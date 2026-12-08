# Submissions

Each method gets its own folder, `submissions/<short-name>/`, containing:

| File | Content |
|---|---|
| `README.md` | Method, references, parameters and how they were chosen (dev plots only), author(s), and known failure cases. |
| `scores_test.json` | Output of `starter/evaluate.py ... --split test --out scores_test.json`. |
| `scores_dev.json` | The same for `--split dev` (optional). |
| `run.*` or a link | Code that reproduces the prediction from this repository's data. |
| `runtime.json` | Wall time and peak memory, for the village subset and, for Phase 3, the whole parish. |

Do not commit large prediction rasters. Publish them as release assets and record their SHA-256 in the submission's README.

Then add a row to the Results table in the top-level README.
