"""Back up every petroleum well and wellsite in Iraq from OSM into data/export/, in formats GIS tools open directly:

  iraq_oil_wells.geojson / .fgb / .parquet     man_made=petroleum_well (nodes)
  iraq_wellsites.geojson / .fgb / .parquet     industrial=wellsite (ways and multipolygons)
  CHANGES.md                                   what changed since the previous backup, newest first

Each feature keeps its OSM type, id, version and timestamp plus all its tags, so a deleted or damaged feature can be
found and put back. Mapper names and user ids are left out on purpose.
Usage: python scripts/export_backup.py"""
import datetime, json, os, socket, sys, time
import requests, urllib3.util.connection as u3
import geopandas as gpd
from shapely.geometry import Point, Polygon, MultiPolygon, LineString, mapping, shape
from shapely.ops import polygonize, unary_union
from pyproj import Geod

u3.allowed_gai_family = lambda: socket.AF_INET  # GitHub runners have no IPv6 route
OUT = "data/export"
MIRRORS = ["https://overpass-api.de/api/interpreter", "https://overpass.private.coffee/api/interpreter",
           "https://overpass.kumi.systems/api/interpreter", "https://maps.mail.ru/osm/tools/overpass/api/interpreter"]
GEOD = Geod(ellps="WGS84")


def overpass(q):
    for attempt in range(4):
        for url in MIRRORS:
            try:
                r = requests.post(url, data={"data": q}, timeout=(20, 600), headers={"User-Agent": "IraqWellsiteMapper/0.1"})
                if r.status_code != 200:
                    print(url, r.status_code); continue
                d = r.json()
                base = d.get("osm3s", {}).get("timestamp_osm_base", "")
                age = (datetime.datetime.now(datetime.timezone.utc)
                       - datetime.datetime.fromisoformat(base.replace("Z", "+00:00"))).total_seconds() if base else 0
                if age > 3 * 3600:  # some mirrors lag by many hours: a backup must be current
                    print(url, f"stale data ({base}), trying the next mirror"); continue
                return d
            except Exception as e:
                print(url, type(e).__name__, str(e)[:100])
        time.sleep(30 * (attempt + 1))
    sys.exit("Overpass unavailable - no backup written")


def meta(el):
    p = {"osm_type": el["type"], "osm_id": el["id"], "version": el.get("version"),
         "timestamp": el.get("timestamp"), "changeset": el.get("changeset")}
    p.update(el.get("tags", {}))
    return p


def relation_geom(el):
    outer, inner = [], []
    for m in el.get("members", []):
        g = m.get("geometry")
        if m["type"] == "way" and g and len(g) > 1:
            (inner if m.get("role") == "inner" else outer).append(LineString([(p["lon"], p["lat"]) for p in g]))
    polys = list(polygonize(unary_union(outer))) if outer else []
    holes = list(polygonize(unary_union(inner))) if inner else []
    if not polys:
        return None
    g = unary_union(polys)
    for h in holes:
        g = g.difference(h)
    return g


data = overpass('[out:json][timeout:600];area["ISO3166-1"="IQ"][admin_level=2]->.iq;'
                '(node["man_made"="petroleum_well"](area.iq);nwr["industrial"="wellsite"](area.iq););out meta geom;')
snapshot = data["osm3s"]["timestamp_osm_base"]
wells, sites, skipped = [], [], 0
for el in data["elements"]:
    tags = el.get("tags", {})
    if tags.get("industrial") == "wellsite":
        if el["type"] == "way":
            c = [(p["lon"], p["lat"]) for p in el.get("geometry", [])]
            g = Polygon(c) if len(c) >= 4 and c[0] == c[-1] else None
        elif el["type"] == "relation":
            g = relation_geom(el)
        else:
            g = Point(el["lon"], el["lat"])  # a wellsite tagged on a node: kept so nothing is lost
        if g is None or g.is_empty:
            skipped += 1; continue
        if not g.is_valid:
            g = g.buffer(0)
        p = meta(el)
        if g.geom_type in ("Polygon", "MultiPolygon"):
            p["area_m2"] = round(abs(GEOD.geometry_area_perimeter(g)[0]))
        sites.append({"type": "Feature", "geometry": mapping(g), "properties": p})
    elif tags.get("man_made") == "petroleum_well" and el["type"] == "node":
        wells.append({"type": "Feature", "geometry": mapping(Point(el["lon"], el["lat"])), "properties": meta(el)})

os.makedirs(OUT, exist_ok=True)


def load_prev(name):
    try:
        return {(f["properties"]["osm_type"], f["properties"]["osm_id"]): f for f in json.load(open(f"{OUT}/{name}.geojson"))["features"]}
    except (FileNotFoundError, json.JSONDecodeError, KeyError):
        return None


def diff(prev, cur):
    now = {(f["properties"]["osm_type"], f["properties"]["osm_id"]): f for f in cur}
    if prev is None:
        return None
    gone = sorted(set(prev) - set(now)); new = sorted(set(now) - set(prev))
    changed = sorted(k for k in set(prev) & set(now) if prev[k]["properties"].get("version") != now[k]["properties"].get("version"))
    return gone, new, changed


report = [f"## Backup {snapshot[:16].replace('T', ' ')} UTC",
          f"{len(wells)} oil wells, {len(sites)} wellsites" + (f" ({skipped} wellsites without usable geometry skipped)" if skipped else "")]
alarm = []
for name, feats, label in (("iraq_oil_wells", wells, "wells"), ("iraq_wellsites", sites, "wellsites")):
    d = diff(load_prev(name), feats)
    if d is None:
        report.append(f"- {label}: first backup"); continue
    gone, new, changed = d
    report.append(f"- {label}: {len(new)} added, {len(changed)} edited, {len(gone)} deleted")
    if gone:
        report.append("  - deleted: " + ", ".join(f"https://www.openstreetmap.org/{t}/{i}" for t, i in gone[:200])
                      + (" …" if len(gone) > 200 else ""))
    if changed and len(changed) <= 200:
        report.append("  - edited: " + ", ".join(f"{t}/{i}" for t, i in changed))
    if len(gone) >= 20:
        alarm.append(f"{len(gone)} {label} deleted")

for name, feats in (("iraq_oil_wells", wells), ("iraq_wellsites", sites)):
    fc = {"type": "FeatureCollection", "snapshot": snapshot,
          "attribution": "© OpenStreetMap contributors, ODbL 1.0 (https://www.openstreetmap.org/copyright)", "features": feats}
    json.dump(fc, open(f"{OUT}/{name}.geojson", "w"), ensure_ascii=False, separators=(",", ":"))
    gdf = gpd.GeoDataFrame.from_features(feats, crs="EPSG:4326")
    gdf.to_file(f"{OUT}/{name}.fgb", driver="FlatGeobuf")
    gdf.to_parquet(f"{OUT}/{name}.parquet")

old = open(f"{OUT}/CHANGES.md").read().split("\n", 2)[2] if os.path.exists(f"{OUT}/CHANGES.md") else ""
open(f"{OUT}/CHANGES.md", "w").write("# Backup log (newest first)\n\n" + "\n".join(report) + "\n\n" + old)
open("backup_summary.txt", "w").write(("ALARM: " + "; ".join(alarm) + " — " if alarm else "") + report[1])
print("\n".join(report))
