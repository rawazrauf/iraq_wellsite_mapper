# Iraq Wellsite Mapper

**Open the mapper: https://rawazrauf.github.io/iraq_wellsite_mapper/**
· **Download the data** (GeoJSON / FlatGeobuf / GeoParquet, for QGIS and cloud tools): [`data/export/`](data/export/)

![Oil wells and wellsites in OpenStreetMap — Iraq, December 2026](images/iraq_wellsites_osm_2026-12.png)

Assisted OSM mapping of `industrial=wellsite` + `landuse=industrial` pads around Iraq's
`man_made=petroleum_well` nodes that have none (~1,990 as of Dec 2026).
Polygons are proposed by Segment Anything (point prompt at the well) on high-resolution imagery,
fitted to clean 4-node rectangles, and every one is human-validated before upload. Not an import.

## Status (23 Dec 2026)
All governorates done: Basra, Maysan · Dhi Qar · Muthanna, Wasit, Kurdistan Region, Kirkuk, and a final push for
Sulaymaniyah/Garmian, Diyala, Salahaddin, Nineveh and Anbar. OSM went from 425 wellsites (Jan 2026) to ~3,070,
against ~3,200 well nodes. Changesets carry `#IraqWellsiteMapper`.

- `iraq_wellsite_pilot.ipynb` — proposal pipeline (SAM 2 on GitHub Actions CPU; run per region with `run_region.trigger`)
- `pilot_results/` — benchmarks and per-region run summaries
- `data/` — candidate list, Overview snapshot, SAM proposals, and `export/` (the public backup)

## Mapper — `index.html`
Opens in **Overview**: the whole country from the snapshot (`data/overview_iraq.json`), wellsites in magenta, wells with
no wellsite in yellow, live OSM data from zoom 14. Tap a well, or put the cross on a missing one, then **Add pad / well
here**; inside a wellsite that's already mapped it adds just the well. **Edit here in iD** opens the same spot in iD.

**Candidates** — one Iraq-wide list (`data/candidates.geojson`), rebuilt from OSM by the overview workflow:

| Kind | What | Accept does |
|---|---|---|
| draw | well with no wellsite | creates the pad you shaped (starts from SAM's proposal, or a 60 m square) |
| retag | well inside a plain `landuse=industrial` area under 10 ha | adds `industrial=wellsite` to that area, other tags kept |
| add well | wellsite with no well inside | creates a `man_made=petroleum_well` node where you dragged the red dot |

Shape tools for new pads: drag corners, tap midpoints to add points, **Remove pt**, **Square** (iD-style), **Reset**,
magnifier while dragging, live magenta outlines of what's in OSM with overlap warnings. **Upload** sends up to 30 per
changeset (OSM OAuth2, `write_api`) after a live re-check: a pad that's now mapped, an area someone else tagged, or a
well that appeared meanwhile is skipped. No names are added.

## Workflows (all started by committing a trigger file, or by hand in the Actions tab)
| Workflow | Trigger file | What it does |
|---|---|---|
| `run_region.yml` | `run_region.trigger` (region name) | SAM 2 proposals for a region, 4 shards + merge → `data/<region>_candidates.geojson`; the next candidate rebuild uses them as starting shapes (kept proposals: `data/sam_proposals.geojson`) |
| `pilot.yml` | `run_pilot.trigger` (`benchmark <set>`) | Benchmark against mapped wellsites |
| `overview.yml` | `overview.trigger` (`iraq`) | Rebuilds the Overview snapshot and the candidate list from OSM (`scripts/make_overview.py`) |
| `backup.yml` | `backup.trigger` (also runs monthly, 1st of the month) | Exports all Iraqi oil wells and wellsites from OSM to `data/export/` and logs what changed since the last backup |
