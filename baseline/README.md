# Baseline algorithm

`tree-clustering-sparse.cjs` is the exact code that produced `baseline_crown_id` and `crowns_baseline.csv`. Its SHA-256 is recorded as `baselineAlgorithmSha256` in `../provenance.json`.

It has no dependencies. `clusterSparse(canopy, bounds, width, height)` takes:

- `canopy`: a `Float32Array` of `[x, y, z, height]` for each occupied 1 m cell.
- `bounds`: the grid's `[x0, y0, x1, y1]`, here `[28572, -44804, 39124, -36420]` in EPSG:3763.
- `width`, `height`: the grid size in cells (10,552 × 8,384).

It returns:

- `labels`: one crown ID per input cell, 0 meaning none.
- `index`: the grid lookup.
- `catalog`: one record per crown.

The rules are summarised in Section 2 of the brief. In short: 3×3 weighted smoothing, then peaks of at least 3 m, then height-dependent seed spacing of 3–6 m, then priority-queue growth (radius at most 12 m, with height-ratio and step limits), then crowns of at least 4 cells are kept.

The edge flag (treetop within 12 m of the parish boundary) and the NDVI medians are added afterwards by the project's build script. They are not part of this function.

Node.js example, from the repository root (it reads the 768 MB CSV, so give Node enough memory):

```js
// node --max-old-space-size=8192 example.cjs
const fs = require('fs'), readline = require('readline');
const { clusterSparse } = require('./baseline/tree-clustering-sparse.cjs');
(async () => {
  const values = [];
  const rl = readline.createInterface({ input: fs.createReadStream('data/canopy_cells.csv') });
  let first = true;
  for await (const line of rl) {
    if (first) { first = false; continue; }
    const c = line.split(','); values.push(+c[2], +c[3], +c[4], +c[5]);
  }
  const r = clusterSparse(Float32Array.from(values), [28572, -44804, 39124, -36420], 10552, 8384, console.log);
  console.log(r.catalog.length, 'crowns');
})();
```

CSV coordinates are rounded to 0.01 m, so a re-run is close but not bit-identical. A test on 8 December 2026 gave 250,318 crowns against the published 250,323, in about 24 seconds on a laptop.
