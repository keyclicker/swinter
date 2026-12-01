"""Draw glyph panels: what a type designer's editor shows, as a PNG.

A page is a grid of panels at one scale, so sizes compare across
masters and glyphs. Two looks:

- detail: the outline with its nodes (corner, smooth and off-curve told
  apart by shape and colour), handles, contour starts and directions,
  components, anchors, metric lines, alignment zones, guidelines, side
  bearings, rulers, a unit grid when zoomed in, cuts with their ink
  widths, findings of the checks, and overlays (reference, before).
- sheet: the filled glyph on its metric lines, small, for many glyphs.

Everything a label says is also in the JSON; the picture is for seeing
shape, the numbers for reasoning.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from swinter.canvas import Canvas, Layer, Placer, Rect, text_width
from swinter.geometry import Affine, Box, Pt, union

from .measure import Shape, num
from .overlay import Overlay
from .sources import Glyph, Metrics

# ---------------------------------------------------------------------------
# Look

PAGE = "#eef0f3"
PAPER = "#ffffff"
INK = "#20242c"
FILL = "#d3d8e0"
MUTED = "#6b7280"
FAINT = "#c9ced6"
CORNER = "#1f5fd0"
SMOOTH = "#168a3a"
HANDLE = "#7b828d"
START = "#d9480f"
COMPONENT = "#0b7f86"
COMPONENT_FILL = "#bfe3e1"
ANCHOR = "#c2185b"
ZONE = "#3b82f6"
GUIDE = "#9b5de5"
CUT = "#6d28d9"
CHECK = "#e11d48"
OVERLAY = {"reference": "#e8590c", "before": "#b91c1c"}

MARGIN = 10
"""Gap around and between panels, pixels."""

TITLE = 40
"""Height of a panel's two title lines."""

PAD = (48, 12, 108, 52)
"""Room inside a detail panel around the glyph: left for the ruler, top,
right for the names of the metric lines, bottom for ruler and bearings."""

SHEET_PAD = (8, 8, 8, 8)
SHEET_TITLE = 34
"""Height of the name and advance under a sheet cell."""

LEGEND = 26
GRID_FROM = 6.0
"""Pixels per unit from which every unit gets a grid line."""

COORDS_FROM = 1.6
"""Pixels per unit from which point labels carry coordinates."""

SMALL_BELOW = 0.3
"""Pixels per unit below which markers shrink."""

RULER_STEPS = (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000, 2000)


@dataclass
class Panel:
    """One glyph at one source, ready to draw.

    Attributes:
        glyph: The glyph's points, anchors and guidelines.
        shape: Its outline with components resolved.
        metrics: The source's metrics.
        data: Its numbers (`swinter.render.measure.measure`), with
            ``checks`` and the overlays' numbers added.
        title: First title line.
        overlays: Outlines to draw under it.
        focus: The point the panel zooms on, None for the whole glyph.
    """

    glyph: Glyph
    shape: Shape
    metrics: Metrics
    data: dict
    title: str
    overlays: list[Overlay] = field(default_factory=list)
    focus: Pt | None = None


@dataclass
class Options:
    """How to draw a page.

    Attributes:
        sheet: The small filled look instead of the detail look.
        size: Largest width and height of the PNG in pixels.
        span: Width of the zoom window in font units, with `Panel.focus`.
        columns: Panels per row; None picks the layout with the largest
            scale.
        labels: Label the points with their index.
    """

    sheet: bool = False
    size: int = 1560
    span: float = 160.0
    columns: int | None = None
    labels: bool = True


