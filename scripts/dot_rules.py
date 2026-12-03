"""SW-325, for the record: the dot rules, the third PR of the dot job.

    uv run scripts/dot_rules.py
    uv run scripts/dot_kerning.py --floors

Run once, on the sources of `6246229a`; it refuses sources whose Thin
dot of `i` is as wide as its stem already. Both styles, every master.
The numbers, and the open fonts each rule was measured on, are D-68 to
D-73.

1. The dot of `i` (`tittle`): as wide as the stem of `i`, its top on
   the capital height, one height from Thin to Regular. Every glyph
   built on `dotaccentcomb` follows by itself.
2. What draws that dot again takes its new size on its own centre
   (`drawn`): the dieresis of the Italic, the dialytika with tonos,
   the narrow dieresis of `ї`, whose dots keep their width where they
   are narrower than the stem.
3. D-56's square dots are sized anew from their round twins
   (`by_ratio`): the superscript `i j` and ten rare marks.
4. The round narrow dieresis (`narrow_round`): the height and the line
   of the round dieresis, an oval as wide as the advance of `ї` holds.
5. A dot beside a second mark (`restack`): under an accent the dots
   stand on their line, or where Inter lowered them, and the accent
   keeps its distance from their top; the Thin masters stack as the
   Regular ones. A dot over a mark or an ascender keeps its foot.
6. The dot stands flush on its stem (`flush`); a dot below hangs as
   far under the baseline as it did (`below`); `Ŀ` takes the raised
   full stop of `ŀ` for the dot of `i` it drew (`middle_dot`).
7. `top` follows a dot it sat on (`anchors`, SW-31).
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import ufoLib2
from dot_geometry import (
    MARK,
    NARROW,
    ROOM_FLOOR,
    STANDS_FOR,
    STYLES,
    fits,
    lines,
    masters,
    place,
    room,
    round_dots,
    slant,
    squared,
    weight,
)
from fontTools.misc.roundTools import otRound
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen
from ufoLib2.objects import Component, Contour, Glyph

TITTLE = "dotaccentcomb"
STEM = "idotless"
ROUND = ".round"

BOTTOM = {"Thin": 1294, "Regular": 1294, "Black": 1230,
          "DisplayThin": 1274, "Display": 1274, "DisplayBlack": 1152}
"""Where the dot of `i` starts in each weight; it ends on the capital
height. Thin has Regular's: only the width follows the stem. The gap
over the stem is 176 in text and 112 at Black, 218 and 96 in Display."""

DRAWN = (MARK, "dialytikavaria", "dieresistonos", NARROW)
"""Glyphs that draw the dot of `i` themselves, on its line."""

ROUND_GAP = {"Thin": 80, "Regular": 80, "Black": 68,
             "DisplayThin": 48, "Display": 60, "DisplayBlack": 52}
"""The white between the two round dots of `ї`, at their widest. A
round pair shows more white than its least distance: three quarters of
the square pair's."""

GROUPED = 1.15
"""D-53: the dots of two `ї` stand this many gaps apart across the two
letters."""

BY_RATIO = tuple(name for name, (part, _) in STANDS_FOR.items()
                 if part in (TITTLE, MARK))
"""D-56's glyphs whose dots stand for the dot of `i` or the dieresis."""

ON_THE_LINE = "dieresistonos_narrow"
"""`ΐ`: its dots stand on the line of the dieresis, as those of `ΰ`."""

TONOS_ROOM = 70
"""Units the tonos of `ΐ` keeps from its dots."""

NEAR = 16
"""A letter's dot Inter set this close to its line stands on it: `Ḃ`
in Display Thin, 11 units under the capitals' line."""

SUPERSCRIPT = ("i.sups", "j.sups", "i.numr")

FLUSH = 3
"""A dot within this many units of a stem's width stands flush on it."""

BELOW = ("dotbelow", "dotdblsubcomb")
"""The dot of `i`, and the dieresis, hung under the baseline."""

MIDDLE = ("Ldot", "periodcentered")
"""`Ŀ` drew its middle dot with the dot of `i` moved down; `ŀ` has the
raised full stop there, as `L·L` is typed. The capital takes it too."""

Box = tuple[float, float, float, float]


# ---------------------------------------------------------------------------
# Measuring


