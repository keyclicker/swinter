"""Outlines as drawing operations, and what can be measured on them.

An outline is a list of operations, ``(op, points)``: ``M`` (move),
``L`` (line), ``Q`` (one control point, then the end point), ``C`` (two
control points, then the end point) and ``Z`` (close). `OpsPen` collects
them from anything that draws to a fontTools pen, so UFO glyphs, compiled
fonts and hand-made shapes all end up in the same form.

Measuring works on the flattened outline: polylines that stay within a
tolerance of the curves.
"""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence

from fontTools.misc.bezierTools import calcCubicBounds, calcQuadraticBounds
from fontTools.pens.basePen import BasePen

Pt = tuple[float, float]
Ops = list[tuple[str, tuple[Pt, ...]]]
Polyline = list[Pt]
Affine = tuple[float, float, float, float, float, float]
"""``(xx, xy, yx, yy, dx, dy)``, as fontTools and UFO write transforms:
``x' = xx*x + yx*y + dx``, ``y' = xy*x + yy*y + dy``."""

IDENTITY: Affine = (1, 0, 0, 1, 0, 0)


class OpsPen(BasePen):
    """A segment pen that records `Ops`.

    `BasePen` splits TrueType splines and longer curves, so every ``Q``
    has one control point and every ``C`` two.
    """

    def __init__(self, glyph_set=None) -> None:
        super().__init__(glyph_set)
        self.ops: Ops = []

    def _moveTo(self, pt):
        self.ops.append(("M", (pt,)))

    def _lineTo(self, pt):
        self.ops.append(("L", (pt,)))

    def _qCurveToOne(self, pt1, pt2):
        self.ops.append(("Q", (pt1, pt2)))

    def _curveToOne(self, pt1, pt2, pt3):
        self.ops.append(("C", (pt1, pt2, pt3)))

    def _closePath(self):
        self.ops.append(("Z", ()))

    def _endPath(self):
        self.ops.append(("Z", ()))


# ---------------------------------------------------------------------------
# Transforms


def apply(t: Affine, p: Pt) -> Pt:
    """Return ``p`` moved by ``t``."""

    xx, xy, yx, yy, dx, dy = t
    x, y = p
    return (xx * x + yx * y + dx, xy * x + yy * y + dy)


def compose(outer: Affine, inner: Affine) -> Affine:
    """Return the transform that applies ``inner``, then ``outer``."""

    a, b, c, d, e, f = inner
    xx, xy, yx, yy, dx, dy = outer
    return (
        xx * a + yx * b, xy * a + yy * b,
        xx * c + yx * d, xy * c + yy * d,
        xx * e + yx * f + dx, xy * e + yy * f + dy,
    )


def is_flipped(t: Affine) -> bool:
    """True when ``t`` mirrors, which reverses contour direction."""

    return t[0] * t[3] - t[1] * t[2] < 0


def transform_ops(ops: Ops, t: Affine) -> Ops:
    """Return ``ops`` with every point moved by ``t``."""

    if t == IDENTITY:
        return ops
    return [(op, tuple(apply(t, p) for p in pts)) for op, pts in ops]


def reverse_ops(ops: Ops) -> Ops:
    """Return ``ops`` with every contour drawn the other way round."""

    out: Ops = []
    for contour in split_contours(ops):
        start = contour[0][1][0]
        points = [start]
        kinds = []
        for op, pts in contour[1:]:
            if op == "Z":
                continue
            kinds.append((op, len(pts)))
            points.extend(pts)
        points.reverse()
        out.append(("M", (points[0],)))
        at = 1
        for op, n in reversed(kinds):
            out.append((op, tuple(points[at:at + n])))
            at += n
        out.append(("Z", ()))
    return out


def split_contours(ops: Ops) -> list[Ops]:
    """Split ``ops`` at each move."""

    out: list[Ops] = []
    for op in ops:
        if op[0] == "M":
            out.append([])
        if out:
            out[-1].append(op)
    return out


# ---------------------------------------------------------------------------
# Flattening


def _steps(second_difference: float, factor: float, tolerance: float) -> int:
    """Segments a curve needs to stay within ``tolerance``."""

    n = math.ceil(math.sqrt(factor * second_difference / tolerance))
    return max(1, min(n, 512))


