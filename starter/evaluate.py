"""Official scorer for the lidar-clustering challenge.

    python evaluate.py --pred PRED.tif --reference reference_crowns.geojson --plots plots.geojson [--split test] [--out scores.json]

PRED.tif     int32 crown-label GeoTIFF (0 = no crown) in EPSG:3763, north-up, square pixels (any extent that
             covers the plots; the parish or village grids from this repository both work).
reference    GeoJSON polygons (EPSG:3763), one feature per reference crown, property "plot_id".
plots        GeoJSON polygons (EPSG:3763), one per evaluation plot, properties "plot_id", "stratum", "split".

Scoring happens per plot on the prediction grid. A grid cell belongs to a reference crown or plot when its
centre lies inside the polygon. A predicted crown takes part in a plot only if at least half of its cells lie
inside that plot, so crowns cut by the plot edge are neither rewarded nor penalised (crown size is counted over the whole raster). Crowns are matched one to
one at IoU >= 0.5 (see crowns.match). Results are pooled (summed counts) per stratum, per split and overall.
"""
import argparse, json, sys
from pathlib import Path
import numpy as np
from PIL import Image
from crowns import match, relabel


def read_labels(path):
    with Image.open(path) as im:
        a = np.array(im, dtype='int64'); scale = im.tag_v2.get(33550); tie = im.tag_v2.get(33922)
    if scale is None or tie is None:
        raise SystemExit('Prediction GeoTIFF lacks ModelPixelScale/ModelTiepoint tags')
    if abs(scale[0] - scale[1]) > 1e-9:
        raise SystemExit('Prediction pixels must be square')
    return a, float(scale[0]), float(tie[3]), float(tie[4])


def rings(geometry):
    if geometry['type'] == 'Polygon':
        return [geometry['coordinates']]
    if geometry['type'] == 'MultiPolygon':
        return geometry['coordinates']
    raise SystemExit('Unsupported geometry ' + geometry['type'])


def inside(geometry, xs, ys):
    """Even-odd point-in-polygon for cell centres (holes and multipolygons supported)."""
    result = np.zeros(xs.shape, bool)
    for polygon in rings(geometry):
        for ring in polygon:
            r = np.asarray(ring, float)
            for (x1, y1), (x2, y2) in zip(r[:-1], r[1:]):
                crosses = (y1 > ys) != (y2 > ys)
                with np.errstate(divide='ignore', invalid='ignore'):
                    xi = x1 + (ys - y1) * (x2 - x1) / (y2 - y1)
                result ^= crosses & (xs < xi)
    return result


def bbox(geometry):
    pts = np.concatenate([np.asarray(ring, float) for poly in rings(geometry) for ring in poly])
    return pts[:, 0].min(), pts[:, 1].min(), pts[:, 0].max(), pts[:, 1].max()


def score_plot(pred, res, left, top, plot, crowns, sizes):
    x0, y0, x1, y1 = bbox(plot['geometry'])
    c0, c1 = int(np.floor((x0 - left) / res)), int(np.ceil((x1 - left) / res))
    r0, r1 = int(np.floor((top - y1) / res)), int(np.ceil((top - y0) / res))
    if c0 < 0 or r0 < 0 or c1 > pred.shape[1] or r1 > pred.shape[0]:
        raise SystemExit(f"Plot {plot['properties']['plot_id']} is not fully covered by the prediction raster")
    cols, rows = np.meshgrid(np.arange(c0, c1), np.arange(r0, r1))
    xs, ys = left + (cols + .5) * res, top - (rows + .5) * res
    in_plot = inside(plot['geometry'], xs, ys)
    ref = np.zeros(xs.shape, 'int64')
    for k, crown in enumerate(crowns, 1):
        cell = inside(crown['geometry'], xs, ys) & in_plot
        if (ref[cell] > 0).any():
            raise SystemExit(f"Overlapping reference crowns in plot {plot['properties']['plot_id']}")
        ref[cell] = k
    # Predicted crowns: keep those with >= 50 % of ALL their cells (whole raster) inside the plot.
    window = pred[r0:r1, c0:c1]
    ids_in, n_in = np.unique(window[in_plot], return_counts=True)
    keep = {i for i, n in zip(ids_in, n_in) if i > 0 and n >= .5 * sizes[i]}
    p = np.where(np.isin(window, list(keep)) & in_plot, window, 0)
    m = match(relabel(p), ref)
    m['reference_crowns_drawn'] = len(crowns)
    return m


def pooled(results):
    keys = ('pred_crowns', 'ref_crowns', 'matched', 'ref_split', 'pred_merged')
    s = {k: int(sum(r[k] for r in results)) for k in keys}
    s['precision'] = s['matched'] / s['pred_crowns'] if s['pred_crowns'] else 0.0
    s['recall'] = s['matched'] / s['ref_crowns'] if s['ref_crowns'] else 0.0
    s['f1'] = 2 * s['precision'] * s['recall'] / (s['precision'] + s['recall']) if s['matched'] else 0.0
    w = [(r['mean_iou_matched'], r['matched']) for r in results if r['matched']]
    s['mean_iou_matched'] = sum(a * b for a, b in w) / sum(b for _, b in w) if w else 0.0
    s['plots'] = len(results)
    return s


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--pred', required=True); ap.add_argument('--reference', required=True); ap.add_argument('--plots', required=True)
    ap.add_argument('--split', help='only score plots whose "split" property equals this value (e.g. dev or test)')
    ap.add_argument('--out', help='write the full result JSON here')
    a = ap.parse_args(argv)
    pred, res, left, top = read_labels(a.pred)
    plots = json.loads(Path(a.plots).read_text())['features']
    reference = json.loads(Path(a.reference).read_text())['features']
    if a.split:
        plots = [p for p in plots if p['properties'].get('split') == a.split]
    if not plots:
        raise SystemExit('No plots to score')
    ids, counts = np.unique(pred, return_counts=True); sizes = dict(zip(ids, counts))
    per_plot = {}
    for plot in plots:
        pid = plot['properties']['plot_id']
        crowns = [c for c in reference if c['properties'].get('plot_id') == pid]
        per_plot[pid] = {**score_plot(pred, res, left, top, plot, crowns, sizes), 'stratum': plot['properties'].get('stratum'), 'split': plot['properties'].get('split')}
    strata = sorted({r['stratum'] for r in per_plot.values()}, key=str)
    result = {'overall': pooled(list(per_plot.values())),
              'by_stratum': {str(s): pooled([r for r in per_plot.values() if r['stratum'] == s]) for s in strata},
              'per_plot': per_plot, 'prediction': a.pred, 'pixel_size_m': res}
    if a.out:
        Path(a.out).write_text(json.dumps(result, indent=2))
    print('| Scope | Plots | Ref crowns | Pred crowns | Precision | Recall | F1 | Mean IoU | Split | Merged |')
    print('|---|---|---|---|---|---|---|---|---|---|')
    for name, r in [('overall', result['overall'])] + list(result['by_stratum'].items()):
        print(f"| {name} | {r['plots']} | {r['ref_crowns']} | {r['pred_crowns']} | {r['precision']:.3f} | {r['recall']:.3f} | {r['f1']:.3f} | {r['mean_iou_matched']:.3f} | {r['ref_split']} | {r['pred_merged']} |")
    return result


if __name__ == '__main__':
    main(sys.argv[1:])
