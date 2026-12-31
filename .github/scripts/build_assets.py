"""Deterministic generator for Task 2 editorial SVGs and 16:10 project placeholder PNGs."""

from __future__ import annotations

import argparse
import ctypes
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
DEFAULT_OUTPUT_DIR = REPO_ROOT / "assets"
MASTHEAD_FONT_PATH = DEFAULT_OUTPUT_DIR / "beauty-nature.regular.otf"

# Palette tokens (anchored to bg-color.png & assets/banner.webp)
BG_CANVAS = "#0d1117"
BG_ELEVATED = "#161b22"
BORDER_SUBTLE = "#21262d"
BORDER_STRUCTURAL = "#30363d"
TEXT_PRIMARY = "#e6edf3"
TEXT_SECONDARY = "#8b949e"
TEXT_SLATE = "#7d8590"
ACCENT_TEAL = "#4ecdc4"

# Camo-safe system font stacks (zero @import webfonts)
FONT_SERIF = "Georgia, 'Times New Roman', serif"
FONT_SANS = "-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif"
FONT_MONO = "ui-monospace, SFMono-Regular, Menlo, Consolas, monospace"

STACK_ROWS: tuple[tuple[str, str], ...] = (
    (
        "FRONTEND",
        "HTML · CSS · JavaScript · TypeScript · React · Next.js · Tailwind CSS · Vite",
    ),
    (
        "BACKEND & DATA",
        "Node.js · Express · Python · Django · PostgreSQL · MySQL · Firebase · Supabase",
    ),
    (
        "DATA SCIENCE & AI",
        "Pandas · NumPy · scikit-learn · Jupyter · Streamlit · Google Generative AI",
    ),
    (
        "TOOLS",
        "Git · GitHub · Vercel · Figma · VS Code",
    ),
)

CHAPTER_RULES: tuple[tuple[str, str, str], ...] = (
    ("rule-projects.svg", "01", "HIGHLIGHTED PROJECTS"),
    ("rule-stack.svg", "02", "STACK"),
    ("rule-stats.svg", "03", "GITHUB STATS"),
)

PROJECT_PLACEHOLDERS: tuple[tuple[str, tuple[int, int], str, str, str], ...] = (
    (
        "frame-01-lead.png",
        (1200, 750),
        "FRAME 01",
        "Sushil.dev",
        "React · TypeScript · Tailwind CSS",
    ),
    (
        "frame-02.png",
        (800, 500),
        "FRAME 02",
        "AI-Career-Forge",
        "React · TypeScript · Express · Firebase · Google Generative AI",
    ),
    (
        "frame-03.png",
        (800, 500),
        "FRAME 03",
        "House Price Intelligence System",
        "Python · Pandas · scikit-learn · Streamlit",
    ),
    (
        "frame-04.png",
        (800, 500),
        "FRAME 04",
        "dear-reader",
        "React · TypeScript · Tailwind CSS · Express",
    ),
    (
        "frame-05.png",
        (800, 500),
        "FRAME 05",
        "PassKeyForge",
        "JavaScript · Tailwind CSS · zxcvbn",
    ),
)

_FONT_CANDIDATES: dict[str, tuple[str, ...]] = {
    "serif_bold": (
        "/usr/share/fonts/liberation-serif-fonts/LiberationSerif-Bold.ttf",
        "/usr/share/fonts/google-noto-vf/NotoSerif[wght].ttf",
        "/usr/share/fonts/dejavu-serif-fonts/DejaVuSerif-Bold.ttf",
    ),
    "sans_regular": (
        "/usr/share/fonts/liberation-sans-fonts/LiberationSans-Regular.ttf",
        "/usr/share/fonts/google-noto-vf/NotoSans[wght].ttf",
        "/usr/share/fonts/dejavu-sans-fonts/DejaVuSans.ttf",
    ),
    "mono_regular": (
        "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf",
        "/usr/share/fonts/google-noto-vf/NotoSansMono[wght].ttf",
        "/usr/share/fonts/dejavu-sans-mono-fonts/DejaVuSansMono.ttf",
    ),
    "mono_bold": (
        "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Bold.ttf",
        "/usr/share/fonts/liberation-mono-fonts/LiberationMono-Regular.ttf",
        "/usr/share/fonts/google-noto-vf/NotoSansMono[wght].ttf",
    ),
}


