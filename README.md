# Iraq Wellsite Mapper

**Open the mapper: https://rawazrauf.github.io/iraq_wellsite_mapper/**
· Retag existing pads: https://rawazrauf.github.io/iraq_wellsite_mapper/retag.html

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

## Validator
`index.html` (GitHub Pages) opens in **Overview**: the whole country, with wells that have no pad in yellow, to find and add missing wells/pads. The queue shows one proposed pad at a time over Esri/Bing; drag corners to nudge, Accept / Reject / Skip / Undo;
uploads accepted pads to OSM in changesets of max 30, in geographic order, after a live check for pads mapped since detection.
Tags: `industrial=wellsite` + `landuse=industrial` only. Input: `data/basra_candidates.geojson` (from the Basra production run).
