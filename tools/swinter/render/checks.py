"""Find the marks of a badly snapped outline in one glyph.

Each check is plain geometry on the glyph's own points, with its
threshold stated; none of them knows what the designer meant. A finding
says where to look, the render shows it, a person or an agent judges.

Kinds:

- ``off-grid``: a coordinate that is not a whole number.
- ``near-line``: the top or bottom of a curve or stroke that ends 1 to
  `NEAR_LINE` units from a metric line or from an alignment zone,
  outside it. A point inside a zone is where overshoots belong.
- ``almost-straight``: a line or a curve handle 1 to `ALMOST` units
  off horizontal or vertical over at least `ALMOST_RUN` units.
- ``missing-extreme``: a curve that bulges more than `EXTREME` units
  beyond its end points, so its widest point has no node.
- ``kink``: a point flagged smooth whose neighbours are not in line
  with it, by more than `KINK` units.
- ``tiny-segment``: two on-curve neighbours closer than `TINY` units.
- ``open-contour``: a contour that is not closed.
"""

from __future__ import annotations

import math

from fontTools.misc.bezierTools import calcCubicBounds

from swinter.geometry import flatten

from .measure import line_names, num
from .sources import Glyph, Metrics, Point

NEAR_LINE = 8
ALMOST = 2
ALMOST_RUN = 24
EXTREME = 1.0
KINK = 1.0
TINY = 4


def check_glyph(glyph: Glyph, metrics: Metrics, grid: bool = True
                ) -> list[dict]:
    """Return the findings for a glyph's own contours.

    Each finding has ``kind``, ``i`` (the point's index in the glyph,
    as the render labels it), ``x`` and ``y`` (where to look: the
    point, or the spot of a missing extreme) and a ``message``.
    Components are not looked into: check the base glyph.

    Args:
        glyph: The glyph.
        metrics: Its source's metrics.
        grid: Report coordinates off the unit grid. Off for an
            interpolated glyph, where every coordinate is.
    """

    found: list[dict] = []
    index = 0
    for contour in glyph.contours:
        ids = list(range(index, index + len(contour)))
        index += len(contour)
        if contour[0].type == "move":
            found.append(_finding("open-contour", ids[0], contour[0],
                                  "the contour is open"))
        if grid:
            _off_grid(contour, ids, found)
        _near_line(contour, ids, metrics, found)
        _almost_straight(contour, ids, metrics, found)
        _missing_extremes(contour, ids, found)
        _kinks(contour, ids, found)
        _tiny_segments(contour, ids, found)

    for name, value in (("advance", glyph.advance),
                        *((f"anchor {a.name}", v) for a in glyph.anchors
                          for v in (a.x, a.y))):
        if grid and value != round(value):
            found.append({"kind": "off-grid", "message":
                          f"{name} is {num(value)}, not a whole number"})
    return found


def _finding(kind: str, i: int, p: Point, message: str) -> dict:
    return {"kind": kind, "i": i, "x": num(p.x), "y": num(p.y),
            "message": message}


def _off_grid(contour, ids, found) -> None:
    for i, p in zip(ids, contour, strict=True):
        if p.x != round(p.x) or p.y != round(p.y):
            found.append(_finding(
                "off-grid", i, p,
                f"({num(p.x)}, {num(p.y)}) is not on the unit grid"))


def _on_curve(contour) -> list[int]:
    """Positions of the on-curve points within a contour."""

    return [k for k, p in enumerate(contour) if p.type]


def _near_line(contour, ids, metrics: Metrics, found) -> None:
    """Flag tops and bottoms that just miss a metric line or a zone."""

    names = line_names(metrics)
    on = _on_curve(contour)
    for n, k in enumerate(on):
        p = contour[k]
        before = contour[on[n - 1]]
        after = contour[on[(n + 1) % len(on)]]

        # A top or bottom: no on-curve neighbour is beyond it.
        top = before.y <= p.y >= after.y
        bottom = before.y >= p.y <= after.y
        if not (top or bottom) or p.y in names:
            continue
        if any(low <= p.y <= high for low, high in metrics.zones):
            continue
        line = min(names, key=lambda value: abs(value - p.y))
        gap = p.y - line
        if 0 < abs(gap) <= NEAR_LINE:
            side = "above" if gap > 0 else "below"
            found.append(_finding(
                "near-line", ids[k], p,
                f"y {num(p.y)} is {num(abs(gap))} {side} {names[line]} "
                f"({num(line)}), outside every zone"))