class View:
    """Maps font units of one panel to pixels.

    Args:
        rect: The pixels the glyph is fitted into.
        scale: Pixels per font unit.
        left: Font-unit x at the left edge of ``rect``.
        top: Font-unit y at its top edge.
        clip: The pixels the panel may draw on: ``rect`` and the
            padding around it.
    """

    def __init__(self, rect: Rect, scale: float, left: float, top: float,
                 clip: Rect) -> None:
        self.rect = rect
        self.scale = scale
        self.left = left
        self.top = top
        self.clip = clip

    def x(self, x: float) -> float:
        """Return the pixel column of a font-unit x."""

        return self.rect[0] + (x - self.left) * self.scale

    def y(self, y: float) -> float:
        """Return the pixel row of a font-unit y."""

        return self.rect[1] + (self.top - y) * self.scale

    def pt(self, x: float, y: float) -> Pt:
        """Return the pixel position of a font-unit point."""

        return (self.x(x), self.y(y))

    @property
    def affine(self) -> Affine:
        """Return the transform from font units to pixels."""

        s = self.scale
        return (s, 0, 0, -s, self.rect[0] - self.left * s,
                self.rect[1] + self.top * s)

    @property
    def window(self) -> Box:
        """Return the font-unit box the panel shows."""

        left, top, right, bottom = self.rect
        return (self.left, self.top - (bottom - top) / self.scale,
                self.left + (right - left) / self.scale, self.top)

    def sees(self, x: float, y: float, slack: float = 0) -> bool:
        """True when a font-unit point is on the panel."""

        px, py = self.pt(x, y)
        left, top, right, bottom = self.clip
        return (left - slack <= px <= right + slack
                and top - slack <= py <= bottom + slack)


# ---------------------------------------------------------------------------
# Layout


def _needed(panel: Panel, sheet: bool) -> Box:
    """Return the font-unit box a panel must show in full."""

    glyph, lines = panel.glyph, panel.metrics.lines
    boxes: list[Box | None] = [
        panel.shape.box,
        (0, 0, glyph.advance, lines.get("xHeight", 0)),
        *(o.box for o in panel.overlays),
        *((0, 0, o.advance, 0) for o in panel.overlays),
    ]
    if not sheet:
        boxes += [(a.x, a.y, a.x, a.y) for a in glyph.anchors]
    return union(boxes)


def _grid(count: int, columns: int | None, unit_w: float, unit_h: float,
          pad: tuple[int, int, int, int], extra_h: int, size: int
          ) -> tuple[int, float]:
    """Pick columns and scale so the page fits ``size`` both ways.

    Returns:
        ``(columns, pixels per unit)``: with ``columns`` None, the
        column count that gives the largest scale.
    """

    best = (1, 0.0)
    for cols in ([columns] if columns else range(1, count + 1)):
        rows = math.ceil(count / cols)
        cell_w = (size - MARGIN * (cols + 1)) // cols - pad[0] - pad[2]
        cell_h = ((size - LEGEND - MARGIN * (rows + 1)) // rows
                  - pad[1] - pad[3] - extra_h)
        scale = min(cell_w / unit_w, cell_h / unit_h)
        if scale > best[1]:
            best = (cols, scale)
    return best


def draw_page(panels: list[Panel], options: Options) -> Canvas:
    """Draw every panel onto one canvas and return it."""

    sheet = options.sheet
    pad = SHEET_PAD if sheet else PAD
    title_h = SHEET_TITLE if sheet else TITLE
    focused = not sheet and any(p.focus for p in panels)

    if focused:
        unit_w, unit_h = options.span, options.span * 0.75
    else:
        need = [_needed(p, sheet) for p in panels]
        unit_w = max(b[2] - b[0] for b in need)
        low = min(b[1] for b in need)
        high = max(b[3] for b in need)
        unit_h = high - low

    cols, scale = _grid(len(panels), options.columns, unit_w, unit_h, pad,
                        title_h, options.size)
    rows = math.ceil(len(panels) / cols)
    cell_w = math.floor(unit_w * scale) + pad[0] + pad[2]
    cell_h = math.floor(unit_h * scale) + pad[1] + pad[3] + title_h
    legend = 0 if sheet else LEGEND
    canvas = Canvas(MARGIN + cols * (cell_w + MARGIN),
                    MARGIN + rows * (cell_h + MARGIN) + legend, PAGE)

    for index, panel in enumerate(panels):
        col, row = index % cols, index // cols
        left = MARGIN + col * (cell_w + MARGIN)
        top = MARGIN + row * (cell_h + MARGIN)
        cell = (left, top, left + cell_w, top + cell_h)
        canvas.layer(PAPER).rect(cell)

        # A detail panel has its title on top, a sheet cell below.
        above = 0 if sheet else title_h
        clip = (left, top + above, left + cell_w,
                top + cell_h - (title_h - above))
        if focused:
            fx, fy = panel.focus or (unit_w / 2, unit_h / 2)
            width = (clip[2] - clip[0]) / scale
            height = (clip[3] - clip[1]) / scale
            view = View(clip, scale, fx - width / 2, fy + height / 2, clip)
        else:
            box = need[index]
            area = (left + pad[0], top + above + pad[1],
                    left + cell_w - pad[2],
                    top + above + pad[1] + math.floor(unit_h * scale))
            # Centre each glyph in its cell; one baseline for the row.
            spare = unit_w - (box[2] - box[0])
            view = View(area, scale, box[0] - spare / 2, high, clip)

        # Where font units landed, so a pixel can be traced back:
        # x_px = origin.x + x * scale, y_px = origin.y - y * scale.
        panel.data["view"] = {
            "pixelsPerUnit": round(scale, 5),
            "origin": [round(view.x(0), 2), round(view.y(0), 2)],
        }
        if sheet:
            _draw_sheet_cell(canvas, panel, view, cell)
        else:
            _draw_detail(canvas, panel, view, cell, options, focused)

    if not sheet:
        _draw_legend(canvas, panels)
    return canvas


