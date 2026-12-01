"""Overlap removal for static TrueType fonts, clean on the integer grid.

skia-pathops merges the overlapping contours of a glyph in floating
point; a TrueType glyph stores integers. fontTools' `removeOverlaps`
rounds skia's result afterwards, and three things break (SW-44):

1. **Twists.** Where the variable font's quadratic outline crosses
   itself, the loop winds backwards. Inter Thin ``iota``: a straight
   segment of the Thin master with reversed handles, which the joint
   quadratic conversion of all masters turns into a loop of 0.08
   unit². skia keeps it as ink; rounded, it is a 1-unit petal and a
   contour of its own.
2. **Abutting contours.** Contours that only touch in floating point
   overlap by up to half a unit once rounded: Inter Display ExtraBold
   Italic ``Ƭ``, 74 unit² along a 150-unit edge.
3. **Crossing vertices.** skia puts a vertex where two edges cross.
   The nearest grid point can lie across the other edge, or leave a
   spur of the curve skia split there: Inter Regular
   ``quoteleft.ss03``, a 0.6-unit piece that rounds to a hook.

So `merge_overlaps`:

- drops twists: ink is where the outline winds as TrueType's
  clockwise contours do. A region it winds the other way is the loop
  of a contour that crosses itself, never drawn ink. A contour drawn
  backwards, which is not a loop, fails loudly;
- rounds, then resolves what overlaps the rounding made, a step at a
  time: merge again (abutting contours), or, where the nearest grid
  points recreate a crossing, move a point at it by one unit to the
  next grid point.

Every step is checked by skia itself: the result is a glyph skia's
`simplify` leaves alone, in area and in contours.
"""

from __future__ import annotations

import itertools
import math
from collections.abc import Iterable

import pathops
from fontTools.ttLib.removeOverlaps import (
    RemoveOverlapsError,
    ttfGlyphFromSkPath,
)
from fontTools.ttLib.tables._g_l_y_f import Glyph

# Relative area change below which skia's `simplify` changed nothing.
# Measured on the 37,314 simple glyphs of the 36 static fonts: float
# error on a clean outline stays under 2e-15 of the glyph's area, the
# smallest real overlap is 3e-10 of it.
AREA_TOLERANCE = 1e-12

# Steps (merge again, or a nudge) before giving up on a glyph. Of the
# 37,314 simple glyphs of the 36 static fonts, 18 need one, 3 need two.
MAX_ROUNDS = 10

# How far from a crossing that skia adds the points a nudge may move
# lie, in units: the vertices and off-curve points of the edges that
# cross there. A search window, not a criterion: every move is checked.
NUDGE_REACH = 2.0

# What `overlap` returns for a glyph without one.
NO_OVERLAP = (0, 0, 0.0)

# The eight one-unit moves on the grid, straight before diagonal.
NUDGES = sorted(
    (d for d in itertools.product((-1, 0, 1), repeat=2) if d != (0, 0)),
    key=lambda d: (abs(d[0]) + abs(d[1]), d),
)


# ---------------------------------------------------------------------------
# One glyph


def merge_overlaps(name: str, glyph: Glyph) -> Glyph | None:
    """Return ``glyph`` without overlaps, on the integer grid.

    Args:
        name: The glyph's name, for errors.
        glyph: A simple glyph; its coordinates may be floats, as the
            instancer leaves them.

    Returns:
        The new glyph, or None when the glyph, rounded as the font
        stores it, already has no overlap: keep it as it is.

    Raises:
        RemoveOverlapsError: skia fails on the glyph, a contour winds
            backwards without crossing itself, or the rounded glyph
            cannot be made free of overlaps.
    """

    path = _glyph_path(glyph)
    ink = drop_twists(_simplify(path, name), path, name)

    if _same_path(ink, path):
        stored = _copy(glyph)
        stored.coordinates.toInt()
        settled = settle(stored, name)
        return None if settled is stored else settled

    return settle(ttfGlyphFromSkPath(ink), name)


# ---------------------------------------------------------------------------
# Twists


