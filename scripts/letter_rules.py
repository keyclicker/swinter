"""The letter rules: the maintainer's picks of the letters stage.

    uv run scripts/letter_rules.py

Run once, on the sources of `514a3b14`; it refuses sources whose `Я`
is drawn already. Both styles, every master, by the numbers of the
trial the maintainer picked from (L1, L3 to L7, all option A):

1. `a` (L1, `foot`): in the Black masters the foot of the stem stands
   on the whole stem, the notch between bowl and foot small and low,
   as Roboto and the Swiss grotesques fill it. Its right side is as
   drawn before, so the text drawing and the Display one stay apart.
   `a.sups` the same, at its own size. The Italic `a` is
   single-storey: nothing to fill.
2. `Я я` (L3, `drawn`): their own outlines, no longer `R` and the
   small capital `R` in a mirror: they keep Inter's straight leg
   whatever `R` gets. The Italic draws them already.
3. `Q` (L4, `tail`): a straight tail at 43 degrees that stands well
   inside the counter and about as far outside, as thick as a share
   of the stem of `O`. Ease the pairs that pulled a neighbour into
   the new tail (`space_tail`, SW-395).
4. `t` (L5, `top`): the top of the stem cut at 28 degrees (20 at
   Black), and the stem taller by half of what the cut drops: the
   middle of the cut stands where the flat top stood. `t.sups` the
   same; the marks above `t` go up with it.
5. `f t` (L6, `arms`): every arm of their bars about a tenth shorter,
   and the bars 20 to 40 units off the left edge. `f.sups t.sups`:
   arms by the same share, side bearings kept. The stroke of `ŧ` is
   as long as the bar: it loses what the bar does.
6. The bars (L7, `bars`): the pairs of `f t` before `f t` leave the
   kerning, so the bars no longer touch.
7. The group of `l` (`apart`): `ä ạ ậ ặ` and the two Cyrillic forms
   of `a` kerned on the right as the tailed `l` does. They get a group
   of their own with its pairs, so the foot of the heavy `a` holds no
   closing quote off `l д ц щ` (SW-393); `tucked-pairs.toml` has its
   tuck.

8. The tucks and the floors, as `dot_kerning.py --floors` sets them:
   `a f t` changed width and side bearings beside the quotes.

Before any of it (`keep`), what Inter drew of a letter that gets a new
shape is copied, for a switch to bring back: `t` and every glyph built
on it as `t.2` (`cv07`), `Q` as `Q.1` (`cv08`), with Inter's advances,
in the kerning groups of their defaults. The compact `t.1`, held in the
sources (SW-152), stay on Inter's stem. The feature code is written by
hand.

A leaning master is edited with the lean taken out about half the
x-height, where the Italic was sheared from the Roman. Values are per
master, by `weight()`: the Italic takes the Roman's.
"""

from __future__ import annotations

import math
import sys
import unicodedata
from itertools import product
from pathlib import Path

import dot_kerning
import ufoLib2
from dot_geometry import (
    STYLES,
    masters,
    skip_in_designspaces,
    slant,
    weight,
)
from fontTools.misc.roundTools import otRound
from fontTools.pens.pointPen import ReverseContourPointPen
from fontTools.pens.transformPen import TransformPointPen
from ufoLib2.objects import Contour, Glyph, Point

from swinter.geometry import OpsPen, flatten

Point2 = tuple[float, float]

# ---------------------------------------------------------------------------
# The numbers, per master


KEPT = {
    ".2": ("_part.t_base", "t", "t.sups"),
    ".1": ("Q",),
}
"""What Inter drew of the letters that get a new shape, by the number
its copies carry: the stem, the letter and the superior of `t` (`.1`
is Inter's compact `t`), and `Q`."""

KEPT_NOTE = "Inter's /{0} as a switch brings it back: not redrawn with /{0}"

FORMS = (".round", ".sups", ".subs")
"""The endings a glyph's number stands before: `a.1.sups`."""

SKIP = "public.skipExportGlyphs"

