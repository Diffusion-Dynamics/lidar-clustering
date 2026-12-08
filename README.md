<p align="center">
  <a href="https://diffusiondynamics.ai/">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="assets/dd-logo-white.png">
      <img src="assets/dd-logo-black.png" alt="Diffusion Dynamics" width="108">
    </picture>
  </a>
</p>

<h1 align="center">lidar-clustering</h1>

<p align="center">
  <b>Individual tree crown segmentation challenge on public airborne LiDAR</b><br>
  Aldeia da Mata parish, Portugal · by <a href="https://diffusiondynamics.ai/">Diffusion Dynamics</a>
</p>

<p align="center">
  <a href="https://github.com/Diffusion-Dynamics/lidar-clustering/actions/workflows/tests.yml"><img src="https://github.com/Diffusion-Dynamics/lidar-clustering/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
  <a href="https://github.com/Diffusion-Dynamics/lidar-clustering/releases"><img src="https://img.shields.io/github/v/release/Diffusion-Dynamics/lidar-clustering?label=data%20release&color=orange" alt="Data release"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.10%2B-blue.svg" alt="Python 3.10+"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/Code-MIT-green.svg" alt="Code licence: MIT"></a>
  <a href="#licence-and-credit"><img src="https://img.shields.io/badge/Data-CC%20BY%204.0-lightgrey.svg" alt="Data licence: CC BY 4.0"></a>
  <a href="#challenge-phases"><img src="https://img.shields.io/badge/Status-Phase%201%20open-yellow.svg" alt="Status: Phase 1 open"></a>
  <img src="https://img.shields.io/badge/CRS-EPSG%3A3763-informational.svg" alt="CRS EPSG:3763">
</p>

<p align="center">
  <img src="assets/aerial-closeup.jpg" alt="2025 aerial photo of a 200 m village window, without and with the baseline LiDAR crown outlines" width="860">
  <br><sub>A 200 m window of the village subset: 2025 DGT aerial photo (0.25 m), without and with the baseline LiDAR crown outlines.</sub>
</p>

