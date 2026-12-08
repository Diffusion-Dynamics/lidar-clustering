"""Template for graduating a segmentation method from a notebook to the benchmark pipeline.

Copy this folder to ``submissions/<your-method>/``, implement ``segment``, and run:

    python -m starter.benchmark --method submissions/<your-method>/run.py --data subset-village-1km
"""

from __future__ import annotations

import numpy as np

from starter import relabel


def segment(chm: np.ndarray, ndvi: np.ndarray | None = None) -> np.ndarray:
    """Segment individual tree crowns from a 1 m CHM (and optional NDVI proxy).

    Args:
        chm: 2D float32 canopy height model in metres (NaN where empty).
        ndvi: Optional 2D float32 uncalibrated NDVI proxy (NaN where missing).

    Returns:
        2D int32 array of the same shape as ``chm`` with ``0 = no crown`` and
        positive crown IDs ``1..N``. Must be deterministic.
    """
    raise NotImplementedError("Replace this stub with your segmentation implementation.")
    # Example return once implemented:
    # return relabel(labels)