PART = "_part."
"""A glyph that is a part of others: its copy is in no font."""

FOOT = {
    "Black": dict(fill=34, notch=138, at=.167, tip=44, cut=8, rise=230,
                  pull=(.30, .50), room=110),
    "DisplayBlack": dict(fill=30, notch=130, at=.094, tip=40, cut=8,
                         rise=220, pull=(.30, .50), room=96),
}
"""The foot of `a` in the Black masters. fill: its left edge from the
stem's; notch: the height the underside of the bowl aims at, `INSIDE`
the foot: the notch ends where the two meet; at: where the right edge is
cut in two (Inter's point 15); tip: how far the foot reaches past the
stem; cut: the upright end of the tip; rise: where the right edge
leaves the stem; pull: its two handles, out of the tip and down the
stem; room: from the stem's right edge to the advance."""

INSIDE = 8
"""How far inside the foot the underside of the bowl aims."""

DRAWN = {"afii10049": "R", "iacyrillic": "r.sc"}
"""`Я я` and what they were a mirror of."""

DRAWN_NOTE = ("Drawn on its own, not a mirror of /{0}: whatever leg /{0} "
              "gets, this one keeps Inter's (letters stage, L3).")

TAIL = {
    "Thin": dict(low=-120, reach=-10, inside=300, thick=.90),
    "Regular": dict(low=-140, reach=-10, inside=285, thick=.80),
    "Black": dict(low=-150, reach=0, inside=255, thick=.63),
}
"""The tail of `Q`, text and Display alike. low: its lowest point;
reach: its outer corner against the right edge of `O`; inside: how far
its middle stands in the counter; thick: across it, a share of the
stem of `O`."""

TAIL_ANGLE = 43
"""Off the vertical, in degrees: the newest Swiss cut's."""

TAIL_PAIRS = ("public.kern2.A", "public.kern2.X", "Zhe-cy",
              "public.kern2.four.subs", "underscore")
"""The pairs of the group of `D` that pull ink into the tail of `Q`."""

TAIL_GAP = 40
"""The white to keep around the new tail, in units, text and Display."""

CUT = {"Thin": 28, "Regular": 28, "Black": 20, "DisplayThin": 28,
       "Display": 28, "DisplayBlack": 21}
"""The cut at the top of `t`, in degrees off the horizontal."""

RISE = .5
"""The share of the cut's drop the top of `t` goes up by."""

ROOF = 10
"""What the top of `t` keeps under the capital height, at least; a
superior stands above the capitals and has no roof."""

ARMS = {
    "f": {"Thin": (38, 39), "Regular": (50, 43), "Black": (18, 8),
          "DisplayThin": (18, 17), "Display": (23, 9),
          "DisplayBlack": (24, 10)},
    "t": {"Thin": (8, 17), "Regular": (12, 22), "Black": (4, 0),
          "DisplayThin": (4, 17), "Display": (23, 9),
          "DisplayBlack": (13, 10)},
}
"""What comes off the left and the right arm of each bar."""

ROOM = {
    "f": {"Thin": (30, 0), "Regular": (40, 0), "Black": (30, 0),
          "DisplayThin": (20, 20), "Display": (28, 12),
          "DisplayBlack": (24, 4)},
    "t": {"Thin": (30, 0), "Regular": (40, 0), "Black": (30, 0),
          "DisplayThin": (20, 10), "Display": (28, 0),
          "DisplayBlack": (24, 0)},
}
"""The left side bearing of each bar, and what its advance gains on
the right."""

UNDER = 20
"""How far under its bar the stem of `f t` is measured."""

CROSSED = {"t": ("tbar",)}
"""The forms that draw a stroke of their own, as long as the bar."""

BARS = [(f"public.kern1.{a}", f"public.kern2.{b}") for a in "ft"
        for b in "ft"]
"""The kerning that makes the bars of `ff ft tf tt` touch."""

TAILED = "public.kern1.ltail"
"""The right side of the tailed `l`, and of `д ц щ`."""

FOOTED = "public.kern1.adieresis"
"""The right side of the forms of `a` that kerned as `TAILED`."""