# ---------------------------------------------------------------------------
# Sheet


def _draw_sheet_cell(canvas: Canvas, panel: Panel, view: View, cell: Rect
                     ) -> None:
    """Draw one small filled glyph with its lines and name."""

    glyph, lines = panel.glyph, panel.metrics.lines
    clip = view.clip
    rules = canvas.layer(FAINT, clip=clip)
    for name in ("baseline", "xHeight", "capHeight"):
        if name in lines:
            y = view.y(lines[name])
            rules.line((cell[0], y), (cell[2], y), 1)
    edges = canvas.layer(MUTED, 0.7, clip=clip)
    for x in (0, glyph.advance):
        edges.line((view.x(x), view.y(0) - 7), (view.x(x), view.y(0) + 7), 1)

    for overlay in panel.overlays:
        canvas.layer(OVERLAY[overlay.kind], 0.55, clip=clip).fill(
            overlay.ops, view.affine)
    canvas.layer(INK, 0.8 if panel.overlays else 1.0, clip=clip).fill(
        panel.shape.ops, view.affine)

    x = (cell[0] + cell[2]) / 2
    title = _fit(panel.title, cell[2] - cell[0] - 6, 12)
    canvas.text((x, cell[3] - SHEET_TITLE + 4), title, 12, INK, "ma", None)
    canvas.text((x, cell[3] - 15), f"adv {panel.data['advance']}", 11,
                MUTED, "ma", None)


def _fit(text: str, width: float, size: int) -> str:
    """Shorten ``text`` with an ellipsis until it fits ``width``."""

    if text_width(text, size) <= width:
        return text
    while len(text) > 1 and text_width(text + "...", size) > width:
        text = text[:-1]
    return text + "..."


# ---------------------------------------------------------------------------
# Detail


