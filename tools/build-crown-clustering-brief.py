"""Final step of the lidar-clustering challenge release: provenance, checksums and the PDF challenge brief.

uv run --with numpy --with matplotlib --with reportlab python scripts/build-crown-clustering-brief.py OUT_FOLDER
"""
import hashlib, json, sys, datetime
from pathlib import Path
import matplotlib
from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle, ListFlowable, ListItem)

out = Path(sys.argv[1] if len(sys.argv) > 1 else 'exports/crown-clustering-sidequest').resolve()
work = out / '.work'; figs = work / 'figures'
root = Path(__file__).resolve().parent.parent
summary = json.loads((work / 'summary.json').read_text()); st = json.loads((work / 'stats.json').read_text())
ex = json.loads((work / 'example_results.json').read_text())
prov_src = json.loads((root / 'docs/aldeia-da-mata/data/vegetation-parish-provenance.json').read_text())
TODAY = datetime.date(2026, 12, 8)

# ---- provenance + checksums (everything except the brief itself, which is written last)
def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 22), b''): h.update(b)
    return h.hexdigest()
provenance = {
    'package': 'lidar-clustering: individual tree crown segmentation challenge, Aldeia da Mata (Portugal)', 'organiser': 'lidar-clustering', 'built': TODAY.isoformat(), 'datasetVersion': summary['version'],
    'crs': 'EPSG:3763', 'gridBounds': summary['bounds'], 'gridSize': [summary['width'], summary['height']], 'cellSizeMetres': 1,
    'villageSubsetBounds': summary['villageBounds'], 'rows': summary['rows'], 'statistics': st,
    'canopyHash': prov_src['canopyHash'], 'baselineAlgorithmSha256': prov_src['algorithmHash'],
    'sourceProvenance': 'vegetation-parish-provenance.json of the upstream Aldeia da Mata LiDAR processing project (its method and limitations are copied here)',
    'method': prov_src['method'], 'ndvi': prov_src['ndvi'], 'limitations': prov_src['limitations'],
    'exportScripts': ['tools/export-crown-clustering-dataset.cjs', 'tools/build-crown-clustering-package.py', 'tools/build-crown-clustering-aerial.py', 'tools/build-crown-clustering-brief.py'],
    'source': prov_src['source'], 'licence': prov_src['licence'],
    'villageAerial2025': json.loads((work / 'aerial.json').read_text()) if (work / 'aerial.json').exists() else None,
}
(out / 'provenance.json').write_text(json.dumps(provenance, indent=2) + '\n')

# ---- fonts and styles
fdir = Path(matplotlib.get_data_path()) / 'fonts/ttf'
pdfmetrics.registerFont(TTFont('DV', fdir / 'DejaVuSans.ttf')); pdfmetrics.registerFont(TTFont('DVB', fdir / 'DejaVuSans-Bold.ttf'))
pdfmetrics.registerFont(TTFont('DVI', fdir / 'DejaVuSans-Oblique.ttf')); pdfmetrics.registerFont(TTFont('DVM', fdir / 'DejaVuSansMono.ttf'))
pdfmetrics.registerFontFamily('DV', normal='DV', bold='DVB', italic='DVI', boldItalic='DVB')
INK, ACCENT, MUTED, RULE, TINT = colors.HexColor('#1f2a33'), colors.HexColor('#2f7d5b'), colors.HexColor('#5f6b73'), colors.HexColor('#d5dbde'), colors.HexColor('#eef5f1')
body = ParagraphStyle('body', fontName='DV', fontSize=9.4, leading=13.6, textColor=INK, spaceAfter=6, alignment=TA_LEFT)
small = ParagraphStyle('small', parent=body, fontSize=8, leading=11, textColor=MUTED)
cell = ParagraphStyle('cell', parent=body, fontSize=8, leading=10.5, spaceAfter=0)
cellb = ParagraphStyle('cellb', parent=cell, fontName='DVB')
h1 = ParagraphStyle('h1', parent=body, fontName='DVB', fontSize=14.5, leading=19, spaceBefore=6, spaceAfter=8, textColor=INK)
h2 = ParagraphStyle('h2', parent=body, fontName='DVB', fontSize=10.5, leading=14, spaceBefore=8, spaceAfter=4, textColor=ACCENT)
title = ParagraphStyle('title', parent=body, fontName='DVB', fontSize=22, leading=27, spaceAfter=6)
sub = ParagraphStyle('sub', parent=body, fontSize=11.5, leading=15, textColor=MUTED, spaceAfter=14)
callout = ParagraphStyle('callout', parent=body, backColor=TINT, borderPadding=(7, 9, 7, 9), borderColor=ACCENT, borderWidth=0, spaceBefore=6, spaceAfter=12)
P = lambda t, s=body: Paragraph(t, s)
n = lambda v: f'{v:,}'

