"""Build the beginner's PDF guide for Agentic Programming with Herdr & Antigravity (AGY)
on macOS for the lidar-clustering repository.

Usage:
    uv run --with reportlab --with matplotlib --with pillow python3 tools/build-agentic-programming-guide.py
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

import matplotlib
from PIL import Image as PILImage
from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    HRFlowable,
    Image,
    KeepTogether,
    ListFlowable,
    ListItem,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parent.parent
OUT_PDF = ROOT / "docs" / "agentic-programming-guide.pdf"
LOGO_PATH = ROOT / "assets" / "dd-logo-black.png"
TODAY = datetime.date.today().strftime("%B %Y")

# ---- Fonts (DejaVu Sans / Mono bundled with matplotlib — matches challenge-brief.pdf)
FONT_DIR = Path(matplotlib.get_data_path()) / "fonts/ttf"
pdfmetrics.registerFont(TTFont("DV", str(FONT_DIR / "DejaVuSans.ttf")))
pdfmetrics.registerFont(TTFont("DVB", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
pdfmetrics.registerFont(TTFont("DVI", str(FONT_DIR / "DejaVuSans-Oblique.ttf")))
pdfmetrics.registerFont(TTFont("DVM", str(FONT_DIR / "DejaVuSansMono.ttf")))
pdfmetrics.registerFont(TTFont("DVMB", str(FONT_DIR / "DejaVuSansMono-Bold.ttf")))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")
pdfmetrics.registerFontFamily("DVM", normal="DVM", bold="DVMB", italic="DVM", boldItalic="DVMB")

# ---- Palette (matches Diffusion Dynamics challenge-brief.pdf + semantic role accents)
INK = colors.HexColor("#1f2a33")
ACCENT = colors.HexColor("#2f7d5b")         # DD forest green
ACCENT_DARK = colors.HexColor("#215941")
MUTED = colors.HexColor("#5f6b73")
RULE = colors.HexColor("#d5dbde")
TINT = colors.HexColor("#eef5f1")           # Soft green tint
CODE_BG = colors.HexColor("#f4f6f7")        # Crisp code box fill
CODE_BORDER = colors.HexColor("#cfd7dc")
WARN_BG = colors.HexColor("#fdf6ec")        # Warm amber callout
WARN_BORDER = colors.HexColor("#d9822b")
BLUE_ACCENT = colors.HexColor("#2b6cb0")    # Implementer role accent
BLUE_TINT = colors.HexColor("#edf4fb")
PURPLE_ACCENT = colors.HexColor("#6b46c1")  # Reviewer role accent
PURPLE_TINT = colors.HexColor("#f3effb")
DARK_UI = colors.HexColor("#1b232a")        # Mock Herdr window chrome
DARK_PANEL = colors.HexColor("#242f38")
DARK_BORDER = colors.HexColor("#3a4854")
WHITE = colors.white

CONTENT_W = (210 - 34) * mm  # A4 width (210mm) minus 17mm left/right margins = 176mm

# ---- Typography Styles
S_EYEBROW = ParagraphStyle(
    "eyebrow", fontName="DVB", fontSize=7.8, leading=10.5, textColor=ACCENT, spaceAfter=3
)
S_TITLE = ParagraphStyle(
    "title", fontName="DVB", fontSize=21, leading=25, textColor=INK, spaceAfter=5
)
S_SUBTITLE = ParagraphStyle(
    "subtitle", fontName="DV", fontSize=10.2, leading=14.2, textColor=MUTED, spaceAfter=9
)
S_H1 = ParagraphStyle(
    "h1", fontName="DVB", fontSize=13.8, leading=17.8, textColor=INK, spaceBefore=2, spaceAfter=5
)
S_H2 = ParagraphStyle(
    "h2", fontName="DVB", fontSize=10.0, leading=13.4, textColor=ACCENT, spaceBefore=6.5, spaceAfter=3.5
)
S_BODY = ParagraphStyle(
    "body", fontName="DV", fontSize=8.9, leading=12.8, textColor=INK, spaceAfter=4.5, alignment=TA_LEFT
)
S_SMALL = ParagraphStyle(
    "small", fontName="DV", fontSize=7.7, leading=10.6, textColor=MUTED, spaceAfter=2.5
)
S_CELL = ParagraphStyle(
    "cell", fontName="DV", fontSize=7.9, leading=10.6, textColor=INK, spaceAfter=0
)
S_CELL_B = ParagraphStyle("cellb", parent=S_CELL, fontName="DVB")
S_CELL_M = ParagraphStyle("cellm", parent=S_CELL, fontName="DVM", fontSize=7.5, leading=10.2)
S_CODE = ParagraphStyle(
    "code", fontName="DVM", fontSize=7.6, leading=10.6, textColor=INK, spaceAfter=0
)
S_PROMPT = ParagraphStyle(
    "prompt", fontName="DV", fontSize=8.1, leading=11.4, textColor=INK, spaceAfter=0
)
S_CAPTION = ParagraphStyle(
    "caption", fontName="DVI", fontSize=7.6, leading=10.2, textColor=MUTED, alignment=TA_CENTER, spaceBefore=2.5, spaceAfter=5
)


def xml_escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def code_inline(text: str) -> str:
    return f'<font name="DVM" size="8.0" color="#215941">{xml_escape(text)}</font>'


def key_pill(text: str) -> str:
    return f'<font name="DVMB" size="7.9" color="#1f2a33">[{xml_escape(text)}]</font>'


def fmt_backticks(text: str) -> str:
    """Escape XML and convert `inline code` spans into styled monospace (no double-escaping)."""
    parts = re.split(r"(`[^`]+`)", text)
    out = []
    for part in parts:
        if part.startswith("`") and part.endswith("`") and len(part) >= 2:
            out.append(code_inline(part[1:-1]))
        else:
            out.append(xml_escape(part))
    return "".join(out)


def P(text: str, style: ParagraphStyle = S_BODY) -> Paragraph:
    return Paragraph(text, style)


def bullets(items: list[str], style: ParagraphStyle = S_BODY, bullet_color=ACCENT) -> ListFlowable:
    return ListFlowable(
        [ListItem(P(it, style), leftIndent=11, value="•") for it in items],
        bulletType="bullet",
        start="•",
        leftIndent=11,
        bulletFontName="DV",
        bulletFontSize=8.0,
        bulletColor=bullet_color,
        spaceBefore=1,
        spaceAfter=4,
    )


def numbered_steps(items: list[str], start: int = 1, style: ParagraphStyle = S_BODY) -> ListFlowable:
    return ListFlowable(
        [ListItem(P(it, style), leftIndent=14) for it in items],
        bulletType="1",
        start=start,
        leftIndent=14,
        bulletFontName="DVB",
        bulletFontSize=8.3,
        bulletColor=ACCENT,
        spaceBefore=1,
        spaceAfter=4,
    )


def callout_box(
    title_text: str,
    body_html: str,
    bg=TINT,
    border=ACCENT,
    title_color=ACCENT_DARK,
) -> KeepTogether:
    inner = [
        P(
            f'<font name="DVB" color="{title_color.hexval()}">{title_text}</font>',
            ParagraphStyle("ct", parent=S_BODY, spaceAfter=2, fontSize=8.7, leading=12.0),
        ),
        P(
            body_html,
            ParagraphStyle("cb", parent=S_BODY, spaceAfter=0, fontSize=8.4, leading=12.0),
        ),
    ]
    tbl = Table([[inner]], colWidths=[CONTENT_W])
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), bg),
                ("LINEBEFORE", (0, 0), (0, -1), 2.8, border),
                ("TOPPADDING", (0, 0), (-1, -1), 5.5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5.5),
                ("LEFTPADDING", (0, 0), (-1, -1), 9.5),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8.5),
            ]
        )
    )
    return KeepTogether([tbl, Spacer(1, 4.5)])


def code_block(lines: str, label: str | None = None) -> KeepTogether:
    escaped = (
        xml_escape(lines.strip("\n"))
        .replace(" ", "&nbsp;")
        .replace("\n", "<br/>")
    )
    rows = []
    if label:
        rows.append(
            [P(f'<font name="DVB" size="7.1" color="#5f6b73">{xml_escape(label)}</font>', ParagraphStyle("cl", parent=S_SMALL, spaceAfter=0))]
        )
    rows.append([P(escaped, S_CODE)])
    tbl = Table(rows, colWidths=[CONTENT_W])
    style = [
        ("BACKGROUND", (0, 0), (-1, -1), CODE_BG),
        ("BOX", (0, 0), (-1, -1), 0.5, CODE_BORDER),
        ("LEFTPADDING", (0, 0), (-1, -1), 7.5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7.5),
        ("TOPPADDING", (0, 0), (-1, -1), 4.5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
    ]
    if label:
        style.extend(
            [
                ("LINEBELOW", (0, 0), (-1, 0), 0.35, CODE_BORDER),
                ("TOPPADDING", (0, 0), (-1, 0), 3.0),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 3.0),
            ]
        )
    tbl.setStyle(TableStyle(style))
    return KeepTogether([tbl, Spacer(1, 4.5)])


def prompt_card(role_label: str, subtitle: str, prompt_text: str, accent=ACCENT, bg=TINT) -> KeepTogether:
    header_html = (
        f'<font name="DVB" size="8.2" color="#ffffff">{xml_escape(role_label)}</font>  '
        f'<font name="DV" size="7.6" color="#e6f2ec">{xml_escape(subtitle)}</font>'
    )
    escaped = xml_escape(prompt_text.strip()).replace("\n", "<br/>")
    tbl = Table(
        [
            [P(header_html, ParagraphStyle("ph", parent=S_SMALL, spaceAfter=0, leading=10.8))],
            [P(escaped, S_PROMPT)],
        ],
        colWidths=[CONTENT_W],
    )
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), accent),
                ("BACKGROUND", (0, 1), (-1, 1), bg),
                ("BOX", (0, 0), (-1, -1), 0.6, accent),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, 0), 4),
                ("BOTTOMPADDING", (0, 0), (-1, 0), 4),
                ("TOPPADDING", (0, 1), (-1, 1), 5.5),
                ("BOTTOMPADDING", (0, 1), (-1, 1), 5.5),
            ]
        )
    )
    return KeepTogether([tbl, Spacer(1, 5)])


def make_table(
    rows: list[list[str]],
    col_widths_mm: list[float],
    header: bool = True,
    mono_cols: set[int] | None = None,
    pad_v: float = 3.2,
    raw_html_cols: set[int] | None = None,
) -> Table:
    mono_cols = mono_cols or set()
    raw_html_cols = raw_html_cols or set()
    data = []
    for r_idx, row in enumerate(rows):
        styled_row = []
        for c_idx, val in enumerate(row):
            if not isinstance(val, str):
                styled_row.append(val)
            elif header and r_idx == 0:
                styled_row.append(P(xml_escape(val), S_CELL_B))
            elif c_idx in mono_cols:
                styled_row.append(P(xml_escape(val), S_CELL_M))
            elif c_idx in raw_html_cols:
                styled_row.append(P(val, S_CELL))
            else:
                styled_row.append(P(fmt_backticks(val).replace("\n", "<br/>"), S_CELL))
        data.append(styled_row)
    tbl = Table(data, colWidths=[w * mm for w in col_widths_mm], repeatRows=1 if header else 0)
    style = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, 0), 0.9, INK) if header else ("LINEBELOW", (0, 0), (-1, 0), 0, WHITE),
        ("LINEBELOW", (0, 1), (-1, -1), 0.3, RULE),
        ("TOPPADDING", (0, 0), (-1, -1), pad_v),
        ("BOTTOMPADDING", (0, 0), (-1, -1), pad_v),
        ("LEFTPADDING", (0, 0), (-1, -1), 4.2),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4.2),
    ]
    if header:
        style.append(("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#f2f5f6")))
    tbl.setStyle(TableStyle(style))
    return tbl


def section_header(step_label: str, title_text: str) -> KeepTogether:
    return KeepTogether(
        [
            P(step_label.upper(), S_EYEBROW),
            P(title_text, S_H1),
            HRFlowable(width="100%", thickness=0.7, color=RULE, spaceBefore=0, spaceAfter=6),
        ]
    )


# ---- Custom Vector Diagrams (ReportLab Drawing)
def draw_architecture_diagram() -> KeepTogether:
    """Diagram 1: How herdr-app, herdr-core (hc), and AGY sessions fit together."""
    w, h = CONTENT_W, 47 * mm
    d = Drawing(w, h)

    d.add(Rect(0, 0, w, h, rx=5, ry=5, fillColor=colors.HexColor("#f8fafb"), strokeColor=RULE, strokeWidth=0.7))

    # Left box: herdr-app
    lx, ly, lw, lh = 4.5 * mm, 4.5 * mm, 75.5 * mm, 38 * mm
    d.add(Rect(lx, ly, lw, lh, rx=4, ry=4, fillColor=WHITE, strokeColor=ACCENT, strokeWidth=1.1))
    d.add(Rect(lx, ly + lh - 7.4 * mm, lw, 7.4 * mm, rx=4, ry=4, fillColor=ACCENT, strokeColor=ACCENT, strokeWidth=0))
    d.add(Rect(lx, ly + lh - 7.4 * mm, lw, 3.6 * mm, fillColor=ACCENT, strokeColor=ACCENT, strokeWidth=0))
    d.add(String(lx + 3.8 * mm, ly + lh - 5.0 * mm, "herdr-app  (Desktop Window)", fontName="DVB", fontSize=8.0, fillColor=WHITE))

    d.add(String(lx + 3.8 * mm, ly + 25.0 * mm, "• Native GPU UI drawn from ~/.config/herdr-app", fontName="DV", fontSize=7.2, fillColor=INK))
    d.add(String(lx + 3.8 * mm, ly + 19.8 * mm, "• Spaces, Tabs, Split Panes, Files & Changes", fontName="DV", fontSize=7.2, fillColor=INK))
    d.add(String(lx + 3.8 * mm, ly + 14.6 * mm, "• Custom widgets (AGY Usage, PR/CI, Preview)", fontName="DV", fontSize=7.2, fillColor=INK))
    d.add(String(lx + 3.8 * mm, ly + 9.4 * mm, "• Live alerts when an agent is blocked / done", fontName="DV", fontSize=7.2, fillColor=INK))
    d.add(String(lx + 3.8 * mm, ly + 3.4 * mm, "Config edits hot-reload within 1 second", fontName="DVI", fontSize=7.0, fillColor=ACCENT_DARK))

    # Right box: herdr-core (hc)
    rx, ry, rw, rh = 96 * mm, 4.5 * mm, 75.5 * mm, 38 * mm
    d.add(Rect(rx, ry, rw, rh, rx=4, ry=4, fillColor=WHITE, strokeColor=INK, strokeWidth=1.1))
    d.add(Rect(rx, ry + rh - 7.4 * mm, rw, 7.4 * mm, rx=4, ry=4, fillColor=INK, strokeColor=INK, strokeWidth=0))
    d.add(Rect(rx, ry + rh - 7.4 * mm, rw, 3.6 * mm, fillColor=INK, strokeColor=INK, strokeWidth=0))
    d.add(String(rx + 3.8 * mm, ry + rh - 5.0 * mm, "herdr-core / hc  (Persistent Engine)", fontName="DVB", fontSize=8.0, fillColor=WHITE))

    pills = [
        ("t1 · Orchestrator", ACCENT),
        ("t2 · Implementer", BLUE_ACCENT),
        ("t3 · Reviewer", PURPLE_ACCENT),
    ]
    pw = 21.8 * mm
    for i, (label, col) in enumerate(pills):
        px = rx + 3.2 * mm + i * (pw + 1.8 * mm)
        py = ry + 17.6 * mm
        d.add(Rect(px, py, pw, 10.6 * mm, rx=3, ry=3, fillColor=colors.HexColor("#f4f6f7"), strokeColor=col, strokeWidth=0.9))
        d.add(String(px + pw / 2, py + 6.5 * mm, label.split(" · ")[0], fontName="DVMB", fontSize=7.1, fillColor=col, textAnchor="middle"))
        d.add(String(px + pw / 2, py + 2.2 * mm, label.split(" · ")[1], fontName="DV", fontSize=6.4, fillColor=INK, textAnchor="middle"))

    d.add(String(rx + 3.8 * mm, ry + 11.4 * mm, "• Owns live shells & AGY sessions (survives close)", fontName="DV", fontSize=7.1, fillColor=INK))
    d.add(String(rx + 3.8 * mm, ry + 6.4 * mm, "• Scriptable via hc ls / read / send / wait", fontName="DV", fontSize=7.1, fillColor=INK))
    d.add(String(rx + 3.8 * mm, ry + 2.0 * mm, "Agents report status via OSC 7501 automatically", fontName="DVI", fontSize=6.8, fillColor=MUTED))

    # Bidirectional arrows
    ax1, ax2, ay = lx + lw + 1.5 * mm, rx - 1.5 * mm, ly + lh / 2
    d.add(Line(ax1 + 1.5 * mm, ay + 2.0 * mm, ax2 - 2 * mm, ay + 2.0 * mm, strokeColor=ACCENT, strokeWidth=1.1))
    d.add(Polygon([ax2, ay + 2.0 * mm, ax2 - 2.8 * mm, ay + 3.4 * mm, ax2 - 2.8 * mm, ay + 0.6 * mm], fillColor=ACCENT, strokeColor=ACCENT))
    d.add(Line(ax1 + 2 * mm, ay - 2.0 * mm, ax2 - 1.5 * mm, ay - 2.0 * mm, strokeColor=MUTED, strokeWidth=1.1))
    d.add(Polygon([ax1, ay - 2.0 * mm, ax1 + 2.8 * mm, ay - 0.6 * mm, ax1 + 2.8 * mm, ay - 3.4 * mm], fillColor=MUTED, strokeColor=MUTED))
    d.add(String((ax1 + ax2) / 2, ay + 4.8 * mm, "commands", fontName="DV", fontSize=6.5, fillColor=ACCENT_DARK, textAnchor="middle"))
    d.add(String((ax1 + ax2) / 2, ay - 6.4 * mm, "live state", fontName="DV", fontSize=6.5, fillColor=MUTED, textAnchor="middle"))

    return KeepTogether([d, P("Figure 1 — Herdr separates the customizable GPU window (herdr-app) from the persistent terminal runtime (herdr-core / hc).", S_CAPTION)])


def draw_workspace_layout_diagram() -> KeepTogether:
    """Diagram 2: Visual mockup of the cloned 'agentic' Herdr layout (compact 63mm height)."""
    w, h = CONTENT_W, 63 * mm
    d = Drawing(w, h)

    d.add(Rect(0, 0, w, h, rx=5, ry=5, fillColor=DARK_UI, strokeColor=INK, strokeWidth=0.9))

    # macOS traffic lights
    for i, col in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
        d.add(Rect(4.2 * mm + i * 4.0 * mm, h - 5.6 * mm, 2.4 * mm, 2.4 * mm, rx=1.2 * mm, ry=1.2 * mm, fillColor=colors.HexColor(col), strokeWidth=0))

    # Top tab bar
    tab_x = 39 * mm
    d.add(Rect(tab_x, h - 8.2 * mm, w - tab_x - 2 * mm, 6.4 * mm, rx=2.2, ry=2.2, fillColor=DARK_PANEL, strokeColor=DARK_BORDER, strokeWidth=0.5))
    d.add(Rect(tab_x + 1.8 * mm, h - 7.3 * mm, 41 * mm, 4.7 * mm, rx=1.8, ry=1.8, fillColor=ACCENT, strokeWidth=0))
    d.add(String(tab_x + 4.0 * mm, h - 5.8 * mm, "1 · feat/watershed-v1", fontName="DVB", fontSize=6.5, fillColor=WHITE))
    d.add(String(tab_x + 46 * mm, h - 5.8 * mm, "+ AGY", fontName="DV", fontSize=6.4, fillColor=colors.HexColor("#b8c5cf")))

    d.add(Rect(w - 31 * mm, h - 7.2 * mm, 12.5 * mm, 4.3 * mm, rx=1.6, ry=1.6, fillColor=colors.HexColor("#31424f"), strokeWidth=0))
    d.add(String(w - 24.75 * mm, h - 5.8 * mm, "Files", fontName="DVB", fontSize=6.0, fillColor=WHITE, textAnchor="middle"))
    d.add(Rect(w - 17.5 * mm, h - 7.2 * mm, 14.5 * mm, 4.3 * mm, rx=1.6, ry=1.6, fillColor=ACCENT_DARK, strokeWidth=0))
    d.add(String(w - 10.25 * mm, h - 5.8 * mm, "Changes", fontName="DVB", fontSize=6.0, fillColor=WHITE, textAnchor="middle"))

    # Left sidebar
    sx, sw = 2.4 * mm, 34.8 * mm
    d.add(Rect(sx, 27.6 * mm, sw, h - 36.8 * mm, rx=2.2, ry=2.2, fillColor=DARK_PANEL, strokeColor=DARK_BORDER, strokeWidth=0.5))
    d.add(String(sx + 2.2 * mm, h - 12.5 * mm, "SPACES (built-in)", fontName="DVB", fontSize=5.8, fillColor=colors.HexColor("#9fb0bd")))
    d.add(String(sx + 2.6 * mm, h - 16.4 * mm, "● lidar-clustering", fontName="DVB", fontSize=6.3, fillColor=colors.HexColor("#68d391")))
    d.add(String(sx + 2.2 * mm, h - 21.4 * mm, "AGENTS (built-in)", fontName="DVB", fontSize=5.8, fillColor=colors.HexColor("#9fb0bd")))
    d.add(String(sx + 2.6 * mm, h - 25.3 * mm, "● orchestrator  idle", fontName="DVM", fontSize=5.6, fillColor=colors.HexColor("#cbd5e0")))
    d.add(String(sx + 2.6 * mm, h - 29.0 * mm, "● implementer  work", fontName="DVM", fontSize=5.6, fillColor=colors.HexColor("#63b3ed")))
    d.add(String(sx + 2.6 * mm, h - 32.7 * mm, "● reviewer     done", fontName="DVM", fontSize=5.6, fillColor=colors.HexColor("#b794f4")))

    # Custom Widget 1: AGY Usage
    d.add(Rect(sx, 15.0 * mm, sw, 11.4 * mm, rx=2.2, ry=2.2, fillColor=colors.HexColor("#1d332a"), strokeColor=ACCENT, strokeWidth=0.7))
    d.add(String(sx + 2.2 * mm, 23.4 * mm, "AGY USAGE  (mod)", fontName="DVB", fontSize=5.7, fillColor=colors.HexColor("#9ae6b4")))
    d.add(Rect(sx + 2.2 * mm, 19.7 * mm, sw - 4.4 * mm, 2.0 * mm, rx=0.9, ry=0.9, fillColor=DARK_UI, strokeWidth=0))
    d.add(Rect(sx + 2.2 * mm, 19.7 * mm, (sw - 4.4 * mm) * 0.72, 2.0 * mm, rx=0.9, ry=0.9, fillColor=ACCENT, strokeWidth=0))
    d.add(String(sx + 2.2 * mm, 16.4 * mm, "5h: 72% left · Wk: 84%", fontName="DVM", fontSize=5.4, fillColor=WHITE))

    # Custom Widget 2: PR & CI Status
    d.add(Rect(sx, 2.6 * mm, sw, 11.2 * mm, rx=2.2, ry=2.2, fillColor=colors.HexColor("#1f2e3d"), strokeColor=BLUE_ACCENT, strokeWidth=0.7))
    d.add(String(sx + 2.2 * mm, 10.9 * mm, "PR & CI  (mod)", fontName="DVB", fontSize=5.7, fillColor=colors.HexColor("#90cdf4")))
    d.add(String(sx + 2.2 * mm, 7.2 * mm, "#14 watershed-v1", fontName="DVB", fontSize=5.9, fillColor=WHITE))
    d.add(String(sx + 2.2 * mm, 3.9 * mm, "✓ tests.yml · Review", fontName="DVM", fontSize=5.4, fillColor=colors.HexColor("#68d391")))

    # Main triple-pane workspace + right Files/Changes panel
    main_x = 39 * mm
    panel_w = 27.5 * mm
    main_w = w - main_x - panel_w - 4.2 * mm
    pane_gap = 1.8 * mm
    pw = (main_w - 2 * pane_gap) / 3.0
    py, ph = 2.6 * mm, h - 12.2 * mm

    pane_specs = [
        ("1 · orchestrator", "branch · plan · PR", ACCENT, ["$ agy", "> Create branch", "  feat/watershed-v1", "> Plan spec & criteria", "> Hand off to impl.", "> gh pr create"]),
        ("2 · implementer", "code · pytest · bench", BLUE_ACCENT, ["$ agy", "> Edit submissions/", "  watershed-v1/run.py", "> pytest  (12 passed)", "> starter.benchmark", "> review_sheet.png ↗"]),
        ("3 · reviewer", "diff · rules · verdict", PURPLE_ACCENT, ["$ agy  (fresh ctx)", "> git diff main..HEAD", "> Check NoData -9999", "> Check determinism", "> Verdict: APPROVE"]),
    ]

    for idx, (ptitle, psub, pcol, plines) in enumerate(pane_specs):
        px = main_x + idx * (pw + pane_gap)
        d.add(Rect(px, py, pw, ph, rx=2.2, ry=2.2, fillColor=colors.HexColor("#161d23"), strokeColor=pcol, strokeWidth=0.9))
        d.add(Rect(px, py + ph - 7.6 * mm, pw, 7.6 * mm, rx=2.2, ry=2.2, fillColor=pcol, strokeWidth=0))
        d.add(Rect(px, py + ph - 7.6 * mm, pw, 3.6 * mm, fillColor=pcol, strokeWidth=0))
        d.add(String(px + 2.0 * mm, py + ph - 3.8 * mm, ptitle, fontName="DVB", fontSize=6.3, fillColor=WHITE))
        d.add(String(px + 2.0 * mm, py + ph - 6.6 * mm, psub, fontName="DV", fontSize=5.3, fillColor=colors.HexColor("#eef5f1")))
        for li, ln in enumerate(plines):
            d.add(String(px + 2.0 * mm, py + ph - 12.5 * mm - li * 5.2 * mm, ln, fontName="DVM", fontSize=5.4, fillColor=colors.HexColor("#d8e1e8")))

    # Right toggleable panel
    rpx = w - panel_w - 2.0 * mm
    d.add(Rect(rpx, py, panel_w, ph, rx=2.2, ry=2.2, fillColor=DARK_PANEL, strokeColor=DARK_BORDER, strokeWidth=0.7))
    d.add(String(rpx + 2.0 * mm, py + ph - 4.6 * mm, "FILES / CHANGES", fontName="DVB", fontSize=5.7, fillColor=colors.HexColor("#9ae6b4")))
    d.add(String(rpx + 2.0 * mm, py + ph - 8.0 * mm, "(built-in panel)", fontName="DVI", fontSize=5.3, fillColor=colors.HexColor("#9fb0bd")))
    flines = [
        "M submissions/",
        "  + watershed-v1/",
        "    run.py",
        "    README.md",
        "    runtime.json",
        "───────────",
        "⌘-click any",
        "review_sheet.png",
        "to preview inside",
        "Herdr (mod)",
    ]
    for li, ln in enumerate(flines):
        col = colors.HexColor("#90cdf4") if li >= 6 else colors.HexColor("#d8e1e8")
        d.add(String(rpx + 2.0 * mm, py + ph - 12.8 * mm - li * 3.8 * mm, ln, fontName="DVM", fontSize=5.2, fillColor=col))

    return KeepTogether([d, P("Figure 2 — Your cloned 'agentic' Herdr layout: built-in sidebars + 2 custom widgets on the left, triple-pane PR workspace in the center, and toggleable Files/Changes on the right.", S_CAPTION)])


def draw_pr_loop_diagram() -> KeepTogether:
    """Diagram 3: PR-first triple-pane lifecycle flow."""
    w, h = CONTENT_W, 33 * mm
    d = Drawing(w, h)
    d.add(Rect(0, 0, w, h, rx=4, ry=4, fillColor=colors.HexColor("#f8fafb"), strokeColor=RULE, strokeWidth=0.6))

    steps = [
        ("1. Plan & Branch", "Orchestrator", "git checkout -b\nscope + criteria", ACCENT),
        ("2. Build & Test", "Implementer", "code + pytest\nstarter.benchmark", BLUE_ACCENT),
        ("3. Audit & Verify", "Reviewer", "git diff main..HEAD\nrules + review_sheet", PURPLE_ACCENT),
        ("4. Open PR & CI", "Orchestrator", "gh pr create\ntests.yml green", ACCENT_DARK),
    ]
    bw = 38.8 * mm
    bh = 19.5 * mm
    gap = 4.2 * mm
    start_x = 4.1 * mm
    by = 10.2 * mm

    for i, (stitle, role, desc, col) in enumerate(steps):
        bx = start_x + i * (bw + gap)
        d.add(Rect(bx, by, bw, bh, rx=3, ry=3, fillColor=WHITE, strokeColor=col, strokeWidth=1.0))
        d.add(Rect(bx, by + bh - 6.0 * mm, bw, 6.0 * mm, rx=3, ry=3, fillColor=col, strokeWidth=0))
        d.add(Rect(bx, by + bh - 6.0 * mm, bw, 3 * mm, fillColor=col, strokeWidth=0))
        d.add(String(bx + bw / 2, by + bh - 4.3 * mm, stitle, fontName="DVB", fontSize=6.9, fillColor=WHITE, textAnchor="middle"))
        d.add(String(bx + bw / 2, by + 9.4 * mm, role, fontName="DVB", fontSize=6.7, fillColor=col, textAnchor="middle"))
        for li, line in enumerate(desc.split("\n")):
            d.add(String(bx + bw / 2, by + 5.4 * mm - li * 3.5 * mm, line, fontName="DVM", fontSize=5.9, fillColor=INK, textAnchor="middle"))
        if i < len(steps) - 1:
            ax1 = bx + bw + 0.5 * mm
            ax2 = bx + bw + gap - 0.5 * mm
            ay = by + bh / 2
            d.add(Line(ax1, ay, ax2 - 1.5 * mm, ay, strokeColor=MUTED, strokeWidth=1.0))
            d.add(Polygon([ax2, ay, ax2 - 2.3 * mm, ay + 1.3 * mm, ax2 - 2.3 * mm, ay - 1.3 * mm], fillColor=MUTED, strokeColor=MUTED))

    # Feedback arrow from Reviewer back to Implementer
    x_rev = start_x + 2 * (bw + gap) + bw / 2
    x_imp = start_x + 1 * (bw + gap) + bw / 2
    y_bot = 4.4 * mm
    d.add(Line(x_rev, by, x_rev, y_bot, strokeColor=WARN_BORDER, strokeWidth=0.9))
    d.add(Line(x_rev, y_bot, x_imp, y_bot, strokeColor=WARN_BORDER, strokeWidth=0.9))
    d.add(Line(x_imp, y_bot, x_imp, by - 1.5 * mm, strokeColor=WARN_BORDER, strokeWidth=0.9))
    d.add(Polygon([x_imp, by, x_imp - 1.5 * mm, by - 2.3 * mm, x_imp + 1.5 * mm, by - 2.3 * mm], fillColor=WARN_BORDER, strokeColor=WARN_BORDER))
    d.add(String((x_rev + x_imp) / 2, 1.8 * mm, "Changes Requested → fix & re-test before PR", fontName="DVI", fontSize=6.5, fillColor=WARN_BORDER, textAnchor="middle"))

    return KeepTogether([d, P("Figure 3 — Every feature or fix travels through a clean branch, independent review, and automated CI before touching main.", S_CAPTION)])


# ---- Page Header / Footer Chrome
def draw_page_chrome(canvas, doc):
    canvas.saveState()
    page_num = doc.page
    w, h = A4
    if page_num > 1:
        canvas.setFont("DV", 7.3)
        canvas.setFillColor(MUTED)
        canvas.drawString(17 * mm, h - 11.5 * mm, "Agentic Programming with Herdr & Antigravity (AGY)  ·  lidar-clustering")
        canvas.drawRightString(w - 17 * mm, h - 11.5 * mm, "Diffusion Dynamics")
        canvas.setStrokeColor(RULE)
        canvas.setLineWidth(0.45)
        canvas.line(17 * mm, h - 13.6 * mm, w - 17 * mm, h - 13.6 * mm)
    canvas.setStrokeColor(RULE)
    canvas.setLineWidth(0.45)
    canvas.line(17 * mm, 13.8 * mm, w - 17 * mm, 13.8 * mm)
    canvas.setFont("DV", 7.3)
    canvas.setFillColor(MUTED)
    canvas.drawString(17 * mm, 9.8 * mm, f"Beginner's Field Guide (macOS + AGY)  ·  {TODAY}")
    canvas.drawRightString(w - 17 * mm, 9.8 * mm, f"Page {page_num} of 10")
    canvas.restoreState()


def build_story() -> list:
    story: list = []

    # =========================================================================
    # PAGE 1 — COVER & MENTAL MODEL
    # =========================================================================
    if LOGO_PATH.exists():
        with PILImage.open(LOGO_PATH) as im:
            lw, lh = im.size
        logo_w = 14 * mm
        logo_img = Image(str(LOGO_PATH), width=logo_w, height=logo_w * lh / lw)
        title_block = [
            P("BEGINNER'S FIELD GUIDE  ·  MACOS + ANTIGRAVITY (AGY)", S_EYEBROW),
            P("Agentic Programming with Herdr", S_TITLE),
        ]
        hdr = Table([[logo_img, title_block]], colWidths=[18 * mm, CONTENT_W - 18 * mm])
        hdr.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                ]
            )
        )
        story.append(hdr)
    else:
        story.append(P("BEGINNER'S FIELD GUIDE  ·  MACOS + ANTIGRAVITY (AGY)", S_EYEBROW))
        story.append(P("Agentic Programming with Herdr", S_TITLE))

    story.append(
        P(
            "A step-by-step handbook for working on <b>lidar-clustering</b> using <b>herdr-app</b>, "
            "<b>Antigravity CLI (agy)</b>, custom workspace widgets, and a disciplined <b>triple-pane Pull Request workflow</b>.",
            S_SUBTITLE,
        )
    )

    story.append(
        callout_box(
            "What you will set up and master in this guide",
            "1. Install <b>Herdr</b>, <b>Antigravity CLI (agy)</b>, and <b>GitHub CLI (gh)</b> on macOS and open <b>lidar-clustering</b> as a Space.<br/>"
            "2. Enable Herdr's built-in <b>Files</b> &amp; <b>Changes</b> panels and ask AGY to build <b>4 baseline widgets</b>: "
            "AGY Vendor Usage, GitHub PR &amp; CI Status, a ⌘-click Review Sheet Image Previewer, and a one-key Triple-Pane Launcher.<br/>"
            "3. Run <b>one task at a time</b> in a single tab split into three focused roles — <b>Orchestrator</b>, <b>Implementer</b>, and "
            "<b>Reviewer</b> — so every update lands cleanly through a verified Pull Request.",
        )
    )

    story.append(P("Why Herdr + Three Roles Beats a Single Agent Chat", S_H2))
    story.append(
        P(
            "When a single coding agent plans, writes code, and reviews its own work inside one long conversation, its context fills up "
            "with noise and it develops tunnel vision — approving its own shortcuts and subtle bugs. "
            "<b>Agentic Programming</b> fixes this by splitting the work the same way strong engineering teams do:"
        )
    )
    story.append(
        bullets(
            [
                "<b>One task, one branch, one Pull Request:</b> Never commit directly to " + code_inline("main") + ". Every baseline method, bug fix, or notebook graduation travels through a feature branch and a reviewed PR.",
                "<b>Clear separation of duties:</b> An <b>Orchestrator</b> scopes the work and owns Git/PR hygiene; an <b>Implementer</b> writes code and runs tests/benchmarks; an independent <b>Reviewer</b> audits the diff from a fresh context.",
                "<b>Persistent, observable workspace:</b> Herdr runs every agent inside <b>herdr-core (hc)</b> so sessions survive app restarts, reports live status (<i>working</i>, <i>blocked</i>, <i>done</i>, <i>idle</i>) with audio/toast alerts, and lets you customize the entire window with plain files.",
            ]
        )
    )

    story.append(draw_architecture_diagram())

    story.append(
        KeepTogether(
            [
                P("Core Herdr Vocabulary (30-Second Glossary)", S_H2),
                make_table(
                    [
                        ["Term", "What it means in Herdr"],
                        ["Space", "A project workspace (e.g., `lidar-clustering`). Follows its terminal's folder and shows its Git branch."],
                        ["Tab", "One piece of work inside a Space — in our workflow, one Tab = one task / Pull Request."],
                        ["Pane", "A split inside a Tab. Holds either a live terminal (running `agy` or a shell) or a visual mod panel."],
                        ["Layout", "A JSON file in `~/.config/herdr-app/layouts/` defining the whole window. Shipped layouts are read-only; clone first."],
                        ["Mod (Widget)", "A small JavaScript UI panel in `~/.config/herdr-app/mods/<name>/` that hot-reloads live inside Herdr."],
                    ],
                    [28, 148],
                    pad_v=2.6,
                ),
            ]
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 2 — STEP 1: INSTALLATION & MACOS SETUP
    # =========================================================================
    story.append(section_header("Step 1 · Environment Setup", "Install Herdr, Antigravity (AGY) & Repo Tools on macOS"))
    story.append(
        P(
            "Everything below runs natively on Apple Silicon macOS (macOS releases of Herdr require Apple Silicon). "
            "Open macOS Terminal once to install these tools; after Step 1.4, you will do all daily work inside Herdr."
        )
    )

    story.append(P("1.1 Install Herdr (herdr-app + herdr-core)", S_H2))
    story.append(
        code_block(
            """curl -fsSL https://releases.herdr.dev/app/install.sh | sh""",
            label="TERMINAL · INSTALL HERDR DESKTOP APP & HERDR-CORE (HC)",
        )
    )
    story.append(
        P(
            "This installs the <b>Herdr</b> desktop app and sets up <b>herdr-core (hc)</b> automatically. "
            "On its first launch from Applications, Herdr creates the CLI symlink at "
            + code_inline("~/.local/bin/herdr-app") + "."
        )
    )

    story.append(P("1.2 Install Antigravity CLI (agy) & Sign In", S_H2))
    story.append(
        code_block(
            """curl -fsSL https://antigravity.google/cli/install.sh | bash
echo 'export PATH="$HOME/.local/bin:$PATH"' >> ~/.zshrc && source ~/.zshrc
agy --version""",
            label="TERMINAL · INSTALL & VERIFY AGY",
        )
    )
    story.append(
        P(
            "Run " + code_inline("agy") + " once and finish browser sign-in. Confirm quota reporting works with "
            + code_inline("agy usage") + " (our Usage widget queries " + code_inline("agy usage --output-format json") + ")."
        )
    )

    story.append(P("1.3 Install GitHub CLI (gh) for Pull Requests", S_H2))
    story.append(
        code_block(
            """brew install gh && gh auth login   # GitHub.com -> HTTPS -> Login with a web browser""",
            label="TERMINAL · GITHUB CLI FOR PRs & CI WIDGET",
        )
    )

    story.append(P("1.4 Clone lidar-clustering & Verify the Python Environment", S_H2))
    story.append(
        code_block(
            """git clone https://github.com/Diffusion-Dynamics/lidar-clustering.git && cd lidar-clustering
# Download lidar-clustering-data-v1.zip from GitHub Releases and unzip here, then:
shasum -a 256 -c SHA256SUMS
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[notebooks,dev]" && pytest""",
            label="TERMINAL · REPOSITORY SETUP",
        )
    )

    story.append(P("1.5 First-Launch Polish Inside Herdr", S_H2))
    story.append(
        numbered_steps(
            [
                "<b>Launch Herdr</b> and open a Space in your " + code_inline("lidar-clustering") + " folder (click <b>+ New Space</b> or press " + key_pill("⌘N") + ").",
                "<b>Tune two settings (" + key_pill("⌘,") + "):</b> Under <b>Alerts</b>, keep sounds enabled so Herdr chimes when an agent finishes or needs you. Under <b>Look</b>, set <b>Pane gaps</b> to <b>8</b> so split panes stand apart cleanly.",
                "<b>Register AGY in Herdr's + menu (optional):</b> Save " + code_inline("~/.config/herdr-app/programs.json") + " below so Antigravity appears as a one-click agent whenever you open a new tab:",
            ]
        )
    )
    story.append(
        code_block(
            """{ "programs": {
    "agy": { "name": "Antigravity", "tile": "#2f7d5b", "color": "#ffffff", "run": ["agy"] }
} }""",
            label="~/.config/herdr-app/programs.json · ONE-CLICK AGY IN HERDR'S + MENU",
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 3 — STEP 2: BUILT-IN PANELS & CLONING YOUR LAYOUT
    # =========================================================================
    story.append(section_header("Step 2 · Workspace Foundation", "Built-in Panels & Cloning Your Layout Safely"))
    story.append(
        P(
            "Herdr's entire interface lives as plain files inside " + code_inline("~/.config/herdr-app/") + ". "
            "Whenever a file there changes, the window redraws within a second. Before building custom widgets, "
            "turn on the panels Herdr <b>already ships</b> and clone the default layout so your edits stay safe."
        )
    )

    story.append(P("2.1 Use Herdr's Built-in File Explorer & Git Changes First", S_H2))
    story.append(
        bullets(
            [
                "<b>Files panel (top-right toggle):</b> A live, collapsible file tree for your active Space. Click any file in " + code_inline("starter/") + " or " + code_inline("submissions/") + " to inspect it, or drag a file straight into a terminal pane to paste its path.",
                "<b>Changes panel (next to Files):</b> Shows every modified, added, and untracked file on your branch with syntax-highlighted diffs. Herdr remembers your preferred side panel per Space.",
                "<b>Spaces &amp; Agents sidebar (left, toggle with " + key_pill("⌘B") + "):</b> Groups your Spaces and lists every running AGY session with live color indicators (<i>working</i>, <i>blocked</i>, <i>done</i>, <i>idle</i>).",
            ]
        )
    )

    story.append(
        callout_box(
            "Golden Rule: Never Edit Shipped Layouts or Mods Directly",
            "Herdr's built-in layouts (" + code_inline("main") + ", " + code_inline("terminals") + ", " + code_inline("win98") + ") "
            "and shipped mods are read-only — Herdr overwrites them on every restart. Always <b>clone</b> " + code_inline("main") + " first "
            "so your custom widgets live in your own personal layout that Herdr never touches.",
            bg=WARN_BG,
            border=WARN_BORDER,
            title_color=colors.HexColor("#9c5210"),
        )
    )

    story.append(P("2.2 Clone the Default Layout into 'agentic'", S_H2))
    story.append(
        P(
            "Run this once in a Herdr terminal (or press " + key_pill("⌘⇧P") + " → <b>Duplicate layout</b>). "
            "Herdr copies " + code_inline("main") + " to " + code_inline("~/.config/herdr-app/layouts/agentic.json") + " and switches to it immediately:"
        )
    )
    story.append(
        code_block(
            """herdr-app do layout.clone '{"name":"main","as":"agentic"}'""",
            label="TERMINAL · CREATE YOUR PERSONAL EDITABLE LAYOUT",
        )
    )

    story.append(draw_workspace_layout_diagram())

    story.append(
        callout_box(
            "Safety Nets You Can Always Rely On",
            "• <b>Broken edits never lock you out:</b> If a JSON or mod file has an error, Herdr keeps the last good version running and writes why to "
            + code_inline("layout.error") + " or " + code_inline("keys.error") + " (also shown by " + code_inline("herdr-app status") + ").<br/>"
            "• <b>Pre-flight mod checker:</b> Always validate any mod with " + code_inline("herdr-app check ~/.config/herdr-app/mods/<name>") + ".<br/>"
            "• <b>Unbindable Escape Hatch:</b> Pressing " + key_pill("⌃⌥⇧Esc") + " always resets the active layout and keys back to factory <b>main</b>.",
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 4 — STEP 3 (PART 1): BASELINE WIDGETS 1 & 2
    # =========================================================================
    story.append(section_header("Step 3 · Baseline Widgets (Part 1)", "Ask AGY to Build Your Usage & PR Status Widgets"))
    story.append(
        P(
            "Here is Herdr's signature superpower: <b>you don't need to learn GPUI or hand-code widgets.</b> "
            "Herdr maintains an up-to-date manual at " + code_inline("~/.config/herdr-app/AGENTS.md") + " plus exact TypeScript "
            "definitions (" + code_inline("gpui-kit.d.ts") + ", " + code_inline("herdr.d.ts") + "). "
            "Open an " + code_inline("agy") + " session in Herdr and paste the prompts below one at a time. "
            "AGY will write each mod, wire it into your cloned " + code_inline("agentic") + " layout, verify it with "
            + code_inline("herdr-app check") + ", and inspect it with " + code_inline("herdr-app shot") + "."
        )
    )

    story.append(P("Widget 1 · AGY Vendor Usage & Quota Meter", S_H2))
    story.append(
        P(
            "<b>Why you want it:</b> Running three AGY panes simultaneously consumes model quota faster than a single chat. "
            "A compact sidebar meter lets you spot rolling 5-hour or weekly limits early and switch models with " + code_inline("/model") + " before hitting a wall."
        )
    )
    story.append(
        prompt_card(
            "COPY-PASTE PROMPT FOR AGY",
            "Widget 1 — mods/agy-usage/",
            "Read ~/.config/herdr-app/AGENTS.md, gpui-kit.d.ts, and herdr.d.ts.\n"
            "Build a Herdr mod at ~/.config/herdr-app/mods/agy-usage/ that displays my Antigravity (AGY) usage quota in the sidebar of my personal layout (~/.config/herdr-app/layouts/agentic.json), right above sidebar-footer (height ~84px).\n"
            "Requirements:\n"
            "- Poll `exec(\"agy\", [\"usage\", \"--output-format\", \"json\"])` once on init and every 60 seconds; pause polling when `window()?.visible` is false, and guard `if (checking()) return;` in init.\n"
            "- Show compact remaining-quota progress bars for the active model groups (plus a manual click-to-refresh icon and a clean fallback message if the command fails).\n"
            "- Follow `theme()` colors so it works in both light and dark themes.\n"
            "- Run `herdr-app check ~/.config/herdr-app/mods/agy-usage` and verify `herdr-app status` shows zero errors.",
            accent=ACCENT,
            bg=TINT,
        )
    )

    story.append(P("Widget 2 · GitHub PR & CI Status Panel", S_H2))
    story.append(
        P(
            "<b>Why you want it:</b> Since every feature in <b>lidar-clustering</b> is a Pull Request, this widget watches your active "
            "Space's branch via " + code_inline("gh") + " so you can see PR review status and GitHub Actions (" + code_inline("tests.yml") + ") pass/fail live without leaving Herdr."
        )
    )
    story.append(
        prompt_card(
            "COPY-PASTE PROMPT FOR AGY",
            "Widget 2 — mods/pr-status/",
            "Read ~/.config/herdr-app/AGENTS.md, gpui-kit.d.ts, and herdr.d.ts.\n"
            "Build a Herdr mod at ~/.config/herdr-app/mods/pr-status/ and dock it in ~/.config/herdr-app/layouts/agentic.json inside the left sidebar just below agy-usage (height ~115px).\n"
            "Requirements:\n"
            "- Read the active Space's folder (`spaces().find(s => s.active)?.folder`) and branch.\n"
            "- Every 45 seconds (and on branch change or manual click), run `exec(\"gh\", [\"pr\", \"list\", \"--limit\", \"5\", \"--json\", \"number,title,headRefName,state,reviewDecision,statusCheckRollup,url\"], { cwd })`.\n"
            "- Highlight the PR matching the active branch at the top with a status dot (green = CI passing, amber = pending, red = failing) and its review state; list other open PRs underneath.\n"
            "- Clicking a PR row opens its URL in macOS via `exec(\"open\", [pr.url])`. Guard `if (checking()) return;` and pause when `window()?.visible` is false.\n"
            "- Verify with `herdr-app check ~/.config/herdr-app/mods/pr-status` and `herdr-app status`.",
            accent=BLUE_ACCENT,
            bg=BLUE_TINT,
        )
    )

    story.append(
        callout_box(
            "Tip: Keep Personal Setup Notes in AGENTS.local.md",
            "Herdr overwrites " + code_inline("AGENTS.md") + " on every update, but it <b>never</b> touches "
            + code_inline("~/.config/herdr-app/AGENTS.local.md") + ". Ask AGY to record your cloned layout name ("
            + code_inline("agentic") + ") and your widgets there so every future AGY session knows your setup immediately.",
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 5 — STEP 3 (PART 2): BASELINE WIDGETS 3 & 4
    # =========================================================================
    story.append(section_header("Step 3 · Baseline Widgets (Part 2)", "Review Sheet Previewer & One-Key Triple-Pane Launcher"))
    story.append(
        P(
            "The next two widgets are tailored directly to <b>lidar-clustering</b> and our PR workflow: one lets you inspect "
            "segmentation outputs (" + code_inline("review_sheet.png") + ") with a single ⌘-click inside Herdr, and the other "
            "spawns your 3-pane PR session in one command."
        )
    )

    story.append(P("Widget 3 · ⌘-Click Image & Review Sheet Previewer", S_H2))
    story.append(
        P(
            "<b>Why you want it:</b> Until Phase 1 ground-truth polygons are complete, qualitative review of "
            + code_inline("outputs/<method>/review_sheet.png") + " across the three landscape windows (<i>village</i>, "
            "<i>open olive grove</i>, <i>dense canopy</i>) is essential. Herdr's " + code_inline("link_handlers") + " feature lets a mod "
            "intercept <b>⌘-clicks</b> on " + code_inline(".png") + " / " + code_inline(".jpg") + " paths printed by "
            + code_inline("starter.benchmark") + " and open the image inside a draggable Herdr window."
        )
    )
    story.append(
        prompt_card(
            "COPY-PASTE PROMPT FOR AGY",
            "Widget 3 — mods/image-preview/ (link.js + main.js)",
            "Read ~/.config/herdr-app/AGENTS.md (especially 'Terminal link handlers' and 'Windows').\n"
            "Build a Herdr mod at ~/.config/herdr-app/mods/image-preview/ with both `link.js` and `main.js`:\n"
            "- In `mod.json`: set `\"place\": \"none\"` and `\"link_handlers\": [{ \"kind\": \"file\", \"pattern\": \"(?i)\\\\.(png|jpe?g)$\" }]`.\n"
            "- Register `\"link_handlers\": [\"image-preview\"]` on the root of ~/.config/herdr-app/layouts/agentic.json.\n"
            "- In `link.js`: export `handleLink({ link })`. If `link.path` exists, open a draggable Herdr window via `openOverlay({ mod: \"image-preview\", kind: \"window\", key: \"image-preview\", width: 920, height: 640, props: { path: link.path } })` and return `\"handled\"` (else `\"pass\"`).\n"
            "- In `main.js`: display the filename header, a Close button, a button to open in macOS Preview (`exec(\"open\", [path])`), and the image scaled cleanly inside the window using `theme()` colors.\n"
            "- Verify with `herdr-app check ~/.config/herdr-app/mods/image-preview`.",
            accent=PURPLE_ACCENT,
            bg=PURPLE_TINT,
        )
    )

    story.append(P("Widget 4 · One-Command Triple-Pane PR Launcher", S_H2))
    story.append(
        P(
            "<b>Why you want it:</b> Every time you start a new task, you want one clean Tab with three named AGY panes "
            "(<b>orchestrator</b>, <b>implementer</b>, <b>reviewer</b>). A tiny palette-registered mod sets up all three in two seconds."
        )
    )
    story.append(
        prompt_card(
            "COPY-PASTE PROMPT FOR AGY",
            "Widget 4 — mods/pr-trio/ (Command Palette Launcher)",
            "Read ~/.config/herdr-app/AGENTS.md (especially 'Commands' and 'palette' in mod.json).\n"
            "Build a tiny launcher mod at ~/.config/herdr-app/mods/pr-trio/:\n"
            "- In `mod.json`: set `\"place\": \"none\"` and register a palette entry `{ \"title\": \"Start Triple-Pane PR Session\", \"command\": \"mod.open\", \"args\": { \"name\": \"pr-trio\" }, \"words\": \"trio orchestrator implementer reviewer pr\" }`.\n"
            "- When opened as a small dialog, ask for a short task/tab name (e.g., `watershed-v1`) and a Launch button.\n"
            "- On Launch: close the overlay, run `tab.new` with `argv: [\"agy\"]` and that tab name, rename the first pane to `orchestrator`, split right twice with `argv: [\"agy\"]`, rename those panes to `implementer` and `reviewer`, and focus the `orchestrator` pane.\n"
            "- Verify with `herdr-app check ~/.config/herdr-app/mods/pr-trio`.",
            accent=ACCENT_DARK,
            bg=TINT,
        )
    )

    story.append(P("3.5 Quick Verification After Adding Widgets", S_H2))
    story.append(
        code_block(
            """herdr-app status                  # Confirm layout=agentic and zero errors
herdr-app shot /tmp/workspace.png # Optional: capture your window to inspect spacing""",
            label="TERMINAL · VERIFY YOUR WORKSPACE",
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 6 — STEP 4 (PART 1): THE TRIPLE-PANE PR PATTERN
    # =========================================================================
    story.append(section_header("Step 4 · The PR Workflow", "The Triple-Pane PR Development Pattern"))
    story.append(
        P(
            "Now that your workspace is ready, here is the daily engineering rhythm. "
            "You work on <b>one task at a time</b> inside a single Herdr tab split into three vertical panes. "
            "Every change — no matter how small — goes through a feature branch and a Pull Request."
        )
    )

    story.append(draw_pr_loop_diagram())

    story.append(P("4.1 The Three Panes & Their Responsibilities", S_H2))
    story.append(
        make_table(
            [
                ["Pane", "Role", "Model Tip (/model)", "Owns", "Never Does"],
                [
                    "Left",
                    "Orchestrator",
                    "High-reasoning model",
                    "Clarifies goal, creates git branch, writes spec & acceptance criteria, coordinates handoffs, creates PR.",
                    "Does not edit source code directly during implementation.",
                ],
                [
                    "Center",
                    "Implementer",
                    "Fast, strong coding model",
                    "Implements changes on the branch, runs `pytest` & `starter.benchmark`, fixes review findings.",
                    "Never commits to `main`, never merges PRs, never skips tests.",
                ],
                [
                    "Right",
                    "Reviewer",
                    "Fresh session / second model",
                    "Reads `git diff main...HEAD`, checks `lidar-clustering` rules, inspects metrics, outputs APPROVE or CHANGES REQUESTED.",
                    "Does not rewrite the feature itself; reports concrete `file:line` issues.",
                ],
            ],
            [14, 24, 29, 59, 50],
        )
    )

    story.append(P("4.2 Setting Up & Navigating the Triple Pane Comfortably", S_H2))
    story.append(
        bullets(
            [
                "<b>Fast start:</b> Press " + key_pill("⌘⇧P") + " → <b>Start Triple-Pane PR Session</b> (Widget 4). Or do it manually: " + key_pill("⌘T") + " (new tab) → " + key_pill("⌘D") + " → " + key_pill("⌘D") + " (two vertical splits) and start " + code_inline("agy") + " in each pane.",
                "<b>Laptop ergonomics (critical tip!):</b> Three panes side-by-side can feel narrow on a 13–14\" screen. Press " + key_pill("⌘⇧↩") + " (<b>Pane Zoom</b>) anytime to expand the active pane to full width, and press " + key_pill("⌘⇧↩") + " again to pop back to the triple view! Fold the sidebar with " + key_pill("⌘B") + " when you want even more width.",
                "<b>Jump smoothly:</b> Use " + key_pill("⌘⌥←") + " and " + key_pill("⌘⌥→") + " to hop left/right between Orchestrator, Implementer, and Reviewer without touching the trackpad.",
            ]
        )
    )

    story.append(P("4.3 Two Ways to Coordinate the Three Panes", S_H2))
    story.append(
        make_table(
            [
                ["Mode", "How handoffs happen", "When to use it"],
                [
                    "Level 1 · Human-in-the-Loop\n(Start here on Day 1)",
                    "You read Orchestrator's plan, say \"approved\", copy/paste the brief into Implementer, then tell Reviewer \"review `git diff main...HEAD`\".",
                    "Best while learning! Zero surprises, full visibility into every step, builds intuition fast.",
                ],
                [
                    "Level 2 · Herdr-Native hc\n(Power mode)",
                    "Give Orchestrator the pane addresses from `hc ls` (e.g., `t2` = implementer, `t3` = reviewer). Orchestrator uses `hc send t2 \"...\"`, `hc wait t2`, and `hc read t2 --lines 60` while you watch live.",
                    "Once you are comfortable with Level 1 and want Orchestrator to drive Implementer & Reviewer hands-free while you supervise.",
                ],
            ],
            [42, 82, 52],
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 7 — STEP 4 (PART 2): COPY-PASTE ROLE PROMPTS
    # =========================================================================
    story.append(section_header("Step 4 · Role Playbooks", "Copy-Paste Starter Prompts for Your Three Panes"))
    story.append(
        P(
            "Paste the matching starter prompt at the beginning of each pane's " + code_inline("agy") + " session. "
            "Keeping each agent anchored to its role prevents scope creep, preserves clean Git history, and catches bugs before they reach GitHub."
        )
    )

    story.append(
        prompt_card(
            "PANE 1 · ORCHESTRATOR",
            "Plans the task, owns the feature branch & PR, coordinates handoffs",
            "You are the ORCHESTRATOR for this task in the lidar-clustering repository.\n"
            "Rules:\n"
            "1. Never work directly on `main`. Start by checking `git status` and creating a descriptive feature branch (e.g., `git checkout -b feat/<short-name>`).\n"
            "2. Do NOT edit application code directly. Instead, interview me briefly if anything is ambiguous, then produce a crisp Implementation Brief containing: Goal, Exact Files to Create/Touch, Constraints (from README.md), and Acceptance Criteria (exact pytest & benchmark commands).\n"
            "3. Wait for my approval before handing off to the Implementer pane.\n"
            "4. Only after the Reviewer pane outputs `VERDICT: APPROVE` and tests pass, help me stage the right files (never large `.tif` files), commit cleanly, push, and open a Pull Request with `gh pr create`.",
            accent=ACCENT,
            bg=TINT,
        )
    )

    story.append(
        prompt_card(
            "PANE 2 · IMPLEMENTER",
            "Writes code on the feature branch, runs pytest & starter.benchmark",
            "You are the IMPLEMENTER for this task in the lidar-clustering repository.\n"
            "Rules:\n"
            "1. Confirm we are on the feature branch (never `main`) before making edits.\n"
            "2. Implement strictly what is in the Orchestrator's Implementation Brief — keep diffs minimal, clean, and well-tested.\n"
            "3. Follow all lidar-clustering rules: deterministic output, handle NoData (-9999) cleanly, return int32 labels (0 = no crown), never tune on `test` plots, and never commit `outputs/` or large `.tif` rasters.\n"
            "4. Activate `.venv` and run `pytest` plus any benchmark command in the brief. Report the exact output, runtime, crown count, and path to `review_sheet.png` so I can inspect it.\n"
            "5. When the Reviewer returns findings, address each one cleanly and re-run `pytest` + benchmark.",
            accent=BLUE_ACCENT,
            bg=BLUE_TINT,
        )
    )

    story.append(
        prompt_card(
            "PANE 3 · REVIEWER",
            "Fresh context — independent code & scientific-integrity audit",
            "You are the independent REVIEWER for this Pull Request in lidar-clustering.\n"
            "Rules:\n"
            "1. Do NOT modify files. Inspect `git status` and `git diff main...HEAD` thoroughly, and read modified files in full.\n"
            "2. Audit against: (a) Orchestrator's Acceptance Criteria, (b) correctness & edge cases (NoData -9999, empty/all-zero CHM, dtype int32, determinism, memory/runtime), (c) repo hygiene (no test-split leakage, no `pred.tif` or temporary files staged, clean `README.md` with parameters & failure notes), and (d) passing `pytest`.\n"
            "3. Output a structured review with:\n"
            "   - `VERDICT: APPROVE` or `VERDICT: CHANGES REQUESTED`\n"
            "   - Concrete findings listed as `[Severity] file:line — issue and suggested fix`.\n"
            "Be rigorous, direct, and constructive.",
            accent=PURPLE_ACCENT,
            bg=PURPLE_TINT,
        )
    )

    story.append(
        callout_box(
            "Pro Tip: Keep the Reviewer Context Clean",
            "Always start the Reviewer in a <b>fresh</b> " + code_inline("agy") + " session (or switch to a different model via "
            + code_inline("/model") + "). Never paste the Implementer's full chain-of-thought into the Reviewer — give it only the "
            "Orchestrator's Acceptance Criteria and let it judge the actual " + code_inline("git diff main...HEAD") + " with fresh eyes.",
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 8 — STEP 5 (PART 1): WORKED WALKTHROUGH (PHASES A, B, C)
    # =========================================================================
    story.append(section_header("Step 5 · Worked Walkthrough", "Your First End-to-End Task: A Baseline Submission PR"))
    story.append(
        P(
            "Let's walk through a real, self-contained task in <b>lidar-clustering</b> from start to merged Pull Request. "
            "This follows the repository's official three-stage research workflow (graduating a method from exploration into "
            + code_inline("submissions/<method>/") + ")."
        )
    )

    story.append(
        callout_box(
            "Starter Task Brief",
            "Create a reproducible marker-controlled watershed baseline submission in "
            + code_inline("submissions/watershed-v1/") + " exposing " + code_inline("segment(chm, ndvi=None) -> np.ndarray")
            + ", benchmark it on " + code_inline("subset-village-1km") + ", inspect the visual review sheet against the aerial photo, "
            "and open a clean Pull Request.",
        )
    )

    story.append(P("Phase A · Plan & Branch (Pane 1 — Orchestrator)", S_H2))
    story.append(
        numbered_steps(
            [
                "Launch your triple-pane tab (" + key_pill("⌘⇧P") + " → <b>Start Triple-Pane PR Session</b>, name it " + code_inline("watershed-v1") + ").",
                "Paste the <b>Orchestrator</b> prompt into Pane 1, then send your task: <i>\"We want to add a clean watershed baseline submission in submissions/watershed-v1/ based on submissions/_template/ and notebooks/02_baseline.ipynb. Check git status, create a feature branch, and draft our Implementation Brief.\"</i>",
                "Orchestrator verifies " + code_inline("main") + " is clean, runs " + code_inline("git checkout -b feat/watershed-v1-baseline") + ", and presents a short brief listing exact files (" + code_inline("run.py") + ", " + code_inline("README.md") + ", " + code_inline("runtime.json") + ") and checks (" + code_inline("pytest") + " + " + code_inline("starter.benchmark") + ").",
                "Review the brief — confirm it looks right before moving to Pane 2.",
            ]
        )
    )

    story.append(P("Phase B · Implement & Benchmark (Pane 2 — Implementer)", S_H2))
    story.append(
        numbered_steps(
            [
                "Hop to Pane 2 (" + key_pill("⌘⌥→") + "), paste the <b>Implementer</b> prompt, and paste the approved Implementation Brief.",
                "Implementer copies " + code_inline("submissions/_template/") + " to " + code_inline("submissions/watershed-v1/") + " and writes a clean, deterministic " + code_inline("segment(chm, ndvi=None)") + " function in " + code_inline("run.py") + " (smoothing CHM, finding local maxima, running skimage watershed on canopy cells ≥ 2 m).",
                "Implementer runs the test suite and the official village-subset benchmark:",
            ]
        )
    )
    story.append(
        code_block(
            """source .venv/bin/activate
pytest
python -m starter.benchmark --method submissions/watershed-v1/run.py --data subset-village-1km""",
            label="PANE 2 (IMPLEMENTER) · TEST & BENCHMARK",
        )
    )
    story.append(
        P(
            "This writes " + code_inline("pred.tif") + ", " + code_inline("runtime.json") + ", "
            + code_inline("vs_baseline.json") + ", and " + code_inline("review_sheet.png") + " into "
            + code_inline("outputs/watershed-v1/") + " (gitignored). Implementer copies "
            + code_inline("runtime.json") + " into " + code_inline("submissions/watershed-v1/runtime.json")
            + " and drafts " + code_inline("submissions/watershed-v1/README.md") + "."
        )
    )

    story.append(P("Phase C · Visual & Diff Check (You + Your Widgets)", S_H2))
    story.append(
        bullets(
            [
                "<b>Inspect the segmentation visually:</b> Hold " + key_pill("⌘") + " and click " + code_inline("outputs/watershed-v1/review_sheet.png") + " in Pane 2's terminal output. Your <b>Image Previewer</b> widget pops it open right inside Herdr! Check whether crowns are over-split in dense stands or missed in the olive grove, and note 1–2 observations for " + code_inline("README.md") + ".",
                "<b>Skim the live diff:</b> Click <b>Changes</b> in Herdr's top-right bar to see every file changed so far. Confirm only files inside " + code_inline("submissions/watershed-v1/") + " are modified — no " + code_inline(".tif") + " rasters or stray files.",
            ]
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 9 — STEP 5 (PART 2): REVIEW LOOP, PR CREATION & LEVELING UP
    # =========================================================================
    story.append(section_header("Step 5 · Worked Walkthrough (Continued)", "Independent Review, Fix Loop & Opening the PR"))

    story.append(P("Phase D · Independent Audit & Fix Loop (Pane 3 → Pane 2)", S_H2))
    story.append(
        numbered_steps(
            [
                "Hop to Pane 3 (" + key_pill("⌘⌥→") + "), paste the <b>Reviewer</b> prompt, and say: <i>\"Review git diff main...HEAD against the Orchestrator's Acceptance Criteria for submissions/watershed-v1/.\"</i>",
                "Suppose Reviewer flags two realistic findings:<br/>"
                "&nbsp;&nbsp;• <i>[Medium]</i> " + code_inline("submissions/watershed-v1/run.py:18") + " — NoData cells (-9999) enter Gaussian smoothing directly, bleeding negative values into canopy edges. Mask " + code_inline("chm <= 0") + " before smoothing.<br/>"
                "&nbsp;&nbsp;• <i>[Low]</i> " + code_inline("submissions/watershed-v1/README.md") + " — Add qualitative observations from " + code_inline("review_sheet.png") + " and exact smoothing/footprint parameters.<br/>"
                "&nbsp;&nbsp;• <b>VERDICT: CHANGES REQUESTED</b>",
                "Hop back to Pane 2 (" + key_pill("⌘⌥←") + ") and paste Reviewer's two findings. Implementer fixes the NoData masking, updates " + code_inline("README.md") + ", re-runs " + code_inline("pytest") + " + " + code_inline("starter.benchmark") + ", and refreshes " + code_inline("submissions/watershed-v1/runtime.json") + ".",
                "Ask Pane 3 (Reviewer) to re-check " + code_inline("git diff main...HEAD") + ". Reviewer confirms the mask fix, verifies determinism and tests, and returns <b>VERDICT: APPROVE</b>.",
            ]
        )
    )

    story.append(P("Phase E · Commit, Open Pull Request & Watch CI (Pane 1 + PR Widget)", S_H2))
    story.append(
        numbered_steps(
            [
                "Return to Pane 1 (" + key_pill("⌘⌥←") + " twice) and tell Orchestrator: <i>\"Reviewer approved. Verify git status, commit cleanly on our branch, push, and open the PR with summary and benchmark results.\"</i>",
                "Orchestrator checks " + code_inline("git status") + ", stages only the three submission files, pushes, and opens the PR:",
            ],
            start=1,
        )
    )
    story.append(
        code_block(
            """git status --short
git add submissions/watershed-v1/{run.py,README.md,runtime.json}
git commit -m "feat(submissions): add watershed-v1 baseline submission"
git push -u origin feat/watershed-v1-baseline
gh pr create --title "Add watershed-v1 baseline submission" --body "..." """,
            label="PANE 1 (ORCHESTRATOR) · CLEAN COMMIT & PULL REQUEST",
        )
    )
    story.append(
        numbered_steps(
            [
                "Watch your sidebar <b>PR &amp; CI Status</b> widget update with your PR number and a live status dot for GitHub Actions (" + code_inline("tests.yml") + "). Click the PR row anytime to open it on GitHub for teammate review and merge.",
                "Once merged on GitHub, switch back to " + code_inline("main") + " and pull (" + code_inline("git checkout main && git pull") + ") before starting your next task.",
            ],
            start=3,
        )
    )

    story.append(P("When You're Ready to Level Up (Optional Next Steps)", S_H2))
    story.append(
        make_table(
            [
                ["Upgrade", "How it works in Herdr", "Benefit"],
                [
                    "Git Worktrees\n(Parallel PRs)",
                    "Open the Space menu → New worktree. Herdr creates an isolated checkout under `~/.herdr/worktrees/<repo>/<branch>` as its own nested Space.",
                    "Start a second PR while waiting for CI or human review on the first — zero `git stash` juggling.",
                ],
                [
                    "Live hc\nOrchestration",
                    "Give Orchestrator the terminal IDs from `hc ls`. Orchestrator runs `hc send`, `hc wait`, and `hc read` to drive Implementer & Reviewer directly.",
                    "Less copy-pasting; Herdr's sounds/toasts still ping you whenever any pane turns blocked.",
                ],
                [
                    "Context\nHygiene",
                    "Use `/compact` in AGY when a long debugging session grows noisy, or start a fresh pane per PR.",
                    "Keeps responses sharp and stretches your AGY quota further.",
                ],
            ],
            [29, 91, 56],
            pad_v=2.8,
        )
    )

    story.append(PageBreak())

    # =========================================================================
    # PAGE 10 — QUICK-REFERENCE CHEAT SHEET
    # =========================================================================
    story.append(section_header("Appendix · Desk Reference", "Quick-Reference Cheat Sheet (macOS + AGY + Herdr)"))

    left_shortcuts = make_table(
        [
            ["macOS Shortcut", "Herdr Action"],
            ["⌘D / ⌘⇧D", "Split pane right / down"],
            ["⌘⇧↩", "Zoom / unzoom focused pane"],
            ["⌘⌥← → ↑ ↓", "Move focus between panes"],
            ["⌘⌥⇧← → ↑ ↓", "Swap pane positions"],
            ["⌘⇧W", "Close focused pane"],
            ["⌘T / ⌘W", "New tab / close tab"],
            ["⌘N", "New Space"],
            ["⌘B", "Toggle / fold left sidebar"],
            ["⌘⇧P", "Open Command Palette"],
            ["⌘] / ⌘[", "Jump to next / prev agent"],
            ["⌘F", "Search terminal scrollback"],
            ["⌘, / ⌘/", "Settings / Keyboard help"],
            ["F2 / ⇧F2", "Rename tab / rename Space"],
            ["⌃⌥⇧Esc", "Emergency reset to default main"],
        ],
        [29, 55],
        mono_cols={0},
        pad_v=2.2,
    )

    right_cmds = make_table(
        [
            ["Command", "What it does"],
            ["agy", "Start interactive AGY session"],
            ["/model", "Switch model / reasoning level"],
            ["/usage", "Inspect AGY quota inside TUI"],
            ["agy usage", "Print quota straight from shell"],
            ["/compact", "Summarize long session context"],
            ["herdr-app status", "Show active layout & any errors"],
            ["herdr-app check <dir>", "Validate a custom mod before use"],
            ["herdr-app shot [png]", "Screenshot the Herdr window"],
            ["herdr-app commands", "List every app command & args"],
            ["hc ls", "List all terminals & IDs (t1..)"],
            ["hc read t2 --lines 50", "Read recent output of terminal t2"],
            ["hc send t2 \"...\"", "Send text/prompt to terminal t2"],
            ["gh pr create", "Open a Pull Request from branch"],
            ["gh pr checks --watch", "Watch tests.yml CI live in terminal"],
        ],
        [39, 49],
        mono_cols={0},
        pad_v=2.2,
    )

    grid = Table([[left_shortcuts, Spacer(4 * mm, 1), right_cmds]], colWidths=[84 * mm, 4 * mm, 88 * mm])
    grid.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
            ]
        )
    )
    story.append(grid)
    story.append(Spacer(1, 4))

    story.append(P("Pre-PR Checklist for lidar-clustering", S_H2))
    story.append(
        bullets(
            [
                "<b>Branch discipline:</b> Work is on a named feature branch (never " + code_inline("main") + ") and " + code_inline("git diff main...HEAD") + " contains only changes for this one task.",
                "<b>Tests &amp; benchmark pass:</b> " + code_inline("pytest") + " passes locally, and " + code_inline("python -m starter.benchmark --method submissions/<name>/run.py --data subset-village-1km") + " runs cleanly.",
                "<b>Visual &amp; scientific sanity:</b> Inspected " + code_inline("review_sheet.png") + " across village, olive grove, and dense canopy; method is deterministic, handles NoData (" + code_inline("-9999") + "), and never touches " + code_inline("test") + " plots for tuning.",
                "<b>Repo hygiene:</b> Committed " + code_inline("run.py") + ", " + code_inline("README.md") + ", and " + code_inline("runtime.json") + " — <b>no</b> " + code_inline("pred.tif") + " or large binaries staged.",
                "<b>Independent review:</b> Reviewer pane (fresh context) returned <b>VERDICT: APPROVE</b>.",
            ],
            style=ParagraphStyle("chk", parent=S_BODY, fontSize=8.4, leading=11.8, spaceAfter=2.5),
        )
    )

    story.append(P("Troubleshooting Quick Fixes", S_H2))
    story.append(
        make_table(
            [
                ["Symptom", "Fix"],
                [
                    "A widget or layout edit didn't appear",
                    "Run `herdr-app status` or check `~/.config/herdr-app/layout.error` — Herdr keeps the last good version whenever a file has an error.",
                ],
                [
                    "Custom edits vanished after restarting Herdr",
                    "You edited shipped `main` instead of a clone. Look for `main-edited` in `layouts/` and clone properly with `layout.clone`.",
                ],
                [
                    "Three panes feel too cramped on a laptop",
                    "Press `⌘⇧↩` to zoom the active pane to 100% width and `⌘⇧↩` again to return; fold the sidebar with `⌘B`.",
                ],
                [
                    "Layout or keybindings got into a broken state",
                    "Press `⌃⌥⇧Esc` (Ctrl+Option+Shift+Escape). Herdr saves your broken files aside as `*.reset-<time>` and restores default `main`.",
                ],
            ],
            [54, 122],
            pad_v=2.4,
        )
    )

    return story


def main() -> None:
    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(
        str(OUT_PDF),
        pagesize=A4,
        leftMargin=17 * mm,
        rightMargin=17 * mm,
        topMargin=17 * mm,
        bottomMargin=18 * mm,
        title="Agentic Programming with Herdr & Antigravity (AGY)",
        author="Diffusion Dynamics",
        subject="Beginner's guide to PR-first, triple-pane agentic programming in lidar-clustering",
    )
    doc.build(build_story(), onFirstPage=draw_page_chrome, onLaterPages=draw_page_chrome)
    print(f"Wrote {OUT_PDF} ({OUT_PDF.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