def _draw_detail(canvas: Canvas, panel: Panel, view: View, cell: Rect,
                 options: Options, focused: bool) -> None:
    """Draw one glyph with everything an editor shows."""

    glyph, metrics, data = panel.glyph, panel.metrics, panel.data
    clip = view.clip
    small = view.scale < SMALL_BELOW
    placer = Placer(clip)
    _, wy0, _, wy1 = view.window

    # Title: what it is, then its numbers.
    canvas.layer(INK).rect((cell[0], cell[1], cell[2], cell[1] + 1.5))
    width = cell[2] - cell[0] - 16
    canvas.text((cell[0] + 8, cell[1] + 6), _fit(panel.title, width, 15),
                15, INK, halo=None)
    canvas.text((cell[0] + 8, cell[1] + 24),
                _fit(_numbers_line(panel), width, 12), 12, MUTED, halo=None)

    # Alignment zones, then the rulers' grid.
    zones = canvas.layer(ZONE, 0.13, clip=clip)
    for low, high in metrics.zones:
        zones.rect((clip[0], view.y(high), clip[2], view.y(low)))
    _draw_rulers(canvas, view, clip, focused)

    # Metric lines and the advance box.
    rules = canvas.layer(MUTED, 0.75, clip=clip)
    for name, value in metrics.lines.items():
        if not wy0 <= value <= wy1:
            continue
        y = view.y(value)
        rules.line((clip[0], y), (clip[2], y), 1)
        spot = (clip[2] - 5, y - 3)
        box = canvas.text(spot, f"{name} {num(value)}", 12, MUTED, "rb")
        placer.reserve(box)
    edges = canvas.layer(INK, 0.55, clip=clip)
    for x in (0, glyph.advance):
        edges.line((view.x(x), clip[1]), (view.x(x), clip[3]), 1, (2, 3))

    # Guidelines: the glyph's own and the font's.
    guides = canvas.layer(GUIDE, 0.6, clip=clip)
    for guide in (*glyph.guides, *metrics.guides):
        _draw_guide(canvas, guides, guide, view, clip, placer)

    # Overlays: a tint under the glyph, their line over its fill.
    for overlay in panel.overlays:
        canvas.layer(OVERLAY[overlay.kind], 0.14, clip=clip).fill(
            overlay.ops, view.affine)
    canvas.layer(FILL, 0.8, clip=clip).fill(panel.shape.ops, view.affine)
    for overlay in panel.overlays:
        line = canvas.layer(OVERLAY[overlay.kind], clip=clip)
        dash = (7, 4) if overlay.kind == "before" else None
        line.stroke(overlay.ops, 2, view.affine, dash)
        x = view.x(overlay.advance + overlay.data.get("shift", 0))
        line.line((x, clip[1]), (x, clip[3]), 1, (6, 4))

    # Components, then the glyph's own outline.
    for part in panel.shape.parts:
        canvas.layer(COMPONENT_FILL, 0.55, clip=clip).fill(part.ops,
                                                           view.affine)
        canvas.layer(COMPONENT, clip=clip).stroke(part.ops, 1.6, view.affine)
        if part.box:
            spot = view.pt((part.box[0] + part.box[2]) / 2, part.box[3])
            _label(canvas, placer, spot, part.component.base, 12, COMPONENT,
                   8, (0, -1))
    canvas.layer(INK, clip=clip).stroke(panel.shape.own, 1.6, view.affine)

    # Zone edges again, over the fill: where an overshoot should end.
    limits = canvas.layer(ZONE, 0.55, clip=clip)
    for edge in {e for zone in metrics.zones for e in zone}:
        limits.line((clip[0], view.y(edge)), (clip[2], view.y(edge)), 1)

    # Bearings belong to the whole glyph; a zoom window has no room.
    if not focused:
        _draw_bearings(canvas, panel, view, clip)
    _draw_cuts(canvas, panel, view, clip, placer)
    _draw_points(canvas, panel, view, clip, placer, options, small)

    # Anchors.
    marks = canvas.layer(ANCHOR, clip=clip)
    for anchor in glyph.anchors:
        if not view.sees(anchor.x, anchor.y):
            continue
        spot = view.pt(anchor.x, anchor.y)
        marks.diamond(spot, 4 if small else 6)
        placer.reserve((spot[0] - 6, spot[1] - 6, spot[0] + 6, spot[1] + 6))
        text = anchor.name if small else (
            f"{anchor.name} {num(anchor.x)},{num(anchor.y)}")
        _label(canvas, placer, spot, text, 12, ANCHOR, 9, (1, 0))

    # Findings of the checks: a ring, and what it is.
    rings = canvas.layer(CHECK, clip=clip)
    for finding in data.get("checks", ()):
        if "x" not in finding or not view.sees(finding["x"], finding["y"]):
            continue
        spot = view.pt(finding["x"], finding["y"])
        rings.circle(spot, 12, outline=2)
        _label(canvas, placer, spot, finding["kind"], 12, CHECK, 15, (-1, 1))


