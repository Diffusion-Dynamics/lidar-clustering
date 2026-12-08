# clustering-lidar: Aldeia da Mata crown segmentation

This repository supports a side-quest experiment: find a better way to split the airborne-LiDAR canopy of one
Portuguese parish (Aldeia da Mata, Crato, CAOP2025 boundary, 37.28 km²) into individual tree crowns.
Start with `crown-clustering-brief.pdf`. It covers the goals, the baseline method, how to evaluate results and some first ideas.

Dataset version: `parish-v1-6c651346-d4efb25b-8966915c` (the same build as the project's live viewer).
Coordinates are EPSG:3763 (ETRS89 / PT-TM06) in metres. Elevations are in metres (Cascais vertical datum, as delivered by DGT).

## Getting the data

Git does not store the large data files (CSV, GeoTIFF, JPEG). They are listed in `.gitignore`.
Copy them into `data/` and `subset-village-1km/` from the distributed package `crown-clustering-sidequest.zip`, then check them:

```
shasum -a 256 -c SHA256SUMS
```

Git tracks the code, the brief, the parish boundary, `provenance.json` and `SHA256SUMS`.

## Repository layout

| Folder | Contents |
|---|---|
| `data/`, `subset-village-1km/` | The data files, described below (not in Git). |
| `starter/` | Python loaders, metrics and an example comparison. Add new methods here or next to it. |
| `baseline/` | `tree-clustering-sparse.cjs`, the exact baseline algorithm that produced `baseline_crown_id` (see `baseline/README.md`). |
| `tools/` | The scripts that built this package. They run inside the source LiDAR project, not on their own (see `tools/README.md`). |

## Resolution

| | Value |
|---|---|
| DGT stated mean point density (national survey) | 10 points/m², ±30 cm horizontal and ±10 cm vertical accuracy |
| Counted in this parish | 680,094,369 point records in 37.28 km² ≈ 18 per m² (spacing ≈ 0.23 m). This includes all returns and probably overlap between flight strips. |
| Ground points (class 2) | ≈ 13.5 per m² |
| Vegetation points (classes 3–5) | ≈ 4.7 per m² averaged over the parish. Much denser over canopy, since about 39% of the parish area has vegetation returns. |
| Canopy height model and crowns (this package) | 1 m cells |
| 3D point sample | 1 return per 1 m voxel, 1 in 5 voxels kept |
| 2025 aerial photo (village) | 0.25 m |

The point density would support a 0.5 m canopy grid. A 3 m crown covers only about 7 cells at 1 m, so trying 0.5 m is a worthwhile experiment. The data can be regenerated at 0.5 m on request.

## Contents

| Path | Rows / size | What it is |
|---|---|---|
| `data/canopy_cells.csv` | 14,623,653 rows, ~768 MB | One row per occupied 1 m canopy cell (the segmentation input). |
| `data/crowns_baseline.csv` | 250,323 rows | One row per crown found by the current algorithm (the baseline). |
| `data/points_sample.csv` | 7,323,951 rows, ~314 MB | A 3D vegetation point **sample** (see limits below). |
| `data/chm_1m.tif` | 10,552 × 8,384 px | Canopy height model GeoTIFF (float32, NoData −9999). |
| `data/baseline_crowns_1m.tif` | same grid | Baseline crown ID per cell (int32, 0 = not in a crown). |
| `data/ndvi_proxy_1m.tif` | same grid | Uncalibrated NDVI proxy (float32, NoData −9999). |
| `data/parish_boundary_epsg3763.geojson` | 1 feature | Official CAOP2025 parish boundary. |
| `subset-village-1km/` | 1000 × 1000 px | The same six data files clipped to the 1 km village square `[34250, −40750, 35250, −39750]`. Use it to iterate quickly. |
| `subset-village-1km/aerial_2025_rgb_0.25m.tif` | 4000 × 4000 px | 2025 DGT aerial photo (RGB, 0.25 m) of the village square. Each 4 × 4 pixel block aligns with one 1 m cell. Use it to draw reference crowns. |
| `subset-village-1km/aerial_2025_with_baseline_crowns.jpg` (+ `.jgw`) | 4000 × 4000 px | The same photo with the baseline crown outlines drawn in red, as a review aid. |
| `starter/` | | Python helpers, metrics and a runnable example that compares algorithms. |
| `provenance.json`, `SHA256SUMS` | | Lineage, counts and checksums. |

The CSV files and the GeoTIFFs hold the same information. For the full parish, use the GeoTIFFs: they load in seconds.

## Columns

**canopy_cells.csv**

- `cell_col`, `cell_row`: the cell's position in the parish grid. Column 0 is x = 28572 and row 0 is y = −36420 (north edge). Row numbers increase southwards. These indices match the pixels of the GeoTIFFs exactly.
- `x`, `y`, `z`: the position of the **highest vegetation return in the cell**. This is not the cell centre. `z` is absolute elevation.
- `height_m`: height above the ground model, between 0.1 and 60 m.
- `ndvi_proxy`: (NIR − red) / (NIR + red) from 8-bit colours. Blank when it cannot be computed.
- `baseline_crown_id`: the crown this cell belongs to under the current algorithm. 0 means the cell is not in any crown.

**crowns_baseline.csv**

- `crown_id`: the crown's ID.
- `treetop_x`, `treetop_y`, `treetop_z`, `height_m`: the highest measured cell in the crown.
- `area_m2`: the number of occupied 1 m cells.
- `median_ndvi_proxy`, `valid_ndvi_cells`: the median proxy value and how many cells it was computed from.
- `flag_sparse`: the crown has fewer than 8 cells.
- `flag_touching`: the crown shares an edge with another crown.
- `flag_edge`: the treetop is within 12 m of the parish boundary.

**points_sample.csv**

- `x`, `y`, `z`, `height_m`, `ndvi_proxy`: as above.
- `baseline_crown_id`: the crown of the cell under the point. It is 0 if the point is below 2 m or above that crown's top.

## How the data was made

DGT's public LiDAR viewer data was used: 60 source files covering the parish, all hierarchy levels, 1,083,339,788 returns.

1. Keep returns classified as vegetation (classes 3–5).
2. Normalise each return against the project's 0.5 m bare-earth model. Keep heights between 0.1 and 60 m that have supported ground under them (165,576,602 returns).
3. Keep the highest return in each 1 m cell. Gaps are **not** filled.
4. Run the baseline segmentation once over the whole parish (described in the brief).

The point sample keeps one measured return per occupied 1 m × 1 m × 1 m voxel, then keeps 1 in 5 of those voxels deterministically.

An empty cell means no vegetation return was recorded there. That can be bare ground, a road, water, a roof or a data gap. It is **not** a confirmed absence of trees.

## Limits

- **Nothing here is a verified tree inventory.** The baseline crowns are estimates, and no reference trees exist yet. Agreement with the baseline is not accuracy.
- **The point sample is for exploration only.** It is thinned, so point-density-based 3D methods will behave differently on the full cloud. The full 165 M normalised returns can be regenerated on request.
- **The NDVI column is only a colour-ratio proxy.** It comes from the viewer's 8-bit colours, with no reflectance calibration. Do not use it for tree-health claims.
- **The aerial photo is a different date and is compressed.** It is 2025 orthophotography (DGT Lote 3, acquired between 26 April and 15 July 2025; exact dates unverified), a year after the LiDAR. It is a mosaic of the project's JPEG display tiles on DGT's native grid, so compression artefacts are possible. It is not reflectance-calibrated. It was assembled from the project's local tiles, with no new download from DGT.
- **The data has no single date.** The LiDAR source files are from 2024 (file names include `04-2024`), and exact acquisition dates within the parish are unverified.
- **The village subset clips crowns at its edge.** `crowns_baseline.csv` in the subset lists crowns whose treetop falls inside the square (6,329). The raster contains 6,391 crown IDs, because some crowns that cross the edge have their treetop outside.
- **Cells near each other are correlated.** Never split train and test sets cell by cell or crown by crown at random. Use spatial blocks (`starter/crowns.py: spatial_blocks`).

## Starter

```
cd starter
python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt
python example_compare.py ../subset-village-1km
```

The example runs three simple watershed variants on the village subset. It prints crown matching (IoU ≥ 0.5), split/merge counts, adjusted Rand index on shared cells and coverage, all measured against the baseline. It takes well under a second per method on a laptop.

## Licence and credit

The source data is LiDAR from Direção-Geral do Território (DGT), CC BY 4.0. Credit it as: “Informação geográfica cedida pela Direção-Geral do Território”, with a note that it has been processed. The parish boundary is from CAOP2025 (DGT). The derived crowns and rasters were produced by the Aldeia da Mata LiDAR project and should be cited with the dataset version above.