def dot_of(contour: Contour, lean: float) -> Box | None:
    """``contour`` as a dot: left, bottom, width, height with the lean
    taken out, or None if it is no rectangle."""

    if len(contour) != 4 or any(p.type != "line" for p in contour):
        return None
    flat = [(p.x - p.y * lean, p.y) for p in contour]
    ys = sorted({y for _, y in flat})
    if len(ys) != 2:
        return None
    low = sorted(x for x, y in flat if y == ys[0])
    high = sorted(x for x, y in flat if y == ys[1])
    if len(low) != 2 or abs(low[0] - high[0]) > 3 \
            or abs(low[1] - high[1]) > 3:
        return None
    return low[0], ys[0], low[1] - low[0], ys[1] - ys[0]


def reshape(contour: Contour, left: float, bottom: float, width: float,
            height: float, lean: float) -> None:
    """Move the four corners of a dot, keeping their order."""

    x0, y0, w, _ = dot_of(contour, lean)
    for p in contour:
        on_left = abs(p.x - p.y * lean - x0) < w / 2
        y = bottom if p.y == y0 else bottom + height
        p.x = otRound((left if on_left else left + width) + y * lean)
        p.y = otRound(y)


def stem(font: ufoLib2.Font) -> float:
    """The width of the stem of `i`."""

    return dot_of(font[STEM].contours[0], slant(font))[2]


def tittle_of(font: ufoLib2.Font) -> tuple[float, float, float]:
    """The dot of `i`: width, bottom, top."""

    _, bottom, width, height = dot_of(font[TITTLE].contours[0], slant(font))
    return width, bottom, bottom + height


def flat_dots(font: ufoLib2.Font, name: str) -> list[Box]:
    """Every rectangle ``name`` draws, parts included, left to right."""

    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    lean, out, points = slant(font), [], []
    for op, args in pen.value:
        if op in ("moveTo", "lineTo"):
            points.append(args[0])
        elif op in ("curveTo", "qCurveTo"):
            points.append(None)
        else:
            if len(points) == 4 and None not in points:
                flat = [(x - y * lean, y) for x, y in points]
                ys = sorted({otRound(y) for _, y in flat})
                xs = sorted(x for x, _ in flat)
                if len(ys) == 2 and abs(xs[0] - xs[1]) <= 3 \
                        and abs(xs[2] - xs[3]) <= 3:
                    out.append((xs[0], ys[0], xs[3] - xs[0], ys[1] - ys[0]))
            points = []
    return sorted(out)


def bounds(font: ufoLib2.Font, part: Component | Contour | Glyph):
    pen = BoundsPen(font)
    part.draw(pen)
    return pen.bounds


# ---------------------------------------------------------------------------
# 1, 2. The dot of `i` and what draws it again


def tittle(font: ufoLib2.Font) -> None:
    """Step 1 in one master."""

    lean = slant(font)
    contour = font[TITTLE].contours[0]
    left, _, width, _ = dot_of(contour, lean)
    now = stem(font)
    bottom = BOTTOM[weight(font)]
    reshape(contour, left + (width - now) / 2, bottom, now,
            font.info.capHeight - bottom, lean)


def drawn(font: ufoLib2.Font, was: tuple[float, float, float]) -> None:
    """Step 2 in one master: each dot that was the old dot of `i`, or
    narrower and as tall, takes the new line and its share of the new
    width, on its centre."""

    lean = slant(font)
    w0, b0, t0 = was
    w1, b1, t1 = tittle_of(font)
    for name in DRAWN:
        for contour in font[name].contours:
            dot = dot_of(contour, lean)
            if dot is None or (dot[1], dot[1] + dot[3]) != (b0, t0):
                continue
            left, _, width, _ = dot
            now = min(width, w1) if name == NARROW \
                else otRound(width * w1 / w0)
            if (now, b1, t1) == (width, b0, t0):
                continue                # as it stands, to the unit
            reshape(contour, left + (width - now) / 2, b1, now, t1 - b1,
                    lean)


def by_ratio(font: ufoLib2.Font) -> None:
    """Step 3 in one master: D-56's rule again, on the new dot. The
    dots of one glyph take one size, the largest that fits them all."""

    for name in BY_RATIO:
        dots = round_dots(font[name + ROUND])
        for percent in range(100, 50, -1):
            shapes = [squared(font, name, i, percent) for i in dots]
            if all(fits(font, name, i, shape)
                   for i, shape in zip(dots, shapes, strict=True)):
                break
        for i, shape in zip(dots, shapes, strict=True):
            place(font, name, i, shape)


