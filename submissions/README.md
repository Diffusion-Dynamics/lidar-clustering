# Submissions

Once a method is prototyped and visually reviewed in `notebooks/02_baseline.ipynb`, graduate it here so it can be benchmarked reproducibly.

## 1. Create a submission folder

Copy `submissions/_template/` to `submissions/<short-name>/` and implement `segment(chm, ndvi=None) -> np.ndarray` in `run.py`.

## 2. Run the benchmark pipeline

From the repository root:

```bash
python -m starter.benchmark --method submissions/<short-name>/run.py --data subset-village-1km
```

This writes the following artifacts into `outputs/<short-name>/` (gitignored):

- `pred.tif` — EPSG:3763 int32 crown-label GeoTIFF compatible with `starter/evaluate.py`.
- `runtime.json` — wall time, peak traced Python memory, and crown count.
- `vs_baseline.json` — diagnostic comparison against the DD baseline (not accuracy).
- `review_sheet.png` — visual side-by-side contact sheet across three fixed landscape windows (village, open olive grove, dense canopy).
- `scores_<split>.json` — generated automatically whenever Phase 1 reference crowns are present in `reference/`.

## 3. What to commit in `submissions/<short-name>/`

| File | Content |
|---|---|
| `README.md` | Method summary, references, parameters, author(s), qualitative review notes, and known failure cases. |
| `run.py` | Reproducible Python code exposing `segment(chm, ndvi=None)` (or a link if external). |
| `runtime.json` | Copy of `outputs/<short-name>/runtime.json` (village subset, and full parish for Phase 3). |
| `scores_test.json` | Output of `starter/evaluate.py ... --split test` once Phase 1 reference crowns exist. |
| `scores_dev.json` | Optional `--split dev` scores once Phase 1 reference crowns exist. |

Do not commit large prediction rasters (`pred.tif`). For full-parish runs, publish them as release assets and record their SHA-256 in the submission's `README.md`.

When ready for the leaderboard, add a row to the Results table in the top-level `README.md`.
