"""Self-tests for the scorer, GeoTIFF writer, and metrics on synthetic data.

Run with either:
    pytest
    python starter/test_evaluate.py
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import numpy as np

try:
    from starter import evaluate
    from starter.crowns import adjusted_rand, match, save_labels_tif
except ImportError:  # Allows running directly via `cd starter && python test_evaluate.py`
    from crowns import adjusted_rand, match, save_labels_tif
    import evaluate

LEFT, TOP = 1000.0, 2000.0


def square(x0: float, y0: float, x1: float, y1: float, **props) -> dict:
    return {
        "type": "Feature",
        "properties": props,
        "geometry": {
            "type": "Polygon",
            "coordinates": [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]],
        },
    }


def scene():
    """A 40 x 40 m grid with four 6 x 6 m crowns inside one 30 x 30 m plot, plus one crown outside."""
    lab = np.zeros((40, 40), dtype="int32")
    crowns = []
    for k, (r, c) in enumerate([(5, 5), (5, 15), (15, 5), (15, 15)], start=1):
        lab[r : r + 6, c : c + 6] = k
        crowns.append(square(LEFT + c, TOP - r - 6, LEFT + c + 6, TOP - r, plot_id="P1"))
    lab[33:39, 33:39] = 9  # outside the plot: must be ignored
    plots = {
        "type": "FeatureCollection",
        "features": [square(LEFT, TOP - 30, LEFT + 30, TOP, plot_id="P1", stratum="open", split="test")],
    }
    return lab, {"type": "FeatureCollection", "features": crowns}, plots


def run_eval(lab: np.ndarray, ref: dict, plots: dict) -> dict:
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d)
        save_labels_tif(tmp / "p.tif", lab, origin=(LEFT, TOP), pixel_size=1.0)
        (tmp / "r.geojson").write_text(json.dumps(ref))
        (tmp / "q.geojson").write_text(json.dumps(plots))
        return evaluate.main(
            ["--pred", str(tmp / "p.tif"), "--reference", str(tmp / "r.geojson"), "--plots", str(tmp / "q.geojson")]
        )["overall"]


def test_perfect():
    lab, ref, plots = scene()
    r = run_eval(lab, ref, plots)
    assert (r["ref_crowns"], r["pred_crowns"], r["matched"], r["f1"], r["mean_iou_matched"]) == (
        4,
        4,
        4,
        1.0,
        1.0,
    )


def test_merge_and_split():
    lab, ref, plots = scene()
    lab[5:11, 5:21] = 1  # crowns 1 and 2 merged into one prediction
    lab[15:21, 15:17], lab[15:21, 17:19], lab[15:21, 19:21] = 4, 7, 10  # crown 4 split in thirds
    r = run_eval(lab, ref, plots)
    # Only crown 3 still matches; a half/half split would match at exactly IoU 0.5 by design.
    assert (r["matched"], r["pred_crowns"], r["pred_merged"], r["ref_split"]) == (1, 5, 1, 1), r


def test_edge_crown_ignored():
    lab, ref, plots = scene()
    lab[0:4, 26:36] = 8  # mostly outside the plot -> not counted
    assert run_eval(lab, ref, plots)["pred_crowns"] == 4


def test_metrics_identity():
    lab, _, _ = scene()
    assert match(lab, lab)["f1"] == 1.0 and adjusted_rand(lab, lab) == 1.0


def test_save_labels_tif_roundtrip():
    lab, _, _ = scene()
    with tempfile.TemporaryDirectory() as d:
        tif_path = save_labels_tif(Path(d) / "labels.tif", lab, origin=(LEFT, TOP), pixel_size=1.0)
        loaded, res, left, top = evaluate.read_labels(tif_path)
    assert np.array_equal(loaded, lab)
    assert (res, left, top) == (1.0, LEFT, TOP)


def test_validate_labels():
    try:
        from starter.benchmark import validate_labels
    except ImportError:
        from benchmark import validate_labels

    lab, _, _ = scene()
    clean = validate_labels(lab, lab.shape)
    assert clean.dtype == np.int32 and clean.max() == 5
    for bad in [np.zeros((10, 10), dtype="int32"), lab.astype("float32"), -lab]:
        try:
            validate_labels(bad, lab.shape)
            raise AssertionError("Expected ValueError for invalid labels")
        except ValueError:
            pass


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
