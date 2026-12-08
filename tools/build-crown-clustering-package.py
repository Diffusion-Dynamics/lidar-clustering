"""Second step of the lidar-clustering challenge release: GeoTIFF rasters, figures and statistics.

uv run --with numpy --with pillow --with matplotlib python scripts/build-crown-clustering-package.py OUT_FOLDER
Run scripts/export-crown-clustering-dataset.cjs OUT_FOLDER first; it leaves raw grids in OUT_FOLDER/.work.
"""
import json, sys
from pathlib import Path
import numpy as np
from PIL import Image, TiffImagePlugin
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

out = Path(sys.argv[1] if len(sys.argv) > 1 else 'exports/crown-clustering-sidequest').resolve()
work = out / '.work'; figs = work / 'figures'; figs.mkdir(parents=True, exist_ok=True)
s = json.loads((work / 'summary.json').read_text())
W, H = s['width'], s['height']; X0, Y0, X1, Y1 = s['bounds']
chm = np.fromfile(work / 'chm.f32', dtype='float32').reshape(H, W)
lab = np.fromfile(work / 'labels.i32', dtype='int32').reshape(H, W)
ndv = np.fromfile(work / 'ndvi.f32', dtype='float32').reshape(H, W)
crowns = np.genfromtxt(out / 'data/crowns_baseline.csv', delimiter=',', names=True)

def geotiff(path, a, left, top, nodata=None, description=''):
    """North-up 1 m GeoTIFF in EPSG:3763 (PT-TM06/ETRS89), pixel-is-area."""
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    entries = [(33550, (1., 1., 0.), 12), (33922, (0., 0., 0., float(left), float(top), 0.), 12),
               (34735, (1, 1, 0, 4, 1024, 0, 1, 1, 1025, 0, 1, 1, 3072, 0, 1, 3763, 3076, 0, 1, 9001), 3),
               (270, description, 2)]
    if nodata is not None: entries.append((42113, str(nodata), 2))
    for tag, value, typ in entries: tags[tag] = value; tags.tagtype[tag] = typ
    Image.fromarray(a).save(path, compression='tiff_adobe_deflate', tiffinfo=tags)

def rasters(folder, sl, left, top):
    c = np.where(np.isfinite(chm[sl]), chm[sl], -9999).astype('float32')
    n = np.where(np.isfinite(ndv[sl]), ndv[sl], -9999).astype('float32')
    note = ' Locally derived from DGT LiDAR (CC BY 4.0). EPSG:3763. See README.'
    geotiff(folder / 'chm_1m.tif', c, left, top, -9999, 'Canopy height above ground (m), highest class 3-5 return per 1 m cell; -9999 = no vegetation return.' + note)
    geotiff(folder / 'baseline_crowns_1m.tif', lab[sl].astype('int32'), left, top, None, 'Baseline crown_id per 1 m cell; 0 = not assigned.' + note)
    geotiff(folder / 'ndvi_proxy_1m.tif', n, left, top, -9999, 'Uncalibrated 8-bit (NIR-red)/(NIR+red) proxy; -9999 = no valid value.' + note)

rasters(out / 'data', np.s_[:, :], X0, Y1)
VX0, VY0, VX1, VY1 = s['villageBounds']
vsl = np.s_[Y1 - VY1:Y1 - VY0, VX0 - X0:VX1 - X0]
rasters(out / 'subset-village-1km', vsl, VX0, VY1)
for folder in ('data', 'subset-village-1km'):
    for name in ('chm_1m.tif', 'baseline_crowns_1m.tif', 'ndvi_proxy_1m.tif'):
        with Image.open(out / folder / name) as im: assert im.size == ((W, H) if folder == 'data' else (1000, 1000)), name

# ---- statistics for the brief
labelled = lab > 0; present = np.isfinite(chm)
h = crowns['height_m']; a = crowns['area_m2']
stats = {
    'canopyCells': int(present.sum()), 'labelledCells': int(labelled.sum()), 'unlabelledCells': int((present & ~labelled).sum()),
    'unlabelledBelow2m': int((present & ~labelled & (chm < 2)).sum()), 'unlabelledAbove2m': int((present & ~labelled & (chm >= 2)).sum()),
    'crowns': int(len(crowns)), 'heightQuantiles': {str(q): float(np.quantile(h, q)) for q in (0.05, .25, .5, .75, .95)},
    'areaQuantiles': {str(q): float(np.quantile(a, q)) for q in (0.05, .25, .5, .75, .95)}, 'areaMax': int(a.max()),
    'flags': {'sparse': int(crowns['flag_sparse'].sum()), 'touching': int(crowns['flag_touching'].sum()), 'edge': int(crowns['flag_edge'].sum())},
    'heightBins': {k: int(v) for k, v in zip(['3-5', '5-10', '10-15', '15-20', '20+'], np.histogram(h, [0, 5, 10, 15, 20, 99])[0])},
    'villageCrowns': s['rows']['village_crowns_baseline'], 'villageCells': s['rows']['village_canopy_cells'],
}
(work / 'stats.json').write_text(json.dumps(stats, indent=2))

