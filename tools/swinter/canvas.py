"""A drawing surface for the agent tools: PNGs a model can read.

Three jobs, three owners:

- HarfBuzz rasterizes every shape (`uharfbuzz.RasterDraw`, the same
  rasterizer ``swinter diff`` measures ink with): glyphs of a compiled
  font directly, everything else (source outlines, lines, markers)
  through a throwaway font, see `_scratch_font`.
- Pillow lays the coverage masks over each other in colour, sets the
  labels in its built-in font and writes the PNG.
- This module turns "a line", "a ring", "an outline" into paths.

A `Canvas` is a stack of `Layer` objects, painted in the order they were
made; labels go on top of all of them. One layer is one colour and one
coverage mask, so shapes of a layer never darken each other where they
overlap. Coordinates are pixels, y down, fractions welcome.
"""

from __future__ import annotations

import io
import itertools
import math
from collections.abc import Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import uharfbuzz as hb
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.t2CharStringPen import T2CharStringPen
from PIL import Image, ImageColor, ImageDraw, ImageFont

from swinter.geometry import (
    IDENTITY,
    Affine,
    Ops,
    Pt,
    flatten,
    signed_area,
    transform_ops,
)

Rect = tuple[float, float, float, float]
"""``(left, top, right, bottom)`` in pixels."""

CURVE_TOLERANCE = 0.1
"""How far a stroked curve may leave the true curve, in pixels."""

SCRATCH_UNIT = 32
"""Pixels per unit of the throwaway font. A CFF number ends at 32,768,
so this lets a shape reach a million pixels beyond the canvas, as a
glyph does at high zoom, and still keeps 1/2,000 of a pixel."""

CIRCLE = 0.5522847498
"""Handle length of a quarter circle of radius 1, as a cubic."""


@dataclass
class _Label:
    """One piece of text waiting for the final pass."""

    x: float
    y: float
    text: str
    size: int
    color: str
    anchor: str
    halo: str | None


