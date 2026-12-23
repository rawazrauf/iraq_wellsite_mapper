"""Build data/overview_<region>.json for the validator's zoomed-out Overview:
all petroleum wells + industrial=wellsite pads (plain landuse=industrial areas are left out), from Overpass.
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
    # whole country: every well, every wellsite, and the industrial areas that hold a well (for retag candidates)
    data = overpass('[out:json][timeout:600];area["ISO3166-1"="IQ"][admin_level=2]->.iq;'
                    'node["man_made"="petroleum_well"](area.iq)->.w;'
                    '(.w;way["industrial"="wellsite"](area.iq);way["landuse"="industrial"](around.w:300););out geom;')
else:
    boxes = REGIONS[region]
    parts = "".join(f'node["man_made"="petroleum_well"]({s},{w},{n},{e});way["industrial"="wellsite"]({s},{w},{n},{e});' for s, w, n, e in boxes)
    data = overpass(f"[out:json][timeout:300];({parts});out geom;")
geod = Geod(ellps="WGS84")
wells, pads, pad_ids, industrial, seen = [], [], [], [], set()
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
        if el.get("tags", {}).get("industrial") != "wellsite":
            if el.get("tags", {}).get("landuse") == "industrial":
                industrial.append((el["id"], c, el["tags"]))
            continue
        pads.append([[round(lo, 6), round(la, 6)] for lo, la in c]); pad_ids.append(el["id"])
# 4th field per well: 1 if it sits inside a wellsite, 0 if it has none (the page shows those in yellow)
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

if region == "iraq":
    # ---- The validator's queue: data/candidates.geojson ----
    #   draw    a well with no wellsite: SAM's proposal if there is one, else a 60 m starting square
    #   retag   a well inside a plain landuse=industrial area under 10 ha: tag that area industrial=wellsite
    #   addwell a wellsite with no well inside: put a well node on its wellhead
    import glob, math
    sam = {}
    for f in ["data/sam_proposals.geojson"] + sorted(glob.glob("data/*_candidates.geojson")):
        try:
            for x in json.load(open(f))["features"]:
                p = x["properties"]; w = p.get("well") or (p.get("wells") or [None])[0]
                if w and p.get("model", "sam2") != "hand":
                    sam[w] = x
        except FileNotFoundError:
            pass
    ind = []
    for wid, c, tags in industrial:
        P = Polygon(c)
        if not P.is_valid: P = P.buffer(0)
        ind.append((wid, c, tags, P, abs(geod.geometry_area_perimeter(P)[0])))
    itree = STRtree([i[3] for i in ind]) if ind else None
    cands, retag = [], {}
    def ha(P): return round(abs(geod.geometry_area_perimeter(P)[0]) / 1e4, 3)
    for lon, lat, wid, has in wells:
        if has:
            continue
        pt = Point(lon, lat)
        holders = sorted((ind[int(i)] for i in (itree.query(pt) if itree else []) if ind[int(i)][3].contains(pt)), key=lambda x: x[4])
        small = [h for h in holders if h[4] <= 100000]
        if small and small[0][2].get("industrial") in (None, "wellsite"):
            h = small[0]
            r = retag.setdefault(h[0], {"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [[[round(a, 7), round(b, 7)] for a, b in h[1]]]},
                                       "properties": {"id": f"r{h[0]}", "kind": "retag", "way": h[0], "wells": [], "well_lat": lat, "well_lon": lon,
                                                      "area_ha": round(h[4] / 1e4, 3), "name": h[2].get("name", "")}})
            r["properties"]["wells"].append(wid)
            continue
        note = ""
        if holders:
            t = holders[0][2]
            note = f"inside {('industrial=' + t['industrial']) if t.get('industrial') else 'a large industrial area'}" + (f" ({t['name']})" if t.get("name") else "")
        if wid in sam:
            g = sam[wid]["geometry"]; sp = sam[wid]["properties"]
            props = {"area_ha": sp.get("area_ha"), "capture_date": sp.get("capture_date", ""), "model": "sam2"}
        else:
            dLat = 30 / 111320; dLon = 30 / (111320 * math.cos(math.radians(lat)))
            ring = [[round(lon - dLon, 7), round(lat - dLat, 7)], [round(lon + dLon, 7), round(lat - dLat, 7)],
                    [round(lon + dLon, 7), round(lat + dLat, 7)], [round(lon - dLon, 7), round(lat + dLat, 7)]]
            g = {"type": "Polygon", "coordinates": [ring + [ring[0]]]}
            props = {"area_ha": 0.36, "capture_date": "", "model": "hand"}
        cands.append({"type": "Feature", "geometry": g, "properties": {"id": f"w{wid}", "kind": "draw", "wells": [wid], "well_lat": lat, "well_lon": lon, "note": note, **props}})
    cands += list(retag.values())
    wtree = STRtree([Point(w[0], w[1]) for w in wells]) if wells else None
    for pid, ringc, P in ((pid, r, Polygon(r)) for pid, r in zip(pad_ids, pads)):
        if not P.is_valid: P = P.buffer(0)
        if wtree is not None and len(wtree.query(P.buffer(0.00005), predicate="intersects")):
            continue
        rp = P.representative_point()
        cands.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ringc]},
                      "properties": {"id": f"p{pid}", "kind": "addwell", "way": pid, "wells": [], "well_lat": round(rp.y, 7), "well_lon": round(rp.x, 7), "area_ha": ha(P)}})
    # geographic order (0.1° cells, north to south), so an upload batch stays compact
    cands.sort(key=lambda f: (-round(f["properties"]["well_lat"], 1), round(f["properties"]["well_lon"], 1), f["properties"]["well_lon"]))
    json.dump({"type": "FeatureCollection", "snapshot": out["snapshot"], "features": cands}, open("data/candidates.geojson", "w"), separators=(",", ":"))
    from collections import Counter
    print("candidates:", dict(Counter(f["properties"]["kind"] for f in cands)))
print(f"{region}: {len(wells)} wells ({sum(1 for w in wells if not w[3])} without a pad), {len(pads)} pads")
