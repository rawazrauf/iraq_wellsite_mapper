# Iraq Wellsite Mapper

**Open the mapper: https://rawazrauf.github.io/iraq_wellsite_mapper/**
· **Download the data** (GeoJSON / FlatGeobuf / GeoParquet, for QGIS and cloud tools): [`data/export/`](data/export/)
· Retag existing pads: https://rawazrauf.github.io/iraq_wellsite_mapper/retag.html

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
- `data/` — validator queues, retag lists and Overview snapshots

## Validator — `index.html`
Opens in **Overview**: the whole country from a daily-ish snapshot (`data/overview_iraq.json`), wells with no pad in yellow,
live OSM data from zoom 14. Tap a well (or put the cross on a missing one) → **Add pad / well here**; inside a pad that's
already mapped it adds just the well.

**Queue** (region menu → Back to queue): one proposed pad at a time over Esri/Bing. Drag corners, tap midpoints to add
points, **Remove pt**, **Square** (iD-style orthogonalize), **Reset**, magnifier while dragging, live magenta outlines of
what's already in OSM with overlap warnings. Accept / Reject / Skip / Undo. **Upload** sends accepted pads in changesets of
max 30 (OSM OAuth2, `write_api`), after a live re-check: >30% overlap with an existing polygon is skipped, a small overlap
goes back to the queue. Tags: `industrial=wellsite` + `landuse=industrial`, no names.

## Retag — `retag.html`
Existing small `landuse=industrial` polygons that hold a well: add `industrial=wellsite` (other tags kept), optionally fix
the outline. Shared nodes are locked; a different `industrial=*` value is only replaced after explicit confirmation.
Lists: `data/<region>_retag.json`.

## Workflows (all started by committing a trigger file, or by hand in the Actions tab)
| Workflow | Trigger file | What it does |
|---|---|---|
| `run_region.yml` | `run_region.trigger` (region name) | SAM 2 proposals for a region, 4 shards + merge → `data/<region>_candidates.geojson` |
| `pilot.yml` | `run_pilot.trigger` (`benchmark <set>`) | Benchmark against mapped wellsites |
| `overview.yml` | `overview.trigger` (`iraq`) | Rebuilds the Overview snapshot (`scripts/make_overview.py`) |
| `backup.yml` | `backup.trigger` (also runs monthly, 1st of the month) | Exports all Iraqi oil wells and wellsites from OSM to `data/export/` and logs what changed since the last backup |
| `prune.yml` | `prune.trigger` | Removes queue/retag entries already done in OSM (`scripts/prune_done.py`); read-only towards OSM, manual only |