def drop_twists(ink: pathops.Path, path: pathops.Path,
                name: str) -> pathops.Path:
    """Remove the contours of ``ink`` where ``path`` winds backwards.

    Args:
        ink: ``path`` with its overlaps merged, by nonzero winding.
        path: The glyph's own outline.
        name: The glyph's name, for errors.

    A contour of ``ink`` bounds a region of one winding sign: between
    regions of opposite sign lies a region of winding 0, so a boundary.
    The half of its area is a robust test of that sign, not a tuning
    knob: the overlap is all of the contour or none of it, up to float
    error.

    Raises:
        RemoveOverlapsError: A backward region is not the loop of a
            contour that crosses itself: a contour drawn backwards.
    """

    backward = backward_region(path)
    if not _contours(backward):
        return ink

    kept = pathops.Path()
    for contour in _contours(ink):
        inside = pathops.op(contour, backward, pathops.PathOp.INTERSECTION)
        if 2 * abs(inside.area) <= abs(contour.area):
            kept.addPath(contour)
        elif not _is_loop(contour, path):
            raise RemoveOverlapsError(
                f"{name!r}: a contour winds backwards around "
                f"{_where(contour)}; draw it clockwise")
    return kept


def backward_region(path: pathops.Path) -> pathops.Path:
    """Return where ``path`` winds against TrueType's ink, if anywhere.

    TrueType ink winds clockwise: winding +1 or more. To find the
    region of winding -k, add k clockwise boxes around the glyph: the
    region becomes winding 0, the only hole of the box. Winding changes
    by one across an edge, so no -2 without a -1: stop at the first k
    with no hole.
    """

    out = pathops.Path()
    for k in range(1, len(_contours(path)) + 1):
        shifted = pathops.Path()
        shifted.addPath(path)
        shifted.addPath(_ink_boxes(path, k))
        holes = pathops.op(_ink_boxes(path, 1), pathops.simplify(shifted),
                           pathops.PathOp.DIFFERENCE)
        if not _contours(holes):
            break
        out = pathops.op(out, holes, pathops.PathOp.UNION)
    return out


def _ink_boxes(path: pathops.Path, count: int) -> pathops.Path:
    """``count`` clockwise boxes 16 units larger than ``path`` all round."""

    x0, y0, x1, y1 = path.bounds
    x0, y0, x1, y1 = x0 - 16, y0 - 16, x1 + 16, y1 + 16
    boxes = pathops.Path()
    for _ in range(count):
        boxes.moveTo(x0, y0)
        boxes.lineTo(x0, y1)
        boxes.lineTo(x1, y1)
        boxes.lineTo(x1, y0)
        boxes.close()
    return boxes


def _is_loop(region: pathops.Path, path: pathops.Path) -> bool:
    """Is ``region`` near a contour of ``path`` that crosses itself?"""

    for contour in _contours(path):
        crosses = len(_contours(pathops.simplify(contour))) > 1
        if crosses and _boxes_meet(region.bounds, contour.bounds):
            return True
    return False


# ---------------------------------------------------------------------------
# The grid


def settle(glyph: Glyph, name: str) -> Glyph:
    """Make a rounded glyph free of overlaps; return it, or a new one.

    Returns ``glyph`` itself when it has none. Otherwise, each round
    takes the step that leaves the least overlap: merge the overlaps
    and round again (abutting contours), or move one point by one unit
    (`nudges`: where the nearest grid points recreate a crossing).
    Merging wins a tie: it moves no point off its nearest grid point.

    Raises:
        RemoveOverlapsError: No step makes the overlap smaller, or still
            overlaps after `MAX_ROUNDS`.
    """

    for _ in range(MAX_ROUNDS):
        path = _glyph_path(glyph)
        merged = _simplify(path, name)
        excess = overlap(path, merged)
        if excess == NO_OVERLAP:
            return glyph

        again = ttfGlyphFromSkPath(merged)
        steps = [((overlap(_glyph_path(again)), 0, -1), again)]
        steps += nudges(glyph, path, merged)
        (left, *_), glyph = min(steps, key=lambda step: step[0])
        if left >= excess:
            added = sorted(_points(merged) - _points(path))
            raise RemoveOverlapsError(
                f"{name!r}: no step resolves the overlap near {added[:3]}")

    raise RemoveOverlapsError(
        f"{name!r}: still overlaps after {MAX_ROUNDS} rounds")