def flatten(ops: Ops, tolerance: float = 0.05) -> list[Polyline]:
    """Return the contours of ``ops`` as polylines.

    Args:
        ops: The outline.
        tolerance: Largest distance between a curve and its polyline, in
            the units of ``ops``.

    Returns:
        One polyline per contour, without a repeated closing point.
    """

    out: list[Polyline] = []
    line: Polyline = []
    for op, pts in ops:
        if op == "M":
            line = [pts[0]]
            out.append(line)
        elif op == "L":
            line.append(pts[0])
        elif op == "Q":
            (x0, y0), (x1, y1), (x2, y2) = line[-1], *pts
            bend = math.hypot(x0 - 2 * x1 + x2, y0 - 2 * y1 + y2)
            n = _steps(bend, 0.25, tolerance)
            for i in range(1, n + 1):
                t = i / n
                a, b, c = (1 - t) ** 2, 2 * t * (1 - t), t * t
                line.append((a * x0 + b * x1 + c * x2,
                             a * y0 + b * y1 + c * y2))
        elif op == "C":
            (x0, y0), (x1, y1), (x2, y2), (x3, y3) = line[-1], *pts
            bend = max(math.hypot(x0 - 2 * x1 + x2, y0 - 2 * y1 + y2),
                       math.hypot(x1 - 2 * x2 + x3, y1 - 2 * y2 + y3))
            n = _steps(bend, 0.75, tolerance)
            for i in range(1, n + 1):
                t = i / n
                u = 1 - t
                a, b, c, d = u * u * u, 3 * t * u * u, 3 * t * t * u, t ** 3
                line.append((a * x0 + b * x1 + c * x2 + d * x3,
                             a * y0 + b * y1 + c * y2 + d * y3))
        elif op == "Z" and len(line) > 1 and line[-1] == line[0]:
            line.pop()
    return [line for line in out if line]


# ---------------------------------------------------------------------------
# Measuring

Box = tuple[float, float, float, float]
"""``(xMin, yMin, xMax, yMax)``."""


def bounds(ops: Ops) -> Box | None:
    """Return the exact bounding box of ``ops``, curves included."""

    boxes: list[Box] = []
    last: Pt | None = None
    for op, pts in ops:
        if op == "L" and last is not None:
            boxes.append((*last, *pts[0]))
        elif op == "Q" and last is not None:
            boxes.append(calcQuadraticBounds(last, *pts))
        elif op == "C" and last is not None:
            boxes.append(calcCubicBounds(last, *pts))
        if pts:
            last = pts[-1]
    return union(boxes)


def union(boxes: Iterable[Box | None]) -> Box | None:
    """Return the box around ``boxes``, None when there is none."""

    real = [b for b in boxes if b is not None]
    if not real:
        return None
    return (
        min(min(b[0], b[2]) for b in real),
        min(min(b[1], b[3]) for b in real),
        max(max(b[0], b[2]) for b in real),
        max(max(b[1], b[3]) for b in real),
    )


def signed_area(line: Sequence[Pt]) -> float:
    """Return the area of a closed polyline; positive when it runs
    counter-clockwise with y up."""

    total = 0.0
    for (x0, y0), (x1, y1) in zip(line, [*line[1:], line[0]], strict=True):
        total += x0 * y1 - x1 * y0
    return total / 2


def ink_runs(lines: Sequence[Polyline], axis: str, at: float
             ) -> list[tuple[float, float]]:
    """Return where a straight cut through an outline meets ink.

    The outline is filled by the non-zero winding rule, as fonts are, so
    overlapping contours and components count as one piece of ink.

    Args:
        lines: The flattened outline (`flatten`).
        axis: ``"y"`` for a horizontal cut at ``y = at``, ``"x"`` for a
            vertical one at ``x = at``.
        at: Where to cut. An edge that lies exactly on the cut counts
            for the side above it (``y``) or right of it (``x``).

    Returns:
        ``(start, end)`` along the cut for each run of ink, in order.
    """

    k = 1 if axis == "y" else 0  # the coordinate the cut fixes
    crossings: list[tuple[float, int]] = []
    for line in lines:
        for p, q in zip(line, [*line[1:], line[0]], strict=True):
            a, b = p[k], q[k]
            if (a <= at) == (b <= at):
                continue
            t = (at - a) / (b - a)
            along = p[1 - k] + t * (q[1 - k] - p[1 - k])
            crossings.append((along, 1 if b > a else -1))

    crossings.sort()
    runs: list[tuple[float, float]] = []
    winding, start = 0, 0.0
    for along, direction in crossings:
        if winding == 0:
            start = along
        winding += direction
        if winding == 0 and along > start:
            if runs and math.isclose(runs[-1][1], start, abs_tol=1e-6):
                runs[-1] = (runs[-1][0], along)
            else:
                runs.append((start, along))
    return runs