def tonos_room(font: ufoLib2.Font) -> float:
    """The least distance from a dot of `ΐ` to its tonos."""

    lean = slant(font)
    glyph = font[ON_THE_LINE]
    rest = lines(font, glyph)[len(glyph.contours):]
    return min(room([(p.x, p.y) for p in c], rest)
               for c in glyph.contours if dot_of(c, lean))


def on_the_line(font: ufoLib2.Font, stood: float, had: float) -> bool:
    """The dots of `ΐ` go onto the line of the dieresis, where the
    tonos between them leaves them `ROOM_FLOOR`; True if they did.
    ``stood``: where their top was before the edit, ``had``: their
    room from the tonos then. Where they come under `TONOS_ROOM` and
    under what they had, the tonos rises as far as they rose: it
    keeps its distance from their top, as an accent of a stack does."""

    lean = slant(font)
    _, bottom, top = tittle_of(font)
    glyph = font[ON_THE_LINE]
    dots = [c for c in glyph.contours if dot_of(c, lean)]
    held = [[(p.x, p.y) for p in c] for c in dots]
    for contour in dots:
        left, _, width, _ = dot_of(contour, lean)
        reshape(contour, left, bottom, width, top - bottom, lean)
    now = tonos_room(font)
    if now < ROOM_FLOOR:
        for contour, points in zip(dots, held, strict=True):
            for p, (x, y) in zip(contour, points, strict=True):
                p.x, p.y = x, y
        return False
    if now < min(TONOS_ROOM, had) and top > stood:
        for part in glyph.components:
            t = part.transformation
            part.transformation = (
                t.xx, t.xy, t.yx, t.yy,
                t.dx + otRound((top - stood) * lean), t.dy + top - stood)
    return True


def runs_at(font: ufoLib2.Font, shapes: list, height: float) -> list[tuple]:
    """The ink of ``shapes`` along a line at ``height``, left to right,
    with the lean taken out."""

    lean = slant(font)
    pen = DecomposingRecordingPen(font)
    for shape in shapes:
        shape.draw(pen)
    cuts, points = [], []
    for op, args in pen.value:
        if op in ("moveTo", "lineTo", "curveTo", "qCurveTo"):
            points.append(args[-1])
        elif points:
            for a, b in zip(points, points[1:] + points[:1], strict=True):
                if (a[1] <= height) != (b[1] <= height):
                    share = (height - a[1]) / (b[1] - a[1])
                    cuts.append(a[0] + share * (b[0] - a[0]) - height * lean)
            points = []
    cuts.sort()
    return list(zip(cuts[::2], cuts[1::2], strict=False))


def superscripts(font: ufoLib2.Font, gaps: dict[str, float],
                 share: float) -> None:
    """The dot of a superscript `i j` follows the rules of the dot of
    `i` on its own stem: as wide as that stem and flush on it, the gap
    between them changed by ``share``, as that of `i` is. ``gaps``:
    the gap of each before the edit."""

    lean = slant(font)
    for name in SUPERSCRIPT:
        glyph = font[name]
        low = min(glyph.contours, key=lambda c: bounds(font, c)[1])
        (dot,) = [c for c in glyph.contours if c is not low]
        left, bottom, width, height = dot_of(dot, lean)
        head = bounds(font, low)[3]
        a, b = min(runs_at(font, [low], head - 40),
                   key=lambda run: abs(sum(run) / 2 - left - width / 2))
        foot = otRound(head + gaps[name] * share)
        reshape(dot, a, foot, otRound(b - a), height, lean)
        for anchor in glyph.anchors:
            if anchor.name == "top" and anchor.y == bottom + height:
                anchor.x += otRound((foot - bottom) * lean)
                anchor.y += foot - bottom


# ---------------------------------------------------------------------------
# 4. The round narrow dieresis


def oval(contour: Contour, lean: float) -> Box:
    """A round dot: its centre, width and height, the lean taken out."""

    on = [(p.x, p.y) for p in contour if p.type]
    cy = (min(y for _, y in on) + max(y for _, y in on)) / 2
    flat = [x - (y - cy) * lean for x, y in on]
    return ((min(flat) + max(flat)) / 2, cy, max(flat) - min(flat),
            max(y for _, y in on) - min(y for _, y in on))