def _escape(value: str) -> str:
    """Escape text for XML attributes and element bodies."""
    return xml_escape(value, {'"': "&quot;", "'": "&apos;"})


def _wrap_svg(width: int, height: int, aria_label: str, body_lines: list[str]) -> str:
    """Wrap SVG elements in a strict XML 1.0 SVG 1.1 root container."""
    inner = "\n  ".join(body_lines)
    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        f'width="{width}" height="{height}" role="img" aria-label="{_escape(aria_label)}">\n'
        f"  {inner}\n"
        "</svg>\n"
    )


def _bg_plate(width: int, height: int, *, border_rx: int | None = None) -> list[str]:
    """Emit explicit #0d1117 background rect and optional structural border."""
    lines = [f'<rect x="0" y="0" width="{width}" height="{height}" fill="{BG_CANVAS}"/>']
    if border_rx is not None:
        lines.append(
            f'<rect x="0.5" y="0.5" width="{width - 1}" height="{height - 1}" '
            f'rx="{border_rx}" fill="none" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>'
        )
    return lines


class _CairoPathDataHeader(ctypes.Structure):
    _fields_ = [("type", ctypes.c_int), ("length", ctypes.c_int)]


class _CairoPathDataPoint(ctypes.Structure):
    _fields_ = [("x", ctypes.c_double), ("y", ctypes.c_double)]


class _CairoPathData(ctypes.Union):
    _fields_ = [("header", _CairoPathDataHeader), ("point", _CairoPathDataPoint)]


class _CairoPath(ctypes.Structure):
    _fields_ = [
        ("status", ctypes.c_int),
        ("data", ctypes.POINTER(_CairoPathData)),
        ("num_data", ctypes.c_int),
    ]


