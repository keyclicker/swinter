"""Compare glyph outlines and advances, as HarfBuzz draws them.

Two outlines match when they have the same drawing operations and every
point lies within the coordinate tolerance, 0 by default: a moved
point, an added or dropped contour is a difference however small.
Contour order and start points do not matter: a renderer fills the same
area either way. What a difference does to the filled shape is measured
exactly, as the area of the XOR of both (`ink_difference`).

With a shape tolerance, two static fonts may also match by shape
(`shape_mismatch`): fonts of two compilers that remove overlaps and
convert curves differently draw the same shape with other points. In a
variable font the points are behaviour too, since they interpolate, so
variable fonts are compared by points only.
"""

from __future__ import annotations

from dataclasses import dataclass

import pathops
import uharfbuzz as hb

from .font import Font

Contour = list[tuple[str, tuple[tuple[float, float], ...]]]


@dataclass
class OutlineVerdict:
    """How two outlines compare.

    Attributes:
        equal: Within tolerance, after normalizing contour order.
        max_delta: Largest point distance on either axis, when the
            structures match; None when they do not.
        reordered: Matched only after normalizing contour order or
            start points.
    """

    equal: bool
    max_delta: float | None
    reordered: bool = False


def _contours(ops) -> list[Contour]:
    """Split drawing operations into closed contours.

    Each contour is a cycle of segments, each segment ending in its on-
    curve point; the move-to point is the end of the closing segment.
    """

    out: list[Contour] = []
    current: Contour = []
    start = None
    for op, pts in ops:
        if op == "M":
            current, start = [], pts[0]
        elif op == "Z":
            if current and current[-1][1][-1] != start:
                current.append(("L", (start,)))
            if current:
                out.append(current)
            current = []
        else:
            current.append((op, pts))
    if current:
        out.append(current)
    return out


def _canonical(contours: list[Contour]) -> list[Contour]:
    """Rotate each contour to its lowest end point, then sort them."""

    canon = []
    for c in contours:
        ends = [(round(seg[1][-1][0]), round(seg[1][-1][1])) for seg in c]
        k = min(range(len(c)), key=lambda i: ends[i])
        # Start after the segment ending at the lowest point.
        rotated = c[k + 1:] + c[:k + 1]
        canon.append(rotated)
    canon.sort(key=lambda c: [(round(x), round(y)) for _, pts in c
                              for x, y in pts])
    return canon


def _structure_delta(a: list[Contour], b: list[Contour]) -> float | None:
    """Max point distance if structures match, else None."""

    if len(a) != len(b):
        return None
    delta = 0.0
    for ca, cb in zip(a, b, strict=True):
        if len(ca) != len(cb):
            return None
        for (oa, pa), (ob, pb) in zip(ca, cb, strict=True):
            if oa != ob or len(pa) != len(pb):
                return None
            for (xa, ya), (xb, yb) in zip(pa, pb, strict=True):
                delta = max(delta, abs(xa - xb), abs(ya - yb))
    return delta


def compare_outlines(ops_f, ops_r, tolerance: float) -> OutlineVerdict:
    """Compare two outlines given as `OutlinePen` operations."""

    if ops_f == ops_r:
        return OutlineVerdict(True, 0.0)

    cf, cr = _contours(ops_f), _contours(ops_r)
    delta = _structure_delta(cf, cr)
    if delta is not None and delta <= tolerance:
        return OutlineVerdict(True, delta)

    canon = _structure_delta(_canonical(cf), _canonical(cr))
    if canon is not None and canon <= tolerance:
        return OutlineVerdict(True, canon, reordered=True)
    return OutlineVerdict(False, delta if delta is not None else canon)


def outline_stats(ops) -> dict:
    """Contours, points and bounding box, for the report."""

    contours = _contours(ops)
    pts = [p for c in contours for _, ps in c for p in ps]
    if not pts:
        return {"contours": 0, "points": 0, "bbox": None}
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {
        "contours": len(contours),
        "points": len(pts),
        "bbox": [round(min(xs)), round(min(ys)), round(max(xs)),
                 round(max(ys))],
    }


def svg_path(ops) -> str:
    """Return the outline as SVG path data, in font units, y up."""

    parts = []
    for op, pts in ops:
        if op == "Z":
            parts.append("Z")
            continue
        # HarfBuzz emits one quadratic per call: control, then end point.
        coords = " ".join(f"{x:g} {y:g}" for x, y in pts)
        parts.append(f"{op} {coords}")
    return " ".join(parts)