# ---------------------------------------------------------------------------
# Upright frame


def frame(font: ufoLib2.Font) -> tuple[float, float]:
    """The lean of a master and the height it was sheared about."""

    return slant(font), font.info.xHeight / 2


def upright(font: ufoLib2.Font, contour: Contour) -> list[Point2]:
    """A contour's points with the lean taken out."""

    lean, middle = frame(font)
    return [(p.x - (p.y - middle) * lean, p.y) for p in contour.points]


def place(font: ufoLib2.Font, contour: Contour,
          points: list[Point2]) -> None:
    """Move a contour's points to upright ``points``, leaning again."""

    lean, middle = frame(font)
    for point, (x, y) in zip(contour.points, points, strict=True):
        point.x, point.y = otRound(x + (y - middle) * lean), otRound(y)


def build(font: ufoLib2.Font, points: list[tuple]) -> Contour:
    """A contour from upright (x, y, kind) points, leaning; `kind` is
    "line", "curve" or "off"."""

    lean, middle = frame(font)
    return Contour([
        Point(otRound(x + (y - middle) * lean), otRound(y),
              None if kind == "off" else kind)
        for x, y, kind in points])


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def meets(curve: list[Point2], x: float) -> float:
    """Where a cubic that runs to the right reaches ``x``: its `t`."""

    low, high = 0.0, 1.0
    for _ in range(40):
        t = (low + high) / 2
        low, high = (t, high) if split(*curve, t)[3][0] < x else (low, t)
    return low


def split(a, b, c, d, t: float) -> list[Point2]:
    """A cubic cut in two at ``t``: the seven points of both halves."""

    def mix(p, q):
        return (lerp(p[0], q[0], t), lerp(p[1], q[1], t))

    ab, bc, cd = mix(a, b), mix(b, c), mix(c, d)
    abc, bcd = mix(ab, bc), mix(bc, cd)
    return [a, ab, abc, mix(abc, bcd), bcd, cd, d]


def polygons(font: ufoLib2.Font, name: str) -> list[list[Point2]]:
    """A glyph flattened, parts included, the lean taken out."""

    lean, middle = frame(font)
    pen = OpsPen(font)
    font[name].draw(pen)
    return [[(x - (y - middle) * lean, y) for x, y in poly]
            for poly in flatten(pen.ops, 0.5)]


def runs(polys: list[list[Point2]], y: float) -> list[Point2]:
    """The runs of ink along the line at height ``y``, nonzero."""

    hits = []
    for poly in polys:
        for a, b in zip(poly, poly[1:] + poly[:1], strict=True):
            if (a[1] <= y) != (b[1] <= y):
                x = a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                hits.append((x, 1 if b[1] > a[1] else -1))
    out, winding, start = [], 0, 0.0
    for x, turn in sorted(hits):
        if winding == 0:
            start = x
        winding += turn
        if winding == 0:
            out.append((start, x))
    return out


# ---------------------------------------------------------------------------
# What is built on a glyph


def is_letter(font: ufoLib2.Font, name: str) -> bool:
    """Is a glyph a letter, by the character of its plain form: the
    name before the first ending (`tbar.2`, `t.subs`)."""

    plain = name.split(".")[0]
    return plain in font and any(
        unicodedata.category(chr(code)).startswith("L")
        for code in font[plain].unicodes)


def users(font: ufoLib2.Font, name: str) -> list[Glyph]:
    """The forms of ``name``: the letters built on it, wherever they
    set it. Its accented forms, round twins, the subscript of a
    superior, `ŧ`; not a sign that holds it beside another (`₧`)."""

    return [g for g in font if is_letter(font, g.name) and any(
        c.baseGlyph == name and tuple(c.transformation)[:4] == (1, 0, 0, 1)
        for c in g.components)]