def _numbers_line(panel: Panel) -> str:
    """Return the second title line: advance, bearings, overlays."""

    data = panel.data
    parts = [f"adv {data['advance']}", f"lsb {data['lsb']}",
             f"rsb {data['rsb']}"]
    if data["bbox"]:
        parts.append("bbox " + " ".join(str(v) for v in data["bbox"]))
    for overlay in panel.overlays:
        parts.append(f"| {overlay.kind} {overlay.label}: adv "
                     f"{num(overlay.advance)}")
    return "  ".join(parts)


def _label(canvas: Canvas, placer: Placer, spot: Pt, text: str, size: int,
           color: str, gap: float, prefer: Pt) -> bool:
    """Set a label near ``spot`` if there is room; say whether."""

    placed = placer.place(spot, text, size, gap, prefer)
    if placed is None:
        return False
    canvas.text(placed[0], text, size, color, placed[1])
    return True


def _ruler_step(scale: float, apart: float) -> int:
    """Return the tick step that keeps ticks ``apart`` pixels apart."""

    return next((s for s in RULER_STEPS if s * scale >= apart),
                RULER_STEPS[-1])


def _draw_rulers(canvas: Canvas, view: View, clip: Rect, focused: bool
                 ) -> None:
    """Draw grid lines with their coordinates along the left and bottom."""

    wx0, wy0, wx1, wy1 = view.window
    # The panel's padding belongs to the picture: extend to the clip.
    wx0 -= (view.rect[0] - clip[0]) / view.scale
    wx1 += (clip[2] - view.rect[2]) / view.scale
    wy0 -= (clip[3] - view.rect[3]) / view.scale
    wy1 += (view.rect[1] - clip[1]) / view.scale

    if view.scale >= GRID_FROM:
        units = canvas.layer(FAINT, 0.55, clip=clip)
        for x in range(math.ceil(wx0), math.floor(wx1) + 1):
            units.line((view.x(x), clip[1]), (view.x(x), clip[3]), 1)
        for y in range(math.ceil(wy0), math.floor(wy1) + 1):
            units.line((clip[0], view.y(y)), (clip[2], view.y(y)), 1)

    step = _ruler_step(view.scale, 58)
    grid = canvas.layer(FAINT, 0.9 if focused else 0.5, clip=clip)
    for x in range(math.ceil(wx0 / step) * step, math.floor(wx1) + 1, step):
        px = view.x(x)
        grid.line((px, clip[1]), (px, clip[3]), 1)
        if clip[0] + 30 < px < clip[2] - 16:
            canvas.text((px, clip[3] - 3), str(x), 11, MUTED, "mb")
    for y in range(math.ceil(wy0 / step) * step, math.floor(wy1) + 1, step):
        py = view.y(y)
        grid.line((clip[0], py), (clip[2], py), 1)
        if clip[1] + 8 < py < clip[3] - 18:
            canvas.text((clip[0] + 4, py), str(y), 11, MUTED, "lm")


def _draw_guide(canvas: Canvas, layer: Layer, guide, view: View, clip: Rect,
                placer: Placer) -> None:
    """Draw one guideline across the panel, named when it has a name."""

    wx0, wy0, wx1, wy1 = view.window
    angle = (guide.angle or 0) % 180
    if guide.x is not None and (guide.y is None or angle == 90):
        if not wx0 <= guide.x <= wx1:
            return
        a, b = (view.x(guide.x), clip[1]), (view.x(guide.x), clip[3])
        spot = (a[0] + 4, clip[1] + 16)
    elif guide.y is not None and (guide.x is None or angle == 0):
        if not wy0 <= guide.y <= wy1:
            return
        a, b = (clip[0], view.y(guide.y)), (clip[2], view.y(guide.y))
        spot = (clip[0] + 44, a[1] - 3)
    else:
        # Slanted: a long line through its point.
        reach = (wx1 - wx0) + (wy1 - wy0)
        dx = math.cos(math.radians(angle)) * reach
        dy = math.sin(math.radians(angle)) * reach
        a = view.pt(guide.x - dx, guide.y - dy)
        b = view.pt(guide.x + dx, guide.y + dy)
        spot = view.pt(guide.x, guide.y)
    layer.line(a, b, 1, (5, 4))
    if guide.name:
        name = guide.name.replace(" [locked]", "")
        if placer.is_free((spot[0], spot[1] - 12,
                           spot[0] + text_width(name, 11), spot[1])):
            placer.reserve(canvas.text(spot, name, 11, GUIDE, "lb"))


