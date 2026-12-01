"""Figure for the lab book or a publication: the gel picture with lane names, ladder sizes, the
user's texts and arrows - each movable and rotatable - as a PNG and as an editable SVG.

The figure is described by ``GelAnalysis.annotations`` (see ``analysis.clean_annotations``) and a
few options (``FigureOptions``). Coordinates are image coordinates of the oriented gel (as shown
in the viewer); labels may lie outside the picture (e.g. lane names above it): the canvas grows.
"""
from __future__ import annotations

import base64
import io
import math
from dataclasses import dataclass
from xml.sax.saxutils import escape

import numpy as np

from .export import _display


@dataclass
class FigureOptions:
    lane_names: bool = True          # lane names (as placed by the user, default above the lanes)
    ladder_sizes: bool = True        # sizes of the ladder bands beside the marker lanes
    band_boxes: bool = False         # the analysis boxes (usually off for a publication)
    dark_on_light: bool = False      # dark bands on white, as in most publications
    only_lanes: bool = True          # trim the picture to the lanes (plus a margin)
    label_size: float = 1.0          # text size relative to the default (lane width / 3)
    font: str = "Arial"              # one font for the whole figure (journals ask for one)


# Okabe-Ito colours (distinguishable with colour-vision deficiency) plus black and white.
# "" = automatic: black on a light figure, white with a dark outline on a dark one.
COLORS = {"automatic": "", "black": "#000000", "white": "#FFFFFF", "orange": "#E69F00",
          "sky blue": "#56B4E9", "green": "#009E73", "yellow": "#F0E442", "blue": "#0072B2",
          "red": "#D55E00", "purple": "#CC79A7"}
FONTS = ["Arial", "Helvetica", "Calibri", "Times New Roman", "DejaVu Sans"]


def available_fonts() -> list[str]:
    """The fonts of ``FONTS`` installed on this computer (DejaVu Sans always: it comes with
    matplotlib)."""
    from matplotlib import font_manager as fm
    out = []
    for fam in FONTS:
        try:
            fm.findfont(fm.FontProperties(family=fam), fallback_to_default=False)
            out.append(fam)
        except ValueError:
            continue
    return out or ["DejaVu Sans"]


_FONT_CACHE: dict = {}


def _font(family: str, size: float, bold: bool = False):
    """Pillow font of that family, size (px) and weight; falls back to DejaVu Sans, then to
    Pillow's built-in font."""
    from PIL import ImageFont
    key = (family, int(round(size)), bool(bold))
    if key in _FONT_CACHE:
        return _FONT_CACHE[key]
    f = None
    try:
        from matplotlib import font_manager as fm
        path = fm.findfont(fm.FontProperties(family=family, weight="bold" if bold else "normal"))
        f = ImageFont.truetype(path, max(6, key[1]))
    except Exception:  # noqa: BLE001 - any font problem: use the built-in font
        try:
            f = ImageFont.load_default(size=max(6, key[1]))
        except TypeError:                                    # Pillow < 10.1
            f = ImageFont.load_default()
    _FONT_CACHE[key] = f
    return f


def item_size(it: dict, size: float) -> float:
    """Text size of a label: the figure's size times the label's own factor."""
    return size * float(it.get("size", 1.0) or 1.0)


def _luma(color: str) -> float:
    c = color.lstrip("#")
    r, g, b = (int(c[i:i + 2], 16) for i in (0, 2, 4))
    return 0.299 * r + 0.587 * g + 0.114 * b


def _contrast(color: str) -> str:
    """Outline colour that keeps a coloured label readable on the dark gel."""
    return "black" if _luma(color) > 110 else "white"


def auto_lane_angle(ga, label_size: float = 1.0) -> float:
    """0 when the lane names fit side by side, otherwise 45 (slanted, as in publications)."""
    if len(ga.lanes) < 2:
        return 0.0
    xs = sorted(l.x for l in ga.lanes)
    spacing = float(np.median(np.diff(xs)))
    size = _base_size(ga) * label_size
    return 45.0 if max(0.6 * size * len(l.name) for l in ga.lanes) > 0.9 * spacing else 0.0


