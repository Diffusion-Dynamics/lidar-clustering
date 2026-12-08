"""Kick-off example: run two simple alternatives on the village subset and compare them with the baseline.

    pip install -r requirements.txt
    python example_compare.py ../subset-village-1km

Agreement with the baseline is NOT accuracy: neither the baseline nor these alternatives have been checked
against verified trees. Use this to learn the data and the metrics, then build reference crowns (see brief).
"""
import json, sys, time
from pathlib import Path
import numpy as np
from scipy import ndimage as ndi
from skimage.feature import peak_local_max
from skimage.segmentation import watershed
from crowns import load_rasters, match, adjusted_rand, coverage, crown_table, relabel


def watershed_fixed(chm, sigma=1.0, min_distance=3, min_height=3.0, mask_height=2.0, min_area=4):
    """Marker-controlled watershed on an inverted, Gaussian-smoothed CHM with a fixed peak spacing."""
    h = np.nan_to_num(chm, nan=0.0)
    s = ndi.gaussian_filter(h, sigma)
    mask = h >= mask_height
    peaks = peak_local_max(s, min_distance=min_distance, threshold_abs=min_height, labels=mask.astype(int), exclude_border=False)
    markers = np.zeros(h.shape, 'int32'); markers[tuple(peaks.T)] = np.arange(1, len(peaks) + 1)
    lab = watershed(-s, markers, mask=mask)
    area = np.bincount(lab.ravel()); lab[area[lab] < min_area] = 0
    return relabel(lab)


def watershed_variable(chm, sigma=1.0, min_height=3.0, mask_height=2.0, min_area=4):
    """Height-dependent peak window (taller trees -> wider exclusion), mimicking the baseline's seed rule."""
    h = np.nan_to_num(chm, nan=0.0); s = ndi.gaussian_filter(h, sigma); mask = h >= mask_height
    cand = peak_local_max(s, min_distance=1, threshold_abs=min_height, labels=mask.astype(int), exclude_border=False)
    cand = cand[np.argsort(-s[tuple(cand.T)])]
    kept, taken = [], np.zeros(h.shape, bool)
    for y, x in cand:
        if taken[y, x]:
            continue
        r = int(round(np.clip(1 + 0.18 * s[y, x], 3, 6)))
        kept.append((y, x)); taken[max(0, y - r):y + r + 1, max(0, x - r):x + r + 1] = True
    markers = np.zeros(h.shape, 'int32')
    for i, (y, x) in enumerate(kept, 1):
        markers[y, x] = i
    lab = watershed(-s, markers, mask=mask)
    area = np.bincount(lab.ravel()); lab[area[lab] < min_area] = 0
    return relabel(lab)


def main(folder):
    chm, base, ndvi, origin = load_rasters(folder)
    print(f'grid {chm.shape}, origin {origin}, canopy cells {int(np.isfinite(chm).sum())}, baseline crowns {len(np.unique(base)) - 1}')
    results = {'baseline': {'crowns': int(len(np.unique(base)) - 1), 'coverage_2m': coverage(base, chm)}}
    print('baseline', results['baseline'])
    for name, fn in [('watershed_fixed_md3', lambda c: watershed_fixed(c, min_distance=3)),
                     ('watershed_fixed_md5', lambda c: watershed_fixed(c, min_distance=5)),
                     ('watershed_variable', watershed_variable)]:
        t = time.time(); lab = fn(chm); dt = time.time() - t
        area, height = crown_table(lab, chm)
        m = match(lab, base); m['ari_shared_cells'] = adjusted_rand(lab, base); m['coverage_2m'] = coverage(lab, chm)
        m.update(seconds=round(dt, 2), median_area_m2=float(np.median(area)), median_height_m=float(np.median(height)))
        results[name] = m; np.save(Path(folder) / f'pred_{name}.npy', lab)
        print(name, json.dumps({k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}))
    (Path(folder) / 'example_results.json').write_text(json.dumps(results, indent=2))


if __name__ == '__main__':
    main(sys.argv[1] if len(sys.argv) > 1 else '../subset-village-1km')