def placed(font: ufoLib2.Font, name: str, dx: float = 0, dy: float = 0
           ) -> list[tuple[Glyph, float, float]]:
    """``name`` and the glyphs built on it as it is drawn, at any
    depth: each with where it sets ``name``."""

    out = [(font[name], dx, dy)]
    for glyph in font:
        for part in glyph.components:
            t = part.transformation
            if part.baseGlyph == name and tuple(t)[:4] == (1, 0, 0, 1):
                out += placed(font, glyph.name, dx + t.dx, dy + t.dy)
    return out


def move_anchor(font: ufoLib2.Font, name: str, anchor: str,
                dx: float, dy: float) -> int:
    """Move an anchor of ``name``, its written-out copy in the glyphs
    built on it (`top_2` in a glyph of two letters), and the marks
    those set on it. The count of marks."""

    (old,) = [a for a in font[name].anchors if a.name == anchor]
    home = (old.x, old.y)
    moved = 0
    for glyph, x, y in placed(font, name):
        at = (home[0] + x, home[1] + y)
        for a in glyph.anchors:
            if a.name.split("_")[0] == anchor and (a.x, a.y) == at:
                a.x, a.y = otRound(a.x + dx), otRound(a.y + dy)

        for part in glyph.components:
            mark = font[part.baseGlyph]
            tie = [a for a in mark.anchors if a.name == "_" + anchor]
            t = part.transformation
            if tie and (t.dx + tie[0].x, t.dy + tie[0].y) == at:
                part.transformation = (t.xx, t.xy, t.yx, t.yy,
                                       otRound(t.dx + dx), otRound(t.dy + dy))
                moved += 1
    return moved


def set_width(font: ufoLib2.Font, name: str, width: int) -> None:
    """A new advance for ``name``; its forms gain what it gains."""

    wider = width - font[name].width
    for glyph in [font[name], *users(font, name)]:
        glyph.width += wider


def shift(font: ufoLib2.Font, name: str, dx: int, wider: int) -> None:
    """Move the ink of ``name`` right by ``dx`` and widen its advance
    by ``wider``. A form of it moves along, its own strokes and marks
    too; any other glyph that holds it keeps it where it stood."""

    def move(glyph: Glyph, skip: str = "") -> None:
        for contour in glyph.contours:
            for p in contour.points:
                p.x += dx
        for part in glyph.components:
            if part.baseGlyph != skip:
                t = part.transformation
                part.transformation = (t.xx, t.xy, t.yx, t.yy, t.dx + dx, t.dy)
        for a in glyph.anchors:
            a.x += dx

    forms = users(font, name)
    held = [part for glyph in font if glyph not in forms
            for part in glyph.components if part.baseGlyph == name]

    move(font[name])
    font[name].width += wider
    for glyph in forms:
        move(glyph, skip=name)
        glyph.width += wider

    for part in held:
        t = part.transformation
        part.transformation = (t.xx, t.xy, t.yx, t.yy,
                               otRound(t.dx - dx * t.xx), t.dy)


# ---------------------------------------------------------------------------
# 0. What Inter drew, kept


def kept_name(name: str, number: str) -> str:
    """The name of the copy of ``name``: its number stands before the
    ending of a round twin or a superior."""

    for ending in FORMS:
        if name.endswith(ending):
            return kept_name(name.removesuffix(ending), number) + ending
    return name + number


def built_on(font: ufoLib2.Font, drawn: tuple[str, ...]) -> list[str]:
    """``drawn`` and every glyph built on them, at any depth."""

    found = set(drawn)
    while True:
        more = {glyph.name for glyph in font
                if any(c.baseGlyph in found for c in glyph.components)}
        if more <= found:
            return sorted(found)
        found |= more


def after(names: list[str], name: str, number: str) -> int:
    """Where the copy of ``name`` stands in a list of glyphs: behind
    the glyph and its copies of a lower number."""

    lower = [kept_name(name, f".{n}") for n in range(1, int(number[1:]))]
    return max(names.index(n) for n in (name, *lower) if n in names) + 1