def _text_to_svg_path(
    text: str,
    font_path: Path,
    font_size: float,
    x: float,
    y: float,
) -> str:
    """Convert text in a local OTF/TTF font into an SVG path `d` string via FreeType + Cairo."""
    if not font_path.is_file():
        raise FileNotFoundError(f"Missing masthead font: {font_path}")

    ft = ctypes.CDLL("libfreetype.so.6")
    cairo_lib = ctypes.CDLL("libcairo.so.2")

    cairo_lib.cairo_ft_font_face_create_for_ft_face.restype = ctypes.c_void_p
    cairo_lib.cairo_ft_font_face_create_for_ft_face.argtypes = [ctypes.c_void_p, ctypes.c_int]
    cairo_lib.cairo_image_surface_create.restype = ctypes.c_void_p
    cairo_lib.cairo_image_surface_create.argtypes = [ctypes.c_int, ctypes.c_int, ctypes.c_int]
    cairo_lib.cairo_create.restype = ctypes.c_void_p
    cairo_lib.cairo_create.argtypes = [ctypes.c_void_p]
    cairo_lib.cairo_set_font_face.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    cairo_lib.cairo_set_font_size.argtypes = [ctypes.c_void_p, ctypes.c_double]
    cairo_lib.cairo_move_to.argtypes = [ctypes.c_void_p, ctypes.c_double, ctypes.c_double]
    cairo_lib.cairo_text_path.argtypes = [ctypes.c_void_p, ctypes.c_char_p]
    cairo_lib.cairo_copy_path.restype = ctypes.c_void_p
    cairo_lib.cairo_copy_path.argtypes = [ctypes.c_void_p]
    cairo_lib.cairo_path_destroy.argtypes = [ctypes.c_void_p]
    cairo_lib.cairo_destroy.argtypes = [ctypes.c_void_p]
    cairo_lib.cairo_surface_destroy.argtypes = [ctypes.c_void_p]
    cairo_lib.cairo_font_face_destroy.argtypes = [ctypes.c_void_p]

    ft_lib = ctypes.c_void_p()
    ft_face = ctypes.c_void_p()
    c_font_face = None
    c_surface = None
    cr = None
    path_ptr = None

    try:
        if ft.FT_Init_FreeType(ctypes.byref(ft_lib)) != 0:
            raise RuntimeError("Failed to initialize FreeType")
        if ft.FT_New_Face(ft_lib, str(font_path).encode("utf-8"), 0, ctypes.byref(ft_face)) != 0:
            raise RuntimeError(f"Failed to load font face: {font_path}")

        c_font_face = cairo_lib.cairo_ft_font_face_create_for_ft_face(ft_face, 0)
        if not c_font_face:
            raise RuntimeError("Failed to create Cairo FreeType font face")

        c_surface = cairo_lib.cairo_image_surface_create(0, 1, 1)
        cr = cairo_lib.cairo_create(c_surface)
        cairo_lib.cairo_set_font_face(cr, c_font_face)
        cairo_lib.cairo_set_font_size(cr, float(font_size))
        cairo_lib.cairo_move_to(cr, float(x), float(y))
        cairo_lib.cairo_text_path(cr, text.encode("utf-8"))

        path_ptr = cairo_lib.cairo_copy_path(cr)
        path = ctypes.cast(path_ptr, ctypes.POINTER(_CairoPath)).contents
        if path.status != 0:
            raise RuntimeError(f"Cairo path extraction failed with status {path.status}")

        cmds: list[str] = []
        i = 0
        while i < path.num_data:
            hdr = path.data[i].header
            if hdr.type == 0:  # CAIRO_PATH_MOVE_TO
                p = path.data[i + 1].point
                cmds.append(f"M{p.x:.1f} {p.y:.1f}")
            elif hdr.type == 1:  # CAIRO_PATH_LINE_TO
                p = path.data[i + 1].point
                cmds.append(f"L{p.x:.1f} {p.y:.1f}")
            elif hdr.type == 2:  # CAIRO_PATH_CURVE_TO
                p1, p2, p3 = path.data[i + 1].point, path.data[i + 2].point, path.data[i + 3].point
                cmds.append(f"C{p1.x:.1f} {p1.y:.1f} {p2.x:.1f} {p2.y:.1f} {p3.x:.1f} {p3.y:.1f}")
            elif hdr.type == 3:  # CAIRO_PATH_CLOSE_PATH
                cmds.append("Z")
            i += hdr.length
        return "".join(cmds)
    finally:
        if path_ptr:
            cairo_lib.cairo_path_destroy(path_ptr)
        if cr:
            cairo_lib.cairo_destroy(cr)
        if c_surface:
            cairo_lib.cairo_surface_destroy(c_surface)
        if c_font_face:
            cairo_lib.cairo_font_face_destroy(c_font_face)
        if ft_face:
            ft.FT_Done_Face(ft_face)
        if ft_lib:
            ft.FT_Done_FreeType(ft_lib)


def render_masthead_svg() -> str:
    """Render the editorial masthead card using outlined Beauty Nature display type on #0d1117."""
    width, height = 880, 116
    name_path = _text_to_svg_path("Sushil Patel", MASTHEAD_FONT_PATH, 52.0, 28.0, 62.0)
    lines = ["<title>Sushil Patel</title>"]
    lines.extend(_bg_plate(width, height))
    lines.extend(
        [
            f'<line x1="0" y1="8" x2="{width}" y2="8" stroke="{BORDER_SUBTLE}" stroke-width="1"/>',
            f'<line x1="0" y1="108" x2="{width}" y2="108" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
            f'<path d="M 0.5 14 L 0.5 8.5 M 879.5 14 L 879.5 8.5 M 0.5 102 L 0.5 107.5 M 879.5 102 L 879.5 107.5" '
            f'fill="none" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
            f'<path d="{name_path}" fill="{TEXT_PRIMARY}"/>',
            f'<text x="852" y="50" text-anchor="end" font-family="{FONT_MONO}" font-size="10.5" '
            f'font-weight="500" letter-spacing="2.0">'
            f'<tspan fill="{TEXT_SECONDARY}">FOLIO 00</tspan>'
            f'<tspan dx="6" fill="{ACCENT_TEAL}">✦</tspan></text>',
            f'<text x="28" y="92" font-family="{FONT_MONO}" font-size="11.5" font-weight="500" '
            f'letter-spacing="2.0">'
            f'<tspan fill="{ACCENT_TEAL}">✦</tspan>'
            f'<tspan dx="8" fill="{TEXT_SECONDARY}">FRONTEND-FOCUSED FULL-STACK DEVELOPER</tspan></text>',
        ]
    )
    return _wrap_svg(width, height, "Sushil Patel — Frontend-focused Full-Stack Developer", lines)