def lane_label_items(ga, top: float | None = None, label_size: float = 1.0) -> list[dict]:
    """Lane-name labels, merged with the user's moved/rotated/hidden ones. By default just above
    the picture (``top``) or the lane, level when the names fit, else slanted at 45 degrees.
    Anchor: a level name sits on its point (bottom centre); a slanted one starts there."""
    size = _base_size(ga) * label_size
    angle = auto_lane_angle(ga, label_size)
    placed = {a["lane"]: a for a in ga.annotations if a["kind"] == "lane" and a["lane"] < len(ga.lanes)}
    out = []
    for i, l in enumerate(ga.lanes):
        a = placed.get(i)
        if a is not None and a.get("hidden"):
            continue
        item = {"kind": "lane", "lane": i, "text": l.name,
                "x": a["x"] if a else float(l.x),
                # a slanted name is anchored at its middle: half a text height more room
                "y": a["y"] if a else (top if top is not None else float(l.y0)) - (0.9 if angle else 0.3) * size,
                "angle": a.get("angle", 0.0) if a else angle}
        for k in ("size", "color", "bold"):
            if a and a.get(k):
                item[k] = a[k]
        out.append(item)
    return out


def anchor_of(item: dict) -> str:
    """Which point of the text sits at (x, y): 'center' (texts), 'bottom' (level lane names),
    'start' (slanted lane names: the name begins at its lane and rises from there)."""
    if item.get("kind") != "lane":
        return "center"
    return "start" if item.get("angle") else "bottom"


def _local(anchor: str, w: float, h: float) -> tuple[float, float, float, float]:
    """Text rectangle (u0, u1, v0, v1) relative to the anchor; u along the text, v down."""
    if anchor == "bottom":
        return -w / 2, w / 2, -h, 0.0
    if anchor == "start":
        return 0.0, w, -h / 2, h / 2
    return -w / 2, w / 2, -h / 2, h / 2


def _extent(text: str, size: float, angle: float, anchor: str) -> tuple[float, float, float, float]:
    """(dx0, dx1, dy0, dy1) of a rotated text around its anchor (approximate glyph widths)."""
    w, h = 0.6 * size * max(1, len(text)), 1.2 * size
    u0, u1, v0, v1 = _local(anchor, w, h)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    pts = [(u * ca + v * sa, -u * sa + v * ca) for u in (u0, u1) for v in (v0, v1)]
    return min(p[0] for p in pts), max(p[0] for p in pts), min(p[1] for p in pts), max(p[1] for p in pts)


def _base_size(ga) -> float:
    return max(10.0, float(np.median([l.width for l in ga.lanes])) / 3) if ga.lanes else 12.0


def _ladder_ticks(ga) -> list[tuple[float, float, str, str]]:
    """(x, y, text, side) for the ladder sizes the calibration assigned, beside each marker lane
    on its outer side, plus the unit below the lane."""
    ticks = []
    xs = [l.x for l in ga.lanes]
    mid = (min(xs) + max(xs)) / 2 if xs else 0.0
    for cal in ga.calibrations:
        if not 0 <= cal.lane < len(ga.lanes):
            continue
        lane = ga.lanes[cal.lane]
        side = "left" if lane.x <= mid else "right"
        for y, s in zip(cal.ys, cal.sizes):
            x = (lane.x0 - 4 if side == "left" else lane.x1 + 4) + float(lane.dx(y))
            ticks.append((x, float(y), f"{s:g}", side))
        if cal.ys:
            ticks.append((float(lane.x), float(lane.y1) + 4, ga.params.marker_unit, "below"))
    return ticks


def _size_text(size: float, unit: str) -> str:
    """1523.4 -> '1520 bp', 0.84 -> '0.84 kb': three significant digits, like a datasheet."""
    if not np.isfinite(size) or size <= 0:
        return ""
    digits = 2 - int(math.floor(math.log10(size)))           # negative: round to tens, hundreds
    return f"{round(size, digits):.{max(0, digits)}f} {unit}".strip()


def _band_size_ticks(ga) -> list[tuple[float, float, str, str]]:
    """(x, y, text, 'right') for the bands the user asked to label: right of the lane, size from
    the current calibration (so a new ladder relabels them)."""
    out = []
    for a in ga.annotations:
        if a["kind"] != "bandsize" or not 0 <= a["lane"] < len(ga.lanes):
            continue
        lane = ga.lanes[a["lane"]]
        size, _ext = ga._size_for(a["lane"], a["y"])
        text = _size_text(size, ga.params.marker_unit)
        if text:
            out.append((float(lane.x1) + 4 + float(lane.dx(a["y"])), float(a["y"]), text, "right"))
    return out


def _thin(ticks, gap: float):
    """Drop size labels that would overlap the one above them (per lane side), like the viewer."""
    out, last = [], {}
    for t in sorted(ticks, key=lambda t: (t[3], round(t[0]), t[1])):
        key = (t[3], round(t[0] / 10))
        if t[3] == "below" or key not in last or t[1] - last[key] >= gap:
            out.append(t)
            last[key] = t[1]
    return out


