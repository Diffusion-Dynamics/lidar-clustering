"""Add the 2025 DGT aerial photo of the 1 km village square to the crown-clustering side-quest package.

uv run --with numpy --with pillow python scripts/build-crown-clustering-aerial.py OUT_FOLDER
Mosaics the project's verified native 0.25 m level-0 JPEG tiles (no new download), crops exactly to the
village subset bounds and writes an RGB GeoTIFF on a grid aligned 4:1 with the 1 m rasters, plus an
annotation preview with baseline crown outlines (JPEG + world file).
"""
import hashlib, json, sys
from pathlib import Path
import numpy as np
from PIL import Image, TiffImagePlugin

root = Path(__file__).resolve().parent.parent; data = root / 'docs/aldeia-da-mata/data'
out = Path(sys.argv[1] if len(sys.argv) > 1 else 'exports/crown-clustering-sidequest').resolve(); sub = out / 'subset-village-1km'
X0, Y0, X1, Y1 = 34250, -40750, 35250, -39750; RES = 0.25; W, H = int((X1 - X0) / RES), int((Y1 - Y0) / RES)
text = (data / 'aerial-2025-index.js').read_text(); index = json.loads(text[text.index('{'):text.rindex('}') + 1])
prov = json.loads((data / 'aerial-2025-provenance.json').read_text())
assert index['nativeResolution'] == RES and index['tilePixels'] == 512

mosaic = np.zeros((H, W, 3), 'uint8'); covered = np.zeros((H, W), bool); used = []
for t in index['tiles'].values():
    if t['level'] != 0: continue
    bx0, by0, bx1, by1 = t['bounds']
    if bx1 <= X0 or bx0 >= X1 or by1 <= Y0 or by0 >= Y1: continue
    raw = (data.parent / t['url']).read_bytes()
    if hashlib.sha256(raw).hexdigest() != t['sha256']: raise SystemExit('Aerial tile checksum mismatch ' + t['id'])
    from io import BytesIO
    img = np.array(Image.open(BytesIO(raw)).convert('RGB'))
    assert img.shape == (512, 512, 3) and bx1 - bx0 == 128
    # Pixel rows run north to south; destination column/row of the tile's top-left corner.
    c0, r0 = int((bx0 - X0) / RES), int((Y1 - by1) / RES)
    sc0, sr0 = max(0, -c0), max(0, -r0); dc0, dr0 = max(0, c0), max(0, r0)
    w = min(512 - sc0, W - dc0); h = min(512 - sr0, H - dr0)
    mosaic[dr0:dr0 + h, dc0:dc0 + w] = img[sr0:sr0 + h, sc0:sc0 + w]; covered[dr0:dr0 + h, dc0:dc0 + w] = True
    used.append({'id': t['id'], 'sha256': t['sha256']})
if not covered.all(): raise SystemExit(f'Village square not fully covered: {int((~covered).sum())} empty pixels')

tags = TiffImagePlugin.ImageFileDirectory_v2()
for tag, value, typ in [(33550, (RES, RES, 0.), 12), (33922, (0., 0., 0., float(X0), float(Y1), 0.), 12),
                        (34735, (1, 1, 0, 4, 1024, 0, 1, 1, 1025, 0, 1, 1, 3072, 0, 1, 3763, 3076, 0, 1, 9001), 3),
                        (270, 'DGT Ortos2025-RGB, 0.25 m, EPSG:3763, mosaic of lossy JPEG display tiles. ' + prov['attribution'] + ', CC BY 4.0.', 2)]:
    tags[tag] = value; tags.tagtype[tag] = typ
Image.fromarray(mosaic).save(sub / 'aerial_2025_rgb_0.25m.tif', compression='tiff_adobe_deflate', tiffinfo=tags)

# Annotation preview: baseline crown outlines (from the 1 m label raster, upsampled 4x) over the photo.
with Image.open(sub / 'baseline_crowns_1m.tif') as im: lab = np.array(im, dtype='int32')
big = np.kron(lab, np.ones((4, 4), 'int32'))
edge = np.zeros(big.shape, bool)
edge[:-1] |= (big[:-1] != big[1:]) & ((big[:-1] > 0) | (big[1:] > 0)); edge[:, :-1] |= (big[:, :-1] != big[:, 1:]) & ((big[:, :-1] > 0) | (big[:, 1:] > 0))
preview = mosaic.copy(); preview[edge] = (255, 40, 40)
Image.fromarray(preview).save(sub / 'aerial_2025_with_baseline_crowns.jpg', quality=88)
(sub / 'aerial_2025_with_baseline_crowns.jgw').write_text(f'{RES}\n0\n0\n{-RES}\n{X0 + RES / 2}\n{Y1 - RES / 2}\n')

# Small crop for the brief: same 200 m window as the village close-up figure (top-left 34700, -40100).
work = out / '.work' / 'figures'; work.mkdir(parents=True, exist_ok=True)
zc, zr = int((34700 - X0) / RES), int((Y1 - -40100) / RES)
crop = np.concatenate([mosaic[zr:zr + 800, zc:zc + 800], np.full((800, 16, 3), 255, 'uint8'), preview[zr:zr + 800, zc:zc + 800]], axis=1)
Image.fromarray(crop).save(work / 'aerial-closeup.jpg', quality=88)

meta = {'source': prov['source'], 'layer': prov['layer'], 'version': index['version'], 'acquisitionNote': prov['acquisitionNote'],
        'attribution': prov['attribution'], 'licence': prov['licence'], 'bounds': [X0, Y0, X1, Y1], 'resolution': RES, 'size': [W, H],
        'tiles': sorted(used, key=lambda t: t['id']), 'note': 'Mosaic of the project\'s level-0 display JPEGs (lossy) on DGT\'s native grid; no resampling or reprojection. Pixel (i, j) covers x = X0 + 0.25 j, y = Y1 - 0.25 i; every 4 x 4 block aligns with one 1 m raster cell.'}
(out / '.work' / 'aerial.json').write_text(json.dumps(meta, indent=2))
print(f'{len(used)} tiles -> {W}x{H} px')