def render_rule_svg(index: str, label: str) -> str:
    """Render a Light/Dark-safe chapter header rule with #0d1117 pills and ✦ mark."""
    width, height = 880, 42
    safe_index = _escape(index)
    safe_label = _escape(label)
    # Estimate monospace width conservatively so the rule never touches the label across OS fonts.
    label_with_slash = f"/ {label}"
    rule_x1 = min(780, max(124, 52 + int(len(label_with_slash) * 9.8) + 22))
    lines = [
        f'<rect x="0.5" y="9" width="38" height="24" rx="4" fill="{BG_CANVAS}" '
        f'stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
        f'<text x="19.5" y="25" text-anchor="middle" font-family="{FONT_MONO}" font-size="11.5" '
        f'font-weight="600" letter-spacing="1.0" fill="{ACCENT_TEAL}">{safe_index}</text>',
        f'<text x="50" y="25" font-family="{FONT_MONO}" font-size="11.5" font-weight="600" '
        f'letter-spacing="2.0" fill="{TEXT_SLATE}">/ {safe_label}</text>',
        f'<line x1="{rule_x1}" y1="21" x2="846" y2="21" stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
        f'<rect x="855.5" y="11" width="24" height="20" rx="4" fill="{BG_CANVAS}" '
        f'stroke="{BORDER_STRUCTURAL}" stroke-width="1"/>',
        f'<text x="867.5" y="25" text-anchor="middle" font-family="{FONT_MONO}" font-size="11" '
        f'fill="{ACCENT_TEAL}">✦</text>',
    ]
    return _wrap_svg(width, height, f"{index} / {label}", lines)


STACK_CATEGORY_ICONS: dict[str, str] = {
    "FRONTEND": (
        '<rect x="1.5" y="2.5" width="13" height="11" rx="2"/>'
        '<line x1="1.5" y1="6" x2="14.5" y2="6"/>'
        '<line x1="6" y1="6" x2="6" y2="13.5"/>'
    ),
    "BACKEND & DATA": (
        '<ellipse cx="8" cy="4" rx="5.5" ry="2.2"/>'
        '<path d="M 2.5 4 L 2.5 12 C 2.5 13.2 4.96 14.2 8 14.2 C 11.04 14.2 13.5 13.2 13.5 12 L 13.5 4"/>'
        '<path d="M 2.5 8 C 2.5 9.2 4.96 10.2 8 10.2 C 11.04 10.2 13.5 9.2 13.5 8"/>'
    ),
    "DATA SCIENCE & AI": (
        '<circle cx="8" cy="3.2" r="1.6"/>'
        '<circle cx="3.2" cy="12" r="1.6"/>'
        '<circle cx="12.8" cy="12" r="1.6"/>'
        '<line x1="7.2" y1="4.6" x2="4" y2="10.5"/>'
        '<line x1="8.8" y1="4.6" x2="12" y2="10.5"/>'
        '<line x1="4.9" y1="12" x2="11.1" y2="12"/>'
    ),
    "TOOLS": (
        '<rect x="1.5" y="2.5" width="13" height="11" rx="2"/>'
        '<path d="M 4.8 6.4 L 7.2 8.5 L 4.8 10.6"/>'
        '<line x1="8.8" y1="10.6" x2="11.4" y2="10.6"/>'
    ),
}


