"""Self-tests for the scorer and metrics on synthetic data: python test_evaluate.py (or pytest)."""
import json, tempfile
from pathlib import Path
import numpy as np
from PIL import Image, TiffImagePlugin
from crowns import match, adjusted_rand
import evaluate

LEFT, TOP = 1000.0, 2000.0


def write_tif(path, labels):
    tags = TiffImagePlugin.ImageFileDirectory_v2()
    for tag, value, typ in [(33550, (1., 1., 0.), 12), (33922, (0., 0., 0., LEFT, TOP, 0.), 12)]:
        tags[tag] = value; tags.tagtype[tag] = typ
    Image.fromarray(labels.astype('int32')).save(path, tiffinfo=tags)


def square(x0, y0, x1, y1, **props):
    return {'type': 'Feature', 'properties': props, 'geometry': {'type': 'Polygon', 'coordinates': [[[x0, y0], [x1, y0], [x1, y1], [x0, y1], [x0, y0]]]}}


def scene():
    """A 40 x 40 m grid with four 6 x 6 m crowns inside one 30 x 30 m plot, plus one crown outside it."""
    lab = np.zeros((40, 40), 'int32'); crowns = []
    for k, (r, c) in enumerate([(5, 5), (5, 15), (15, 5), (15, 15)], 1):
        lab[r:r + 6, c:c + 6] = k
        crowns.append(square(LEFT + c, TOP - r - 6, LEFT + c + 6, TOP - r, plot_id='P1'))
    lab[33:39, 33:39] = 9  # outside the plot: must be ignored
    plots = {'type': 'FeatureCollection', 'features': [square(LEFT, TOP - 30, LEFT + 30, TOP, plot_id='P1', stratum='open', split='test')]}
    return lab, {'type': 'FeatureCollection', 'features': crowns}, plots


def run(lab, ref, plots):
    with tempfile.TemporaryDirectory() as d:
        d = Path(d); write_tif(d / 'p.tif', lab)
        (d / 'r.geojson').write_text(json.dumps(ref)); (d / 'q.geojson').write_text(json.dumps(plots))
        return evaluate.main(['--pred', str(d / 'p.tif'), '--reference', str(d / 'r.geojson'), '--plots', str(d / 'q.geojson')])['overall']


def test_perfect():
    lab, ref, plots = scene(); r = run(lab, ref, plots)
    assert (r['ref_crowns'], r['pred_crowns'], r['matched'], r['f1'], r['mean_iou_matched']) == (4, 4, 4, 1.0, 1.0)


def test_merge_and_split():
    lab, ref, plots = scene()
    lab[5:11, 5:21] = 1                                     # crowns 1 and 2 merged into one prediction
    lab[15:21, 15:17], lab[15:21, 17:19], lab[15:21, 19:21] = 4, 7, 10  # crown 4 split in thirds (IoU 1/3 each)
    r = run(lab, ref, plots)
    # Only crown 3 still matches; a half/half split would match at exactly IoU 0.5 by design.
    assert (r['matched'], r['pred_crowns'], r['pred_merged'], r['ref_split']) == (1, 5, 1, 1), r


def test_edge_crown_ignored():
    lab, ref, plots = scene(); lab[0:4, 26:36] = 8          # mostly outside the plot -> not counted
    assert run(lab, ref, plots)['pred_crowns'] == 4


def test_metrics_identity():
    lab, _, _ = scene()
    assert match(lab, lab)['f1'] == 1.0 and adjusted_rand(lab, lab) == 1.0


if __name__ == '__main__':
    for name, fn in list(globals().items()):
        if name.startswith('test_'):
            fn(); print('ok', name)
