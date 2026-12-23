# Iraq oil wells and wellsites — OSM backup

Every `man_made=petroleum_well` node and every `industrial=wellsite` area in Iraq, copied from OpenStreetMap by
`scripts/export_backup.py` (workflow `backup.yml`). Each feature keeps its OSM type, id, version, timestamp, changeset
and all tags; wellsites also get `area_m2`. Mapper names and user ids are not included.

| File | What |
|---|---|
| `iraq_oil_wells.geojson` · `.fgb` · `.parquet` | oil wells (points) |
| `iraq_wellsites.geojson` · `.fgb` · `.parquet` | wellsites (polygons) |
| `CHANGES.md` | added / edited / deleted since the previous backup, newest first |

## Open in QGIS
*Layer → Add Layer → Add Vector Layer → Protocol: HTTP(S)* and paste a URL, e.g.

    https://raw.githubusercontent.com/rawazrauf/iraq_wellsite_mapper/main/data/export/iraq_wellsites.fgb
    https://raw.githubusercontent.com/rawazrauf/iraq_wellsite_mapper/main/data/export/iraq_oil_wells.fgb

FlatGeobuf (`.fgb`) streams only the area you're looking at. GeoParquet (`.parquet`) suits DuckDB, GeoPandas,
Apache Sedona and other cloud tools, e.g. in DuckDB:

    INSTALL spatial; LOAD spatial;
    SELECT count(*), sum(area_m2)/1e6 AS km2
    FROM 'https://raw.githubusercontent.com/rawazrauf/iraq_wellsite_mapper/main/data/export/iraq_wellsites.parquet';

Older states are in the git history of these files (each backup is one commit).

## Restoring after vandalism
1. `CHANGES.md` lists deleted features with links. Check the OSM history of one to find the changeset that removed them.
2. The cleanest fix is reverting that changeset (JOSM Reverter plugin, or ask the Data Working Group for large cases).
3. If that's not possible, the previous backup's GeoJSON has the geometry and tags to redraw them.

## Licence
© OpenStreetMap contributors. Data available under the Open Database License 1.0
(https://www.openstreetmap.org/copyright). If you use it, credit "© OpenStreetMap contributors".
