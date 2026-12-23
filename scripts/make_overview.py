"""Build data/overview_<region>.json for the validator's zoomed-out Overview:
all petroleum wells + wellsite / small (<10 ha) landuse=industrial pads in the region, from Overpass.
Usage: python scripts/make_overview.py south"""
import json, socket, sys, time, datetime
import requests, urllib3.util.connection as u3
from shapely.geometry import Polygon
from pyproj import Geod

u3.allowed_gai_family = lambda: socket.AF_INET  # GitHub runners have no IPv6 route
REGIONS = {
    "basra": [(29.90, 46.90, 31.30, 48.00)],
    "south": [(31.20, 46.60, 32.70, 47.90), (30.50, 45.70, 31.80, 47.00), (29.00, 44.50, 31.20, 46.40), (29.90, 46.40, 31.30, 46.90)],
    "wasit": [(32.00, 44.60, 33.60, 46.60)],
    "krg": [(35.90, 42.50, 37.40, 45.00)],
    "kirkuk": [(35.00, 43.60, 35.90, 44.70)],
    "remaining": [(33.25, 41.75, 33.75, 42.25), (33.25, 43.75, 33.75, 44.25), (33.25, 44.25, 33.75, 44.75), (33.75, 41.25, 34.25, 41.75), (33.75, 41.75, 34.25, 42.25), (33.75, 42.25, 34.25, 42.75), (34.25, 44.25, 34.75, 44.75), (34.25, 44.75, 34.75, 45.25), (34.25, 45.25, 34.75, 45.75), (34.75, 43.25, 35.25, 43.75), (34.75, 43.75, 35.25, 44.25), (34.75, 44.75, 35.25, 45.25), (34.75, 45.25, 35.25, 45.75), (35.25, 44.75, 35.75, 45.25), (35.25, 45.25, 35.75, 45.75), (35.75, 42.75, 36.25, 43.25), (35.75, 43.25, 36.25, 43.75), (36.25, 42.25, 36.75, 42.75), (36.75, 41.75, 37.25, 42.25), (36.75, 42.25, 37.25, 42.75)],
}
MIRRORS = ["https://overpass.private.coffee/api/interpreter", "https://overpass-api.de/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]

def overpass(q):
    for attempt in range(4):
        for url in MIRRORS:
            try:
                r = requests.post(url, data={"data": q}, timeout=(20, 400), headers={"User-Agent": "IraqWellsiteMapper/0.1"})
                if r.status_code == 200:
                    d = r.json()
                    # some mirrors lag by many hours: only accept data less than 3 h old
                    base = d.get("osm3s", {}).get("timestamp_osm_base", "")
                    try:
                        age = (datetime.datetime.now(datetime.timezone.utc) - datetime.datetime.fromisoformat(base.replace("Z", "+00:00"))).total_seconds()
                    except ValueError:
                        age = 0
                    if age > 3 * 3600:
                        print(url, f"stale data ({base}), trying the next mirror")
                        continue
                    return d
                print(url, r.status_code)
            except Exception as e:
                print(url, type(e).__name__, str(e)[:120])
        time.sleep(20 * (attempt + 1))
    sys.exit("Overpass unavailable")

region = sys.argv[1]
if region == "iraq":
    # whole country: every well, every wellsite, and small industrial areas within 1 km of a well
    data = overpass('[out:json][timeout:600];area["ISO3166-1"="IQ"][admin_level=2]->.iq;'
                    'node["man_made"="petroleum_well"](area.iq)->.w;'
                    '(.w;way["industrial"="wellsite"](area.iq);way["landuse"="industrial"](around.w:1000););out geom;')
else:
    boxes = REGIONS[region]
    parts = "".join(f'node["man_made"="petroleum_well"]({s},{w},{n},{e});way["industrial"="wellsite"]({s},{w},{n},{e});way["landuse"="industrial"]({s},{w},{n},{e});' for s, w, n, e in boxes)
    data = overpass(f"[out:json][timeout:300];({parts});out geom;")
geod = Geod(ellps="WGS84")
wells, pads, seen = [], [], set()
for el in data["elements"]:
    if (el["type"], el["id"]) in seen:
        continue
    seen.add((el["type"], el["id"]))
    if el["type"] == "node":
        if el.get("tags", {}).get("man_made") == "petroleum_well":
            wells.append([round(el["lon"], 6), round(el["lat"], 6), el["id"]])
    elif el["type"] == "way" and "geometry" in el:
        c = [(p["lon"], p["lat"]) for p in el["geometry"]]
        if len(c) < 4 or c[0] != c[-1]:
            continue
        if el.get("tags", {}).get("industrial") != "wellsite" and abs(geod.geometry_area_perimeter(Polygon(c))[0]) > 100000:
            continue
        pads.append([[round(lo, 6), round(la, 6)] for lo, la in c])
# 4th field per well: 1 if it sits inside a pad, 0 if it has none (the page shows those in yellow)
from shapely.geometry import Point
from shapely.strtree import STRtree
polys = [Polygon(p) for p in pads]
tree = STRtree(polys) if polys else None
for w in wells:
    pt = Point(w[0], w[1])
    inside = tree is not None and any(polys[int(i)].buffer(0.00005).contains(pt) for i in tree.query(pt))
    w.append(1 if inside else 0)
out = {"snapshot": datetime.date.today().isoformat(), "wells": wells, "pads": pads}
json.dump(out, open(f"data/overview_{region}.json", "w"), separators=(",", ":"))
print(f"{region}: {len(wells)} wells ({sum(1 for w in wells if not w[3])} without a pad), {len(pads)} pads")