def render_stack_svg() -> str:
    """Render the 4-row categorized Stack index aligned to 880x196."""
    width, height = 880, 196
    lines = _bg_plate(width, height, border_rx=6)
    lines.append(
        f'<line x1="212" y1="24" x2="212" y2="172" stroke="{BORDER_SUBTLE}" stroke-width="1"/>'
    )

    row_ys = (42, 82, 122, 162)
    divider_ys = (60, 100, 140)
    for div_y in divider_ys:
        lines.append(
            f'<line x1="24" y1="{div_y}" x2="856" y2="{div_y}" '
            f'stroke="{BORDER_SUBTLE}" stroke-width="1"/>'
        )

    for row_y, (category, items) in zip(row_ys, STACK_ROWS):
        icon_markup = STACK_CATEGORY_ICONS.get(category, "")
        lines.extend(
            [
                f'<g transform="translate(24, {row_y - 12})" fill="none" stroke="{ACCENT_TEAL}" '
                f'stroke-width="1.3" stroke-linecap="round" stroke-linejoin="round">{icon_markup}</g>',
                f'<text x="48" y="{row_y}" font-family="{FONT_MONO}" font-size="11" '
                f'font-weight="600" letter-spacing="1.4" fill="{TEXT_SECONDARY}">'
                f"{_escape(category)}</text>",
                f'<text x="230" y="{row_y}" font-family="{FONT_SANS}" font-size="13.5" '
                f'font-weight="400" fill="{TEXT_PRIMARY}">{_escape(items)}</text>',
            ]
        )

    return _wrap_svg(width, height, "Tech Stack Index", lines)


