"""Lightweight plotting and qualitative review helpers for notebooks and pipelines."""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

import matplotlib.pyplot as plt
import numpy as np

# Three contrasting 200 x 200 m windows inside subset-village-1km (1000 x 1000 m):
# (label, top_row_m, left_col_m, size_m)
DEFAULT_REVIEW_WINDOWS: list[tuple[str, int, int, int]] = [
    ("Village & gardens", 350, 450, 200),
    ("Open olive grove", 550, 200, 200),
    ("Dense canopy", 200, 800, 200),
]


def crown_boundaries(labels: np.ndarray, scale: int = 1) -> np.ndarray:
    """Return a boolean mask of crown boundary pixels (optionally upsampled by ``scale``)."""
    grid = labels if scale == 1 else np.kron(labels, np.ones((scale, scale), dtype=labels.dtype))
    edge = np.zeros(grid.shape, dtype=bool)
    edge[:-1, :] |= (grid[:-1, :] != grid[1:, :]) & ((grid[:-1, :] > 0) | (grid[1:, :] > 0))
    edge[:, :-1] |= (grid[:, :-1] != grid[:, 1:]) & ((grid[:, :-1] > 0) | (grid[:, 1:] > 0))
    return edge


def overlay_crowns(
    rgb: np.ndarray,
    labels: np.ndarray,
    color: tuple[int, int, int] = (255, 50, 50),
) -> np.ndarray:
    """Draw 1 m crown boundaries onto an aligned RGB image (e.g. 4x higher-res aerial photo)."""
    if rgb.shape[0] % labels.shape[0] != 0 or rgb.shape[1] % labels.shape[1] != 0:
        raise ValueError(f"RGB shape {rgb.shape[:2]} is not an integer multiple of labels {labels.shape}")
    scale_y = rgb.shape[0] // labels.shape[0]
    scale_x = rgb.shape[1] // labels.shape[1]
    if scale_y != scale_x:
        raise ValueError(f"Non-square scale between RGB {rgb.shape[:2]} and labels {labels.shape}")

    out = rgb.copy()
    out[crown_boundaries(labels, scale=scale_y)] = color
    return out


def _crop_window(
    chm: np.ndarray,
    row: int,
    col: int,
    size: int,
    *arrays: np.ndarray | None,
    aerial: np.ndarray | None = None,
) -> tuple[np.ndarray, list[np.ndarray | None], np.ndarray | None]:
    r1 = min(row + size, chm.shape[0])
    c1 = min(col + size, chm.shape[1])
    chm_crop = chm[row:r1, col:c1]
    cropped = [a[row:r1, col:c1] if a is not None else None for a in arrays]
    aerial_crop = None
    if aerial is not None:
        scale = aerial.shape[0] // chm.shape[0]
        aerial_crop = aerial[row * scale : r1 * scale, col * scale : c1 * scale]
    return chm_crop, cropped, aerial_crop


def _count_crowns(labels: np.ndarray) -> int:
    ids = np.unique(labels)
    return int((ids > 0).sum())


def plot_window(
    chm: np.ndarray,
    labels: np.ndarray | None = None,
    aerial: np.ndarray | None = None,
    row: int = 350,
    col: int = 450,
    size: int = 200,
    title: str | None = None,
    vmax: float = 20.0,
):
    """Plot a square window of the aerial photo (if available) alongside the CHM.

    If ``labels`` is provided, crown boundaries are drawn on both panels.
    """
    chm_w, (lab_w,), rgb_w = _crop_window(chm, row, col, size, labels, aerial=aerial)
    extent = (col, col + chm_w.shape[1], row + chm_w.shape[0], row)

    n_cols = 2 if rgb_w is not None else 1
    fig, axes = plt.subplots(1, n_cols, figsize=(6 * n_cols, 5.5), constrained_layout=True)
    axes_list = [axes] if n_cols == 1 else list(axes)

    ax_idx = 0
    if rgb_w is not None:
        img = overlay_crowns(rgb_w, lab_w) if lab_w is not None else rgb_w
        axes_list[ax_idx].imshow(img, extent=extent)
        suffix = f" ({_count_crowns(lab_w)} crowns)" if lab_w is not None else ""
        axes_list[ax_idx].set_title(f"2025 aerial (0.25 m){suffix}")
        axes_list[ax_idx].set_xlabel("Column (m)")
        axes_list[ax_idx].set_ylabel("Row (m)")
        ax_idx += 1

    ax_chm = axes_list[ax_idx]
    im = ax_chm.imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
    if lab_w is not None:
        edges = np.ma.masked_where(~crown_boundaries(lab_w), np.ones_like(lab_w))
        ax_chm.imshow(edges, cmap="autumn", interpolation="nearest", extent=extent)
    ax_chm.set_title("Canopy height model (1 m)")
    ax_chm.set_xlabel("Column (m)")
    if ax_idx == 0:
        ax_chm.set_ylabel("Row (m)")
    fig.colorbar(im, ax=ax_chm, fraction=0.046, pad=0.04, label="Height (m)")

    if title:
        fig.suptitle(title, fontsize=12, fontweight="bold")
    return fig, axes