def ink_difference(ops_f, ops_r) -> float:
    """Area inked by exactly one of two outlines, in font units².

    Exact up to skia's floating point: the XOR of both filled shapes,
    nonzero winding as TrueType fills. 0 means the same shape drawn
    with other points, such as a split edge, a merged overlap or a
    dropped contour without area.
    """

    try:
        xor = pathops.op(_skia_path(ops_f), _skia_path(ops_r),
                         pathops.PathOp.XOR)
    except pathops.PathOpsError:
        # skia bug 11958, as in `swinter.overlaps`: rounding first
        # works around it. Only the measure loses the half unit, the
        # verdict is by points.
        xor = pathops.op(_skia_path(ops_f, rounded=True),
                         _skia_path(ops_r, rounded=True),
                         pathops.PathOp.XOR)
    return abs(xor.area)


def _skia_path(ops, rounded: bool = False) -> pathops.Path:
    """Return `OutlinePen` operations as a skia path."""

    path = pathops.Path(fillType=pathops.FillType.WINDING)
    pen = path.getPen()
    for op, pts in ops:
        if rounded:
            pts = tuple((round(x), round(y)) for x, y in pts)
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
    return path


# Byte map for `bytes.translate`: A8 coverage to 0 or 1.
_HALF = bytes(1 if v >= 128 else 0 for v in range(256))


# ---------------------------------------------------------------------------
# Shape

SHAPE_GRID_UNITS = 2
"""Pixel size of the shape check, in font units.

At 1 unit the check costs about 7 times as much (31 s of CPU per font
of 2,987 glyphs, against 4.5 s) and resolves the same: over the 36
static fonts, 68,963 glyphs of other structure were at most 3 units
thick at 1 unit per pixel, 2 pixels at 2.
"""

SHAPE_LIMIT_PIXELS = 32
"""Where `shape_mismatch` stops measuring: 64 units is a broken glyph."""


def shape_mismatch(font: Font, gid_f: int, ref: Font, gid_r: int) -> float:
    """Thickness of the area inked by exactly one glyph, in font units.

    The measure behind a shape tolerance, so only as fine as its grid:
    a change thinner than a pixel may measure 0. Without a tolerance,
    outlines are compared by points and measured by `ink_difference`.

    Both glyphs are rasterized at their font's current location onto one
    grid of `SHAPE_GRID_UNITS` units per pixel; a pixel is inked from
    half coverage. The result is the side of the largest square of
    pixels that fits into the area where the two differ, times the grid:
    0 for equal shapes, the grid size for a boundary that moved by less
    than a pixel, and large for a missing contour, a filled counter or a
    glyph drawn at another weight. Capped at `SHAPE_LIMIT_PIXELS`.

    The square grows one pixel per step by eroding the difference with
    its left, upper and upper-left neighbours. The image is one big
    integer, a byte per pixel, rows of ``width`` bytes; a margin of
    `SHAPE_LIMIT_PIXELS` empty columns on the right keeps a row's start
    from eroding against the previous row's end.
    """

    ext_f = font.hb_font.get_glyph_extents(gid_f)
    ext_r = ref.hb_font.get_glyph_extents(gid_r)
    boxes = [e for e in (ext_f, ext_r) if e and e.width and e.height]
    if not boxes:
        return 0.0

    s = SHAPE_GRID_UNITS
    x0 = min(e.x_bearing for e in boxes) // s - 1
    x1 = -(-max(e.x_bearing + e.width for e in boxes) // s) + 1
    y0 = min(e.y_bearing + e.height for e in boxes) // s - 1
    y1 = -(-max(e.y_bearing for e in boxes) // s) + 1
    width = x1 - x0 + SHAPE_LIMIT_PIXELS
    extents = hb.RasterExtents(x_origin=x0, y_origin=y0, width=width,
                               height=y1 - y0, stride=width)

    images = []
    for f, gid in ((font, gid_f), (ref, gid_r)):
        raster = hb.RasterDraw()
        raster.scale_factor = (s, s)
        raster.extents = extents
        raster.draw_glyph(f.hb_font, gid)
        images.append(int.from_bytes(raster.render().buffer.translate(_HALF)))

    diff = images[0] ^ images[1]
    left, up = 8, 8 * width
    side = 0
    while diff and side < SHAPE_LIMIT_PIXELS:
        # Drop empty rows at the bottom: smaller numbers, same result.
        low = (diff & -diff).bit_length() - 1
        diff >>= (low // up) * up
        diff &= (diff >> left) & (diff >> up) & (diff >> (left + up))
        side += 1
    return float(side * s)