def table(rows, widths, header=True, zebra=False):
    data = [[P(c, cellb if (header and i == 0) else cell) if isinstance(c, str) else c for c in r] for i, r in enumerate(rows)]
    t = Table(data, colWidths=[w * mm for w in widths], repeatRows=1 if header else 0)
    style = [('VALIGN', (0, 0), (-1, -1), 'TOP'), ('LINEBELOW', (0, 0), (-1, 0), .8, INK) if header else ('LINEBELOW', (0, 0), (-1, 0), 0, colors.white),
             ('LINEBELOW', (0, 1), (-1, -1), .3, RULE), ('TOPPADDING', (0, 0), (-1, -1), 3), ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
             ('LEFTPADDING', (0, 0), (-1, -1), 4), ('RIGHTPADDING', (0, 0), (-1, -1), 4)]
    t.setStyle(TableStyle(style)); return t

def fig(name, width_mm, caption):
    from PIL import Image as PI
    with PI.open(figs / name) as im: w, h = im.size
    img = Image(str(figs / name), width=width_mm * mm, height=width_mm * mm * h / w)
    return KeepTogether([img, P(caption, small), Spacer(1, 4)])

def bullets(items, style=body):
    return ListFlowable([ListItem(P(i, style), leftIndent=12, value='•') for i in items], bulletType='bullet', start='•', leftIndent=12, bulletFontName='DV', bulletFontSize=8, bulletColor=ACCENT)

def page(canvas, doc):
    canvas.saveState(); canvas.setFont('DV', 7.5); canvas.setFillColor(MUTED)
    canvas.drawString(18 * mm, 10 * mm, 'lidar-clustering  ·  tree crown segmentation challenge  ·  dataset ' + summary['version'])
    canvas.drawRightString(A4[0] - 18 * mm, 10 * mm, str(doc.page)); canvas.restoreState()

unl_tall = st['unlabelledAbove2m']; tall_total = st['labelledCells'] + unl_tall
touch_pct = 100 * st['flags']['touching'] / st['crowns']
q = st['heightQuantiles']; qa = st['areaQuantiles']
s = []

# ---- 1. Cover / summary
s += [P('lidar-clustering', title),
      P('Individual tree crown segmentation challenge on public airborne LiDAR: Aldeia da Mata parish, Portugal', sub),
      P(f'Challenge brief  ·  {TODAY.day} December {TODAY.year}  ·  Organiser: lidar-clustering  ·  CAOP2025 parish, 37.28 km²  ·  EPSG:3763  ·  Code MIT, data CC BY 4.0', small), Spacer(1, 8)]
s += [P('The challenge', h2),
      P('lidar-clustering developed this challenge internally to test the state of the art on one specific problem: delineating individual tree crowns from '
        'Portugal\'s national 2024 airborne LiDAR in a Mediterranean landscape. The landscape includes open montado and olive groves, dense plantations and village gardens. '
        'Our baseline splits the parish canopy into <b>250,323 candidate crowns</b> with seeded region growing. Those crowns drive tree counts and plot reports in an interactive '
        'web viewer, but they have never been checked against real trees. The challenge asks two questions: <b>how good are the baseline crowns</b>, and <b>can any current method do better</b> '
        'at a cost that still scales to the whole parish? The problem, data, scoring code and results are published openly.'),
      P('What the challenge provides', h2),
      bullets(['Every occupied 1 m canopy cell of the parish, about 14.6 M rows, as CSV and as GeoTIFF rasters (height model, baseline crown labels, NDVI proxy).',
               'The 250,323 baseline crowns with treetop, height, area and quality flags.',
               'A 7.3 M-point 3D vegetation sample for exploring point-based methods.',
               'A 1 km village subset for fast iteration, the parish boundary, provenance and checksums.',
               'A Python starter kit: loaders, crown matching, split/merge, ARI and coverage metrics, spatial train/test blocks, three example algorithms and the official scorer (evaluate.py).']),
      P('<b>Phase 1 comes first:</b> no crowns in this dataset have been checked against real trees yet. Until the reference crowns exist, comparing a method with the baseline only measures '
        '<i>agreement</i>. Building a careful, stratified reference set is therefore Phase 1 of the challenge (Section 7). Every later score depends on it.', callout)]