def keep(font: ufoLib2.Font, drawn: tuple[str, ...], number: str
         ) -> dict[str, str]:
    """Copy ``drawn`` and the glyphs built on them, as they are now:
    each copy with its default's advance, anchors, kerning groups and
    pairs, built on the copies. A glyph no font holds is no default:
    it moves to the copy of its part. The copies, by their default."""

    lib = font.lib
    held = set(lib[SKIP])
    forms = built_on(font, drawn)
    copies = {name: kept_name(name, number) for name in forms
              if name in drawn or name not in held}

    def swap(glyph: Glyph) -> None:
        for part in glyph.components:
            part.baseGlyph = copies.get(part.baseGlyph, part.baseGlyph)

    for name in forms:
        if name not in copies:
            swap(font[name])
            continue

        copy = font.newGlyph(copies[name])
        copy.copyDataFromGlyph(font[name])
        copy.unicodes = []
        swap(copy)
        if name in drawn:
            note = KEPT_NOTE.format(name)
            copy.note = f"{copy.note}\n{note}" if copy.note else note

        # Where the glyph is named, its copy is
        order = lib["public.glyphOrder"]
        order.insert(after(order, name, number), copies[name])
        names = lib["public.postscriptNames"]
        if name in names:
            names[copies[name]] = kept_name(names[name], number)
        kinds = lib["public.openTypeCategories"]
        if name in kinds:
            kinds[copies[name]] = kinds[name]
        if name.startswith(PART):
            lib[SKIP].append(copies[name])
        for members in font.groups.values():
            if name in members:
                members.insert(after(members, name, number), copies[name])

    # A pair that names a glyph holds for its copy
    for pair, value in list(font.kerning.items()):
        for both in product(*((name, copies[name]) if name in copies
                              else (name,) for name in pair)):
            font.kerning[both] = value
    return copies


# ---------------------------------------------------------------------------
# 1. The foot of `a`


def foot(font: ufoLib2.Font, name: str) -> tuple[int, int] | None:
    """Redraw points 1 to 18 of the outer contour of ``name``: the
    underside of the bowl, the notch, the foot. The notch is a corner:
    the contour laps over itself nowhere. `a.sups` takes the numbers
    of `a` scaled by its stem and its height. The advance, before and
    after."""

    p = FOOT.get(weight(font))
    if p is None or slant(font):
        return None

    glyph, model = font[name], font["a"]
    old = upright(font, glyph.contours[0])
    stem = old[19][0]
    stem_left = max(x for x, _ in upright(font, glyph.contours[1]))

    # A superior `a`: the same drawing smaller, on a raised baseline
    a = upright(font, model.contours[0])
    sx = (stem - stem_left) / (a[19][0] - max(
        x for x, _ in upright(font, model.contours[1])))
    sy = (old[21][1] - old[0][1]) / (a[21][1] - a[0][1])
    base = old[0][1] - a[0][1] * sy

    def at(x: float, y: float) -> Point2:
        return (x, base + y * sy)

    tip, cut, rise = stem + p["tip"] * sx, p["cut"], p["rise"]
    left, top = stem_left + p["fill"] * sx, p["notch"]

    # The underside of the bowl: up into the notch, at a slope, as far
    # as the left edge of the foot
    low = (old[0][0], (old[0][1] - base) / sy)
    aim = (left + INSIDE * sx, top)
    whole = [low, (lerp(low[0], aim[0], .46), low[1]),
             (aim[0] - top * .42 * sx, lerp(low[1], top, .12)), aim]
    _, *under, apex = split(*whole, meets(whole, left))[:4]
    apex = (left, apex[1])

    # The left edge of the foot: a straight line from the notch down
    # to a corner, in five equal steps
    heel = (left + 12 * sx, 0)
    edge_left = [(lerp(apex[0], heel[0], step / 5),
                  lerp(apex[1], heel[1], step / 5)) for step in range(1, 5)]

    # The right side, from the tip up into the stem: one curve, cut in
    # two where Inter's tail has its point 15, so the handles of that
    # point stay in line at every weight between
    out, down = p["pull"]
    edge = split((tip, cut), (lerp(tip, stem, out), cut + (rise - cut) * .16),
                 (stem, lerp(rise, cut, down)), (stem, rise), p["at"])

    drawn = [*under, apex, *edge_left, heel, (lerp(heel[0], tip, 1 / 3), 0),
             (lerp(heel[0], tip, 2 / 3), 0), (tip, 0), *edge]
    place(font, glyph.contours[0],
          [old[0], *(at(x, y) for x, y in drawn), *old[19:]])

    # The ends of the straight runs are corners, not Inter's curve
    for corner in (5, 8):
        glyph.contours[0].points[corner].smooth = False

    # The ogonek hangs from the tip, as high as Inter joined it to the
    # tail, but no higher than the tip's upright end: it laps into the
    # foot and no corner of it stands out
    if any(a.name == "ogonek" for a in glyph.anchors):
        (anchor,) = [a for a in glyph.anchors if a.name == "ogonek"]
        height = min(anchor.y - base, cut * sy)
        move_anchor(font, name, "ogonek", otRound(tip) - anchor.x,
                    otRound(base + height) - anchor.y)

    was = glyph.width
    set_width(font, name, otRound(stem + p["room"] * sx))
    return was, glyph.width