def _almost_straight(contour, ids, metrics: Metrics, found) -> None:
    """Flag lines and handles that are slightly off an axis."""

    upright = metrics.italic_angle == 0
    count = len(contour)
    for k, p in enumerate(contour):
        q = contour[(k + 1) % count]
        if k == count - 1 and contour[0].type == "move":
            break
        # Two off-curve points in a row are the middle of a curve, not
        # a line or a handle.
        if not p.type and not q.type:
            continue
        dx, dy = q.x - p.x, q.y - p.y
        what = "line" if p.type and q.type else "handle"
        if 0 < abs(dy) <= ALMOST and abs(dx) >= ALMOST_RUN:
            found.append(_finding(
                "almost-straight", ids[k], p,
                f"{what} to point {ids[(k + 1) % count]} is almost "
                f"horizontal: {num(dy):+} over {num(abs(dx))}"))
        elif upright and 0 < abs(dx) <= ALMOST and abs(dy) >= ALMOST_RUN:
            found.append(_finding(
                "almost-straight", ids[k], p,
                f"{what} to point {ids[(k + 1) % count]} is almost "
                f"vertical: {num(dx):+} over {num(abs(dy))}"))


def _missing_extremes(contour, ids, found) -> None:
    """Flag cubic segments that reach beyond their end points."""

    on = _on_curve(contour)
    count = len(contour)
    for n, k in enumerate(on):
        end = on[(n + 1) % len(on)]
        between = [contour[j % count]
                   for j in range(k + 1, k + 1 + (end - k - 1) % count)]
        if contour[end].type != "curve" or len(between) != 2:
            continue
        p0, p3 = contour[k], contour[end]
        c1, c2 = between
        curve = ((p0.x, p0.y), (c1.x, c1.y), (c2.x, c2.y), (p3.x, p3.y))
        x0, y0, x1, y1 = calcCubicBounds(*curve)
        over = {
            "left": min(p0.x, p3.x) - x0, "right": x1 - max(p0.x, p3.x),
            "bottom": min(p0.y, p3.y) - y0, "top": y1 - max(p0.y, p3.y),
        }
        for side, amount in over.items():
            if amount > EXTREME:
                x, y = _outermost(curve, side)
                found.append({
                    "kind": "missing-extreme", "i": ids[k], "x": num(x),
                    "y": num(y), "message":
                    f"the curve to point {ids[end]} reaches {num(amount)} "
                    f"beyond its end points at the {side}, at "
                    f"({num(x)}, {num(y)}), no node there"})


def _outermost(curve, side: str) -> tuple[float, float]:
    """Return the point of a cubic that lies furthest to ``side``."""

    axis = 0 if side in ("left", "right") else 1
    sign = -1 if side in ("left", "bottom") else 1
    (pt,) = flatten([("M", curve[:1]), ("C", curve[1:])], 0.01)
    return max(pt, key=lambda p: sign * p[axis])


def _kinks(contour, ids, found) -> None:
    """Flag smooth points that do not lie between their neighbours."""

    count = len(contour)
    for k, p in enumerate(contour):
        if not (p.type and p.smooth):
            continue
        a, b = contour[k - 1], contour[(k + 1) % count]
        span = math.hypot(b.x - a.x, b.y - a.y)
        if span == 0 or (a.x, a.y) == (p.x, p.y) or (b.x, b.y) == (p.x, p.y):
            continue
        # Distance of the point from the line through its neighbours.
        off = abs((b.x - a.x) * (p.y - a.y) - (b.y - a.y) * (p.x - a.x)) / span
        turn = math.degrees(abs(_turn(a, p, b)))
        if off > KINK:
            found.append(_finding(
                "kink", ids[k], p,
                f"smooth point is {num(off)} off the line through its "
                f"neighbours, a turn of {turn:.1f} degrees"))


def _turn(a: Point, p: Point, b: Point) -> float:
    """Angle between the directions a to p and p to b, in radians."""

    ux, uy = p.x - a.x, p.y - a.y
    vx, vy = b.x - p.x, b.y - p.y
    return math.atan2(ux * vy - uy * vx, ux * vx + uy * vy)


def _tiny_segments(contour, ids, found) -> None:
    on = _on_curve(contour)
    if len(on) < 2:
        return
    for n, k in enumerate(on):
        end = on[(n + 1) % len(on)]
        if end == on[0] and contour[0].type == "move":
            continue
        p, q = contour[k], contour[end]
        distance = math.hypot(q.x - p.x, q.y - p.y)
        if distance < TINY:
            found.append(_finding(
                "tiny-segment", ids[k], p,
                f"point {ids[end]} is {num(distance)} away"))