s += [fig('parish.png', 100, 'Figure 1. Maximum canopy height in 10 m blocks across the parish. Dense stands in the north-west, east and south contrast with open, '
          'scattered-tree land in the centre. The orange square is the 1 km village subset.')]
s.append(PageBreak())

# ---- 2. Data
s += [P('1. The dataset', h1),
      P('Source: DGT public airborne-LiDAR viewer data. That is 60 source files covering the parish, all hierarchy levels, 1,083,339,788 returns. The source file names carry 2024 survey months, such as 04-2024. '
        'Vegetation returns (classes 3–5) were normalised against a 0.5 m bare-earth model built from the same survey\'s ground returns. Returns between 0.1 and 60 m above supported ground were kept '
        '(165,576,602). The <b>highest return in each 1 m cell</b> forms the canopy surface, with no gap filling. This is the exact input the baseline segmented.'),
      table([['File', 'Size', 'Use'],
             ['data/canopy_cells.csv', '14,623,653 rows · 768 MB', 'Segmentation input, one row per occupied 1 m cell, with baseline label.'],
             ['data/chm_1m.tif · baseline_crowns_1m.tif · ndvi_proxy_1m.tif', '10,552 × 8,384 px', 'The same information as aligned GeoTIFF rasters. Fastest way to load the full parish.'],
             ['data/crowns_baseline.csv', '250,323 rows', 'One row per baseline crown.'],
             ['data/points_sample.csv', '7,323,951 rows · 314 MB', '3D sample: one return per 1 m voxel, 1 in 5 voxels kept.'],
             ['data/parish_boundary_epsg3763.geojson', '1 feature', 'Official CAOP2025 boundary.'],
             ['subset-village-1km/', '355,175 cells · 6,329 crowns', 'The same files for the 1 km village square.'],
             ['subset-village-1km/aerial_2025_rgb_0.25m.tif', '4,000 × 4,000 px · 42 MB', '2025 DGT aerial photo of the village square at 0.25 m. Each 4 × 4 pixel block lines up with one 1 m cell. For drawing reference crowns.'],
             ['subset-village-1km/aerial_2025_with_baseline_crowns.jpg', '4,000 × 4,000 px + .jgw', 'The same photo with the baseline crown outlines drawn in red, as a review aid.'],
             ['starter/', 'Python', 'Loaders, metrics, example comparison.']], [62, 42, 70]),
      Spacer(1, 8), P('Column meanings', h2),
      table([['Column', 'Meaning'],
             ['cell_col, cell_row', 'Grid indices. Column 0 is x = 28572, row 0 is y = −36420, and rows increase southwards. They match the GeoTIFF pixels.'],
             ['x, y, z', 'Position of the highest return in the cell, not the cell centre. z is absolute elevation (m).'],
             ['height_m', 'Height above the bare-earth model (m), between 0.1 and 60.'],
             ['ndvi_proxy', '(NIR − red)/(NIR + red) from uncalibrated 8-bit viewer colours. Blank if unusable.'],
             ['baseline_crown_id', 'Crown under the current algorithm. 0 means the cell is not in any crown.'],
             ['flag_sparse / touching / edge', 'The crown has fewer than 8 cells / shares an edge with another crown / its treetop is within 12 m of the parish boundary.']], [42, 132]),
      Spacer(1, 6),
      P('An empty cell means that no vegetation return was recorded there. That can be ground, a road, a roof, water or a data gap. It is not a proven absence of trees. '
        'The point sample is thinned, so density-based 3D methods will behave differently on the full cloud. The full 165 M normalised returns can be regenerated if needed.', small)]
s.append(PageBreak())