def _load_font(kind: str, size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a crisp system TTF font with fallback to Pillow's scalable default."""
    for candidate in _FONT_CANDIDATES.get(kind, ()):
        if Path(candidate).is_file():
            try:
                return ImageFont.truetype(candidate, size=size)
            except OSError:
                continue
    return ImageFont.load_default(size=size)


def _text_metrics(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
) -> tuple[int, int, int, int]:
    """Measure pixel width, height, and top-left ink offset for anchor='lt'."""
    left, top, right, bottom = draw.textbbox((0, 0), text, font=font, anchor="lt")
    return int(right - left), int(bottom - top), int(left), int(top)


def _text_size(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont) -> tuple[int, int]:
    """Measure pixel width and height for text."""
    width_px, height_px, _, _ = _text_metrics(draw, text, font)
    return width_px, height_px


def _draw_ink_text(
    draw: ImageDraw.ImageDraw,
    xy: tuple[int, int],
    text: str,
    font: ImageFont.ImageFont,
    fill: str,
) -> None:
    """Draw text with exact top-left ink alignment at xy."""
    _, _, off_x, off_y = _text_metrics(draw, text, font)
    draw.text((xy[0] - off_x, xy[1] - off_y), text, font=font, fill=fill, anchor="lt")


def _wrap_tokens(
    draw: ImageDraw.ImageDraw,
    text: str,
    font: ImageFont.ImageFont,
    max_width: int,
    separator: str,
) -> list[str]:
    """Wrap text along a preferred separator so lines stay inside max_width."""
    full_w, _ = _text_size(draw, text, font)
    if full_w <= max_width:
        return [text]

    tokens = text.split(separator)
    lines: list[str] = []
    current = ""
    for token in tokens:
        candidate = token if not current else f"{current}{separator}{token}"
        cand_w, _ = _text_size(draw, candidate, font)
        if cand_w <= max_width or not current:
            current = candidate
        else:
            lines.append(current)
            current = token
    if current:
        lines.append(current)
    return lines


def _fit_title_and_lines(
    draw: ImageDraw.ImageDraw,
    title: str,
    max_width: int,
    base_size: int,
    min_size: int,
) -> tuple[ImageFont.ImageFont, list[str]]:
    """Shrink title slightly before wrapping on spaces so editorial plates stay balanced."""
    for size in range(base_size, min_size - 1, -2):
        font = _load_font("serif_bold", size)
        width_px, _ = _text_size(draw, title, font)
        if width_px <= max_width:
            return font, [title]

    font = _load_font("serif_bold", min_size)
    return font, _wrap_tokens(draw, title, font, max_width, " ")


def _draw_crop_marks(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    arm: int,
    color: str,
    stroke_w: int,
) -> None:
    """Draw 4 L-shaped editorial crop marks around an inner frame box."""
    x0, y0, x1, y1 = box
    corners = (
        ((x0, y0 + arm), (x0, y0), (x0 + arm, y0)),
        ((x1 - arm, y0), (x1, y0), (x1, y0 + arm)),
        ((x0, y1 - arm), (x0, y1), (x0 + arm, y1)),
        ((x1 - arm, y1), (x1, y1), (x1, y1 - arm)),
    )
    for p1, corner, p2 in corners:
        draw.line([p1, corner, p2], fill=color, width=stroke_w)


def generate_placeholder_png(
    path: str,
    size: tuple[int, int],
    frame_no: str,
    title: str,
    subtitle: str,
) -> None:
    """Render an editorial 16:10 dark storyboard placeholder plate as PNG."""
    width, height = size
    scale = width / 800.0
    stroke_w = max(1, round(scale))
    margin = round(16 * scale)
    plate_box = (margin, margin, width - margin, height - margin)
    header_y = margin + round(52 * scale)
    footer_y = height - margin - round(42 * scale)
    pad_x = margin + round(24 * scale)

    im = Image.new("RGB", (width, height), BG_CANVAS)
    draw = ImageDraw.Draw(im)

    # Elevated #161b22 inner plate with hairline #30363d frame
    draw.rounded_rectangle(
        plate_box,
        radius=round(6 * scale),
        fill=BG_ELEVATED,
        outline=BORDER_STRUCTURAL,
        width=stroke_w,
    )

    # Header & footer divider lines
    draw.line([(margin, header_y), (width - margin, header_y)], fill=BORDER_SUBTLE, width=stroke_w)
    draw.line([(margin, footer_y), (width - margin, footer_y)], fill=BORDER_SUBTLE, width=stroke_w)

    # Subtle architectural edge guide ticks in the central viewport (never crossing copy)
    mid_x = width // 2
    mid_y = (header_y + footer_y) // 2
    tick_len = round(14 * scale)
    draw.line([(mid_x, header_y + round(10 * scale)), (mid_x, header_y + round(10 * scale) + tick_len)], fill=BORDER_SUBTLE, width=stroke_w)
    draw.line([(mid_x, footer_y - round(10 * scale) - tick_len), (mid_x, footer_y - round(10 * scale))], fill=BORDER_SUBTLE, width=stroke_w)
    draw.line([(margin + round(12 * scale), mid_y), (margin + round(12 * scale) + tick_len, mid_y)], fill=BORDER_SUBTLE, width=stroke_w)
    draw.line([(width - margin - round(12 * scale) - tick_len, mid_y), (width - margin - round(12 * scale), mid_y)], fill=BORDER_SUBTLE, width=stroke_w)

    crop_inset = round(20 * scale)
    _draw_crop_marks(
        draw,
        (margin + crop_inset, header_y + crop_inset, width - margin - crop_inset, footer_y - crop_inset),
        arm=round(12 * scale),
        color=BORDER_STRUCTURAL,
        stroke_w=stroke_w,
    )

    # Top header badge (`FRAME 0X`) + right-aligned `16:10 · SCREENSHOT SLOT`
    badge_font = _load_font("mono_bold", round(12 * scale))
    meta_font = _load_font("mono_regular", round(11 * scale))
    badge_w, badge_h = _text_size(draw, frame_no, badge_font)
    badge_pad_x = round(10 * scale)
    badge_pad_y = round(6 * scale)
    badge_top = margin + ((header_y - margin) - (badge_h + 2 * badge_pad_y)) // 2
    badge_box = (
        pad_x,
        badge_top,
        pad_x + badge_w + 2 * badge_pad_x,
        badge_top + badge_h + 2 * badge_pad_y,
    )
    draw.rounded_rectangle(
        badge_box,
        radius=round(4 * scale),
        fill=BG_CANVAS,
        outline=BORDER_STRUCTURAL,
        width=stroke_w,
    )
    _draw_ink_text(draw, (pad_x + badge_pad_x, badge_top + badge_pad_y), frame_no, badge_font, ACCENT_TEAL)

    slot_label = "16:10 · SCREENSHOT SLOT"
    slot_w, slot_h = _text_size(draw, slot_label, meta_font)
    slot_y = margin + ((header_y - margin) - slot_h) // 2
    _draw_ink_text(draw, (width - pad_x - slot_w, slot_y), slot_label, meta_font, TEXT_SECONDARY)

    # Central title & tech stack block
    safe_text_w = width - 2 * round(76 * scale)
    title_font, title_lines = _fit_title_and_lines(
        draw,
        title,
        max_width=safe_text_w,
        base_size=round(38 * scale),
        min_size=round(26 * scale),
    )
    sub_font = _load_font("sans_regular", round(15 * scale))
    sub_lines = _wrap_tokens(draw, subtitle, sub_font, safe_text_w, " · ")

    accent_w = round(36 * scale)
    accent_h = max(2, round(2 * scale))
    title_line_gap = round(8 * scale)
    sub_line_gap = round(6 * scale)
    section_gap = round(16 * scale)

    title_heights = [_text_size(draw, line, title_font)[1] for line in title_lines]
    sub_heights = [_text_size(draw, line, sub_font)[1] for line in sub_lines]
    total_block_h = (
        accent_h
        + section_gap
        + sum(title_heights)
        + title_line_gap * max(0, len(title_lines) - 1)
        + section_gap
        + sum(sub_heights)
        + sub_line_gap * max(0, len(sub_lines) - 1)
    )

    cursor_y = header_y + ((footer_y - header_y) - total_block_h) // 2
    draw.rectangle(
        [mid_x - accent_w // 2, cursor_y, mid_x + accent_w // 2, cursor_y + accent_h],
        fill=ACCENT_TEAL,
    )
    cursor_y += accent_h + section_gap

    for idx, line in enumerate(title_lines):
        line_w, line_h = _text_size(draw, line, title_font)
        _draw_ink_text(draw, (mid_x - line_w // 2, cursor_y), line, title_font, TEXT_PRIMARY)
        cursor_y += line_h + (title_line_gap if idx < len(title_lines) - 1 else 0)

    cursor_y += section_gap
    for idx, line in enumerate(sub_lines):
        line_w, line_h = _text_size(draw, line, sub_font)
        _draw_ink_text(draw, (mid_x - line_w // 2, cursor_y), line, sub_font, TEXT_SECONDARY)
        cursor_y += line_h + (sub_line_gap if idx < len(sub_lines) - 1 else 0)

    # Bottom footer metadata
    left_footer = "SUSHIL930 · STORYBOARD"
    right_footer = f"{width} × {height}"
    _, lf_h = _text_size(draw, left_footer, meta_font)
    rf_w, rf_h = _text_size(draw, right_footer, meta_font)
    footer_text_y = footer_y + ((height - margin - footer_y) - max(lf_h, rf_h)) // 2
    _draw_ink_text(draw, (pad_x, footer_text_y), left_footer, meta_font, TEXT_SECONDARY)
    _draw_ink_text(draw, (width - pad_x - rf_w, footer_text_y), right_footer, meta_font, TEXT_SECONDARY)

    out_path = Path(path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    im.save(out_path, format="PNG", optimize=True)


def build_all(output_dir: Path) -> None:
    """Generate all static editorial SVGs and 16:10 placeholder PNGs under output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    projects_dir = output_dir / "projects"
    projects_dir.mkdir(parents=True, exist_ok=True)

    (output_dir / "masthead.svg").write_text(render_masthead_svg(), encoding="utf-8")
    for filename, index, label in CHAPTER_RULES:
        (output_dir / filename).write_text(render_rule_svg(index, label), encoding="utf-8")
    (output_dir / "stack.svg").write_text(render_stack_svg(), encoding="utf-8")

    for filename, size, frame_no, title, subtitle in PROJECT_PLACEHOLDERS:
        generate_placeholder_png(
            str(projects_dir / filename),
            size,
            frame_no,
            title,
            subtitle,
        )


def main(argv: list[str] | None = None) -> int:
    """CLI entry point for generating Task 2 static assets."""
    parser = argparse.ArgumentParser(description="Build editorial SVGs and 16:10 placeholder PNGs.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Destination assets directory (default: repo assets/).",
    )
    args = parser.parse_args(argv)
    build_all(args.output_dir)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
