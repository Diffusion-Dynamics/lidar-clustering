"""Small helpers for the lidar-clustering tree crown segmentation challenge (Aldeia da Mata).

Everything works on 1 m label grids (int32, 0 = no crown) aligned with chm_1m.tif.
Dependencies: numpy, pillow (see requirements.txt). No GDAL required.
"""
from pathlib import Path
import numpy as np
from PIL import Image

NODATA = -9999.0


def load_rasters(folder):
    """Return (chm, baseline_labels, ndvi, origin) from a data/ or subset folder.

    chm and ndvi use NaN where there is no value; origin = (left x, top y) in EPSG:3763, 1 m pixels, row 0 = north.
    """
    folder = Path(folder)
    with Image.open(folder / 'chm_1m.tif') as im:
        chm = np.array(im, dtype='float32')
        tie = im.tag_v2.get(33922)
    with Image.open(folder / 'baseline_crowns_1m.tif') as im:
        labels = np.array(im, dtype='int32')
    with Image.open(folder / 'ndvi_proxy_1m.tif') as im:
        ndvi = np.array(im, dtype='float32')
    chm[chm == NODATA] = np.nan
    ndvi[ndvi == NODATA] = np.nan
    return chm, labels, ndvi, (tie[3], tie[4])


def load_cells_csv(path):
    """Rebuild grids from canopy_cells.csv (use the GeoTIFFs for the full parish: they are much faster)."""
    import csv
    rows = list(csv.DictReader(open(path)))
    col = np.array([int(r['cell_col']) for r in rows]); row = np.array([int(r['cell_row']) for r in rows])
    c0, r0 = col.min(), row.min(); shape = (row.max() - r0 + 1, col.max() - c0 + 1)
    chm = np.full(shape, np.nan, 'float32'); lab = np.zeros(shape, 'int32')
    chm[row - r0, col - c0] = [float(r['height_m']) for r in rows]
    lab[row - r0, col - c0] = [int(r['baseline_crown_id']) for r in rows]
    return chm, lab, (c0, r0)


def relabel(labels):
    """Map arbitrary positive ids to 1..n (0 stays 0)."""
    ids, inv = np.unique(labels, return_inverse=True)
    out = inv.reshape(labels.shape).astype('int32')
    if ids[0] != 0:
        out += 1
    return out


def crown_table(labels, chm):
    """Per-crown area (cells) and maximum height."""
    flat, h = labels.ravel(), np.nan_to_num(chm.ravel(), nan=0)
    n = flat.max() + 1
    area = np.bincount(flat, minlength=n)
    height = np.zeros(n, 'float32'); np.maximum.at(height, flat, h)
    return area[1:], height[1:]


def match(pred, ref, min_iou=0.5):
    """One-to-one crown matching by intersection over union (IoU).

    Pairs with IoU > 0.5 are necessarily unique, so the greedy pass is exact at the default threshold.
    Returns dict with counts, precision/recall/F1 (of ref by pred), mean IoU of matches,
    and over/under-segmentation counts (a ref crown split across >=2 pred crowns with >=25% of its
    area each, and vice versa).
    """
    p, r = pred.ravel().astype('int64'), ref.ravel().astype('int64')
    np_, nr = int(p.max()) + 1, int(r.max()) + 1
    both = (p > 0) & (r > 0)
    pair, counts = np.unique(p[both] * nr + r[both], return_counts=True)
    pi, ri = pair // nr, pair % nr
    pa, ra = np.bincount(p, minlength=np_), np.bincount(r, minlength=nr)
    iou = counts / (pa[pi] + ra[ri] - counts)
    order = np.argsort(-iou); used_p, used_r, ious = set(), set(), []
    for k in order:
        if iou[k] < min_iou:
            break
        if pi[k] in used_p or ri[k] in used_r:
            continue
        used_p.add(pi[k]); used_r.add(ri[k]); ious.append(iou[k])
    n_pred, n_ref, tp = int((pa[1:] > 0).sum()), int((ra[1:] > 0).sum()), len(ious)
    share_r = counts / ra[ri]; share_p = counts / pa[pi]
    split = np.bincount(ri[share_r >= .25], minlength=nr)   # ref crowns covered by several pred crowns
    merged = np.bincount(pi[share_p >= .25], minlength=np_)  # pred crowns covering several ref crowns
    prec = tp / n_pred if n_pred else 0.0; rec = tp / n_ref if n_ref else 0.0
    return {'pred_crowns': n_pred, 'ref_crowns': n_ref, 'matched': tp,
            'precision': prec, 'recall': rec, 'f1': 2 * prec * rec / (prec + rec) if tp else 0.0,
            'mean_iou_matched': float(np.mean(ious)) if ious else 0.0,
            'ref_split': int((split >= 2).sum()), 'pred_merged': int((merged >= 2).sum())}


def adjusted_rand(pred, ref):
    """Adjusted Rand index of the two partitions over cells that BOTH maps assign to some crown.

    Measures whether the shared cells are grouped the same way; which cells are crowns at all is
    reported separately by coverage().
    """
    p, r = pred.ravel(), ref.ravel(); keep = (p > 0) & (r > 0); p, r = p[keep], r[keep]
    if len(p) < 2:
        return 1.0
    _, c = np.unique(np.stack([p, r]), axis=1, return_counts=True)
    comb = lambda x: (x * (x - 1) / 2).sum()
    a = comb(np.unique(p, return_counts=True)[1].astype(float)); b = comb(np.unique(r, return_counts=True)[1].astype(float))
    idx = comb(c.astype(float)); total = len(p) * (len(p) - 1) / 2
    expected = a * b / total; best = (a + b) / 2
    return float((idx - expected) / (best - expected)) if best != expected else 1.0


def coverage(labels, chm, min_height=2.0):
    """Share of canopy cells at or above min_height that are assigned to any crown."""
    tall = np.nan_to_num(chm, nan=0) >= min_height
    return float((labels[tall] > 0).mean()) if tall.any() else 0.0


def spatial_blocks(shape, block=250, seed=0, test_fraction=0.3):
    """Assign whole 250 m blocks to train/test so that neighbouring cells never straddle the split."""
    rng = np.random.default_rng(seed)
    by, bx = -(-shape[0] // block), -(-shape[1] // block)
    test = rng.random((by, bx)) < test_fraction
    return np.kron(test, np.ones((block, block), bool))[:shape[0], :shape[1]]