# ---- 3. Baseline
s += [P('2. The baseline algorithm', h1),
      P('<font name="DVM" size="8.5">tree-clustering-sparse.cjs</font> runs once over the whole parish grid, before tiling, so that crowns never break at tile seams. '
        'It is a marker-based region-growing method in the family of watershed approaches:'),
      table([['Step', 'Rule', 'Parameters'],
             ['1. Smooth', 'Weighted 3×3 mean over cells ≥ 2 m, weight 1/(1 + d²)', '—'],
             ['2. Peaks', 'Smoothed cell ≥ 3 m and highest within a radius of 2 cells. Ties broken by position.', 'peak ≥ 3 m'],
             ['3. Seeds', 'Peaks are taken from tallest to lowest. A peak is dropped if an existing seed is closer than the spacing.', 'spacing = clamp(1 + 0.18·h, 3, 6) m'],
             ['4. Grow', 'Priority-queue growth from every seed at once, through all 8 neighbours. A neighbour is added only if it stays inside the crown radius, '
              'has a height between max(2 m, 0.15·h) and 1.35·h, and is not a step change.', 'radius = min(12, 2 + 0.45·h) m\nstep ≤ max(3 m, 0.4·h)'],
             ['5. Filter', 'Drop crowns with fewer than 4 cells. Flag sparse, touching and edge crowns.', 'area ≥ 4 m²']], [22, 100, 52]),
      Spacer(1, 6), P('What it produced', h2),
      table([['Measure', 'Value'],
             ['Crowns', n(st['crowns'])],
             ['Crown height (5 / 25 / 50 / 75 / 95 %)', ' / '.join(f"{q[k]:.1f}" for k in ('0.05', '0.25', '0.5', '0.75', '0.95')) + ' m'],
             ['Crown area (5 / 25 / 50 / 75 / 95 %)', ' / '.join(f"{qa[k]:.0f}" for k in ('0.05', '0.25', '0.5', '0.75', '0.95')) + f" m²   (max {st['areaMax']} m²)"],
             ['Crowns that touch another crown', f"{n(st['flags']['touching'])} ({touch_pct:.0f} %)"],
             ['Sparse crowns (< 8 cells)', n(st['flags']['sparse'])],
             ['Canopy cells assigned to a crown', f"{n(st['labelledCells'])} of {n(st['canopyCells'])}"],
             ['Unassigned cells below 2 m (shrubs and grass by design)', n(st['unlabelledBelow2m'])],
             ['Unassigned cells ≥ 2 m', f"{n(unl_tall)} ({100 * unl_tall / tall_total:.1f} % of all cells ≥ 2 m)"]], [92, 82]),
      Spacer(1, 6), fig('distributions.png', 165, 'Figure 2. Baseline crown heights and areas. Area is the count of occupied 1 m cells.')]
s += [fig('closeup.png', 165, 'Figure 3. A 200 m window at the village edge, with scattered trees. Many low tree-shaped patches (about 2–4 m) are never assigned, because a crown needs a smoothed peak of at least 3 m.'),
      fig('closeup-dense.png', 165, 'Figure 4. A 200 m window in a dense north-western stand. Most crowns touch their neighbours, so the split lines are decided by the seed spacing and growth rules rather than by visible gaps.')]
s.append(PageBreak())

# ---- 4. Known weaknesses
s += [P('3. Where we think it is weak', h1),
      P('These are hypotheses from inspecting the outputs, not measured errors. Each is a candidate place where a better method could gain:'),
      bullets([f'<b>Small and low trees are missed.</b> The 3 m peak rule leaves young or pruned trees and tall shrubs out. {n(unl_tall)} cells at or above 2 m belong to no crown (Figure 3).',
               f'<b>Dense stands depend on parameters.</b> {touch_pct:.0f} % of crowns touch a neighbour. In closed canopy the boundaries come from seed spacing and the radius cap, which were set while developing the 1 km village prototype.',
               '<b>One parameter set covers every landscape.</b> Open montado/olive land, dense plantations and village gardens probably need different seed spacing and smoothing.',
               '<b>The input is 2.5D only.</b> Using one top return per cell hides understory trees and loses the vertical structure that 3D methods use to separate crowns.',
               '<b>No check against other evidence.</b> The NDVI proxy and the 0.25 m 2025 aerial photos are not used, so walls, hedges or other low vegetation can become "crowns" (the straight-edged outline in Figure 5 is one such suspect).',
               '<b>No uncertainty.</b> Each crown is all or nothing, with no confidence score and no record of how stable it is when parameters change.'])]

