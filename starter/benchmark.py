"""Stage 3 pipeline runner: benchmark a migrated segmentation method and export review artifacts.

Usage:
    python -m starter.benchmark --method submissions/my_method/run.py --data subset-village-1km

Your method file must expose ``segment(chm, ndvi=None) -> np.ndarray`` returning a 2D integer array
of the same shape as ``chm`` with ``0 = no crown`` and positive IDs for detected crowns.
You can also target another function name with ``--method path/to/file.py:func_name``.
"""

from __future__ import annotations

import argparse
import importlib.util
import inspect
import json
import sys
import time
import tracemalloc
from pathlib import Path
from typing import Callable

import numpy as np

try:
    from starter import evaluate
    from starter.crowns import (
        adjusted_rand,
        coverage,
        crown_table,
        load_aerial,
        load_rasters,
        match,
        relabel,
        save_labels_tif,
    )
except ImportError:  # Allows running directly via `cd starter && python benchmark.py`
    import evaluate
    from crowns import (
        adjusted_rand,
        coverage,
        crown_table,
        load_aerial,
        load_rasters,
        match,
        relabel,
        save_labels_tif,
    )

MAX_CROWN_ID = (1 << 24) - 1


def load_method(spec: str) -> tuple[str, Callable]:
    """Load ``path/to/file.py[:func_name]`` and return ``(method_name, callable)``."""
    if ":" in spec:
        file_part, func_name = spec.rsplit(":", 1)
    else:
        file_part, func_name = spec, "segment"

    path = Path(file_part).resolve()
    if not path.exists():
        raise SystemExit(f"Method file not found: {path}")

    module_spec = importlib.util.spec_from_file_location(path.stem, path)
    if module_spec is None or module_spec.loader is None:
        raise SystemExit(f"Could not load Python module from {path}")
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)

    fn = getattr(module, func_name, None)
    if not callable(fn):
        raise SystemExit(f"Function '{func_name}' not found in {path}")

    name = path.parent.name if path.stem == "run" else path.stem
    return name, fn


def validate_labels(labels: np.ndarray, expected_shape: tuple[int, int]) -> np.ndarray:
    """Validate and normalize a method's output crown-label array."""
    arr = np.asarray(labels)
    if arr.shape != expected_shape:
        raise ValueError(f"Expected label shape {expected_shape}, got {arr.shape}")
    if not np.issubdtype(arr.dtype, np.integer):
        raise ValueError(f"Expected an integer dtype, got {arr.dtype}")
    if arr.size and int(arr.min()) < 0:
        raise ValueError("Crown labels must be non-negative (0 = no crown)")

    clean = relabel(arr)
    max_id = int(clean.max()) if clean.size else 0
    if max_id > MAX_CROWN_ID:
        raise ValueError(f"Crown ID count ({max_id}) exceeds the 2^24 Phase 3 limit")
    return clean


def _invoke_method(fn: Callable, chm: np.ndarray, ndvi: np.ndarray) -> np.ndarray:
    params = inspect.signature(fn).parameters
    if "ndvi" in params:
        return fn(chm, ndvi=ndvi)
    return fn(chm)