def _frame(ga, opts: FigureOptions, items) -> tuple[int, int, int, int]:
    """(y0, y1, x0, x1) of the picture part shown."""
    H, W = ga.data.shape
    if opts.only_lanes and ga.lanes:
        m = float(np.median([l.width for l in ga.lanes]))
        x0 = max(0, int(min(l.x0 for l in ga.lanes) - 0.6 * m))
        x1 = min(W, int(max(l.x1 for l in ga.lanes) + 0.6 * m))
        y0 = max(0, int(min(l.y0 for l in ga.lanes) - 0.3 * m))
        y1 = min(H, int(max(l.y1 for l in ga.lanes) + 2))
        return y0, y1, x0, x1
    return 0, H, 0, W


def figure_items(ga, df, opts: FigureOptions) -> dict:
    """Everything drawn on the figure, in image coordinates."""
    texts = [a for a in ga.annotations if a["kind"] == "text"]
    arrows = [a for a in ga.annotations if a["kind"] == "arrow"]
    top = _frame(ga, opts, {})[0]
    lanes = lane_label_items(ga, top, opts.label_size) if opts.lane_names else []
    ticks = _thin(_ladder_ticks(ga), 0.8 * _base_size(ga) * opts.label_size * 1.1) if opts.ladder_sizes else []
    # the user picked these bands: never thinned
    return {"lanes": lanes, "texts": texts, "arrows": arrows, "ticks": ticks + _band_size_ticks(ga)}


def layout(ga, df, opts: FigureOptions) -> dict:
    """Canvas geometry: picture frame and padding so every label fits."""
    items = figure_items(ga, df, opts)
    y0, y1, x0, x1 = _frame(ga, opts, items)
    size = _base_size(ga) * opts.label_size
    lo_x, hi_x, lo_y, hi_y = float(x0), float(x1), float(y0), float(y1)
    for it in items["lanes"] + items["texts"]:
        dx0, dx1, dy0, dy1 = _extent(it["text"], item_size(it, size), it.get("angle", 0.0), anchor_of(it))
        lo_x, hi_x = min(lo_x, it["x"] + dx0), max(hi_x, it["x"] + dx1)
        lo_y, hi_y = min(lo_y, it["y"] + dy0), max(hi_y, it["y"] + dy1)
    for x, y, t, side in items["ticks"]:
        w = 0.6 * size * 0.8 * len(t) + 6
        lo_x = min(lo_x, x - w) if side == "left" else lo_x
        hi_x = max(hi_x, x + w) if side == "right" else hi_x
        hi_y = max(hi_y, y + size) if side == "below" else hi_y
    for a in items["arrows"]:
        lo_x, hi_x = min(lo_x, a["x0"], a["x1"]), max(hi_x, a["x0"], a["x1"])
        lo_y, hi_y = min(lo_y, a["y0"], a["y1"]), max(hi_y, a["y0"], a["y1"])
    pad = 0.5 * size
    ox, oy = math.floor(lo_x - pad), math.floor(lo_y - pad)
    return {"items": items, "frame": (y0, y1, x0, x1), "size": size, "origin": (ox, oy),
            "canvas": (int(math.ceil(hi_x + pad)) - ox, int(math.ceil(hi_y + pad)) - oy)}


def _gel_rgb(ga, frame, opts: FigureOptions) -> np.ndarray:
    y0, y1, x0, x1 = frame
    a = ga.data[y0:y1, x0:x1]
    lo, hi = _display(ga.data)
    g = np.clip((a - lo) * np.float32(255.0 / max(hi - lo, 1e-9)), 0, 255).astype(np.uint8)
    if opts.dark_on_light:
        g = 255 - g
    return np.repeat(g[:, :, None], 3, axis=2)


def _ink(opts: FigureOptions) -> tuple[str, str]:
    """(text colour, outline colour) readable on the figure background."""
    return ("black", "white") if opts.dark_on_light else ("white", "black")