def nudges(glyph: Glyph, path: pathops.Path, merged: pathops.Path
           ) -> list[tuple[tuple, Glyph]]:
    """Every one-unit move of a point near the overlap, with its result.

    The points that may move lie within `NUDGE_REACH` of where skia adds
    a vertex to merge the overlap: the ends and off-curve points of the
    edges that cross there.

    Returns:
        ``((overlap left, move length, point index), moved glyph)``:
        sorting picks the least overlap, then the shortest move, then
        the lowest index, so the build stays deterministic.
    """

    added = _points(merged) - _points(path)
    near = [i for i, p in enumerate(glyph.coordinates)
            if any(math.dist(p, q) <= NUDGE_REACH for q in added)]

    out = []
    for index, (dx, dy) in itertools.product(near, NUDGES):
        moved = _copy(glyph)
        x, y = moved.coordinates[index]
        moved.coordinates[index] = (x + dx, y + dy)
        key = (overlap(_glyph_path(moved)), abs(dx) + abs(dy), index)
        out.append((key, moved))
    return out


def overlap(path: pathops.Path, merged: pathops.Path | None = None
            ) -> tuple[int, int, float]:
    """How much ``path`` overlaps itself, as skia's `simplify` merges it.

    Returns:
        `NO_OVERLAP` when merging keeps every contour and the area,
        within `AREA_TOLERANCE`. Otherwise the contours merging
        removes, the points it adds (where edges cross: a spur removed
        drops its own) and the area it removes. Tuples compare, so a
        smaller one is less overlap.
    """

    if merged is None:
        merged = _simplify(path, "")
    contours = abs(len(_contours(path)) - len(_contours(merged)))
    area = abs(abs(path.area) - abs(merged.area))
    if area <= AREA_TOLERANCE * abs(path.area):
        area = 0.0
    if not contours and not area:
        return NO_OVERLAP
    return contours, len(_points(merged) - _points(path)), area


# ---------------------------------------------------------------------------
# Paths


def _simplify(path: pathops.Path, name: str) -> pathops.Path:
    """Merge overlaps, keeping the outer contours' direction.

    skia fails on some float paths with close control points
    (skia bug 11958); rounding first works around it, as fontTools'
    `removeOverlaps` does.
    """

    try:
        return pathops.simplify(path, clockwise=path.clockwise)
    except pathops.PathOpsError:
        rounded = pathops.Path()
        for verb, points in path:
            rounded.add(verb, *((round(x), round(y)) for x, y in points))
        try:
            return pathops.simplify(rounded, clockwise=path.clockwise)
        except pathops.PathOpsError as e:
            raise RemoveOverlapsError(f"{name!r}: skia fails") from e


def _glyph_path(glyph: Glyph) -> pathops.Path:
    """The skia path of a simple glyph, float coordinates kept."""

    path = pathops.Path()
    glyph.draw(path.getPen(), None)
    return path


def _contours(path: pathops.Path) -> list[pathops.Path]:
    return list(path.contours)


def _same_path(a: pathops.Path, b: pathops.Path) -> bool:
    """The same contours, in any order."""

    return {tuple(c) for c in a.contours} == {tuple(c) for c in b.contours}


def _points(path: pathops.Path) -> set[tuple[float, float]]:
    return {tuple(p) for _, points in path for p in points}


def _copy(glyph: Glyph) -> Glyph:
    copy = Glyph()
    copy.__dict__.update(glyph.__dict__)
    copy.coordinates = glyph.coordinates.copy()
    return copy


def _boxes_meet(a: Iterable[float], b: Iterable[float]) -> bool:
    ax0, ay0, ax1, ay1 = a
    bx0, by0, bx1, by1 = b
    return ax0 <= bx1 and bx0 <= ax1 and ay0 <= by1 and by0 <= ay1


def _where(path: pathops.Path) -> str:
    x0, y0, x1, y1 = path.bounds
    return f"({x0:.0f}, {y0:.0f}) to ({x1:.0f}, {y1:.0f})"
