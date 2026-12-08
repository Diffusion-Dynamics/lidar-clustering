"""Starter kit for the Aldeia da Mata LiDAR tree crown segmentation project."""

from starter.crowns import (
    NODATA,
    adjusted_rand,
    coverage,
    crown_table,
    load_aerial,
    load_cells_csv,
    load_rasters,
    match,
    relabel,
    save_labels_tif,
    spatial_blocks,
)

__all__ = [
    "NODATA",
    "adjusted_rand",
    "coverage",
    "crown_table",
    "load_aerial",
    "load_cells_csv",
    "load_rasters",
    "match",
    "relabel",
    "save_labels_tif",
    "spatial_blocks",
]

try:
    from starter.viz import (
        DEFAULT_REVIEW_WINDOWS,
        crown_boundaries,
        overlay_crowns,
        plot_comparison,
        plot_window,
        save_review_sheet,
    )

    __all__ += [
        "DEFAULT_REVIEW_WINDOWS",
        "crown_boundaries",
        "overlay_crowns",
        "plot_comparison",
        "plot_window",
        "save_review_sheet",
    ]
except ImportError:
    # Allows running core scorer/metrics in minimal environments without matplotlib.
    pass
