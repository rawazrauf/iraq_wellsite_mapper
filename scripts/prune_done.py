"""Remove work that is already done in OSM from the validator's lists, so every device starts from the real
OSM state rather than its own local progress. Read-only towards OSM; it only ever removes entries:
- data/<region>_candidates.geojson: drop pads whose well already sits inside a wellsite polygon, or that overlap one >30%
- data/<region>_retag.json: drop ways that already carry industrial=wellsite or no longer exist"""
import datetime, json, glob, os, socket, sys, time
import requests, urllib3.util.connection as u3
from shapely.geometry import shape, Point, Polygon
from shapely.strtree import STRtree

u3.allowed_gai_family = lambda: socket.AF_INET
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
                print(url, type(e).__name__, str(e)[:100])
        time.sleep(20 * (attempt + 1))
    sys.exit("Overpass unavailable")

for path in sorted(glob.glob("data/*_candidates.geojson")):
    region = os.path.basename(path).split("_")[0]
    fc = json.load(open(path)); feats = fc["features"]
    if not feats:
        continue
    lats = [f["properties"]["well_lat"] for f in feats]; lons = [f["properties"]["well_lon"] for f in feats]
    s, w, n, e = min(lats) - 0.02, min(lons) - 0.02, max(lats) + 0.02, max(lons) + 0.02
    data = overpass(f'[out:json][timeout:300];way["industrial"="wellsite"]({s},{w},{n},{e});out geom;')
    polys = []
    for el in data["elements"]:
        c = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
        if len(c) >= 4 and c[0] == c[-1]:
            g = Polygon(c)
            polys.append(g if g.is_valid else g.buffer(0))
    tree = STRtree(polys) if polys else None
    keep = []
    for f in feats:
        p = f["properties"]; pad = shape(f["geometry"]); pad = pad if pad.is_valid else pad.buffer(0)
        well = Point(p["well_lon"], p["well_lat"]); done = False
        if tree is not None:
            for i in tree.query(pad.buffer(0.0005)):
                g = polys[int(i)]
                if g.contains(well) or g.intersection(pad).area > 0.3 * pad.area:
                    done = True; break
        if not done:
            keep.append(f)
    print(f"{region}: {len(feats)} candidates, {len(feats) - len(keep)} already mapped in OSM -> {len(keep)} left")
    fc["features"] = keep
    json.dump(fc, open(path, "w"))

for path in sorted(glob.glob("data/*_retag.json")):
    items = json.load(open(path))
    if not items:
        continue
    ids = ",".join(str(i["way"]) for i in items)
    data = overpass(f"[out:json][timeout:120];way(id:{ids});out tags;")
    tagged = {el["id"]: el.get("tags", {}) for el in data["elements"]}
    keep = [i for i in items if i["way"] in tagged and tagged[i["way"]].get("industrial") != "wellsite"]
    print(f"{os.path.basename(path)}: {len(items)} ways, {len(items) - len(keep)} done or gone -> {len(keep)} left")
    json.dump(keep, open(path, "w"))
