"""Loaders, GeoTIFF writer, and crown-level metrics for the lidar-clustering project.

Everything works on 1 m label grids (int32, 0 = no crown) aligned with ``chm_1m.tif``.
Dependencies: numpy, pillow (no GDAL required).
"""

from __future__ import annotations

import csv
from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin

NODATA = -9999.0

# GeoKeyDirectoryTag (34735) for projected CRS EPSG:3763 (ETRS89 / PT-TM06), pixel-is-area.
_EPSG_3763_GEOKEYS = (
    1, 1, 0, 4,
    1024, 0, 1, 1,     # GTModelTypeGeoKey = Projected
    1025, 0, 1, 1,     # GTRasterTypeGeoKey = PixelIsArea
    3072, 0, 1, 3763,  # ProjectedCSTypeGeoKey = EPSG:3763
    3076, 0, 1, 9001,  # ProjLinearUnitsGeoKey = metre
)


def load_rasters(
    folder: str | Path,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, tuple[float, float]]:
    """Load the 1 m CHM, baseline crown labels, NDVI proxy, and grid origin.

    Args:
        folder: Path to ``data/`` or ``subset-village-1km/``.

    Returns:
        ``(chm, baseline_labels, ndvi, origin)`` where ``chm`` and ``ndvi`` are
        float32 arrays with ``NaN`` for missing values, ``baseline_labels`` is an
        int32 array (0 = no crown), and ``origin`` is ``(left_x, top_y)`` in
        EPSG:3763 (1 m pixels, row 0 = north).
    """
    folder = Path(folder)
    with Image.open(folder / "chm_1m.tif") as im:
        chm = np.array(im, dtype="float32")
        tie = im.tag_v2.get(33922)
    with Image.open(folder / "baseline_crowns_1m.tif") as im:
        labels = np.array(im, dtype="int32")
    with Image.open(folder / "ndvi_proxy_1m.tif") as im:
        ndvi = np.array(im, dtype="float32")

    chm[chm == NODATA] = np.nan
    ndvi[ndvi == NODATA] = np.nan
    origin = (float(tie[3]), float(tie[4]))
    return chm, labels, ndvi, origin


def load_aerial(folder: str | Path) -> np.ndarray | None:
    """Load the 0.25 m RGB aerial photo if present in ``folder``, else return ``None``.

    Each 4 x 4 pixel block aligns with one 1 m cell of ``chm_1m.tif``.
    """
    path = Path(folder) / "aerial_2025_rgb_0.25m.tif"
    if not path.exists():
        return None
    with Image.open(path) as im:
        return np.array(im.convert("RGB"), dtype="uint8")


def save_labels_tif(
    path: str | Path,
    labels: np.ndarray,
    origin: tuple[float, float],
    pixel_size: float = 1.0,
) -> Path:
    """Write a 2D crown-label array as an EPSG:3763 int32 GeoTIFF readable by ``evaluate.py``.

    Args:
        path: Output ``.tif`` file path (parent directories are created automatically).
        labels: 2D array of non-negative integer crown IDs (0 = no crown).
        origin: ``(left_x, top_y)`` in EPSG:3763, as returned by :func:`load_rasters`.
        pixel_size: Square pixel size in metres (default ``1.0``).
    """
    arr = np.asarray(labels)
    if arr.ndim != 2:
        raise ValueError(f"Expected a 2D label array, got shape {arr.shape}")
    if arr.min() < 0:
        raise ValueError("Crown labels must be non-negative (0 = no crown)")

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    left, top = float(origin[0]), float(origin[1])
    res = float(pixel_size)

    tags = TiffImagePlugin.ImageFileDirectory_v2()
    tags[33550] = (res, res, 0.0)
    tags.tagtype[33550] = 12  # DOUBLE
    tags[33922] = (0.0, 0.0, 0.0, left, top, 0.0)
    tags.tagtype[33922] = 12  # DOUBLE
    tags[34735] = _EPSG_3763_GEOKEYS
    tags.tagtype[34735] = 3  # SHORT

    Image.fromarray(arr.astype("int32")).save(
        out_path,
        compression="tiff_adobe_deflate",
        tiffinfo=tags,
    )
    return out_path


def load_cells_csv(path: str | Path) -> tuple[np.ndarray, np.ndarray, tuple[int, int]]:
    """Rebuild CHM and baseline label grids from ``canopy_cells.csv``.

    Prefer :func:`load_rasters` for the full parish: the GeoTIFFs load in seconds.
    """
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))

    col = np.array([int(r["cell_col"]) for r in rows])
    row = np.array([int(r["cell_row"]) for r in rows])
    c0, r0 = int(col.min()), int(row.min())
    shape = (int(row.max()) - r0 + 1, int(col.max()) - c0 + 1)

    chm = np.full(shape, np.nan, dtype="float32")
    labels = np.zeros(shape, dtype="int32")
    chm[row - r0, col - c0] = [float(r["height_m"]) for r in rows]
    labels[row - r0, col - c0] = [int(r["baseline_crown_id"]) for r in rows]
    return chm, labels, (c0, r0)