# ---- 5. Evaluation
s += [P('4. Evaluation', h1),
      P('All results are scored with the same code, so methods stay comparable. The official scorer, <font name="DVM" size="8.5">starter/evaluate.py</font>, takes a crown-label GeoTIFF, '
        'the reference crowns and the evaluation plots. It scores each plot on the prediction grid: a cell belongs to a polygon when its centre is inside it, and a predicted crown counts only if at least half of it lies in the plot. '
        'Crowns are matched one to one at IoU ≥ 0.5, and counts are pooled per stratum and split. <b>The primary score is F1 on the test plots</b>, reported overall and per stratum. '
        'The metrics are implemented in <font name="DVM" size="8.5">starter/crowns.py</font>:'),
      table([['Metric', 'What it says'],
             ['Matched crowns (IoU ≥ 0.5)', 'One-to-one matches between predicted and reference crowns. Gives precision, recall and F1, plus the mean IoU of the matches.'],
             ['Split / merged counts', 'Reference crowns broken into several predictions (over-segmentation) and predictions that swallow several reference crowns (under-segmentation).'],
             ['ARI on shared cells', 'Whether the cells both maps call crown are grouped the same way.'],
             ['Coverage ≥ 2 m', 'Share of canopy cells at or above 2 m that belong to any crown.'],
             ['Height and area error', 'For matched crowns: predicted versus reference height and area.'],
             ['Runtime and memory', 'A Phase 3 method must run on the whole parish (Section 7).']], [48, 126]),
      Spacer(1, 6),
      bullets(['<b>Reference crowns are the ground truth. The baseline is not.</b> Report agreement with the baseline only as a diagnostic.',
               '<b>Split by space.</b> Use whole 250 m blocks for tuning and separate blocks for testing (<font name="DVM" size="8.5">spatial_blocks()</font>). Neighbouring cells are strongly correlated.',
               '<b>Stratify.</b> Report results separately for open/scattered land, dense stands and village gardens. A single parish-wide number hides where each method wins.',
               '<b>Fix the test plots before tuning,</b> and do not look at them while choosing parameters.'])]
s.append(PageBreak())

# ---- 6. Starter result
rows = [['Method', 'Crowns', 'Matched', 'Precision', 'Recall', 'F1', 'Split', 'Merged', 'ARI', 'Cov. ≥2 m']]
rows.append(['Baseline', n(ex['baseline']['crowns']), '—', '—', '—', '—', '—', '—', '—', f"{ex['baseline']['coverage_2m']:.2f}"])
names = {'watershed_fixed_md3': 'Watershed, fixed 3 m window', 'watershed_fixed_md5': 'Watershed, fixed 5 m window', 'watershed_variable': 'Watershed, height-dependent window'}
for k, label in names.items():
    m = ex[k]; rows.append([label, n(m['pred_crowns']), n(m['matched']), f"{m['precision']:.2f}", f"{m['recall']:.2f}", f"{m['f1']:.2f}", n(m['ref_split']), n(m['pred_merged']), f"{m['ari_shared_cells']:.2f}", f"{m['coverage_2m']:.2f}"])
s += [P('5. A first run with the starter kit', h1),
      P('<font name="DVM" size="8.5">python example_compare.py ../subset-village-1km</font> runs three textbook marker-controlled watersheds on the village square and scores them '
        '<b>against the baseline</b>. Each one takes well under a second on a laptop.'),
      table(rows, [34, 16, 19, 20, 16, 11, 13, 18, 12, 15]), Spacer(1, 6),
      P('<b>How to read this:</b> the watersheds find fewer, larger crowns than the baseline (4,021 to 4,652 versus 6,391) and assign more of the tall canopy (0.89 versus 0.81 coverage). '
        'Where they do match, boundaries agree closely (mean IoU 0.84–0.85). The height-dependent window, which mimics the baseline\'s seed rule, agrees most. '
        'None of this says which is right. The baseline may over-split, or the watersheds may merge neighbours. Only reference crowns can tell.'),
      fig('compare.png', 165, 'Figure 5. The same village-edge window as Figure 3. Left: baseline. Right: height-dependent watershed. The watershed claims more low patches. One outline (upper right) has a straight edge along a boundary wall, and the 2025 photo shows mainly the wall edge and low vegetation there, not a tree crown.'),
      fig('aerial-closeup.jpg', 165, 'Figure 6. The same 200 m window in the 2025 DGT aerial photo (0.25 m), without and with the baseline crown outlines. The outlines sit on the visible trees, including the row of young trees in the central yard. Shrubs and low garden vegetation are left out. The LiDAR is from 2024, the photo from April–July 2025.')]

