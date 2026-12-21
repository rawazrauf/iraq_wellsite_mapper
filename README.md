# Iraq Wellsite Mapper

Assisted OSM mapping of `industrial=wellsite` + `landuse=industrial` pads around Iraq's
`man_made=petroleum_well` nodes that have none (~1,990 as of Dec 2026).
Polygons are proposed by Segment Anything (point prompt at the well) on high-resolution imagery,
fitted to clean 4-node rectangles, and every one is human-validated before upload. Not an import.

## Status
Pilot: 100 random wells (50 Rumaila, 50 Kirkuk) to measure accept / nudge / reject rates.

- `iraq_wellsite_pilot.ipynb` — the pilot (runs in Colab with GPU; SAM 2 + SAM 3)
- `.github/workflows/pilot.yml` — the same pilot on GitHub Actions (CPU, SAM 2 only)
- `pilot_results/` — contact sheets, proposed pads (GeoJSON), summary CSV

## Validator
`index.html` (GitHub Pages): one proposed pad at a time over Esri/Bing; drag corners to nudge, Accept / Reject / Skip / Undo;
uploads accepted pads to OSM in changesets of max 30, in geographic order, after a live check for pads mapped since detection.
Tags: `industrial=wellsite` + `landuse=industrial` only. Input: `data/basra_candidates.geojson` (from the Basra production run).