def relabel(labels: np.ndarray) -> np.ndarray:
    """Map arbitrary positive crown IDs to contiguous ``1..n`` (0 stays 0)."""
    ids, inv = np.unique(labels, return_inverse=True)
    out = inv.reshape(labels.shape).astype("int32")
    if len(ids) > 0 and ids[0] != 0:
        out += 1
    return out


def crown_table(labels: np.ndarray, chm: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Return per-crown ``(area_m2, max_height_m)`` arrays for positive crown IDs.

    Note: assumes labels are contiguous ``1..n`` (or returns zeros for unused IDs;
    call :func:`relabel` first if IDs have gaps).
    """
    flat = labels.ravel()
    heights = np.nan_to_num(chm.ravel(), nan=0.0)
    n_ids = int(flat.max()) + 1
    area = np.bincount(flat, minlength=n_ids)
    max_height = np.zeros(n_ids, dtype="float32")
    np.maximum.at(max_height, flat, heights)
    return area[1:], max_height[1:]


def match(pred: np.ndarray, ref: np.ndarray, min_iou: float = 0.5) -> dict[str, int | float]:
    """One-to-one crown matching by intersection over union (IoU).

    Pairs with IoU > 0.5 are necessarily unique, so the greedy pass is exact at
    the default threshold.

    Returns a dict with counts, precision/recall/F1 (of ``ref`` by ``pred``),
    mean IoU of matched crowns, and split/merge counts (a ref crown split across
    >= 2 pred crowns with >= 25% of its area each, and vice versa).
    """
    p = pred.ravel().astype("int64")
    r = ref.ravel().astype("int64")
    n_p = int(p.max()) + 1
    n_r = int(r.max()) + 1

    both = (p > 0) & (r > 0)
    pair, counts = np.unique(p[both] * n_r + r[both], return_counts=True)
    pi, ri = pair // n_r, pair % n_r

    pred_area = np.bincount(p, minlength=n_p)
    ref_area = np.bincount(r, minlength=n_r)
    iou = counts / (pred_area[pi] + ref_area[ri] - counts)

    order = np.argsort(-iou)
    used_pred: set[int] = set()
    used_ref: set[int] = set()
    matched_ious: list[float] = []
    for k in order:
        if iou[k] < min_iou:
            break
        p_id, r_id = int(pi[k]), int(ri[k])
        if p_id in used_pred or r_id in used_ref:
            continue
        used_pred.add(p_id)
        used_ref.add(r_id)
        matched_ious.append(float(iou[k]))

    n_pred = int((pred_area[1:] > 0).sum())
    n_ref = int((ref_area[1:] > 0).sum())
    tp = len(matched_ious)

    share_ref = counts / ref_area[ri]
    share_pred = counts / pred_area[pi]
    split = np.bincount(ri[share_ref >= 0.25], minlength=n_r)
    merged = np.bincount(pi[share_pred >= 0.25], minlength=n_p)

    precision = tp / n_pred if n_pred else 0.0
    recall = tp / n_ref if n_ref else 0.0
    f1 = 2 * precision * recall / (precision + recall) if tp else 0.0

    return {
        "pred_crowns": n_pred,
        "ref_crowns": n_ref,
        "matched": tp,
        "precision": precision,
        "recall": recall,
        "f1": f1,
        "mean_iou_matched": float(np.mean(matched_ious)) if matched_ious else 0.0,
        "ref_split": int((split >= 2).sum()),
        "pred_merged": int((merged >= 2).sum()),
    }


def adjusted_rand(pred: np.ndarray, ref: np.ndarray) -> float:
    """Adjusted Rand index over cells that BOTH maps assign to a crown.

    Measures whether shared canopy cells are grouped the same way; which cells
    receive a crown at all is reported separately by :func:`coverage`.
    """
    p = pred.ravel()
    r = ref.ravel()
    keep = (p > 0) & (r > 0)
    p, r = p[keep], r[keep]
    if len(p) < 2:
        return 1.0

    _, joint_counts = np.unique(np.stack([p, r]), axis=1, return_counts=True)

    def comb2(x: np.ndarray) -> float:
        return float((x * (x - 1) / 2).sum())

    a = comb2(np.unique(p, return_counts=True)[1].astype(float))
    b = comb2(np.unique(r, return_counts=True)[1].astype(float))
    index = comb2(joint_counts.astype(float))
    total = len(p) * (len(p) - 1) / 2
    expected = a * b / total
    best = (a + b) / 2
    return float((index - expected) / (best - expected)) if best != expected else 1.0


def coverage(labels: np.ndarray, chm: np.ndarray, min_height: float = 2.0) -> float:
    """Share of canopy cells at or above ``min_height`` assigned to any crown."""
    tall = np.nan_to_num(chm, nan=0.0) >= min_height
    return float((labels[tall] > 0).mean()) if tall.any() else 0.0


def spatial_blocks(
    shape: tuple[int, int],
    block: int = 250,
    seed: int = 0,
    test_fraction: float = 0.3,
) -> np.ndarray:
    """Assign whole ``block x block`` m tiles to train/test so neighbours never straddle a split."""
    rng = np.random.default_rng(seed)
    n_rows = -(-shape[0] // block)
    n_cols = -(-shape[1] // block)
    is_test = rng.random((n_rows, n_cols)) < test_fraction
    return np.kron(is_test, np.ones((block, block), dtype=bool))[: shape[0], : shape[1]]