def _draw_bearings(canvas: Canvas, panel: Panel, view: View, clip: Rect
                   ) -> None:
    """Mark the side bearings under the baseline."""

    box, glyph = panel.shape.box, panel.glyph
    if box is None:
        return
    y = min(view.y(min(box[1], 0)) + 16, clip[3] - 32)
    layer = canvas.layer(MUTED, clip=clip)
    for a, b, value in ((0, box[0], panel.data["lsb"]),
                        (box[2], glyph.advance, panel.data["rsb"])):
        xa, xb = view.x(a), view.x(b)
        layer.line((xa, y), (xb, y), 1)
        for x in (xa, xb):
            layer.line((x, y - 4), (x, y + 4), 1)
        canvas.text(((xa + xb) / 2, y + 3), str(value), 11, MUTED, "ma")


def _draw_cuts(canvas: Canvas, panel: Panel, view: View, clip: Rect,
               placer: Placer) -> None:
    """Draw each cut: a line, its ink runs, and their widths."""

    sets = [(CUT, panel.data.get("cuts", ()), -1)]
    sets += [(OVERLAY[o.kind], o.data.get("cuts", ()), 1)
             for o in panel.overlays]
    for color, cuts, side in sets:
        thin = canvas.layer(color, 0.7, clip=clip)
        thick = canvas.layer(color, clip=clip)
        for cut in cuts:
            flat = cut["axis"] == "y"
            if side < 0:
                if flat:
                    y = view.y(cut["at"])
                    thin.line((clip[0], y), (clip[2], y), 1, (3, 3))
                else:
                    x = view.x(cut["at"])
                    thin.line((x, clip[1]), (x, clip[3]), 1, (3, 3))
            for (a, b), width in zip(cut["ink"], cut["widths"], strict=True):
                # The overlay's runs sit beside the line, not on it.
                shift = 5 if side > 0 else 0
                if flat:
                    y = view.y(cut["at"]) + shift
                    p, q = (view.x(a), y), (view.x(b), y)
                    middle = ((p[0] + q[0]) / 2, y)
                    prefer = (0.0, float(side))
                else:
                    x = view.x(cut["at"]) + shift
                    p, q = (x, view.y(a)), (x, view.y(b))
                    middle = (x, (p[1] + q[1]) / 2)
                    prefer = (float(side), 0.0)
                thick.line(p, q, 3)
                _label(canvas, placer, middle, str(width), 12, color, 6,
                       prefer)


