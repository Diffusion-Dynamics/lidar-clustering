"""Fixed-window marker-controlled watershed baseline (watershed-v1).

Graduated from ``submissions/_template/`` and the Stage 2-3 workflow in
``notebooks/02_baseline.ipynb``. Run with:

    python -m starter.benchmark --method submissions/watershed-v1/run.py --data subset-village-1km
"""

from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter
from skimage.feature import peak_local_max
from skimage.segmentation import watershed

from starter import NODATA, relabel

SIGMA = 1.0
MIN_DISTANCE = 3
MIN_HEIGHT = 3.0
MASK_HEIGHT = 2.0
MIN_AREA = 4


def segment(chm: np.ndarray, ndvi: np.ndarray | None = None) -> np.ndarray:
    """Segment individual tree crowns from a 1 m CHM via fixed-window watershed.

    Args:
        chm: 2D float32 canopy height model in metres (NaN or -9999 where empty).
        ndvi: Optional 2D float32 uncalibrated NDVI proxy (ignored in v1).

    Returns:
        2D int32 array of the same shape as ``chm`` with ``0 = no crown`` and
        contiguous positive crown IDs ``1..N``. Deterministic for identical inputs.
    """
    del ndvi  # Unused in watershed-v1.

    height = np.asarray(chm, dtype=np.float32)
    height = np.where(np.isnan(height) | (height == NODATA), np.float32(0.0), height)

    smooth = gaussian_filter(height, sigma=SIGMA)
    mask = height >= MASK_HEIGHT

    peaks = peak_local_max(
        smooth,
        min_distance=MIN_DISTANCE,
        threshold_abs=MIN_HEIGHT,
        labels=mask.astype(np.int32),
        exclude_border=False,
    )
    if len(peaks) == 0:
        return np.zeros(height.shape, dtype=np.int32)

    markers = np.zeros(height.shape, dtype=np.int32)
    markers[peaks[:, 0], peaks[:, 1]] = np.arange(1, len(peaks) + 1, dtype=np.int32)

    labels = watershed(-smooth, markers, mask=mask)

    counts = np.bincount(labels.ravel())
    small = counts < MIN_AREA
    small[0] = False
    labels[small[labels]] = 0

    return relabel(labels)
