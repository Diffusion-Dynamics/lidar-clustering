"""Official scorer for the lidar-clustering challenge.

    python -m starter.evaluate --pred PRED.tif --reference reference/reference_crowns.geojson \
        --plots reference/plots.geojson [--split test] [--out scores.json]

PRED.tif     int32 crown-label GeoTIFF (0 = no crown) in EPSG:3763, north-up, square pixels (any extent that
             covers the plots; the parish or village grids from this repository both work).
reference    GeoJSON polygons (EPSG:3763), one feature per reference crown, property "plot_id".
plots        GeoJSON polygons (EPSG:3763), one per evaluation plot, properties "plot_id", "stratum", "split".

Scoring happens per plot on the prediction grid. A grid cell belongs to a reference crown or plot when its
centre lies inside the polygon. A predicted crown takes part in a plot only if at least half of its cells lie
inside that plot, so crowns cut by the plot edge are neither rewarded nor penalised (crown size is counted
over the whole raster). Crowns are matched one to one at IoU >= 0.5 (see crowns.match). Results are pooled
(summed counts) per stratum, per split and overall.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

try:
    from starter.crowns import match, relabel
except ImportError:  # Allows running directly via `cd starter && python evaluate.py`
    from crowns import match, relabel


def read_labels(path: str | Path) -> tuple[np.ndarray, float, float, float]:
    """Read an int64 crown-label GeoTIFF and its (pixel_size, left_x, top_y)."""
    with Image.open(path) as im:
        arr = np.array(im, dtype="int64")
        scale = im.tag_v2.get(33550)
        tie = im.tag_v2.get(33922)

    if scale is None or tie is None:
        raise SystemExit("Prediction GeoTIFF lacks ModelPixelScale/ModelTiepoint tags")
    if abs(scale[0] - scale[1]) > 1e-9:
        raise SystemExit("Prediction pixels must be square")
    return arr, float(scale[0]), float(tie[3]), float(tie[4])


def rings(geometry: dict) -> list:
    if geometry["type"] == "Polygon":
        return [geometry["coordinates"]]
    if geometry["type"] == "MultiPolygon":
        return geometry["coordinates"]
    raise SystemExit("Unsupported geometry " + geometry["type"])


def inside(geometry: dict, xs: np.ndarray, ys: np.ndarray) -> np.ndarray:
    """Even-odd point-in-polygon for cell centres (holes and multipolygons supported)."""
    result = np.zeros(xs.shape, dtype=bool)
    for polygon in rings(geometry):
        for ring in polygon:
            coords = np.asarray(ring, dtype=float)
            for (x1, y1), (x2, y2) in zip(coords[:-1], coords[1:]):
                crosses = (y1 > ys) != (y2 > ys)
                with np.errstate(divide="ignore", invalid="ignore"):
                    xi = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
                result ^= crosses & (xs < xi)
    return result


def bbox(geometry: dict) -> tuple[float, float, float, float]:
    pts = np.concatenate([np.asarray(ring, dtype=float) for poly in rings(geometry) for ring in poly])
    return float(pts[:, 0].min()), float(pts[:, 1].min()), float(pts[:, 0].max()), float(pts[:, 1].max())


def score_plot(
    pred: np.ndarray,
    res: float,
    left: float,
    top: float,
    plot: dict,
    crowns: list[dict],
    sizes: dict[int, int],
) -> dict[str, int | float]:
    x0, y0, x1, y1 = bbox(plot["geometry"])
    c0 = int(np.floor((x0 - left) / res))
    c1 = int(np.ceil((x1 - left) / res))
    r0 = int(np.floor((top - y1) / res))
    r1 = int(np.ceil((top - y0) / res))

    if c0 < 0 or r0 < 0 or c1 > pred.shape[1] or r1 > pred.shape[0]:
        raise SystemExit(
            f"Plot {plot['properties']['plot_id']} is not fully covered by the prediction raster"
        )

    cols, rows = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
    xs = left + (cols + 0.5) * res
    ys = top - (rows + 0.5) * res
    in_plot = inside(plot["geometry"], xs, ys)

    ref = np.zeros(xs.shape, dtype="int64")
    for k, crown in enumerate(crowns, start=1):
        cell = inside(crown["geometry"], xs, ys) & in_plot
        if (ref[cell] > 0).any():
            raise SystemExit(f"Overlapping reference crowns in plot {plot['properties']['plot_id']}")
        ref[cell] = k

    # Predicted crowns: keep those with >= 50% of ALL their cells (whole raster) inside the plot.
    window = pred[r0:r1, c0:c1]
    ids_in, counts_in = np.unique(window[in_plot], return_counts=True)
    keep = {int(i) for i, n in zip(ids_in, counts_in) if i > 0 and n >= 0.5 * sizes[int(i)]}
    filtered = np.where(np.isin(window, list(keep)) & in_plot, window, 0)

    metrics = match(relabel(filtered), ref)
    metrics["reference_crowns_drawn"] = len(crowns)
    return metrics


def pooled(results: list[dict]) -> dict[str, int | float]:
    keys = ("pred_crowns", "ref_crowns", "matched", "ref_split", "pred_merged")
    summary: dict[str, int | float] = {k: int(sum(r[k] for r in results)) for k in keys}
    summary["precision"] = summary["matched"] / summary["pred_crowns"] if summary["pred_crowns"] else 0.0
    summary["recall"] = summary["matched"] / summary["ref_crowns"] if summary["ref_crowns"] else 0.0
    summary["f1"] = (
        2 * summary["precision"] * summary["recall"] / (summary["precision"] + summary["recall"])
        if summary["matched"]
        else 0.0
    )
    weighted = [(r["mean_iou_matched"], r["matched"]) for r in results if r["matched"]]
    summary["mean_iou_matched"] = (
        sum(iou * n for iou, n in weighted) / sum(n for _, n in weighted) if weighted else 0.0
    )
    summary["plots"] = len(results)
    return summary


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--pred", required=True)
    parser.add_argument("--reference", required=True)
    parser.add_argument("--plots", required=True)
    parser.add_argument(
        "--split",
        help='Only score plots whose "split" property equals this value (e.g. dev or test)',
    )
    parser.add_argument("--out", help="Write the full result JSON here")
    args = parser.parse_args(argv)

    pred, res, left, top = read_labels(args.pred)
    plots = json.loads(Path(args.plots).read_text())["features"]
    reference = json.loads(Path(args.reference).read_text())["features"]
    if args.split:
        plots = [p for p in plots if p["properties"].get("split") == args.split]
    if not plots:
        raise SystemExit("No plots to score")

    ids, counts = np.unique(pred, return_counts=True)
    sizes = {int(i): int(c) for i, c in zip(ids, counts)}

    per_plot = {}
    for plot in plots:
        pid = plot["properties"]["plot_id"]
        crowns = [c for c in reference if c["properties"].get("plot_id") == pid]
        per_plot[pid] = {
            **score_plot(pred, res, left, top, plot, crowns, sizes),
            "stratum": plot["properties"].get("stratum"),
            "split": plot["properties"].get("split"),
        }

    strata = sorted({r["stratum"] for r in per_plot.values()}, key=str)
    result = {
        "overall": pooled(list(per_plot.values())),
        "by_stratum": {
            str(s): pooled([r for r in per_plot.values() if r["stratum"] == s]) for s in strata
        },
        "per_plot": per_plot,
        "prediction": args.pred,
        "pixel_size_m": res,
    }
    if args.out:
        Path(args.out).write_text(json.dumps(result, indent=2))

    print("| Scope | Plots | Ref crowns | Pred crowns | Precision | Recall | F1 | Mean IoU | Split | Merged |")
    print("|---|---|---|---|---|---|---|---|---|---|")
    for name, r in [("overall", result["overall"])] + list(result["by_stratum"].items()):
        print(
            f"| {name} | {r['plots']} | {r['ref_crowns']} | {r['pred_crowns']} | "
            f"{r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | "
            f"{r['mean_iou_matched']:.3f} | {r['ref_split']} | {r['pred_merged']} |"
        )
    return result


if __name__ == "__main__":
    main(sys.argv[1:])