def _draw_points(canvas: Canvas, panel: Panel, view: View, clip: Rect,
                 placer: Placer, options: Options, small: bool) -> None:
    """Draw handles, nodes, contour starts and point labels."""

    glyph = panel.glyph
    on_r, off_r = (3.2, 2.3) if small else (4.6, 3.3)
    handles = canvas.layer(HANDLE, clip=clip)
    off_fill = canvas.layer(PAPER, clip=clip)
    off_ring = canvas.layer(HANDLE, clip=clip)
    corners = canvas.layer(CORNER, clip=clip)
    smooths = canvas.layer(SMOOTH, clip=clip)
    starts = canvas.layer(START, clip=clip)
    centre = panel.shape.box or (0, 0, 0, 0)
    centre = view.pt((centre[0] + centre[2]) / 2, (centre[1] + centre[3]) / 2)
    with_coords = view.scale >= COORDS_FROM
    labels: list[tuple[Pt, str, str, bool]] = []

    index = 0
    for contour in glyph.contours:
        count = len(contour)
        for k, p in enumerate(contour):
            spot = view.pt(p.x, p.y)
            i = index + k
            if not view.sees(p.x, p.y, 40):
                continue
            if p.type is None:
                # A handle runs to the on-curve point it belongs to.
                for other in (contour[k - 1], contour[(k + 1) % count]):
                    if other.type is not None:
                        handles.line(spot, view.pt(other.x, other.y), 1)
                off_fill.circle(spot, off_r)
                off_ring.circle(spot, off_r, outline=1.2)
            elif p.smooth:
                smooths.circle(spot, on_r)
            else:
                corners.square(spot, on_r * 0.92)
            placer.reserve((spot[0] - on_r, spot[1] - on_r, spot[0] + on_r,
                            spot[1] + on_r))
            if p.type is None and not with_coords:
                continue
            text = f"{i}  {num(p.x)},{num(p.y)}" if with_coords else str(i)
            color = HANDLE if p.type is None else (
                SMOOTH if p.smooth else CORNER)
            labels.append((spot, text, color, p.type is not None))

        # The start: an arrow along the first segment.
        first, second = contour[0], contour[1 % count]
        if view.sees(first.x, first.y):
            a, b = view.pt(first.x, first.y), view.pt(second.x, second.y)
            reach = math.hypot(b[0] - a[0], b[1] - a[1]) or 1.0
            ux, uy = (b[0] - a[0]) / reach, (b[1] - a[1]) / reach
            gap = on_r + (9 if small else 13)
            starts.arrow((a[0] + ux * gap, a[1] + uy * gap), (ux, uy),
                         7 if small else 10, 6 if small else 9)
        index += count

    if not options.labels:
        return
    # On-curve labels first: they matter more when room is short.
    for spot, text, color, _ in sorted(labels, key=lambda item: not item[3]):
        away = (spot[0] - centre[0], spot[1] - centre[1])
        if away == (0, 0):
            away = (1.0, -1.0)
        _label(canvas, placer, spot, text, 11 if small else 12, color,
               7 if small else 9, away)


# ---------------------------------------------------------------------------
# Legend


def _draw_legend(canvas: Canvas, panels: list[Panel]) -> None:
    """Explain the markers in one line under the panels."""

    y = canvas.height - LEGEND / 2 - 3
    x = MARGIN + 6.0
    marks = {
        "corner": canvas.layer(CORNER), "smooth": canvas.layer(SMOOTH),
        "off-curve": canvas.layer(HANDLE), "start": canvas.layer(START),
        "anchor": canvas.layer(ANCHOR), "component": canvas.layer(COMPONENT),
        "zone": canvas.layer(ZONE, 0.3), "guideline": canvas.layer(GUIDE),
        "cut": canvas.layer(CUT), "finding": canvas.layer(CHECK),
    }
    entries = [("corner", "corner"), ("smooth", "smooth"),
               ("off-curve", "off-curve"), ("start", "start, direction"),
               ("anchor", "anchor"), ("zone", "alignment zone")]
    if any(p.shape.parts for p in panels):
        entries.append(("component", "component"))
    if any(p.glyph.guides or p.metrics.guides for p in panels):
        entries.append(("guideline", "guideline"))
    if any(p.data.get("cuts") for p in panels):
        entries.append(("cut", "cut: ink width"))
    if any(p.data.get("checks") for p in panels):
        entries.append(("finding", "finding"))
    kinds = {o.kind: o for p in panels for o in p.overlays}
    for kind, overlay in kinds.items():
        marks[kind] = canvas.layer(OVERLAY[kind])
        entries.append((kind, f"{kind}: {overlay.label}"))

    for kind, text in entries:
        layer, spot = marks[kind], (x + 6, y)
        if kind == "corner":
            layer.square(spot, 4.4)
        elif kind == "smooth":
            layer.circle(spot, 4.8)
        elif kind == "off-curve":
            layer.circle(spot, 3.6, outline=1.2)
        elif kind == "start":
            layer.arrow((x + 12, y), (1, 0), 10, 9)
        elif kind == "anchor":
            layer.diamond(spot, 6)
        elif kind == "finding":
            layer.circle(spot, 6, outline=2)
        elif kind == "zone":
            layer.rect((x, y - 5, x + 12, y + 5))
        else:
            dash = (4, 3) if kind in ("guideline", "before") else None
            layer.line((x - 1, y), (x + 14, y), 2, dash)
        canvas.text((x + 18, y), text, 12, INK, "lm", None)
        x += 18 + text_width(text, 12) + 16