# ---------------------------------------------------------------------------
# 2. `Я я`: drawn


def drawn(font: ufoLib2.Font) -> list[str]:
    """Draw each of `Я я` as the outline of its mirror. The names
    drawn: none where the master draws them already."""

    done = []
    for name, model in DRAWN.items():
        glyph = font[name]
        if not glyph.components:
            continue
        (part,) = glyph.components
        assert part.baseGlyph == model, name

        # A mirror turns a contour round: draw it back the other way
        pen = TransformPointPen(ReverseContourPointPen(glyph.getPointPen()),
                                tuple(part.transformation))
        glyph.components.clear()
        font[model].drawPoints(pen)
        note = DRAWN_NOTE.format(model)
        glyph.note = f"{glyph.note}\n{note}" if glyph.note else note
        done.append(name)
    return done


# ---------------------------------------------------------------------------
# 3. The tail of `Q`


def tail(font: ufoLib2.Font) -> dict:
    """Draw the tail of `Q` again, its 8 points: a straight bar at
    `TAIL_ANGLE`, square ends, through the stroke of `O`."""

    p = TAIL[weight(font).removeprefix("Display") or "Regular"]
    bowl = polygons(font, "O")
    right = max(x for poly in bowl for x, _ in poly)
    middle = max(y for poly in bowl for _, y in poly) / 2
    stroke = runs(bowl, middle)[0]
    thick = (stroke[1] - stroke[0]) * p["thick"]

    turn = math.radians(TAIL_ANGLE)
    along, across = (math.sin(turn), -math.cos(turn)), \
        (math.cos(turn), math.sin(turn))

    def move(point: Point2, way: Point2, far: float) -> Point2:
        return (point[0] + way[0] * far, point[1] + way[1] * far)

    upper = (right + p["reach"], p["low"] + thick * across[1])
    lower = move(upper, across, -thick)

    # Up the middle of the tail: through the stroke, then `inside`
    middle_end, far, entered = move(upper, across, -thick / 2), 0, False
    while far < 2000:
        far += 2
        x, y = move(middle_end, along, -far)
        inked = any(a <= x <= b for a, b in runs(bowl, y))
        if entered and not inked:
            break
        entered = entered or inked
    long = far + p["inside"]

    inner_lower = move(lower, along, -long)
    inner_upper = move(upper, along, -long)

    def third(a: Point2, b: Point2, t: float) -> tuple:
        return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), "line")

    (_,) = font["Q"].contours
    font["Q"].contours[0] = build(font, [
        (*inner_lower, "line"),
        third(inner_lower, lower, 1 / 3), third(inner_lower, lower, 2 / 3),
        (*lower, "line"), (*upper, "line"),
        third(upper, inner_upper, 1 / 3), third(upper, inner_upper, 2 / 3),
        (*inner_upper, "line")])
    return dict(thick=thick, inside=p["inside"], long=long)