def narrow_round(font: ufoLib2.Font) -> None:
    """A dot of `dieresiscomb.round`, made narrower along the lean,
    twice, on the centre line of the pair: as wide as the advance of
    `ї` holds with the dots of two letters `GROUPED` gaps apart, never
    wider than the round dieresis' own."""

    lean = slant(font)
    model = font[MARK + ROUND].contours[0]
    twin = font[NARROW + ROUND]
    cx, cy, full, _ = oval(model, lean)
    gap = ROUND_GAP[weight(font)]
    room = min(font[name + ROUND].width for name in ("yi-cy", "Yi-cy"))
    width = min(full, math.floor((room - (1 + GROUPED) * gap) / 2))
    scale = width / full

    pair = sorted(twin.contours, key=lambda c: oval(c, lean)[0])
    middle = sum(oval(c, lean)[0] + (cy - oval(c, lean)[1]) * lean
                 for c in pair) / 2
    for side, contour in zip((-1, 1), pair, strict=True):
        at = middle + side * (width + gap) / 2
        for p, q in zip(contour, model, strict=True):
            along = q.x - (q.y - cy) * lean - cx
            p.x = otRound(at + along * scale + (q.y - cy) * lean)
            p.y = q.y


# ---------------------------------------------------------------------------
# 5. A dot beside a second mark


def is_mark(name: str) -> bool:
    return name.endswith("comb") or "comb." in name or name in (
        "dotmacron.lc", "dialytikaperispomeni", "carondot.lc",
        "carondot.uc")


Stack = tuple[float, float, float]
"""Dots under an accent: their foot over the plain line, how tall they
are against the plain dot, and the accent's distance from their top."""


def restack(font: ufoLib2.Font, was: tuple[float, float, float],
            boxes: dict[str, Box | None], model: dict[str, Stack] | None
            ) -> tuple[list[str], dict[str, Stack]]:
    """Step 5 in one master; ``boxes`` are the glyphs' bounds before
    any edit. A Thin master takes the stacks of the Regular one of its
    size, ``model``: its dots are Regular's now. Returns the glyphs it
    changed and its own stacks."""

    lean = slant(font)
    _, b0, t0 = was
    _, b1, t1 = tittle_of(font)
    lift = font.info.capHeight - font.info.xHeight
    changed, stacks = [], {}

    def placed(part: Component) -> tuple[float, float] | None:
        box = boxes[part.baseGlyph]
        if box is None:
            return None
        t = part.transformation
        return box[1] * t.yy + t.dy, box[3] * t.yy + t.dy

    def move(part: Component, dy: float) -> None:
        t = part.transformation
        part.transformation = (t.xx, t.xy, t.yx, t.yy,
                               t.dx + otRound(dy * lean), t.dy + otRound(dy))

    def put(dot: Component, yy: float, bottom: float) -> None:
        """Set the dot ``yy`` tall with its foot at ``bottom``, on the
        leaning line its foot stood on."""

        t = dot.transformation
        stood = b0 * t.yy + t.dy
        dot.transformation = (
            t.xx, t.xy, t.yx, yy,
            t.dx + otRound((t.xx * (b0 - b1) + bottom - stood) * lean),
            otRound(bottom - b1 * yy))

    for glyph in font:
        if glyph.name.endswith(ROUND) or ROUND + "." in glyph.name:
            continue
        dots = [c for c in glyph.components
                if c.baseGlyph in (TITTLE, MARK, NARROW)]
        rest = [c for c in glyph.components if c not in dots]
        if not dots or glyph.name in (*BELOW, MIDDLE[0]):
            continue
        before = [tuple(c.transformation) for c in glyph.components]
        rises = []
        for dot in dots:
            t = dot.transformation
            bottom, top = b0 * t.yy + t.dy, t0 * t.yy + t.dy
            above = [c for c in rest if placed(c)
                     and placed(c)[0] >= top - 60]
            under = [c for c in rest if placed(c)
                     and placed(c)[1] <= bottom + 60]
            mark = is_mark(glyph.name)
            line = min((0, lift), key=lambda y: abs(t.dy - y))
            near = not mark and abs(t.dy - line) <= NEAR
            if t.yy == 1 and not (mark and under) and (
                    t.dy == line or near):
                # On its line, or as good as: onto it
                dot.transformation = (
                    t.xx, t.xy, t.yx, 1,
                    t.dx + otRound((line - t.dy) * lean), line)
                rise = t1 - t0 + line - t.dy
            elif mark and above and not under and model:
                # Thin, under an accent: as Regular stacks them
                foot, yy, room = model[glyph.name]
                put(dot, yy, b1 + foot)
                lowest = min(placed(c)[0] for c in above)
                rise = b1 + foot + (t1 - b1) * yy + room - lowest
            elif mark and above and not under:
                # Under an accent: on the plain line, or where Inter
                # lowered it; flattened, no taller than it was
                yy = 1.0
                if t.yy < 1:
                    yy = round(min(1.0, (top - bottom) / (t1 - b1)), 3)
                foot = bottom if bottom < b0 - 1 else b1
                put(dot, yy, foot)
                rise = foot + (t1 - b1) * yy - top
            else:
                # Over a mark or an ascender: the foot stays, and a dot
                # flattened to fit is no taller than it was
                yy = 1.0
                if t.yy < 1:
                    yy = round(min(1.0, (top - bottom) / (t1 - b1)), 3)
                put(dot, yy, bottom)
                rise = bottom + (t1 - b1) * yy - top
            rises.append((above, rise))
        # What stands on the dots keeps its distance from their top
        lifted = {}
        for part in rest:
            by = [rise for above, rise in rises if part in above]
            if by:
                lifted[id(part)] = placed(part)[0] + by[0]
                move(part, by[0])
        if is_mark(glyph.name) and lifted and len(dots) == 1:
            t = dots[0].transformation
            stacks[glyph.name] = (
                b1 * t.yy + t.dy - b1, t.yy,
                min(lifted.values()) - (t1 * t.yy + t.dy))
        if before != [tuple(c.transformation) for c in glyph.components]:
            changed.append(glyph.name)
    return changed, stacks