def render_png(ga, df, opts: FigureOptions, path: str | None = None, scale: float = 1.0):
    """The figure as a Pillow image (and saved to ``path``). ``scale`` < 1 for a quick preview."""
    from PIL import Image, ImageDraw
    L = layout(ga, df, opts)
    (cw, ch), (ox, oy) = L["canvas"], L["origin"]
    y0, y1, x0, x1 = L["frame"]
    bg = (255, 255, 255) if opts.dark_on_light else (0, 0, 0)
    im = Image.new("RGB", (cw, ch), bg)
    im.paste(Image.fromarray(_gel_rgb(ga, L["frame"], opts)), (x0 - ox, y0 - oy))
    d = ImageDraw.Draw(im)
    ink, edge = _ink(opts)
    size = L["size"]

    if opts.band_boxes:
        for b in ga.bands:
            l = ga.lanes[b.lane]
            o = l.dx(b.y)
            d.rectangle([l.x0 + o - ox, b.y0 - oy, l.x1 + o - ox, b.y1 + 1 - oy], outline="#E69F00", width=1)
    f_small = _font(opts.font, 0.8 * size)
    for x, y, t, side in L["items"]["ticks"]:
        anchor = {"left": "rm", "right": "lm", "below": "mt"}[side]
        d.text((x - ox, y - oy), t, fill=ink, font=f_small, anchor=anchor)
    for a in L["items"]["arrows"]:
        _arrow(d, a["x0"] - ox, a["y0"] - oy, a["x1"] - ox, a["y1"] - oy, a.get("color") or ink,
               max(2, size / 6))
    for it in L["items"]["lanes"] + L["items"]["texts"]:
        color = it.get("color") or ink
        # outline: always on the dark gel; on a white figure only for very bright colours (yellow, white)
        outline = not opts.dark_on_light or bool(it.get("color") and _luma(it["color"]) > 180)
        _rotated_text(im, it["text"], it["x"] - ox, it["y"] - oy, it.get("angle", 0.0),
                      _font(opts.font, item_size(it, size), it.get("bold", False)), color,
                      _contrast(color) if it.get("color") else edge, outline=bool(outline), anchor=anchor_of(it))
    if scale != 1.0:
        im = im.resize((max(1, int(cw * scale)), max(1, int(ch * scale))), Image.LANCZOS)
    if path:
        im.save(path, dpi=(300, 300))
    return im


def _arrow(d, x0, y0, x1, y1, color, width):
    """Line with a filled head at (x1, y1)."""
    d.line([(x0, y0), (x1, y1)], fill=color, width=int(round(width)))
    ang = math.atan2(y1 - y0, x1 - x0)
    head = 4 * width
    pts = [(x1, y1),
           (x1 - head * math.cos(ang - 0.45), y1 - head * math.sin(ang - 0.45)),
           (x1 - head * math.cos(ang + 0.45), y1 - head * math.sin(ang + 0.45))]
    d.polygon(pts, fill=color)


def _rotated_text(im, text, x, y, angle, font, ink, edge, outline=True, anchor="center"):
    """Text rotated counter-clockwise by ``angle`` degrees, with its ``anchor`` point (see
    ``anchor_of``) at (x, y)."""
    from PIL import Image, ImageDraw
    probe = ImageDraw.Draw(im)
    box = probe.textbbox((0, 0), text, font=font, stroke_width=2 if outline else 0)
    w, h = box[2] - box[0] + 4, box[3] - box[1] + 4
    tile = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    td = ImageDraw.Draw(tile)
    td.text((2 - box[0], 2 - box[1]), text, font=font, fill=ink,
            stroke_width=2 if outline else 0, stroke_fill=edge)
    dx = -w / 2 if anchor == "start" else 0.0          # anchor relative to the tile centre
    dy = h / 2 if anchor == "bottom" else 0.0
    if angle:
        tile = tile.rotate(angle, expand=True, resample=Image.BICUBIC)
    ca, sa = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    ax, ay = tile.width / 2 + dx * ca + dy * sa, tile.height / 2 - dx * sa + dy * ca
    im.paste(tile, (int(round(x - ax)), int(round(y - ay))), tile)


