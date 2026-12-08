"""Reference example: run three watershed variants on the village subset and compare with the baseline.

    python -m starter.example_compare subset-village-1km

Agreement with the baseline is NOT accuracy: neither the baseline nor these alternatives have been
checked against verified trees. If you are onboarding onto this repo, try building your own baseline
in ``notebooks/02_baseline.ipynb`` before reading these implementations.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi
from skimage.feature import peak_local_max
from skimage.segmentation import watershed

try:
    from starter.crowns import adjusted_rand, coverage, crown_table, load_rasters, match, relabel
except ImportError:  # Allows running via `cd starter && python example_compare.py`
    from crowns import adjusted_rand, coverage, crown_table, load_rasters, match, relabel


def watershed_fixed(
    chm: np.ndarray,
    sigma: float = 1.0,
    min_distance: int = 3,
    min_height: float = 3.0,
    mask_height: float = 2.0,
    min_area: int = 4,
) -> np.ndarray:
    """Marker-controlled watershed on an inverted, Gaussian-smoothed CHM with fixed peak spacing."""
    height = np.nan_to_num(chm, nan=0.0)
    smooth = ndi.gaussian_filter(height, sigma)
    mask = height >= mask_height
    peaks = peak_local_max(
        smooth,
        min_distance=min_distance,
        threshold_abs=min_height,
        labels=mask.astype(int),
        exclude_border=False,
    )
    markers = np.zeros(height.shape, dtype="int32")
    markers[tuple(peaks.T)] = np.arange(1, len(peaks) + 1)
    labels = watershed(-smooth, markers, mask=mask)
    area = np.bincount(labels.ravel())
    labels[area[labels] < min_area] = 0
    return relabel(labels)


def watershed_variable(
    chm: np.ndarray,
    sigma: float = 1.0,
    min_height: float = 3.0,
    mask_height: float = 2.0,
    min_area: int = 4,
) -> np.ndarray:
    """Height-dependent peak window (taller trees -> wider exclusion), mimicking the baseline seed rule."""
    height = np.nan_to_num(chm, nan=0.0)
    smooth = ndi.gaussian_filter(height, sigma)
    mask = height >= mask_height
    candidates = peak_local_max(
        smooth,
        min_distance=1,
        threshold_abs=min_height,
        labels=mask.astype(int),
        exclude_border=False,
    )
    candidates = candidates[np.argsort(-smooth[tuple(candidates.T)])]

    kept: list[tuple[int, int]] = []
    taken = np.zeros(height.shape, dtype=bool)
    for y, x in candidates:
        if taken[y, x]:
            continue
        radius = int(round(np.clip(1 + 0.18 * smooth[y, x], 3, 6)))
        kept.append((int(y), int(x)))
        taken[max(0, y - radius) : y + radius + 1, max(0, x - radius) : x + radius + 1] = True

    markers = np.zeros(height.shape, dtype="int32")
    for idx, (y, x) in enumerate(kept, start=1):
        markers[y, x] = idx

    labels = watershed(-smooth, markers, mask=mask)
    area = np.bincount(labels.ravel())
    labels[area[labels] < min_area] = 0
    return relabel(labels)


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", nargs="?", default="subset-village-1km", help="Input data folder")
    parser.add_argument(
        "--out",
        default="outputs/example_compare",
        help="Output directory for predictions and example_results.json (default: outputs/example_compare)",
    )
    args = parser.parse_args(argv)

    chm, base, _, origin = load_rasters(args.folder)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    print(
        f"grid {chm.shape}, origin {origin}, canopy cells {int(np.isfinite(chm).sum())}, "
        f"baseline crowns {len(np.unique(base)) - 1}"
    )
    results = {
        "baseline": {
            "crowns": int(len(np.unique(base)) - 1),
            "coverage_2m": coverage(base, chm),
        }
    }
    print("baseline", results["baseline"])

    methods = [
        ("watershed_fixed_md3", lambda c: watershed_fixed(c, min_distance=3)),
        ("watershed_fixed_md5", lambda c: watershed_fixed(c, min_distance=5)),
        ("watershed_variable", watershed_variable),
    ]
    for name, fn in methods:
        t0 = time.perf_counter()
        labels = fn(chm)
        dt = time.perf_counter() - t0
        area, height = crown_table(labels, chm)
        metrics = match(labels, base)
        metrics["ari_shared_cells"] = adjusted_rand(labels, base)
        metrics["coverage_2m"] = coverage(labels, chm)
        metrics.update(
            seconds=round(dt, 2),
            median_area_m2=float(np.median(area)),
            median_height_m=float(np.median(height)),
        )
        results[name] = metrics
        np.save(out_dir / f"pred_{name}.npy", labels)
        print(name, json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in metrics.items()}))

    (out_dir / "example_results.json").write_text(json.dumps(results, indent=2))
    return results


if __name__ == "__main__":
    main(sys.argv[1:])