[Diffusion Dynamics](https://diffusiondynamics.ai/) developed this challenge internally to test the state of the art on one specific problem.
**How well can current methods delineate individual tree crowns from Portugal's national 2024 airborne LiDAR in a Mediterranean landscape? And can any of them beat our baseline across a whole parish?**
The problem, data, scoring and results are published openly so that the methods and their limits can be checked and reused.

| | |
|---|---|
| Organiser | [Diffusion Dynamics](https://diffusiondynamics.ai/) |
| Study area | Aldeia da Mata, Crato, Portugal. Official CAOP2025 parish boundary, 37.28 km² |
| Input | 14.6 M occupied 1 m canopy cells (canopy height model), a 7.3 M-point 3D sample, and a 0.25 m aerial photo of a 1 km subset |
| Baseline | 250,323 crowns from seeded region growing ([details](#baseline)) |
| Coordinates | EPSG:3763 (ETRS89 / PT-TM06), metres; heights relative to the Cascais datum |
| Data | Direção-Geral do Território (DGT), CC BY 4.0 |
| Code | MIT |
| Status | **Phase 1 (reference crowns) is open.** No scored results yet. |

The [challenge brief (PDF)](challenge-brief.pdf) is the long-form version of this page, with figures.

## Getting started & workflow

```bash
git clone https://github.com/Diffusion-Dynamics/lidar-clustering.git && cd lidar-clustering
# download the data release (see "Getting the data") into this folder, then:
shasum -a 256 -c SHA256SUMS
python -m venv .venv && source .venv/bin/activate
pip install -e ".[notebooks,dev]"
pytest
```

We follow a three-stage research workflow — start fast in Jupyter on `subset-village-1km/`, then graduate working methods to the reproducible pipeline:

1. **Explore the data** — Open [`notebooks/01_eda.ipynb`](notebooks/01_eda.ipynb) in JupyterLab (`jupyter lab`) to inspect the 1 m CHM, crown distributions, unlabelled canopy cells, and how the existing baseline behaves on the 0.25 m aerial photo.
2. **Build & review your own baseline** — Work in [`notebooks/02_baseline.ipynb`](notebooks/02_baseline.ipynb) to implement a simple baseline from scratch and review it qualitatively against the aerial photo across three contrasting windows (*village*, *open olive grove*, *dense canopy*).
3. **Migrate to the pipeline & benchmark** — Copy [`submissions/_template/`](submissions/_template/) to `submissions/<your-method>/`, move your function into `run.py` as `segment(chm, ndvi=None)`, and run:

```bash
python -m starter.benchmark --method submissions/<your-method>/run.py --data subset-village-1km
```

This writes `pred.tif` (EPSG:3763 GeoTIFF), `runtime.json`, `vs_baseline.json`, and a visual `review_sheet.png` to `outputs/<your-method>/`, and automatically runs `starter/evaluate.py` once Phase 1 reference crowns are present in `reference/`.

## Why this problem

Individual-tree methods are mostly developed and benchmarked in temperate and boreal forests, often with denser LiDAR than national surveys provide.
This parish has a mix of conditions those benchmarks under-represent:

- open cork/holm-oak montado and olive groves with widely spaced trees
- dense plantations and closed stands where most crowns touch
- village gardens with trees next to walls and roofs.

The input is the kind of data a national mapping agency gives away: on average about 18 point records per m² and a 1 m canopy height model.
A 3 m olive crown covers only about 7 cells.
In the baseline, 75% of crowns touch another crown, and it leaves 1.25 M canopy cells of 2 m or more without a crown.
Nobody yet knows how good it, or anything else, is here.

<p align="center">
  <img src="assets/parish-canopy.png" alt="Maximum canopy height across the parish" width="640">
  <br><sub>Maximum canopy height in 10 m blocks across the parish. Dense stands in the north-west, east and south; open scattered-tree land in the centre. The orange square is the 1 km village subset.</sub>
</p>

## Challenge phases

**Phase 1: reference crowns (open).** Build the ground truth that every method is scored against.

- Choose evaluation plots, for example 20 or more plots of 50 × 50 m, stratified across:
  - `open`: montado and olive land
  - `dense`: closed stands
  - `village`: gardens and built-up areas
  - `edge`: plots touching the parish boundary.
- Fix each plot's `split` (`dev` or `test`) **before** any method is tuned. Commit `reference/plots.geojson` first.
- Outline every crown in each plot as a polygon, using the 0.25 m 2025 aerial photo together with the canopy height model.
  - Where possible, two people annotate the same plots independently. Their disagreement sets the realistic ceiling.
  - Record trees that changed between the 2024 LiDAR and the 2025 photo, and plots checked in the field.
- Deliver `reference/plots.geojson` and `reference/reference_crowns.geojson` (schema below), plus `reference/PROTOCOL.md` describing how they were drawn.

**Phase 2: methods (open).** Benchmark the state of the art against the baseline on the `test` plots. Tune only on `dev` plots. Families worth covering:

- **Height-model methods:** variable-window local maxima, marker-controlled watershed, Dalponte & Coomes (2016), Silva et al. (2016).
- **Per-landscape parameter sets:** different settings for each stratum.
- **Point-based methods:** Li et al. (2012), mean-shift/AMS3D, HDBSCAN.
- **Image-based detectors:** RGB detectors such as DeepForest.
- **Learned models:** instance segmentation on height model, NDVI proxy and RGB.

The [brief](challenge-brief.pdf) has a longer list and the known weaknesses of the baseline.

**Phase 3: parish scale.** Run the best method over the whole parish, within the [constraints](#rules).

## Evaluation

```bash
python -m starter.evaluate --pred outputs/<name>/pred.tif \
                           --reference reference/reference_crowns.geojson \
                           --plots reference/plots.geojson --split test --out scores.json
```

- **Prediction (`PRED.tif`):** an int32 crown-label GeoTIFF (0 = no crown) in EPSG:3763 that covers the plots. Use `starter.save_labels_tif()` (or `python -m starter.benchmark`) to write one directly on the `chm_1m.tif` grid.
- **How cells are assigned:** a cell belongs to a crown or plot when its centre is inside the polygon.
- **Crowns cut by a plot edge:** a predicted crown counts in a plot only if at least half of its cells lie inside it.
- **Matching:** crowns are matched one to one at **IoU ≥ 0.5**. Counts are pooled per stratum, per split and overall.
- **Reported metrics:** precision, recall, F1, mean IoU of matched crowns, and split and merged crown counts. Also report runtime and peak memory.
- **Primary score:** F1 on the `test` split, overall and per stratum. Until Phase 1 reference crowns exist, use `review_sheet.png` for qualitative visual review alongside diagnostic baseline diffs (`vs_baseline.json`).

`pytest` (or `python starter/test_evaluate.py`) checks the scorer and GeoTIFF helpers on synthetic scenes.

Reference schema (GeoJSON, EPSG:3763):

| File | Geometry | Properties |
|---|---|---|
| `reference/plots.geojson` | Polygon per plot | `plot_id`, `stratum`, `split` (`dev`/`test`), optional `annotators`, `field_checked` |
| `reference/reference_crowns.geojson` | Polygon per crown, no overlaps within a plot | `plot_id`, optional `annotator`, `confidence`, `changed_since_lidar` |

## Rules

1. The `test` plots are scored once per final method. They are never used to tune, select or train.
2. Split any training data by space (for example `starter/crowns.py: spatial_blocks`), never by random cell or crown.
3. The code must be published with its parameters, and the result must be reproducible from this repository's data.
4. A Phase 3 method must run over the whole parish (10,552 × 8,384 cells) in minutes on a laptop, using no more than about 4 GB of memory. It must be deterministic, and it must keep one global ID per crown (below 2²⁴) across 250 m tiles.
5. Use the data under its CC BY 4.0 licence and include the DGT credit line (see [Licence](#licence-and-credit)).

## Results

Scored on the `test` plots once Phase 1 is complete.

| Method | Submitted by | Test F1 | Precision | Recall | Mean IoU | Runtime (parish) | Code |
|---|---|---|---|---|---|---|---|
| Baseline: seeded region growing | Diffusion Dynamics | pending reference set | | | | ~25 s | [`baseline/`](baseline/) |

Submissions go in `submissions/<name>/`, as described in [submissions/README.md](submissions/README.md).

## Getting the data

Git does not store the large data files (CSV, GeoTIFF, JPEG). They are published as the release asset **`lidar-clustering-data-v1.zip`** (about 530 MB) on the [Releases page](https://github.com/Diffusion-Dynamics/lidar-clustering/releases).
Unzip it into the repository root and run `shasum -a 256 -c SHA256SUMS`. `SHA256SUMS` covers the data files only, and the same file ships in Git and in the zip. Git tracks the code, the brief, the parish boundary, `provenance.json` and `SHA256SUMS`.

Dataset version: `parish-v1-6c651346-d4efb25b-8966915c`.

## Data

### Resolution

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

### Contents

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
| `provenance.json`, `SHA256SUMS` | | Lineage and counts, and checksums of the data files. |

The CSV files and the GeoTIFFs hold the same information. For the full parish, use the GeoTIFFs: they load in seconds.

### Columns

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

### How the data was made

DGT's public LiDAR viewer data was used: 60 source files covering the parish, all hierarchy levels, 1,083,339,788 returns.

1. Keep returns classified as vegetation (classes 3–5).
2. Normalise each return against a 0.5 m bare-earth model built from the same survey's ground returns. Keep heights between 0.1 and 60 m that have supported ground under them (165,576,602 returns).
3. Keep the highest return in each 1 m cell. Gaps are **not** filled.
4. Run the baseline segmentation once over the whole parish (see [Baseline](#baseline)).

The point sample keeps one measured return per occupied 1 m × 1 m × 1 m voxel, then keeps 1 in 5 of those voxels deterministically.

An empty cell means no vegetation return was recorded there. That can be bare ground, a road, water, a roof or a data gap. It is **not** a confirmed absence of trees.

### Limits

- **Nothing here is a verified tree inventory.** The baseline crowns are estimates. Reference crowns are built in Phase 1 of the challenge. Until then, agreement with the baseline is not accuracy.
- **The point sample is for exploration only.** It is thinned, so point-density-based 3D methods will behave differently on the full cloud. The full 165 M normalised returns can be regenerated on request.
- **The NDVI column is only a colour-ratio proxy.** It comes from 8-bit colour attributes in DGT's public viewer data, with no reflectance calibration. Do not use it for tree-health claims.
- **The aerial photo is a different date and is compressed.** It is 2025 orthophotography (DGT Lote 3, acquired between 26 April and 15 July 2025; exact dates unverified), a year after the LiDAR. It is a mosaic of JPEG display tiles on DGT's native grid, so compression artefacts are possible. It is not reflectance-calibrated.
- **The data has no single date.** The LiDAR source files are from 2024 (file names include `04-2024`), and exact acquisition dates within the parish are unverified.
- **The village subset clips crowns at its edge.** `crowns_baseline.csv` in the subset lists crowns whose treetop falls inside the square (6,329). The raster contains 6,391 crown IDs, because some crowns that cross the edge have their treetop outside.
- **Cells near each other are correlated.** Never split train and test sets cell by cell or crown by crown at random. Use spatial blocks (`starter/crowns.py: spatial_blocks`).


## Baseline

[`baseline/tree-clustering-sparse.cjs`](baseline/) is the exact code that produced `baseline_crown_id`. It runs once over the whole parish grid, so crowns never break at tile seams. In order:

1. Smooth the canopy with a 3×3 weighted mean.
2. Find peaks of at least 3 m.
3. Choose seeds, with spacing that grows with tree height from 3 to 6 m.
4. Grow crowns from all seeds at once through a priority queue. A crown's radius is at most 12 m, and growth is limited by height ratio and height steps.
5. Keep crowns of 4 cells or more.

Section 2 of the brief gives the full rules and figures.

## Repository layout

| Folder | Contents |
|---|---|
| `notebooks/` | Guided Jupyter notebooks for Stage 1 EDA (`01_eda.ipynb`) and Stage 2 baseline prototyping (`02_baseline.ipynb`). |
| `starter/` | Installable Python kit: loaders, GeoTIFF writer & metrics (`crowns.py`), plotting (`viz.py`), pipeline runner (`benchmark.py`), official scorer (`evaluate.py`, `test_evaluate.py`), and a reference watershed comparison (`example_compare.py`). |
| `submissions/` | Stage 3 graduated methods (`_template/` to get started), runtime logs, and scores. |
| `data/`, `subset-village-1km/` | Data files (from the release; not in Git) and the parish boundary. |
| `baseline/` | The original Node.js baseline algorithm and how to run it. |
| `reference/` | Phase 1 output: plots, reference crowns, protocol. |
| `assets/` | Logo and README figures. |
| `.github/workflows/` | CI: unit tests run on every push and pull request. |
| `tools/` | The scripts that built the data release from the upstream processing project. Kept for provenance; they do not run on their own here. |

## Licence and credit

- **Code** (starter kit, scorer, baseline, tools): MIT, see [LICENSE](LICENSE).
- **Data:** derived from Direção-Geral do Território (DGT) LiDAR, 2025 orthophotography and the CAOP2025 boundary, all CC BY 4.0. Required credit: *“Informação geográfica cedida pela Direção-Geral do Território”*, with a note that the data has been processed.
- **Derived data** in this repository (canopy grid, baseline crowns, rasters): CC BY 4.0. Cite as below.

```
Diffusion Dynamics (2026). lidar-clustering: individual tree crown segmentation challenge, Aldeia da Mata, Portugal.
https://github.com/Diffusion-Dynamics/lidar-clustering.
Dataset version parish-v1-6c651346-d4efb25b-8966915c. Source data © Direção-Geral do Território, CC BY 4.0.
```

## References

- Popescu & Wynne (2004), *Photogrammetric Engineering & Remote Sensing* 70(5): variable-window local maxima.
- Dalponte & Coomes (2016), *Methods in Ecology and Evolution* 7(10).
- Silva et al. (2016), *Canadian Journal of Remote Sensing* 42(5).
- Li, Guo, Jakubowski & Kelly (2012), *Photogrammetric Engineering & Remote Sensing* 78(1).
- Weinstein et al. (2020), DeepForest, *Methods in Ecology and Evolution* 11(12).
- Roussel et al., lidR, and *The lidR handbook*: [individual tree detection and segmentation](https://r-lidar.github.io/lidRbook/itd.html).