def render_svg(ga, df, opts: FigureOptions, path: str) -> str:
    """The same figure as SVG: the gel as an embedded picture, every label, size and arrow as its
    own editable object (PowerPoint: Insert > Pictures, then 'Convert to Shape'; Inkscape)."""
    from PIL import Image
    L = layout(ga, df, opts)
    (cw, ch), (ox, oy) = L["canvas"], L["origin"]
    y0, y1, x0, x1 = L["frame"]
    buf = io.BytesIO()
    Image.fromarray(_gel_rgb(ga, L["frame"], opts)).save(buf, format="PNG")
    png = base64.b64encode(buf.getvalue()).decode("ascii")
    ink, edge = _ink(opts)
    size = L["size"]
    bg = "white" if opts.dark_on_light else "black"
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
           f'width="{cw}" height="{ch}" viewBox="0 0 {cw} {ch}">',
           f'<rect id="background" x="0" y="0" width="{cw}" height="{ch}" fill="{bg}"/>',
           f'<image id="gel" x="{x0 - ox}" y="{y0 - oy}" width="{x1 - x0}" height="{y1 - y0}" '
           f'xlink:href="data:image/png;base64,{png}"/>']
    if opts.band_boxes:
        out.append('<g id="band_boxes" fill="none" stroke="#E69F00" stroke-width="1">')
        for b in ga.bands:
            l = ga.lanes[b.lane]
            o = l.dx(b.y)
            out.append(f'<rect x="{l.x0 + o - ox:.1f}" y="{b.y0 - oy:.1f}" width="{l.x1 - l.x0:.1f}" '
                       f'height="{b.y1 - b.y0 + 1:.1f}"/>')
        out.append("</g>")
    family = escape(opts.font, {'"': "&quot;"})
    halo = "" if opts.dark_on_light else f' stroke="{edge}" stroke-width="{size / 10:.1f}" paint-order="stroke"'
    style = f'font-family="{family}, Arial, Helvetica, sans-serif" fill="{ink}"' + halo
    out.append(f'<g id="ladder_sizes" font-size="{0.8 * size:.1f}" {style}>')
    for x, y, t, side in L["items"]["ticks"]:
        anchor = {"left": "end", "right": "start", "below": "middle"}[side]
        dy = "0.35em" if side != "below" else "1em"
        out.append(f'<text x="{x - ox:.1f}" y="{y - oy:.1f}" dy="{dy}" text-anchor="{anchor}">{escape(t)}</text>')
    out.append("</g>")
    out.append(f'<g id="arrows" stroke="{ink}" fill="{ink}" stroke-width="{max(2, size / 6):.1f}">')
    for a in L["items"]["arrows"]:
        col = f' stroke="{a["color"]}" fill="{a["color"]}"' if a.get("color") else ""
        X0, Y0, X1, Y1 = a["x0"] - ox, a["y0"] - oy, a["x1"] - ox, a["y1"] - oy
        ang = math.atan2(Y1 - Y0, X1 - X0)
        head = 4 * max(2, size / 6)
        p1 = (X1 - head * math.cos(ang - 0.45), Y1 - head * math.sin(ang - 0.45))
        p2 = (X1 - head * math.cos(ang + 0.45), Y1 - head * math.sin(ang + 0.45))
        out.append(f'<g{col}><line x1="{X0:.1f}" y1="{Y0:.1f}" x2="{X1:.1f}" y2="{Y1:.1f}"/>'
                   f'<polygon points="{X1:.1f},{Y1:.1f} {p1[0]:.1f},{p1[1]:.1f} {p2[0]:.1f},{p2[1]:.1f}" '
                   f'stroke="none"/></g>')
    out.append("</g>")
    for gid, its in (("lane_names", L["items"]["lanes"]), ("texts", L["items"]["texts"])):
        out.append(f'<g id="{gid}" font-size="{size:.1f}" {style}>')
        for it in its:
            x, y = it["x"] - ox, it["y"] - oy
            rot = f' transform="rotate({-it.get("angle", 0.0):.1f} {x:.1f} {y:.1f})"' if it.get("angle") else ""
            anchor = anchor_of(it)
            ta = "start" if anchor == "start" else "middle"
            dy = "-0.2em" if anchor == "bottom" else "0.35em"
            own = ""
            if it.get("size") and float(it["size"]) != 1.0:
                own += f' font-size="{item_size(it, size):.1f}"'
            if it.get("color"):
                own += f' fill="{it["color"]}"' + (f' stroke="{_contrast(it["color"])}"' if halo else "")
            if it.get("bold"):
                own += ' font-weight="bold"'
            out.append(f'<text x="{x:.1f}" y="{y:.1f}" dy="{dy}" text-anchor="{ta}"{own}{rot}>'
                       f'{escape(it["text"])}</text>')
        out.append("</g>")
    out.append("</svg>")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    return path


def save_figure(ga, df, opts: FigureOptions, path_png: str) -> tuple[str, str]:
    """PNG (full resolution, 300 dpi tag) and an editable SVG next to it; logged."""
    import os
    render_png(ga, df, opts, path_png)
    svg = os.path.splitext(path_png)[0] + ".svg"
    render_svg(ga, df, opts, svg)
    ga._log("save_figure", {"png": path_png, "svg": svg, "options": opts.__dict__},
            f"{os.path.basename(path_png)} and {os.path.basename(svg)}")
    return path_png, svg