# ---------------------------------------------------------------------------
# 6. Flush on the stem; the dots below


def flush(font: ufoLib2.Font) -> list[str]:
    """Each lone dot of `i` over a stem of its width moves onto it."""

    lean = slant(font)
    width = tittle_of(font)[0]
    left = dot_of(font[TITTLE].contours[0], lean)[0]
    moved = []
    for glyph in font:
        parts = [c for c in glyph.components if c.baseGlyph == TITTLE]
        if len(parts) != 1 or tuple(parts[0].transformation)[:4] != (
                1, 0, 0, 1) or parts[0].transformation.dy:
            continue
        (dot,) = parts
        at = left + dot.transformation.dx
        cuts = runs_at(font, [c for c in glyph.components if c is not dot],
                       font.info.xHeight - 40)
        for a, b in cuts:
            if abs(b - a - width) <= FLUSH and abs(a - at) <= width / 2:
                by = otRound((a + b) / 2 - (at + width / 2))
                if by:
                    t = dot.transformation
                    dot.transformation = (1, 0, 0, 1, t.dx + by, 0)
                    moved.append(glyph.name)
    return moved


def below(font: ufoLib2.Font, was: tuple[float, float, float],
          regular: float) -> None:
    """A dot below is the dot of `i` moved down: its top stays where it
    hung, in Thin where Regular's hangs (``regular``). Display hangs
    by one offset at Thin and Regular and keeps it."""

    if weight(font) not in ("Thin", "Black"):
        return
    lean = slant(font)
    top = tittle_of(font)[2]
    for name in BELOW:
        part = font[name].components[0]
        t = part.transformation
        hung = regular if weight(font) == "Thin" else was[2] + t.dy
        part.transformation = (
            t.xx, t.xy, t.yx, t.yy,
            t.dx + otRound((hung - top - t.dy) * lean), otRound(hung - top))


def middle_dot(font: ufoLib2.Font, centre: tuple[float, float]) -> None:
    """`Ŀ`: the raised full stop, its middle at ``centre``, where the
    middle of the old dot was; `top` on it."""

    name, stop = MIDDLE
    glyph = font[name]
    x0, y0, x1, y1 = bounds(font, font[stop])
    dx = otRound(centre[0] - (x0 + x1) / 2)
    dy = otRound(centre[1] - (y0 + y1) / 2)
    (old,) = [c for c in glyph.components if c.baseGlyph == TITTLE]
    glyph.components[glyph.components.index(old)] = Component(
        stop, (1, 0, 0, 1, dx, dy))
    for anchor in glyph.anchors:
        if anchor.name == "top":
            anchor.x += otRound((y1 + dy - anchor.y) * slant(font))
            anchor.y = otRound(y1 + dy)


# ---------------------------------------------------------------------------
# 7. Anchors


