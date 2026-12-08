# Phase 1: reference crowns

This folder holds the challenge's ground truth once it is built. Nothing is here yet.

| File | Content |
|---|---|
| `plots.geojson` | One polygon per evaluation plot (EPSG:3763). Properties: `plot_id`, `stratum` (`open`, `dense`, `village`, `edge`), `split` (`dev`/`test`), optional `annotators`, `field_checked`. |
| `reference_crowns.geojson` | One polygon per tree crown (EPSG:3763), with no overlaps inside a plot. Properties: `plot_id`, optional `annotator`, `confidence` (`high`/`medium`/`low`), `changed_since_lidar`. |
| `PROTOCOL.md` | How plots were chosen and how crowns were drawn: imagery and height layers used, rules for touching crowns, shrubs and hedges, and how disagreements were resolved. |

Order matters. Commit `plots.geojson` with its `dev`/`test` split before any method is tuned. Git history is then the record that the test plots were fixed in advance.

Drawing tips:

- Open `subset-village-1km/aerial_2025_rgb_0.25m.tif` and `chm_1m.tif` together in QGIS. They share EPSG:3763 and line up exactly.
- Save polygons as GeoJSON in EPSG:3763.
- Plots outside the village square need aerial imagery for their area. The upstream project can provide 0.25 m crops on request (see `tools/build-crown-clustering-aerial.py`).