def run_benchmark(
    method_spec: str,
    data_dir: str | Path,
    out_dir: str | Path | None = None,
    reference_path: str | Path | None = None,
    plots_path: str | Path | None = None,
    split: str | None = None,
    skip_review_sheet: bool = False,
) -> dict:
    """Execute a method, save ``pred.tif`` and diagnostics, and score if reference data exists."""
    name, fn = load_method(method_spec)
    data_path = Path(data_dir)
    target_dir = Path(out_dir) if out_dir else Path("outputs") / name
    target_dir.mkdir(parents=True, exist_ok=True)

    chm, baseline, ndvi, origin = load_rasters(data_path)
    aerial = load_aerial(data_path)

    tracemalloc.start()
    t0 = time.perf_counter()
    raw_labels = _invoke_method(fn, chm, ndvi)
    elapsed_s = time.perf_counter() - t0
    _, peak_bytes = tracemalloc.get_traced_memory()
    tracemalloc.stop()

    pred = validate_labels(raw_labels, chm.shape)
    pred_tif = save_labels_tif(target_dir / "pred.tif", pred, origin=origin, pixel_size=1.0)

    areas, heights = crown_table(pred, chm)
    n_crowns = int(len(areas))

    runtime = {
        "method": name,
        "source": str(method_spec),
        "dataset": str(data_path),
        "grid_shape": list(chm.shape),
        "crowns": n_crowns,
        "wall_time_s": round(elapsed_s, 3),
        "peak_python_memory_mb": round(peak_bytes / (1024 * 1024), 2),
    }
    (target_dir / "runtime.json").write_text(json.dumps(runtime, indent=2))

    diag = match(pred, baseline)
    diag["ari_shared_cells"] = adjusted_rand(pred, baseline)
    diag["coverage_2m"] = coverage(pred, chm)
    diag["baseline_coverage_2m"] = coverage(baseline, chm)
    diag["median_area_m2"] = float(np.median(areas)) if n_crowns else 0.0
    diag["median_height_m"] = float(np.median(heights)) if n_crowns else 0.0
    diag["note"] = "Agreement with the DD baseline is a diagnostic diff, NOT ground-truth accuracy."
    (target_dir / "vs_baseline.json").write_text(json.dumps(diag, indent=2))

    review_png = None
    if not skip_review_sheet and aerial is not None:
        from starter.viz import save_review_sheet

        review_png = save_review_sheet(
            target_dir / "review_sheet.png",
            chm=chm,
            baseline=baseline,
            pred=pred,
            aerial=aerial,
            pred_name=name,
        )

    print(f"\n=== Benchmark summary: {name} ({data_path}) ===")
    print(f"Runtime:       {runtime['wall_time_s']:.3f} s  (peak traced RAM: {runtime['peak_python_memory_mb']:.1f} MB)")
    print(f"Crowns:        {n_crowns:,}  (baseline: {diag['ref_crowns']:,})")
    print(f"Coverage >=2m: {diag['coverage_2m']:.3f}  (baseline: {diag['baseline_coverage_2m']:.3f})")
    print(
        f"vs Baseline:   F1={diag['f1']:.3f}  IoU={diag['mean_iou_matched']:.3f}  "
        f"ARI={diag['ari_shared_cells']:.3f}  splits={diag['ref_split']}  merges={diag['pred_merged']}"
    )
    print("               (diagnostic diff only — visually inspect review_sheet.png!)")
    print(f"Saved:         {pred_tif}")
    if review_png:
        print(f"Review sheet:  {review_png}")

    # Auto-detect Phase 1 reference files if not passed explicitly.
    ref_file = Path(reference_path) if reference_path else Path("reference/reference_crowns.geojson")
    plots_file = Path(plots_path) if plots_path else Path("reference/plots.geojson")

    scores = None
    if ref_file.exists() and plots_file.exists():
        score_name = f"scores_{split}.json" if split else "scores.json"
        eval_args = [
            "--pred", str(pred_tif),
            "--reference", str(ref_file),
            "--plots", str(plots_file),
            "--out", str(target_dir / score_name),
        ]
        if split:
            eval_args.extend(["--split", split])
        print("\n--- Reference ground-truth evaluation ---")
        scores = evaluate.main(eval_args)
    else:
        print(
            "\nNote: No reference ground-truth found in reference/ yet (Phase 1 open).\n"
            "      Use review_sheet.png for qualitative review; once reference crowns are added,\n"
            "      re-running this command will score automatically."
        )

    return {"runtime": runtime, "vs_baseline": diag, "scores": scores, "out_dir": str(target_dir)}


def main(argv: list[str] | None = None) -> dict:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("--method", required=True, help="Path to Python file exposing segment(chm, ndvi=None)")
    parser.add_argument("--data", default="subset-village-1km", help="Data folder (default: subset-village-1km)")
    parser.add_argument("--out", help="Output folder (default: outputs/<method_name>)")
    parser.add_argument("--reference", help="Optional path to reference_crowns.geojson")
    parser.add_argument("--plots", help="Optional path to plots.geojson")
    parser.add_argument("--split", help="Optional split filter for evaluate.py (e.g. dev or test)")
    parser.add_argument("--no-review-sheet", action="store_true", help="Skip generating review_sheet.png")
    args = parser.parse_args(argv)

    return run_benchmark(
        method_spec=args.method,
        data_dir=args.data,
        out_dir=args.out,
        reference_path=args.reference,
        plots_path=args.plots,
        split=args.split,
        skip_review_sheet=args.no_review_sheet,
    )


if __name__ == "__main__":
    main(sys.argv[1:])
