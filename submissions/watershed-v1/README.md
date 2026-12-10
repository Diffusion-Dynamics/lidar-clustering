# watershed-v1

- **Author:** [@bayalams](https://github.com/bayalams)
- **Family:** Height-model marker-controlled watershed (fixed-window)
- **References:**
  - `scipy.ndimage` (`gaussian_filter`) and `scikit-image` (`peak_local_max`, `watershed`)
  - Popescu, S. C. & Wynne, R. H. (2004), *Seeing the Trees in the Forest: Using Lidar and Multispectral Data Fusion with Local Filtering and Variable Window Size for Estimating Tree Height*, Photogrammetric Engineering & Remote Sensing, 70(5), 589–604 (context for local-maximum treetop detection; this v1 baseline uses a fixed window rather than a height-dependent variable window).
  - Source elevation and orthoimagery data: Direção-Geral do Território (DGT), Portugal, licensed under CC BY 4.0.

## Summary & parameters

`watershed-v1` is a deterministic, reproducible fixed-window marker-controlled watershed baseline graduated from `submissions/_template/` and `notebooks/02_baseline.ipynb`. It operates solely on the 1 m CHM (`ndvi` is accepted by the `segment(chm, ndvi=None)` interface and ignored in v1):

1. Replace `NaN` (and `-9999` NoData) values with `0.0` in a `float32` working copy without mutating the input CHM.
2. Smooth the height grid with `scipy.ndimage.gaussian_filter(height, sigma=SIGMA)`.
3. Build a binary canopy mask `height >= MASK_HEIGHT`.
4. Detect treetop local maxima inside the canopy mask using `skimage.feature.peak_local_max(smooth, min_distance=MIN_DISTANCE, threshold_abs=MIN_HEIGHT, labels=mask.astype(np.int32), exclude_border=False)`.
5. Assign deterministic sequential `int32` markers `1..K` (returning an all-zero `int32` grid if `K == 0`) and flood the inverted smoothed surface via `skimage.segmentation.watershed(-smooth, markers, mask=mask)`.
6. Remove fragments smaller than `MIN_AREA` cells using `np.bincount`, and relabel to contiguous `1..N` (`0 = no crown`) via `starter.relabel`.

| Parameter | Value | Role |
|---|---|---|
| `SIGMA` | `1.0` | Gaussian smoothing standard deviation (m) applied before peak detection and watershed flooding |
| `MIN_DISTANCE` | `3` | Fixed minimum separation (m) between detected treetop markers |
| `MIN_HEIGHT` | `3.0` | Minimum smoothed height (m) required for a treetop marker (`threshold_abs`) |
| `MASK_HEIGHT` | `2.0` | Minimum raw CHM height (m) defining the floodable canopy mask |
| `MIN_AREA` | `4` | Minimum crown area (m² / cells) retained after watershed segmentation |

## How to run

```bash
python -m starter.benchmark --method submissions/watershed-v1/run.py --data subset-village-1km
```

## Benchmark diagnostics (`subset-village-1km`)

Measured on the 1000 × 1000 m `subset-village-1km` tile (see `runtime.json`):

- **Runtime:** `0.485 s` (peak traced Python memory: `47.81 MB`)
- **Detected crowns:** `4,021` (DD baseline: `6,391`)
- **Median crown area / height:** `29.0 m²` / `5.33 m`
- **Canopy coverage (`>= 2 m`):** `0.891` (DD baseline: `0.814`)
- **Diagnostic diff vs. DD baseline (`vs_baseline.json`):** `matched = 3,528`, `precision = 0.877`, `recall = 0.552`, `F1 = 0.678`, `mean_iou_matched = 0.852`, `ari_shared_cells = 0.687`, `ref_split = 89`, `pred_merged = 622`.

> **Note:** Phase 1 reference ground-truth crowns are not yet present. Agreement with the DD baseline in `vs_baseline.json` is strictly a diagnostic diff, **not** ground-truth accuracy.

## Qualitative review notes

Observations from inspecting `outputs/watershed-v1/review_sheet.png` across the three fixed landscape windows:

- **Village & gardens (117 crowns vs. 190 in DD baseline):** Isolated tall garden and roadside trees are cleanly outlined. Several smaller/younger trees (e.g., the row of small trees in the central open lot) are missed because Gaussian smoothing (`SIGMA = 1.0`) lowers narrow 2–3 m peaks below `MIN_HEIGHT = 3.0`. Tightly clustered courtyard trees are occasionally merged, and because `ndvi` is unused, a few elevated non-vegetation returns near roof/wall edges remain inside the `>= 2 m` mask.
- **Open olive grove (281 crowns vs. 402 in DD baseline):** Medium and large isolated olive trees are cleanly separated with smooth, well-shaped boundaries. However, many smaller/lower olive crowns (especially across the eastern half of the window) are omitted due to smoothing attenuation below `MIN_HEIGHT = 3.0` and the `MIN_AREA = 4` filter, while closely spaced olives in hedgerow strips are merged by the fixed `MIN_DISTANCE = 3` m window.
- **Dense canopy (144 crowns vs. 284 in DD baseline):** Prominent individual canopies are captured and overall `>= 2 m` canopy coverage is higher (`0.891` vs. `0.814`), but continuous multi-crown stands suffer from pronounced under-segmentation (merging adjacent crowns into large composite polygons), reflected in `pred_merged = 622` across the 1 km tile.
- **Known failure cases:**
  - **Omission of small/low trees:** Narrow 2–3 m crowns (young trees, small olives) drop below `MIN_HEIGHT = 3.0` after `SIGMA = 1.0` smoothing or below `MIN_AREA = 4`.
  - **Merging in dense/clumped stands:** A fixed `MIN_DISTANCE = 3` m peak window cannot adapt to smaller crowns in dense woodland or tightly planted olive rows.
  - **Splitting of very wide irregular crowns:** Broad multi-leader crowns can still produce multiple local maxima (`ref_split = 89` vs. baseline).
  - **No NDVI / structure filtering & skirt bleed:** Ignoring `ndvi` leaves non-tree elevated returns unfiltered, and flooding the entire `height >= 2.0` mask can absorb adjacent low understory/shrub cells into crown footprints.