# ---- 7. Ideas
s += [P('6. Directions to explore', h1),
      P('These are ordered roughly by how much each one unlocks. A is Phase 1 of the challenge, and every claimed improvement depends on it.')]
ideas = [
    ('A. Build the reference set (Phase 1)', 'Pick 20 or more plots of 50 × 50 m, stratified across open/scattered land, dense stands, village gardens and the boundary. Outline every crown on the 0.25 m 2025 DGT aerial photo, checking against the height model. For the village square, <font name="DVM" size="8.5">aerial_2025_rgb_0.25m.tif</font> is included and lines up with the 1 m rasters, so any GIS tool (e.g. QGIS) can display both and save outlines as GeoJSON in EPSG:3763. Photos for plots elsewhere in the parish can be supplied on request. Commit the plots and their dev/test split before tuning any method. '
     'Have two people annotate the same plots independently, so their disagreement sets a realistic ceiling. Visit a handful in the field if possible. The LiDAR (2024) and the photos (2025) are a year apart, so record trees that changed.'),
    ('B. Sweep the classic CHM methods', 'Variable-window local maxima (Popescu & Wynne 2004), marker-controlled watershed, Dalponte & Coomes (2016) and Silva et al. (2016) region growing, all available in the R package lidR. '
     'Sweep smoothing, minimum peak height and window size per landscape type, and plot F1 against each parameter to see how sensitive it is.'),
    ('C. Use different parameters for each landscape', 'Classify each 50–100 m block by canopy cover and height texture, then apply different seed spacing and smoothing in each. This may beat any single global setting, and it is cheap to run.'),
    ('D. Recover low and small trees', 'Investigate the 1.25 M unassigned cells at or above 2 m. Test lower peak thresholds together with shape filters (compactness, NDVI proxy) so that shrubs and hedges do not flood the result.'),
    ('E. Use the NDVI proxy and aerial colour as evidence', 'Reject outlines that have straight edges or low NDVI (likely walls, hedges or roofs). Use a change in colour or texture between neighbouring crowns as an extra cue for where to split them.'),
    ('F. 3D point-based methods', 'Li et al. (2012) point-cloud segmentation, mean-shift / AMS3D, or HDBSCAN on (x, y, scaled z). Prototype them on points_sample.csv. If they look promising, the full normalised point cloud can be regenerated for the test plots.'),
    ('G. Learned and independent detectors', 'Use DeepForest (Weinstein et al.), an RGB tree-crown detector trained on aerial photos, on the 2025 aerial tiles as a second opinion that does not depend on LiDAR. Once the reference set exists, train a small instance-segmentation model on height model + NDVI + RGB using the spatial blocks.'),
    ('H. Confidence per crown', 'Re-run a method under small parameter changes and score each crown by how often it reappears. That gives each crown a confidence score, which no current output has.'),
]
for t_, d in ideas:
    s.append(KeepTogether([P(t_, h2), P(d)]))
s.append(PageBreak())