def anchors(font: ufoLib2.Font, before: dict[str, list[Box]],
            tops: dict[str, tuple[float, float]]) -> int:
    """`top` follows the dot it sat on, or a unit under (Inter's, on
    the Black dieresis): the dot above the letter with the same centre
    in the glyph as it was and as it is. A round twin's follows its
    highest point."""

    lean, moved = slant(font), 0
    floor = font.info.xHeight
    for glyph in font:
        if glyph.name not in before and glyph.name not in tops:
            continue
        for anchor in glyph.anchors:
            if anchor.name != "top":
                continue
            if glyph.name in tops:
                was, now = tops[glyph.name]
            else:
                old = [d for d in before[glyph.name]
                       if d[1] > floor and abs(d[1] + d[3] - anchor.y) <= 1]
                new = [d for d in flat_dots(font, glyph.name)
                       if d[1] > floor]
                if not old or not new:
                    continue
                centre = old[0][0] + old[0][2] / 2
                near = min(new, key=lambda d: abs(d[0] + d[2] / 2 - centre))
                was, now = anchor.y, near[1] + near[3]
            if anchor.y == was and now != was:
                anchor.x += otRound((now - was) * lean)
                anchor.y = otRound(now)
                moved += 1
    return moved


def top_of(font: ufoLib2.Font, name: str) -> float:
    return bounds(font, font[name])[3]


# ---------------------------------------------------------------------------

MASTERS: list[ufoLib2.Font] = []
PLACES: dict[int, tuple[float, float, float]] = {}
"""The dot of `i` of each master before the edit."""

HUNG: list[float] = []
"""Where the top of Regular's dot below hangs, under the baseline."""


def edit(font: ufoLib2.Font, model: dict[str, Stack] | None
         ) -> dict[str, Stack]:
    was = PLACES[id(font)]
    boxes = {g.name: bounds(font, g) for g in font}
    before = {g.name: flat_dots(font, g.name) for g in font
              if not g.name.endswith(ROUND)}
    before = {n: dots for n, dots in before.items() if dots}
    round_names = [g.name for g in font
                   if any(c.baseGlyph == NARROW + ROUND
                          for c in g.components)] + [NARROW + ROUND]
    round_tops = {n: top_of(font, n) for n in round_names}
    gaps = {}
    for name in SUPERSCRIPT:
        low = min(font[name].contours, key=lambda c: bounds(font, c)[1])
        (dot,) = [c for c in font[name].contours if c is not low]
        gaps[name] = bounds(font, dot)[1] - bounds(font, low)[3]
    over = was[1] - font.info.xHeight
    stood = max(d[1] + d[3] for d in before[ON_THE_LINE])
    had = tonos_room(font)
    x0, y0, x1, y1 = bounds(font, next(
        c for c in font[MIDDLE[0]].components if c.baseGlyph == TITTLE))

    tittle(font)
    changed = tittle_of(font) != was
    if changed:
        drawn(font, was)
        by_ratio(font)
        stacked, stacks = restack(font, was, boxes, model)
        below(font, was, HUNG[0])
    else:
        stacked, stacks = [], {}
    middle_dot(font, ((x0 + x1) / 2, (y0 + y1) / 2))
    lined = on_the_line(font, stood, had)
    superscripts(font, gaps,
                 (tittle_of(font)[1] - font.info.xHeight) / over)
    narrow_round(font)
    moved = flush(font)
    tops = {n: (round_tops[n], top_of(font, n)) for n in round_names}
    count = anchors(font, before, tops)
    print(f"{Path(font.path).stem:27} dot {was} -> {tittle_of(font)}  "
          f"restacked {len(stacked)}  flush {moved}  anchors {count}"
          f"{'' if lined else '  the dots of ΐ stay off the line'}")
    return stacks


def main() -> None:
    for style in STYLES:
        MASTERS[:] = masters(style)
        thin = next(f for f in MASTERS if weight(f) == "Thin")
        if tittle_of(thin)[0] == stem(thin):
            sys.exit("the Thin dot of i is as wide as its stem: run it "
                     "on 6246229a")
        PLACES.clear()
        PLACES.update({id(f): tittle_of(f) for f in MASTERS})
        regular = next(f for f in MASTERS if weight(f) == "Regular")
        HUNG[:] = [tittle_of(regular)[2]
                   + regular[BELOW[0]].components[0].transformation.dy]
        models: dict[bool, dict[str, Stack]] = {}
        for font in sorted(MASTERS, key=lambda f: "Thin" in weight(f)):
            display = "Display" in weight(font)
            thin = "Thin" in weight(font)
            stacks = edit(font, models[display] if thin else None)
            if weight(font) in ("Regular", "Display"):
                models[display] = stacks
        for font in MASTERS:
            font.save(overwrite=True)


if __name__ == "__main__":
    main()
