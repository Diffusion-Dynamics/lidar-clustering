# Notebooks

Use these notebooks to explore the data and prototype your first baseline before migrating it to the pipeline:

1. `01_eda.ipynb` — Inspect the 1 km village subset, crown statistics, unlabelled canopy cells, and where the existing baseline struggles.
2. `02_baseline.ipynb` — Implement your own simple baseline, inspect it visually against the 0.25 m aerial photo, and iterate on failure modes.

## Notebook hygiene

- **Keep raw data read-only.** Never write predictions or figures into `data/` or `subset-village-1km/`; write temporary artifacts to `outputs/` (gitignored).
- **Clear heavy outputs before committing** (or keep only small, intentional summary plots) so pull requests stay easy to review.
- **Graduate working code to `.py`.** Once a baseline looks solid in `02_baseline.ipynb`, copy it into `submissions/<your-method>/run.py` and run `python -m starter.benchmark` from the repo root.