def space_tail(fonts: list[ufoLib2.Font],
               lines: list[list[dot_kerning.Inks]]) -> None:
    """Ease the tucks of `Q` alone, never past zero. `Q.1` under `cv08`
    stays with the pairs of `D` (D-121)."""

    font = fonts[0]
    held = font.lib[SKIP]
    for right in TAIL_PAIRS:
        # Ж belongs to X but has its own pair with D, hence with Q too.
        members = font.groups.get(right, [right])
        pairs = [dot_kerning.Spaced("Q", name, TAIL_GAP)
                 for name in members if name not in held
                 and (name == right or name not in TAIL_PAIRS)]

        values = [master.kerning["public.kern1.D", right] for master in fonts]
        for line in lines:
            values = dot_kerning.settle(
                line, lambda _, pairs=pairs: pairs, values, [0] * len(fonts))
        for master, value in zip(fonts, values, strict=True):
            master.kerning["Q", right] = value


# ---------------------------------------------------------------------------
# 4. The top of `t`


def cut_top(font: ufoLib2.Font, stem: Contour, bar_top: float,
            roof: float = math.inf) -> float:
    """Cut the top of a stem of `t`, points 0 (left) and 15 (right),
    and raise it, no higher than ``roof``. How far its right corner
    went up."""

    old = upright(font, stem)
    width = old[15][0] - old[0][0]
    drop = min(width * math.tan(math.radians(CUT[weight(font)])),
               old[0][1] - bar_top)
    up = min(drop * RISE, roof - old[15][1])

    new = list(old)
    new[0] = (old[0][0], old[0][1] + up - drop)
    new[15] = (old[15][0], old[15][1] + up)
    place(font, stem, new)
    return up


def top(font: ufoLib2.Font) -> dict:
    """Step 4 in one master: `t` through its stem `_part.t_base`, and
    `t.sups`; the marks above go up along the lean."""

    lean = slant(font)
    out = {}
    bar_top = max(p.y for p in font["t"].contours[0].points)
    up = cut_top(font, font["_part.t_base"].contours[0], bar_top,
                 font.info.capHeight - ROOF)
    for anchor in ("top", "raccent"):
        # From where the anchor is first written: the stem, or `t`
        home = next(name for name in ("_part.t_base", "t")
                    if any(a.name == anchor for a in font[name].anchors))
        out[anchor] = move_anchor(font, home, anchor, up * lean, up)
    out["t"] = up

    sups = font["t.sups"]
    bar_top = max(p.y for p in sups.contours[1].points)
    up = cut_top(font, sups.contours[0], bar_top)
    for anchor in ("top", "raccent"):
        move_anchor(font, "t.sups", anchor, up * lean, up)
    out["t.sups"] = up
    return out


# ---------------------------------------------------------------------------
# 5. The arms of `f t`


def bar_left(font: ufoLib2.Font, bar: Contour) -> float:
    """A bar's left edge, as the Roman has it."""

    return min(x for x, _ in upright(font, bar))


def shorten(font: ufoLib2.Font, bar: Contour, left: float,
            right: float) -> None:
    """Take ``left`` and ``right`` off the ends of a bar."""

    points = upright(font, bar)
    west = min(x for x, _ in points)
    east = max(x for x, _ in points)
    place(font, bar, [
        (x + left, y) if x < west + 2 else (x - right, y) if x > east - 2
        else (x, y) for x, y in points])


def stem_width(font: ufoLib2.Font, name: str, bar: Contour) -> float:
    """The stem of `f` or `t`, just under its bar: no hook is there."""

    under = min(p.y for p in bar.points) - UNDER
    ((left, right),) = runs(polygons(font, name), under)
    return right - left


def span(font: ufoLib2.Font, name: str) -> Point2:
    """The left and right end of a glyph's ink, the lean taken out."""

    xs = [x for poly in polygons(font, name) for x, _ in poly]
    return min(xs), max(xs)