# ---- 8. Plan, constraints
s += [P('7. Phases, rules and submissions', h1),
      table([['Phase', 'Work', 'Output'],
             ['1. Reference crowns', 'Choose stratified plots and fix the dev/test split first. Draw every crown on the aerial photo and height model, with two annotators where possible.', 'reference/plots.geojson, reference_crowns.geojson, PROTOCOL.md, agreement between annotators'],
             ['2. Methods', 'Score the baseline, then state-of-the-art methods (directions B–G). Tune on dev plots only.', 'One submissions/&lt;name&gt;/ folder per method, with test scores per stratum'],
             ['3. Parish scale', 'Run the best method over the whole parish within the constraints below.', 'Parish label raster, runtime and memory report']], [30, 86, 58]),
      Spacer(1, 8), P('Rules', h2),
      bullets(['Test plots are scored once per final method. They are never used to tune, select or train.',
               'Split any training data by space, never by random cell or crown.',
               'Publish the code and parameters. The result must be reproducible from the repository data.']),
      P('Phase 3 constraints', h2),
      bullets(['Run over the whole parish (14.6 M cells, 10,552 × 8,384 grid) in minutes on a laptop with no more than about 4 GB of memory.',
               'Be <b>deterministic</b>: the same input always gives the same crowns, independent of tile or processing order.',
               'Produce one global ID per crown, below 2<super>24</super> (so it is exact as a WebGL float), with crowns intact across 250 m tile seams.',
               'Report the per-crown fields the baseline publishes: treetop, height, area, flags and median NDVI proxy.']),
      Spacer(1, 6), P('Submission format', h2),
      P('An int32 crown-label GeoTIFF on the data grid (0 = none), scored with <font name="DVM" size="8.5">evaluate.py --split test</font>. Each method gets a <font name="DVM" size="8.5">submissions/&lt;name&gt;/</font> folder with a README '
        '(method, parameters, authors, failure cases), the score JSON files, runtime and memory, and code that reproduces the prediction. Results are added to the table in the repository README.'),
      P('Limits and licence', h2),
      bullets(['These are LiDAR-derived candidate crowns, not a verified tree inventory. Species and tree condition are not inferred. Avoid area or carbon claims until reference results exist.',
               'The NDVI proxy is an exploratory colour ratio with no calibration. It does not indicate tree health.',
               'The exact acquisition dates within the parish are unverified, and the 2025 aerial photos postdate the LiDAR.',
               'Source data: Direção-Geral do Território (DGT), CC BY 4.0. Credit: “Informação geográfica cedida pela Direção-Geral do Território”, with a note that the data has been processed. Challenge code (starter kit, scorer, baseline) is MIT-licensed. Cite the dataset version shown in the footer.'], small),
      Spacer(1, 6), P('References', h2),
      P('Popescu, S. C. &amp; Wynne, R. H. (2004). Seeing the trees in the forest: using lidar and multispectral data fusion with local filtering and variable window size for estimating tree height. <i>Photogrammetric Engineering &amp; Remote Sensing</i> 70(5).<br/>'
        'Dalponte, M. &amp; Coomes, D. A. (2016). Tree-centric mapping of forest carbon density from airborne laser scanning and hyperspectral data. <i>Methods in Ecology and Evolution</i> 7(10).<br/>'
        'Silva, C. A. et al. (2016). Imputation of individual longleaf pine tree attributes from field and LiDAR data. <i>Canadian Journal of Remote Sensing</i> 42(5).<br/>'
        'Li, W., Guo, Q., Jakubowski, M. K. &amp; Kelly, M. (2012). A new method for segmenting individual trees from the lidar point cloud. <i>Photogrammetric Engineering &amp; Remote Sensing</i> 78(1).<br/>'
        'Weinstein, B. G. et al. (2020). DeepForest: a Python package for RGB deep learning tree crown delineation. <i>Methods in Ecology and Evolution</i> 11(12).<br/>'
        'Roussel, J.-R. et al. lidR: airborne LiDAR data manipulation and visualization for forestry applications, and <i>The lidR handbook</i>, chapter on individual tree detection and segmentation: r-lidar.github.io/lidRbook/itd.html', small)]

doc = SimpleDocTemplate(str(out / 'challenge-brief.pdf'), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=18 * mm,
                        title='lidar-clustering: tree crown segmentation challenge (Aldeia da Mata)', author='lidar-clustering', subject='Challenge brief and dataset guide')
doc.build(s, onFirstPage=page, onLaterPages=page)

# ---- checksums of every delivered file
files = sorted(p for p in out.rglob('*') if p.is_file() and '.work' not in p.parts and p.name != 'SHA256SUMS' and '.venv' not in p.parts and '__pycache__' not in p.parts)
(out / 'SHA256SUMS').write_text(''.join(f'{sha(p)}  {p.relative_to(out)}\n' for p in files))
print('brief + checksums written for', len(files), 'files')