class Layer:
    """One colour of a `Canvas`: shapes that share a coverage mask.

    Shapes are joined by the non-zero winding rule. Every method here
    draws its shape the same way round, so they add up; `fill` keeps the
    winding of the outline it is given, because that is what a font
    renderer fills. Keep outlines from different sources (two fonts, a
    glyph and markers) in separate layers.

    Args:
        color: Any colour Pillow understands, ``"#1f5fd0"``.
        opacity: 0 to 1, applied to the whole layer.
        clip: Draw only inside this rectangle; None for the whole
            canvas.
    """

    def __init__(self, color: str, opacity: float, clip: Rect | None
                 ) -> None:
        self.color = color
        self.opacity = opacity
        self.clip = clip
        self.ops: Ops = []
        self.glyphs: list[tuple[hb.Font, int, float, Pt]] = []

    # -- Outlines ------------------------------------------------------------

    def fill(self, ops: Ops, transform: Affine = IDENTITY) -> None:
        """Fill an outline, moved by ``transform`` into pixels."""

        self.ops.extend(transform_ops(ops, transform))

    def stroke(self, ops: Ops, width: float, transform: Affine = IDENTITY,
               dash: tuple[float, float] | None = None) -> None:
        """Draw an outline as a line ``width`` pixels wide.

        Args:
            ops: The outline.
            width: Line width in pixels.
            transform: From the units of ``ops`` into pixels.
            dash: ``(on, off)`` lengths in pixels for a dashed line.
        """

        for line in flatten(transform_ops(ops, transform), CURVE_TOLERANCE):
            self.polyline(line, width, closed=True, dash=dash)

    def glyph(self, font: hb.Font, gid: int, scale: float, origin: Pt
              ) -> None:
        """Fill a glyph of a compiled font at its current location.

        Args:
            font: The HarfBuzz font; its variations are respected.
            gid: Glyph id.
            scale: Pixels per font unit.
            origin: Where the glyph origin goes, in pixels.
        """

        self.glyphs.append((font, gid, scale, origin))

    # -- Lines ---------------------------------------------------------------

    def line(self, a: Pt, b: Pt, width: float = 1.0,
             dash: tuple[float, float] | None = None) -> None:
        """Draw a straight line from ``a`` to ``b``."""

        self.polyline([a, b], width, dash=dash)

    def polyline(self, points: Sequence[Pt], width: float = 1.0,
                 closed: bool = False,
                 dash: tuple[float, float] | None = None) -> None:
        """Draw connected line segments ``width`` pixels wide."""

        pairs = list(itertools.pairwise(points))
        if closed and len(points) > 2:
            pairs.append((points[-1], points[0]))
        if dash is not None:
            pairs = _dashes(pairs, *dash)
        half = width / 2
        for (x0, y0), (x1, y1) in pairs:
            length = math.hypot(x1 - x0, y1 - y0)
            if length == 0:
                continue
            nx, ny = -(y1 - y0) / length * half, (x1 - x0) / length * half
            self.polygon([(x0 + nx, y0 + ny), (x1 + nx, y1 + ny),
                          (x1 - nx, y1 - ny), (x0 - nx, y0 - ny)])

        # Round the joints of thick lines; thin ones show no gap.
        if width >= 2.5 and dash is None:
            for p in points if closed else points[1:-1]:
                self.circle(p, half)

    def arrow(self, tip: Pt, direction: Pt, length: float, width: float
              ) -> None:
        """Draw an arrow head ending at ``tip``, pointing ``direction``."""

        dx, dy = direction
        norm = math.hypot(dx, dy) or 1.0
        dx, dy = dx / norm, dy / norm
        bx, by = tip[0] - dx * length, tip[1] - dy * length
        self.polygon([tip, (bx - dy * width / 2, by + dx * width / 2),
                      (bx + dy * width / 2, by - dx * width / 2)])

    # -- Shapes --------------------------------------------------------------

    def polygon(self, points: Sequence[Pt], hole: bool = False) -> None:
        """Fill a polygon; with ``hole``, cut it out of this layer's
        shapes instead."""

        points = list(points)
        if (signed_area(points) < 0) != hole:
            points.reverse()
        self.ops.append(("M", (points[0],)))
        self.ops.extend(("L", (p,)) for p in points[1:])
        self.ops.append(("Z", ()))

    def rect(self, box: Rect, outline: float | None = None) -> None:
        """Fill a rectangle, or draw its frame ``outline`` pixels wide
        (inside the box)."""

        x0, y0, x1, y1 = box
        self.polygon([(x0, y0), (x1, y0), (x1, y1), (x0, y1)])
        if outline is not None:
            w = outline
            self.polygon([(x0 + w, y0 + w), (x1 - w, y0 + w),
                          (x1 - w, y1 - w), (x0 + w, y1 - w)], hole=True)

    def circle(self, center: Pt, radius: float,
               outline: float | None = None) -> None:
        """Fill a circle, or draw a ring ``outline`` pixels wide."""

        self._round(center, radius, hole=False)
        if outline is not None and outline < radius:
            self._round(center, radius - outline, hole=True)

    def square(self, center: Pt, half: float,
               outline: float | None = None) -> None:
        """Fill a square of side ``2 * half`` around ``center``."""

        x, y = center
        self.rect((x - half, y - half, x + half, y + half), outline)

    def diamond(self, center: Pt, half: float) -> None:
        """Fill a square standing on its corner."""

        x, y = center
        self.polygon([(x, y - half), (x + half, y), (x, y + half),
                      (x - half, y)])

    def _round(self, center: Pt, r: float, hole: bool) -> None:
        """Add a circle as four cubics, clockwise on screen for a hole."""

        x, y = center
        k = r * CIRCLE
        quarters = [
            ((x + r, y), (x + r, y + k), (x + k, y + r), (x, y + r)),
            ((x, y + r), (x - k, y + r), (x - r, y + k), (x - r, y)),
            ((x - r, y), (x - r, y - k), (x - k, y - r), (x, y - r)),
            ((x, y - r), (x + k, y - r), (x + r, y - k), (x + r, y)),
        ]
        if hole:
            quarters = [q[::-1] for q in reversed(quarters)]
        self.ops.append(("M", (quarters[0][0],)))
        self.ops.extend(("C", q[1:]) for q in quarters)
        self.ops.append(("Z", ()))


def _dashes(pairs: list[tuple[Pt, Pt]], on: float, off: float
            ) -> list[tuple[Pt, Pt]]:
    """Cut line segments into dashes; the pattern runs across joints."""

    out: list[tuple[Pt, Pt]] = []
    period, phase = on + off, 0.0
    for (x0, y0), (x1, y1) in pairs:
        length = math.hypot(x1 - x0, y1 - y0)
        if length == 0:
            continue
        ux, uy = (x1 - x0) / length, (y1 - y0) / length
        at = -phase
        while at < length:
            a, b = max(at, 0.0), min(at + on, length)
            if b > a:
                out.append(((x0 + ux * a, y0 + uy * a),
                            (x0 + ux * b, y0 + uy * b)))
            at += period
        phase = (phase + length) % period
    return out