def arms(font: ufoLib2.Font) -> dict:
    """Step 5 in one master: the bars of `f t`, their side bearings,
    and those of `f.sups t.sups`. The advances, before and after."""

    key, out = weight(font), {}
    for name in "ft":
        bar = font[name].contours[0]
        was = font[name].width
        shorten(font, bar, *ARMS[name][key])
        for form in CROSSED.get(name, ()):
            (stroke,) = font[form].contours
            shorten(font, stroke, *ARMS[name][key])
        left, right = ROOM[name][key]
        dx = otRound(left - bar_left(font, bar))
        shift(font, name, dx, dx + right)
        out[name] = (was, font[name].width)

        # The superior: the same share of its stem; its side bearings
        # stay, so it moves left by what its left arm loses
        sups = f"{name}.sups"
        small = font[sups].contours[1]
        share = stem_width(font, sups, small) / stem_width(font, name, bar)
        cut_left, cut_right = (otRound(v * share) for v in ARMS[name][key])

        west, east = span(font, sups)
        shorten(font, small, cut_left, cut_right)
        now_west, now_east = span(font, sups)

        dx = otRound(west - now_west)
        shift(font, sups, dx, dx + otRound(now_east - east))
        out[sups] = (otRound(east - west), otRound(now_east - now_west))
    return out


# ---------------------------------------------------------------------------
# 6. The bars


def bars(font: ufoLib2.Font) -> dict:
    """Take the pairs of the bars out of the kerning."""

    return {pair: font.kerning.pop(pair) for pair in BARS
            if pair in font.kerning}


# ---------------------------------------------------------------------------
# 7. The group of `l`


def apart(font: ufoLib2.Font) -> list[str]:
    """Give the forms of `a` in `TAILED` their group, `FOOTED`, with
    every pair of `TAILED`. The forms: none in the Italic, where `a`
    has its own group."""

    forms = [name for name in font.groups[TAILED]
             if "a" in [part.baseGlyph for part in font[name].components]]
    if not forms:
        return forms

    font.groups[TAILED] = [name for name in font.groups[TAILED]
                           if name not in forms]
    font.groups[FOOTED] = forms
    for (first, second), value in list(font.kerning.items()):
        if first == TAILED:
            font.kerning[(FOOTED, second)] = value
    return forms


# ---------------------------------------------------------------------------


def edit(font: ufoLib2.Font) -> None:
    copies = {name: copy for number, drawn in KEPT.items()
              for name, copy in keep(font, drawn, number).items()}
    sizes = {name: foot(font, name) for name in ("a", "a.sups")}
    done = drawn(font)
    q = tail(font)
    t = top(font)
    widths = arms(font)
    pairs = bars(font)
    footed = apart(font)
    print(f"{Path(font.path).stem:27} a {sizes['a']} a.sups "
          f"{sizes['a.sups']}  drawn {done}  Q tail {q['thick']:.0f} "
          f"thick, {q['long']:.0f} long  t up {t['t']:.0f}, sups "
          f"{t['t.sups']:.0f}, marks {t['top']}+{t['raccent']}  "
          f"widths {widths}  pairs out {pairs}  footed {footed}  "
          f"kept {' '.join(copies.values())}")


def main() -> None:
    regular = ufoLib2.Font.open("sources/Swinter-Regular.ufo")
    if not regular["afii10049"].components:
        sys.exit("Я is drawn already: run it on 514a3b14")

    for style in STYLES:
        fonts = masters(style)
        for font in fonts:
            edit(font)
        for font in fonts:
            font.save(overwrite=True)

    # The copies of the parts are in no font: no designspace's either
    skip_in_designspaces([kept_name(name, number)
                          for number, drawn in KEPT.items()
                          for name in drawn if name.startswith(PART)])

    # 8. The tucks and the floors
    for style in STYLES:
        fonts, lines = dot_kerning.lines_of(style)
        space_tail(fonts, lines)
        dot_kerning.tucks(fonts, lines, dot_kerning.retaken(fonts))
        dot_kerning.floors(fonts, lines)
        for font in fonts:
            font.save(overwrite=True)


if __name__ == "__main__":
    main()