# ---- figures
plt.rcParams.update({'font.size': 9, 'font.family': 'DejaVu Sans', 'axes.spines.top': False, 'axes.spines.right': False})
ink, accent, muted = '#1f2a33', '#2f7d5b', '#9aa7b0'

# 1. Parish overview: maximum canopy height in 10 m blocks, with boundary and village square.
b = 10; hh, ww = H // b * b, W // b * b
blk = np.nanmax(np.where(present, chm, -1)[:hh, :ww].reshape(hh // b, b, ww // b, b), axis=(1, 3))
blk = np.where(blk < 0, np.nan, blk)
fig, ax = plt.subplots(figsize=(7.2, 5.9))
im = ax.imshow(blk, extent=[X0, X0 + ww, Y1 - hh, Y1], cmap='YlGn', vmin=0, vmax=25, interpolation='nearest')
geo = json.loads((out / 'data/parish_boundary_epsg3763.geojson').read_text())
for poly in geo['features'][0]['geometry']['coordinates']:
    r = np.array(poly[0]); ax.plot(r[:, 0], r[:, 1], color=ink, lw=.8)
ax.add_patch(plt.Rectangle((VX0, VY0), 1000, 1000, fill=False, ec='#c2410c', lw=1.4))
ax.text(VX0, VY1 + 120, 'village subset (1 km)', color='#c2410c', fontsize=8)
ax.set_xlabel('EPSG:3763 x (m)'); ax.set_ylabel('EPSG:3763 y (m)'); ax.set_aspect('equal')
cb = fig.colorbar(im, ax=ax, shrink=.75); cb.set_label('max canopy height in 10 m block (m)')
fig.tight_layout(); fig.savefig(figs / 'parish.png', dpi=200, bbox_inches='tight'); plt.close(fig)

# 2. Height and area distributions of baseline crowns.
fig, axs = plt.subplots(1, 2, figsize=(7.2, 2.6))
axs[0].hist(h, bins=np.arange(3, 32, .5), color=accent); axs[0].set_xlabel('crown height (m)'); axs[0].set_ylabel('crowns')
axs[1].hist(a, bins=np.logspace(np.log10(4), np.log10(a.max() + 1), 50), color=accent); axs[1].set_xscale('log')
axs[1].set_xlabel('crown area (m², occupied 1 m cells, log scale)')
fig.tight_layout(); fig.savefig(figs / 'distributions.png', dpi=200); plt.close(fig)

# 3. Close-up: CHM and baseline crown boundaries in a 200 m window of the village square.
def crown_edges(l):
    e = np.zeros(l.shape, bool)
    e[:-1] |= (l[:-1] != l[1:]) & ((l[:-1] > 0) | (l[1:] > 0)); e[:, :-1] |= (l[:, :-1] != l[:, 1:]) & ((l[:, :-1] > 0) | (l[:, 1:] > 0))
    return e
def closeup(zx, zy, name):
  zsl = np.s_[Y1 - zy:Y1 - zy + 200, zx - X0:zx - X0 + 200]
  fig, axs = plt.subplots(1, 2, figsize=(7.2, 3.7))
  for ax_, show_edges, title in ((axs[0], False, 'Canopy height model (1 m)'), (axs[1], True, 'Baseline crowns')):
      ax_.imshow(np.where(present[zsl], chm[zsl], np.nan), cmap='YlGn', vmin=0, vmax=20, extent=[zx, zx + 200, zy - 200, zy], interpolation='nearest')
      if show_edges:
          e = np.ma.masked_where(~crown_edges(lab[zsl]), np.ones((200, 200)))
          ax_.imshow(e, cmap='autumn', alpha=.9, extent=[zx, zx + 200, zy - 200, zy], interpolation='nearest')
          sel = (crowns['treetop_x'] >= zx) & (crowns['treetop_x'] < zx + 200) & (crowns['treetop_y'] <= zy) & (crowns['treetop_y'] > zy - 200)
          ax_.plot(crowns['treetop_x'][sel], crowns['treetop_y'][sel], '.', color=ink, ms=2.5)
      ax_.set_title(title, fontsize=9); ax_.set_xticks([]); ax_.set_yticks([])
  fig.tight_layout(); fig.savefig(figs / name, dpi=220); plt.close(fig)
# Top-left corners of the two 200 m windows: sparse village/olive edge, dense northwestern stand.
closeup(34700, -40100, 'closeup.png')
closeup(31200, -37500, 'closeup-dense.png')
print(json.dumps(stats, indent=2))