def plot_comparison(
    chm: np.ndarray,
    baseline: np.ndarray,
    pred: np.ndarray,
    aerial: np.ndarray | None = None,
    row: int = 350,
    col: int = 450,
    size: int = 200,
    pred_name: str = "My baseline",
    title: str | None = None,
    vmax: float = 20.0,
):
    """Side-by-side qualitative review of the existing baseline vs a candidate method."""
    chm_w, (base_w, pred_w), rgb_w = _crop_window(
        chm, row, col, size, baseline, pred, aerial=aerial
    )
    extent = (col, col + chm_w.shape[1], row + chm_w.shape[0], row)

    fig, axes = plt.subplots(1, 3, figsize=(15, 5.0), constrained_layout=True)

    if rgb_w is not None:
        axes[0].imshow(overlay_crowns(rgb_w, base_w, color=(255, 50, 50)), extent=extent)
        axes[1].imshow(overlay_crowns(rgb_w, pred_w, color=(0, 230, 255)), extent=extent)
    else:
        axes[0].imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
        axes[0].imshow(
            np.ma.masked_where(~crown_boundaries(base_w), np.ones_like(base_w)),
            cmap="autumn",
            interpolation="nearest",
            extent=extent,
        )
        axes[1].imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
        axes[1].imshow(
            np.ma.masked_where(~crown_boundaries(pred_w), np.ones_like(pred_w)),
            cmap="cool",
            interpolation="nearest",
            extent=extent,
        )

    axes[0].set_title(f"DD baseline ({_count_crowns(base_w)} crowns)")
    axes[1].set_title(f"{pred_name} ({_count_crowns(pred_w)} crowns)")

    im = axes[2].imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
    axes[2].set_title("CHM (1 m)")
    fig.colorbar(im, ax=axes[2], fraction=0.046, pad=0.04, label="Height (m)")

    for i, ax in enumerate(axes):
        ax.set_xlabel("Column (m)")
        if i == 0:
            ax.set_ylabel("Row (m)")

    if title:
        fig.suptitle(title, fontsize=12, fontweight="bold")
    return fig, axes


def save_review_sheet(
    path: str | Path,
    chm: np.ndarray,
    baseline: np.ndarray,
    pred: np.ndarray,
    aerial: np.ndarray | None = None,
    windows: Sequence[tuple[str, int, int, int]] = DEFAULT_REVIEW_WINDOWS,
    pred_name: str = "Method",
    vmax: float = 20.0,
) -> Path:
    """Save a multi-window visual review sheet (PNG) comparing baseline vs ``pred``."""
    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    valid_windows = [
        (name, r, c, s)
        for name, r, c, s in windows
        if r < chm.shape[0] and c < chm.shape[1]
    ]
    n_rows = len(valid_windows)
    fig, axes = plt.subplots(
        n_rows, 3, figsize=(15, 4.8 * n_rows), squeeze=False, constrained_layout=True
    )

    for idx, (label, row, col, size) in enumerate(valid_windows):
        chm_w, (base_w, pred_w), rgb_w = _crop_window(
            chm, row, col, size, baseline, pred, aerial=aerial
        )
        extent = (col, col + chm_w.shape[1], row + chm_w.shape[0], row)
        ax_base, ax_pred, ax_chm = axes[idx]

        if rgb_w is not None:
            ax_base.imshow(overlay_crowns(rgb_w, base_w, color=(255, 50, 50)), extent=extent)
            ax_pred.imshow(overlay_crowns(rgb_w, pred_w, color=(0, 230, 255)), extent=extent)
        else:
            ax_base.imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
            ax_base.imshow(
                np.ma.masked_where(~crown_boundaries(base_w), np.ones_like(base_w)),
                cmap="autumn",
                interpolation="nearest",
                extent=extent,
            )
            ax_pred.imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
            ax_pred.imshow(
                np.ma.masked_where(~crown_boundaries(pred_w), np.ones_like(pred_w)),
                cmap="cool",
                interpolation="nearest",
                extent=extent,
            )

        ax_chm.imshow(chm_w, cmap="viridis", vmin=0, vmax=vmax, extent=extent)
        ax_base.set_title(f"{label} — DD baseline ({_count_crowns(base_w)})")
        ax_pred.set_title(f"{label} — {pred_name} ({_count_crowns(pred_w)})")
        ax_chm.set_title(f"{label} — CHM (m)")

        for ax in (ax_base, ax_pred, ax_chm):
            ax.set_xticks([])
            ax.set_yticks([])

    fig.suptitle(f"Qualitative review: DD baseline vs {pred_name}", fontsize=14, fontweight="bold")
    fig.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path