# ---------------------------------------------------------------------------
# Canvas


class Canvas:
    """A picture in the making.

    Args:
        width: Width in pixels.
        height: Height in pixels.
        background: Fill colour.
    """

    def __init__(self, width: int, height: int, background: str = "#ffffff"
                 ) -> None:
        self.width = width
        self.height = height
        self.background = background
        self.layers: list[Layer] = []
        self.labels: list[_Label] = []

    def layer(self, color: str, opacity: float = 1.0,
              clip: Rect | None = None) -> Layer:
        """Add a layer on top of the ones made so far."""

        layer = Layer(color, opacity, clip)
        self.layers.append(layer)
        return layer

    def text(self, xy: Pt, text: str, size: int = 13, color: str = "#111111",
             anchor: str = "la", halo: str | None = "#ffffff") -> Rect:
        """Set a label; labels are painted last, over every layer.

        Args:
            xy: The anchor point in pixels.
            text: One line of text.
            size: Font size in pixels.
            color: Text colour.
            anchor: Pillow's text anchor: ``la`` puts ``xy`` at the top
                left, ``mm`` in the middle, ``rs`` at the right end of
                the baseline.
            halo: Colour of a 2 px outline that keeps the text readable
                over shapes; None for no outline.

        Returns:
            The rectangle the text covers.
        """

        self.labels.append(_Label(xy[0], xy[1], text, size, color, anchor,
                                  halo))
        return text_box(xy, text, size, anchor)

    def render(self) -> Image.Image:
        """Rasterize every layer and label into an image."""

        image = Image.new("RGB", (self.width, self.height), self.background)
        font, gids = _scratch_font(self.layers, self.height)
        for layer in self.layers:
            painted = self._mask(layer, font, gids.get(id(layer)))
            if painted is None:
                continue
            mask, corner = painted
            # Most layers are a few marks: paint only where they are.
            inked = mask.getbbox()
            if inked is None:
                continue
            mask = mask.crop(inked)
            corner = (corner[0] + inked[0], corner[1] + inked[1])
            if layer.opacity < 1:
                mask = mask.point(lambda v, o=layer.opacity: round(v * o))
            image.paste(ImageColor.getrgb(layer.color), corner, mask)

        draw = ImageDraw.Draw(image)
        for label in self.labels:
            draw.text(
                (label.x, label.y), label.text, font=_label_font(label.size),
                fill=label.color, anchor=label.anchor,
                stroke_width=2 if label.halo else 0, stroke_fill=label.halo,
            )
        return image

    def save(self, path: Path) -> None:
        """Render and write a PNG."""

        path.parent.mkdir(parents=True, exist_ok=True)
        self.render().save(path, format="PNG", compress_level=3)

    def _mask(self, layer: Layer, font: hb.Font | None, gid: int | None
              ) -> tuple[Image.Image, tuple[int, int]] | None:
        """Return a layer's coverage and the pixel it starts at."""

        if gid is None and not layer.glyphs:
            return None

        # HarfBuzz rasters with y up; the canvas has y down.
        left, top, right, bottom = layer.clip or (0, 0, self.width,
                                                  self.height)
        left, top = max(0, math.floor(left)), max(0, math.floor(top))
        right = min(self.width, math.ceil(right))
        bottom = min(self.height, math.ceil(bottom))
        w, h = right - left, bottom - top
        if w <= 0 or h <= 0:
            return None

        raster = hb.RasterDraw()
        raster.extents = hb.RasterExtents(
            x_origin=left, y_origin=self.height - bottom, width=w, height=h,
            stride=w,
        )
        if gid is not None:
            raster.transform = (SCRATCH_UNIT, 0, 0, SCRATCH_UNIT, 0, 0)
            raster.draw_glyph(font, gid)
        for glyph_font, glyph, scale, (x, y) in layer.glyphs:
            # Coordinates arrive in the font's scale, by default its
            # units per em.
            per_unit = scale * glyph_font.face.upem / glyph_font.scale[0]
            raster.transform = (per_unit, 0, 0, per_unit, x, self.height - y)
            raster.draw_glyph(glyph_font, glyph)

        buffer = raster.render().buffer
        mask = Image.frombuffer("L", (w, h), buffer, "raw", "L", w, -1)
        return mask, (left, top)


# ---------------------------------------------------------------------------
# The throwaway font


