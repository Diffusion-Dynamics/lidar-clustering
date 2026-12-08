# Build tools

These scripts produced this package from the source Aldeia da Mata LiDAR project. They are kept here for provenance. They expect to sit in that project's `scripts/` folder and read its `docs/aldeia-da-mata/data/` assets, so they do not run on their own here.

Order (OUT is the package folder):

1. `node --max-old-space-size=6144 export-crown-clustering-dataset.cjs OUT`: writes the CSVs and the boundary, and checks tile hashes and counts.
2. `uv run --with numpy --with pillow --with matplotlib python build-crown-clustering-package.py OUT`: writes the GeoTIFFs, statistics and figures.
3. `uv run --with numpy --with pillow python build-crown-clustering-aerial.py OUT`: builds the village aerial mosaic and crown-outline preview.
4. Run `starter/example_compare.py ../subset-village-1km` and move its `example_results.json` to `OUT/.work/`.
5. `uv run --with numpy --with pillow --with matplotlib --with reportlab python build-crown-clustering-brief.py OUT`: writes the provenance, the PDF brief and SHA256SUMS.
