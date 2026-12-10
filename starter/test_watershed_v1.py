"""Synthetic unit tests for submissions/watershed-v1/run.py.

Self-contained (does not require subset-village-1km/ or data/) so CI passes.
Run with:
    pytest -v
"""

from __future__ import annotations

from pathlib import Path

import numpy as np

from starter import NODATA
from starter.benchmark import load_method, validate_labels

METHOD_PATH = Path(__file__).resolve().parent.parent / "submissions" / "watershed-v1" / "run.py"
_, segment = load_method(str(METHOD_PATH))


def _gaussian_crown(
    shape: tuple[int, int],
    center: tuple[float, float],
    peak_height: float,
    radius: float,
) -> np.ndarray:
    """Create a synthetic Gaussian tree crown on a 1 m grid."""
    rr, cc = np.indices(shape, dtype=np.float32)
    dist2 = (rr - center[0]) ** 2 + (cc - center[1]) ** 2
    return (peak_height * np.exp(-dist2 / (2.0 * radius**2))).astype(np.float32)


def test_output_contract_and_validate_labels():
    chm = _gaussian_crown((32, 32), (16.0, 16.0), peak_height=10.0, radius=3.5)
    chm_copy = chm.copy()

    labels = segment(chm)

    assert labels.shape == chm.shape
    assert labels.dtype == np.int32
    assert np.array_equal(chm, chm_copy), "segment must not mutate input chm"
    validated = validate_labels(labels, chm.shape)
    assert np.array_equal(labels, validated)
    assert int(labels.max()) == 1


def test_determinism():
    chm = np.maximum(
        _gaussian_crown((40, 40), (12.0, 12.0), peak_height=11.0, radius=3.0),
        _gaussian_crown((40, 40), (26.0, 26.0), peak_height=9.0, radius=3.0),
    )
    chm[0:4, 0:4] = np.nan

    first = segment(chm)
    second = segment(chm)

    assert np.array_equal(first, second)
    assert first.dtype == np.int32


def test_ndvi_ignored_consistently():
    chm = _gaussian_crown((32, 32), (15.0, 15.0), peak_height=9.0, radius=3.0)
    ndvi = np.full_like(chm, 0.5, dtype=np.float32)
    ndvi[0:5, 0:5] = np.nan

    without_ndvi = segment(chm, ndvi=None)
    with_ndvi = segment(chm, ndvi=ndvi)

    assert np.array_equal(without_ndvi, with_ndvi)


def test_empty_and_subthreshold_chm():
    shape = (24, 24)
    cases = [
        np.full(shape, np.nan, dtype=np.float32),
        np.full(shape, NODATA, dtype=np.float32),
        np.zeros(shape, dtype=np.float32),
        np.full(shape, 2.5, dtype=np.float32),  # >= MASK_HEIGHT but < MIN_HEIGHT
    ]
    for chm in cases:
        labels = segment(chm)
        assert labels.shape == shape
        assert labels.dtype == np.int32
        assert int(labels.max()) == 0
        assert int(labels.min()) == 0


def test_separates_two_synthetic_crowns():
    shape = (40, 40)
    crown_a = _gaussian_crown(shape, (12.0, 12.0), peak_height=12.0, radius=3.0)
    crown_b = _gaussian_crown(shape, (12.0, 26.0), peak_height=10.0, radius=3.0)
    chm = np.maximum(crown_a, crown_b)

    labels = segment(chm)

    assert labels.dtype == np.int32
    assert int(labels.max()) == 2
    assert labels[12, 12] > 0
    assert labels[12, 26] > 0
    assert labels[12, 12] != labels[12, 26]


def test_removes_small_fragments_below_min_area():
    chm = np.zeros((32, 32), dtype=np.float32)
    # Single-pixel tall spike: smoothed peak stays above MIN_HEIGHT if tall enough,
    # while the raw canopy mask (height >= 2.0) has only 1 cell (< MIN_AREA = 4).
    chm[10, 10] = 30.0
    # Add a valid crown well away from the spike.
    chm = np.maximum(chm, _gaussian_crown((32, 32), (22.0, 22.0), peak_height=10.0, radius=3.0))

    labels = segment(chm)

    assert labels.dtype == np.int32
    assert labels[10, 10] == 0
    assert labels[22, 22] > 0
    assert int(labels.max()) == 1


def test_nodata_surround_does_not_corrupt_crown():
    crown = _gaussian_crown((32, 32), (16.0, 16.0), peak_height=10.0, radius=3.5)
    chm = np.where(crown >= 2.0, crown, np.float32(NODATA)).astype(np.float32)
    chm_copy = chm.copy()

    labels = segment(chm)

    assert np.array_equal(chm, chm_copy), "segment must not mutate input chm"
    assert labels.dtype == np.int32
    assert np.array_equal(labels, validate_labels(labels, chm.shape))
    assert int(labels.max()) == 1
    assert labels[16, 16] == 1
    assert labels[0, 0] == 0