def _scratch_font(layers: list[Layer], height: int
                  ) -> tuple[hb.Font | None, dict[int, int]]:
    """Pack the paths of ``layers`` into a font HarfBuzz can rasterize.

    `uharfbuzz` 0.57 rasterizes glyphs of a font and nothing else: the
    draw callbacks of `hb_raster_draw_t` are not exposed. So the shapes
    of each layer become one glyph of a CFF font built in memory,
    `SCRATCH_UNIT` pixels per font unit, y flipped (fonts have y up).
    CFF keeps cubic curves and fractions of a unit as they are.

    Returns:
        The font, None when no layer has paths, and the glyph id of each
        layer that has, by ``id(layer)``.
    """

    with_paths = [layer for layer in layers if layer.ops]
    if not with_paths:
        return None, {}

    order = [".notdef"]
    charstrings = {".notdef": T2CharStringPen(0, None).getCharString()}
    gids: dict[int, int] = {}
    for layer in with_paths:
        pen = T2CharStringPen(0, None, roundTolerance=0)
        for op, pts in layer.ops:
            pts = [(x / SCRATCH_UNIT, (height - y) / SCRATCH_UNIT)
                   for x, y in pts]
            if op == "M":
                pen.moveTo(pts[0])
            elif op == "L":
                pen.lineTo(pts[0])
            elif op == "Q":
                pen.qCurveTo(*pts)
            elif op == "C":
                pen.curveTo(*pts)
            else:
                pen.closePath()
        name = f"layer{len(order)}"
        gids[id(layer)] = len(order)
        order.append(name)
        charstrings[name] = pen.getCharString()

    builder = FontBuilder(1000, isTTF=False)
    builder.setupGlyphOrder(order)
    builder.setupCharacterMap({})
    builder.setupCFF("SwinterScratch", {}, charstrings, {})
    # HarfBuzz draws from `CFF `, `head` and `maxp` alone; bounding
    # boxes would cost a second pass over every charstring.
    builder.font.recalcBBoxes = False
    data = io.BytesIO()
    builder.font.save(data)
    return hb.Font(hb.Face(data.getvalue())), gids


# ---------------------------------------------------------------------------
# Labels


@cache
def _label_font(size: int) -> ImageFont.FreeTypeFont:
    """Return Pillow's built-in font: the same on every system."""

    return ImageFont.load_default(size=size)


def text_box(xy: Pt, text: str, size: int = 13, anchor: str = "la") -> Rect:
    """Return the rectangle `Canvas.text` would cover."""

    box = _label_font(size).getbbox(text, anchor=anchor)
    return (xy[0] + box[0], xy[1] + box[1], xy[0] + box[2], xy[1] + box[3])


def text_width(text: str, size: int = 13) -> float:
    """Return the advance of ``text`` in pixels."""

    return _label_font(size).getlength(text)


class Placer:
    """Keeps labels from covering each other and the things they name.

    Reserve the rectangles that must stay visible, then ask `place` for
    a free spot near a point.
    """

    def __init__(self, bounds: Rect) -> None:
        self.bounds = bounds
        self.taken: list[Rect] = []

    def reserve(self, box: Rect) -> None:
        """Mark ``box`` as occupied."""

        self.taken.append(box)

    def is_free(self, box: Rect) -> bool:
        """True when ``box`` is inside the bounds and hits nothing."""

        left, top, right, bottom = box
        within = self.bounds
        if (left < within[0] or top < within[1] or right > within[2]
                or bottom > within[3]):
            return False
        return not any(left < r and right > l_ and top < b and bottom > t
                       for l_, t, r, b in self.taken)

    def place(self, point: Pt, text: str, size: int, gap: float,
              prefer: Pt = (1.0, -1.0)) -> tuple[Pt, str] | None:
        """Find room for a label next to ``point``.

        Args:
            point: What the label names.
            text: The label.
            size: Font size in pixels.
            gap: Distance between the point and the label.
            prefer: The direction to try first, e.g. away from a shape.

        Returns:
            The position and Pillow anchor to draw it with, and the spot
            is reserved; None when every side is taken.
        """

        px, py = prefer
        angle = math.atan2(py, px)
        for turn in (0, 1, -1, 2, -2, 3, -3, 4):
            a = angle + turn * math.pi / 4
            dx, dy = math.cos(a), math.sin(a)
            horizontal = "l" if dx > 0.4 else "r" if dx < -0.4 else "m"
            vertical = "t" if dy > 0.4 else "b" if dy < -0.4 else "m"
            anchor = horizontal + vertical
            xy = (point[0] + dx * gap, point[1] + dy * gap)
            left, top, right, bottom = text_box(xy, text, size, anchor)
            box = (left - 2, top - 2, right + 2, bottom + 2)
            if self.is_free(box):
                self.reserve(box)
                return xy, anchor
        return None
