"""SW-296, for the record: the dot geometry, the first PR of the dot job.

    uv run scripts/dot_geometry.py

Run once, on the sources of `d4b003b2`; it refuses sources that have
`dieresiscomb.narrow`. Both styles, every master. The numbers, and the
open fonts each rule was measured on, are D-53 to D-58.

1. A narrow dieresis for `ї Ї ϊ Ϊ` and the serif `Ї`
   (`narrow_dieresis`): the part `dieresiscomb.narrow` and its round
   twin, in no font by themselves; each letter is its plain letter
   and that mark, `ї Ї` with room on both sides. They kern as their
   plain letters (`regroup`), with a floor under the capitals that
   reach over them (`floor`). Latin `ï Ï` are not touched.
2. Square forms for the round dots D-40 left (`square_dots`): today's
   drawing stays as `X.round`, each round dot of `X` becomes a
   rectangle on its centre, sized as the square part it stands for is
   to its round one; `¡` in capitals is the square `¡` raised. In
   the Black masters `ͼ ͽ` get one size and mirrored places.
3. A capital `¿` (`capital_questiondown`).
4. `ỵ Ͽ Ͼ ʘ` eased in the Black masters (`ease_black`).
5. The round tabular raised colon as high as the proportional one
   (`raise_tabular_colon`).
6. Feature code: an `ss04` rule for each new round twin, `¿` in `case`.
"""

from __future__ import annotations

import copy
import math
import re
import sys
from pathlib import Path

import ufoLib2
from complete_twins import Rules, add, follow
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.roundTools import otRound
from fontTools.pens.recordingPen import DecomposingRecordingPen
from ufoLib2.objects import Anchor, Component, Contour, Glyph, Point

from swinter.geometry import OpsPen, Polyline, flatten

SOURCES = Path("sources")
FEATURES = SOURCES / "features"
STYLES = ("Roman", "Italic")
SKIPPED = "public.skipExportGlyphs"

Box = tuple[float, float, float, float]


def weight(font: ufoLib2.Font) -> str:
    """A master's name without its slope: `BlackItalic` is `Black`."""

    name = Path(font.path).stem.removeprefix("Swinter-")
    return name.removesuffix("Italic") or "Regular"


def slant(font: ufoLib2.Font) -> float:
    """Units a point moves right per unit up, by the italic angle."""

    return math.tan(math.radians(-(font.info.italicAngle or 0)))


def outlines(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """``name``'s contours, parts included, as lists of on-curve points."""

    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    out, points = [], []
    for op, args in pen.value:
        points += args[-1:]
        if op in ("closePath", "endPath"):
            out.append(points)
            points = []
    return out


def box(points: list[tuple]) -> Box:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def rectangle(x0: int, y0: int, w: int, h: int, shear: int = 0,
              clockwise: bool = False) -> Contour:
    """A square dot ``w`` by ``h`` from its lower left corner; its top
    stands ``shear`` units right of its bottom, as the style leans."""

    corners = [(x0, y0), (x0 + w, y0), (x0 + w + shear, y0 + h),
               (x0 + shear, y0 + h)]
    if clockwise:
        corners = [corners[0], *reversed(corners[1:])]
    return Contour([Point(x, y, "line") for x, y in corners])


def _to_segment(p: tuple, a: tuple, b: tuple) -> float:
    """The distance from the point ``p`` to the segment ``a`` ``b``."""

    ax, ay, bx, by = b[0] - a[0], b[1] - a[1], p[0] - a[0], p[1] - a[1]
    length = ax * ax + ay * ay
    t = max(0.0, min(1.0, (ax * bx + ay * by) / length)) if length else 0.0
    return math.hypot(bx - t * ax, by - t * ay)


def _cross(a: tuple, b: tuple, c: tuple, d: tuple) -> bool:
    """True if the segments ``a`` ``b`` and ``c`` ``d`` cross."""

    def side(p: tuple, q: tuple, r: tuple) -> float:
        return (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])

    return side(a, b, c) * side(a, b, d) < 0 \
        and side(c, d, a) * side(c, d, b) < 0


def room(dot: Polyline, others: list[Polyline]) -> float:
    """The least distance from the outline ``dot`` to the outlines
    ``others``; 0 where they cross."""

    best = math.inf
    edges = list(zip(dot, dot[1:] + dot[:1], strict=True))
    for line in others:
        for c, d in zip(line, line[1:] + line[:1], strict=True):
            for a, b in edges:
                if _cross(a, b, c, d):
                    return 0.0
                best = min(best, _to_segment(a, c, d), _to_segment(c, a, b))
    return best


def lines(font: ufoLib2.Font, glyph: Glyph, dx: float = 0) -> list[Polyline]:
    """``glyph``'s outlines as polylines, its own contours first, moved
    ``dx`` units right."""

    pen = OpsPen(font)
    glyph.draw(pen)
    return [[(x + dx, y) for x, y in line] for line in flatten(pen.ops)]



# ---------------------------------------------------------------------------
# 1. The narrow dieresis

MARK = "dieresiscomb"
NARROW = "dieresiscomb.narrow"

DOTS = {
    "Thin": (64, 140), "Regular": (168, 106), "Black": (276, 90),
    "DisplayThin": (54, 100), "Display": (156, 80),
    "DisplayBlack": (264, 68),
}
"""Each weight's narrow dieresis: the width of a dot and the gap
between the two. A dot keeps the height of `dieresiscomb`'s."""

ROUND_DOTS = {
    "Thin": (94, 80), "Regular": (180, 90), "Black": (284, 78),
    "DisplayThin": (80, 48), "Display": (162, 68),
    "DisplayBlack": (268, 60),
}
"""The round twin's: today's round dot scaled to the width, and the gap.
A round pair needs less white between than a square one, and is no
wider than it by more than 8 units."""

ROOM = {
    "Thin": (0, 0), "Regular": (68, 14), "Black": (140, 150),
    "DisplayThin": (14, 0), "Display": (62, 8),
    "DisplayBlack": (104, 100),
}
"""Advance `ї` and `Ї` gain over the plain letter, half on each side: in
`її` and `ЇЇ` the dots stand at least 1.15 gaps apart across the two
letters, so each pair stays with its stem."""

LETTERS = {"yi-cy": ("idieresis", 0), "Yi-cy": ("Idieresis", 1),
           "iotadieresis": ("iotadieresis", None),
           "Iotadieresis": ("Idieresis", None),
           "Yi-cy.1": ("Yi-cy.1", None)}
"""Each letter of the narrow dieresis: the glyph that holds its letter
and the wide mark today, and which `ROOM` it gets. Latin `ï Ï` keep
the wide mark (D-54), so no letter is built on them any more."""

SPACED_AS = {"yi-cy": "i", "Yi-cy": "I", "iotadieresis": "iota",
             "Iotadieresis": "IotaGreek"}
"""Whose kerning groups each letter joins, its round twin too."""

NOTE = ("The dieresis of the letters one stem wide (/yi-cy /Yi-cy "
        "/iotadieresis /Iotadieresis): its dots are closer than those of "
        "/{0}. Redraw together with /{0}.")
"""The glyph note of the narrow marks, naming the mark each follows."""

FLOOR = {"text": 100, "Display": 80}
"""The least distance, in units, from a capital to the dots of the
letter after it."""

FLOORED = (("U-cy", "yi-cy"), ("Upsilon", "iotadieresis"),
           ("Epsilon", "iotadieresis"))
"""A capital whose arm reaches over the narrow dots, and the letter of
its script: the pair is eased to `FLOOR` for the capital's whole group,
the letter's round twin alike."""

OLD_GROUPS = ("idieresis", "Idieresis", "iotadieresisgreek")
"""The groups of the wide dieresis: `ï ĩ ī ĭ ȋ ḯ` and their capitals
stay."""


def narrow_square(font: ufoLib2.Font) -> Glyph:
    """`dieresiscomb.narrow`: the dots of `dieresiscomb`, narrower and
    closer, on its centre line and with its lean; its anchors."""

    dot, gap = DOTS[weight(font)]
    points = [p for d in outlines(font, MARK) for p in d]
    _, y0, _, y1 = box(points)
    feet = [x for x, y in points if y == y0]
    shear = otRound(min(x for x, y in points if y == y1) - min(feet))
    cx = otRound((min(feet) + max(feet)) / 2)

    out = Glyph(NARROW)
    for left in (cx - gap // 2 - dot, cx + gap // 2):
        out.contours.append(rectangle(left, otRound(y0), dot,
                                      otRound(y1 - y0), shear))
    out.anchors = [copy.copy(a) for a in font[MARK].anchors]
    out.note = NOTE.format(MARK)
    return out


def narrow_round(font: ufoLib2.Font) -> Glyph:
    """The round twin: a dot of `dieresiscomb.round` scaled to
    `ROUND_DOTS`, twice, on the centre of the pair; `top` follows the
    dots."""

    model = font[MARK + ".round"]
    width, gap = ROUND_DOTS[weight(font)]
    boxes = [box([(p.x, p.y) for p in c if p.type]) for c in model.contours]
    x0, y0, x1, y1 = boxes[0]
    scale = width / (x1 - x0)
    cx = (min(b[0] for b in boxes) + max(b[2] for b in boxes)) / 2
    cy = otRound((y0 + y1) / 2)

    out = Glyph(NARROW + ".round")
    for side in (-1, 1):
        at = otRound(cx + side * (width + gap) / 2)
        out.contours.append(Contour([
            Point(at + otRound((p.x - (x0 + x1) / 2) * scale),
                  cy + otRound((p.y - (y0 + y1) / 2) * scale), p.type,
                  p.smooth) for p in model.contours[0]]))
    foot = next(a for a in model.anchors if a.name == "_top")
    top = max(p.y for c in out.contours for p in c)
    out.anchors = [
        Anchor(foot.x, foot.y, "_top"),
        Anchor(otRound(foot.x + (top - foot.y) * slant(font)), top, "top"),
    ]
    out.note = NOTE.format(MARK + ".round")
    return out


def narrow_dieresis(font: ufoLib2.Font) -> None:
    """Step 1 in one master (see the module)."""

    add(font, MARK, narrow_square(font), ".narrow")
    add(font, NARROW, narrow_round(font), ".round")
    font.lib[SKIPPED] = sorted([*font.lib[SKIPPED], NARROW,
                                NARROW + ".round"])

    for twin in ("", ".round"):
        built = {name: letter(font, name + twin, model + twin, twin, room)
                 for name, (model, room) in LETTERS.items()}
        for name, (parts, width, anchors) in built.items():
            glyph = font[name + twin]
            glyph.components, glyph.width = parts, width
            glyph.anchors = anchors
    regroup(font)
    floor(font)


def letter(font: ufoLib2.Font, name: str, model: str, twin: str,
           room: int | None) -> tuple[list[Component], float, list[Anchor]]:
    """``name`` as ``model`` is built, the wide mark swapped for the
    narrow one: its parts, advance and anchors, with half its `ROOM` on
    each side. `top` sits where the narrow mark's does (SW-31)."""

    half = ROOM[weight(font)][room] // 2 if room is not None else 0
    like = font[model]
    assert [a.name for a in font[name].anchors] == [
        a.name for a in like.anchors], name
    parts = [Component(NARROW + twin if c.baseGlyph == MARK + twin
                       else c.baseGlyph,
                       c.transformation.translate(half, 0))
             for c in like.components]
    (mark,) = [c for c in parts if c.baseGlyph == NARROW + twin]
    top = next(a for a in font[NARROW + twin].anchors if a.name == "top")
    anchors = [Anchor(top.x + mark.transformation.dx,
                      top.y + mark.transformation.dy, "top")
               if a.name == "top" else Anchor(a.x + half, a.y, a.name)
               for a in like.anchors]
    return parts, like.width + 2 * half, anchors


def regroup(font: ufoLib2.Font) -> None:
    """The letters leave the groups of the wide dieresis for those of
    the plain letter (`SPACED_AS`), their round twins with them."""

    for name, plain in SPACED_AS.items():
        for side in ("public.kern1.", "public.kern2."):
            home = next(g for g, members in font.groups.items()
                        if g.startswith(side) and plain in members)
            for twin in (name, name + ".round"):
                for old in OLD_GROUPS:
                    if twin in font.groups[side + old]:
                        font.groups[side + old].remove(twin)
                font.groups[home].append(twin)


def group_of(font: ufoLib2.Font, side: str, name: str) -> str | None:
    """The kerning group of ``name`` on ``side``, `public.kern1.` or
    `public.kern2.`."""

    return next((g for g, members in font.groups.items()
                 if g.startswith(side) and name in members), None)


def kerning(font: ufoLib2.Font, left: str, right: str) -> float:
    """What the sources kern ``left`` and ``right`` by: the pair of the
    glyphs first, then of a glyph and a group, then of the groups."""

    first = (left, group_of(font, "public.kern1.", left))
    second = (right, group_of(font, "public.kern2.", right))
    for pair in ((first[0], second[0]), (first[0], second[1]),
                 (first[1], second[0]), (first[1], second[1])):
        if pair in font.kerning:
            return font.kerning[pair]
    return 0


def floor(font: ufoLib2.Font) -> None:
    """Ease each pair of `FLOORED` until the capital stands `FLOOR` from
    the letter and from its round twin: one value for both, a pair of
    the capital's group with each."""

    least = FLOOR["Display" if "Display" in weight(font) else "text"]
    for left, right in FLOORED:
        value = kerning(font, left, right)
        capital = lines(font, font[left])
        twins = (right, right + ".round")

        while any(room(line, capital) < least for twin in twins
                  for line in lines(font, font[twin],
                                    font[left].width + value)):
            value += 1
        group = group_of(font, "public.kern1.", left)
        for twin in twins:
            font.kerning[(group, twin)] = value


# ---------------------------------------------------------------------------
# 2. Square forms for the round dots of D-40

STANDS_FOR = {
    "divide": ("period", 2), "commercialMinusSign": ("period", 2),
    "referencemark": ("period", 4), "warningSign": ("period", 1),
    "uni037C": ("period", 1), "uni037D": ("period", 1),
    "uni0352": ("dotaccentcomb", 1), "uni1DC0": ("dotaccentcomb", 2),
    "uni1DC1": ("dotaccentcomb", 2), "uni034B": ("dotaccentcomb", 2),
    "uni0365": ("dotaccentcomb", 1), "uni1DF2": ("dotaccentcomb", 2),
    "uni1DF3": ("dotaccentcomb", 2), "uni1DF4": ("dotaccentcomb", 2),
    "i.sups": ("dotaccentcomb", 1), "i.numr": ("dotaccentcomb", 1),
    "j.sups": ("dotaccentcomb", 1), "candrabinducomb": ("dotaccentcomb", 1),
    "acutedotcomb.cn": ("dotaccentcomb", 1),
    "dieresistonos_narrow": ("dieresiscomb", 2),
}
"""Each glyph that draws round dots: the part its dots stand for (a full
stop, a tittle, a dieresis) and how many it draws."""

ROOM_FLOOR = 40
"""Units a square dot keeps from the rest of its glyph, where its round
dot kept as many."""

MIRRORED = ("uni037C", "uni037D")
"""`ͼ ͽ`: a letter and its mirror image, one dot in each."""

RAISED = "exclamdown.case"
"""Drawn round too; its square form is the square `¡`, raised (D-41)."""

BUILT_ON = ("divide.case", "divide.tf", "divide.case.tf", "divide.circled",
            "divide.squared", "i.subs", "j.subs", "Sacutedotaccent",
            "iotadieresistonos", "uni1FD3")
"""Glyphs built on those above, parts first: each gets a round twin
built on the round twins."""


def ratio(font: ufoLib2.Font, part: str) -> tuple[float, float]:
    """A dot of the square ``part`` against one of its round twin:
    width and height. A leaning square counts as wide as its foot."""

    square, round_ = outlines(font, part)[0], outlines(font, part
                                                       + ".round")[0]
    x0, y0, x1, y1 = box(square)
    shear = min(x for x, y in square if y == y1) \
        - min(x for x, y in square if y == y0)
    a0, b0, a1, b1 = box(round_)
    return (x1 - x0 - abs(shear)) / (a1 - a0), (y1 - y0) / (b1 - b0)


def round_dots(glyph: Glyph) -> list[int]:
    """The contours of ``glyph`` that are round dots, by index: four
    curves between the four extremes of an oval."""

    found = []
    for i, contour in enumerate(glyph.contours):
        on = [p for p in contour if p.type]
        if len(contour) != 12 or [p.type for p in on] != ["curve"] * 4:
            continue
        x0, y0, x1, y1 = box([(p.x, p.y) for p in on])
        if 0.7 <= (x1 - x0) / (y1 - y0) <= 1.4:
            found.append(i)
    return found


def clockwise(points: list[tuple]) -> bool:
    """True if ``points`` run clockwise: a hole, in these sources."""

    return sum(x0 * y1 - x1 * y0 for (x0, y0), (x1, y1)
               in zip(points, points[1:] + points[:1], strict=True)) < 0


def squared(font: ufoLib2.Font, name: str, i: int, percent: int = 100,
            shift: int = 0) -> Contour:
    """The square form of round dot ``i`` of ``name``, read from its
    round twin: a rectangle on the dot's centre, ``percent`` of the
    rule's size, ``shift`` units right, leaning as the style does."""

    rx, ry = ratio(font, STANDS_FOR[name][0])
    on = [(p.x, p.y) for p in font[name + ".round"].contours[i] if p.type]
    x0, y0, x1, y1 = box(on)
    w = otRound((x1 - x0) * rx * percent / 100)
    h = otRound((y1 - y0) * ry * percent / 100)
    shear = otRound(h * slant(font))
    return rectangle(otRound((x0 + x1 - w - shear) / 2) + shift,
                     otRound((y0 + y1 - h) / 2), w, h, shear, clockwise(on))


def fits(font: ufoLib2.Font, name: str, i: int, dot: Contour) -> bool:
    """True if ``dot``, in the place of round dot ``i`` of ``name``,
    stands as far from the rest of the glyph as the round dot did, or
    `ROOM_FLOOR`."""

    rest = lines(font, font[name])
    del rest[i]
    (own,) = lines(font, Glyph(contours=[font[name + ".round"].contours[i]]))
    least = min(room(own, rest), ROOM_FLOOR)
    return room([(p.x, p.y) for p in dot], rest) >= least - 1


def place(font: ufoLib2.Font, name: str, i: int, dot: Contour) -> None:
    """Set ``dot`` as contour ``i`` of ``name``; `top` follows a dot it
    sat on."""

    glyph = font[name]
    was = max(p.y for p in glyph.contours[i])
    now = max(p.y for p in dot)
    glyph.contours[i] = dot
    for anchor in glyph.anchors:
        if anchor.name == "top" and anchor.y == was:
            anchor.x += otRound((now - was) * slant(font))
            anchor.y = now


def square(font: ufoLib2.Font, name: str) -> None:
    """Each round dot of ``name`` becomes a rectangle (`squared`). One
    whose corners come closer to the rest of the glyph than the round
    dot stood shrinks until it `fits`."""

    dots = round_dots(font[name + ".round"])
    assert len(dots) == STANDS_FOR[name][1], (font.path, name, dots)
    for i in dots:
        place(font, name, i, next(
            dot for dot in (squared(font, name, i, percent)
                            for percent in range(100, 50, -1))
            if fits(font, name, i, dot)))


def off_middle(font: ufoLib2.Font, name: str, i: int) -> float:
    """How far right of the middle of its letter round dot ``i`` of
    ``name`` stands: the letter is the glyph's one part."""

    (part,) = font[name].components
    ink = font[part.baseGlyph].getBounds(font)
    x0, _, x1, _ = box([(p.x, p.y) for p
                        in font[name + ".round"].contours[i] if p.type])
    return (x0 + x1) / 2 - part.transformation.dx \
        - (ink.xMin + ink.xMax) / 2


def mirror_dots(font: ufoLib2.Font) -> None:
    """`MIRRORED` in the Black masters, where the dots shrink to fit:
    the second letter's dot goes to the mirror of the place the first
    one's has, and both take the largest size that fits both."""

    if "Black" not in weight(font):
        return
    first, second = MIRRORED
    (i,), (j,) = (round_dots(font[n + ".round"]) for n in MIRRORED)
    shift = otRound(-off_middle(font, first, i) - off_middle(font, second, j))
    for percent in range(100, 50, -1):
        dots = (squared(font, first, i, percent),
                squared(font, second, j, percent, shift))
        if fits(font, first, i, dots[0]) and fits(font, second, j, dots[1]):
            break
    place(font, first, i, dots[0])
    place(font, second, j, dots[1])


def raised(font: ufoLib2.Font, of: str, name: str,
           by: int | None = None) -> Glyph:
    """``name``, a capital form of ``of``: the glyph itself, raised
    ``by`` units, or until its top is on the capital height."""

    base = font[of]
    if by is None:
        by = otRound(font.info.capHeight - base.getBounds(font).yMax)
    out = Glyph(name)
    out.width = base.width
    out.components = [Component(of, (1, 0, 0, 1, 0, by))]
    return out


def square_dots(font: ufoLib2.Font) -> None:
    """Step 2 in one master (see the module)."""

    drawn = (*STANDS_FOR, RAISED)
    for name in drawn:
        twin = font[name].copy(name + ".round")
        twin.unicodes = []
        add(font, name, twin, ".round")
    rules = Rules({n: n + ".round" for n in drawn})
    for name in BUILT_ON:
        add(font, name, follow(font, name, rules, name + ".round"), ".round")
        rules.twins[name] = name + ".round"

    for name in STANDS_FOR:
        square(font, name)
    mirror_dots(font)
    capital = raised(font, "exclamdown", RAISED)
    font[RAISED].clearContours()
    font[RAISED].components = capital.components
    font[RAISED].width = capital.width

    # anchors a glyph repeats from its part (SW-31)
    for name in BUILT_ON:
        for part in font[name].components:
            was = {a.name: (a.x, a.y)
                   for a in font[part.baseGlyph + ".round"].anchors} \
                if part.baseGlyph in rules.twins else {}
            now = {a.name: a for a in font[part.baseGlyph].anchors}
            dx, dy = part.transformation.dx, part.transformation.dy
            for anchor in font[name].anchors:
                if was.get(anchor.name) == (anchor.x - dx, anchor.y - dy):
                    anchor.x = now[anchor.name].x + dx
                    anchor.y = now[anchor.name].y + dy


# ---------------------------------------------------------------------------
# 3. A capital `¿`

CAPITAL = "questiondown.case"


def capital_questiondown(font: ufoLib2.Font) -> None:
    """`questiondown.case` and its round twin: `¿` raised until its dot
    is on the capital height, so the bowl overshoots the baseline as
    the bowl of `?` overshoots the capitals. In no kerning group: `¿`'s
    pairs tuck capitals over a low dot."""

    order = font.lib["public.glyphOrder"]
    by = None
    for twin in ("", ".round"):
        glyph = raised(font, "questiondown" + twin, CAPITAL + twin, by)
        by = glyph.components[0].transformation.dy
        font.layers.defaultLayer.insertGlyph(glyph, copy=False)
        order.insert(order.index("questiondown" + twin) + 1, glyph.name)


# ---------------------------------------------------------------------------
# 4. Tight spots in the Black masters

DOT_BELOW = {"Black": 72, "DisplayBlack": 70, "BlackItalic": 78,
             "DisplayBlackItalic": 76}
"""`ỵ`: units its dot moves right, off the tail, to stand 80 from it."""

INNER_DOT = {
    "Black": {"uni03FE": (0, 0.88), "uni03FF": (26, 0.88),
              "bullseye": (0, 0.89)},
    "DisplayBlack": {"uni03FE": (0, 0.95), "uni03FF": (16, 0.95),
                     "bullseye": (0, 0.97)},
    "BlackItalic": {"uni03FE": (0, 0.86), "uni03FF": (30, 0.86),
                    "bullseye": (0, 0.89)},
    "DisplayBlackItalic": {"uni03FE": (0, 0.86), "uni03FF": (46, 0.86),
                           "bullseye": (0, 0.91)},
}
"""`Ͼ Ͽ ʘ`: units the dot moves right and its scale about its own
centre, to stand 80 from the letter. `Ͽ` is `Ͼ` mirrored: its dot goes
to the mirrored place first, then both shrink alike."""


def ease_black(font: ufoLib2.Font) -> None:
    """Step 4 in one master: nothing outside the four Black ones."""

    master = Path(font.path).stem.removeprefix("Swinter-")
    if master not in DOT_BELOW:
        return
    (dot,) = [c for c in font["ydotbelow"].components
              if c.baseGlyph == "dotbelow"]
    dot.transformation = dot.transformation.translate(DOT_BELOW[master], 0)

    for name, (dx, scale) in INNER_DOT[master].items():
        (dot,) = [c for c in font[name].components
                  if c.baseGlyph == "period"]
        ink = font["period"].getBounds(font)
        cx, cy = (ink.xMin + ink.xMax) / 2, (ink.yMin + ink.yMax) / 2
        t = dot.transformation
        dot.transformation = (scale, 0, 0, scale,
                              otRound(t.dx + dx + (1 - scale) * cx),
                              otRound(t.dy + (1 - scale) * cy))


# ---------------------------------------------------------------------------
# 5. The round tabular raised colon


def raise_tabular_colon(font: ufoLib2.Font) -> None:
    """`colon.case.tf.round` rises as `colon.case.round` does."""

    (model,) = font["colon.case.round"].components
    (part,) = font["colon.case.tf.round"].components
    t = part.transformation
    part.transformation = (*t[:5], model.transformation.dy)


# ---------------------------------------------------------------------------
# 6. Feature code

CASE_RULE = "sub exclamdown by exclamdown.case;\n"
CLASS = re.compile(r"^(@\w+ = )\[(.*?)\];", re.M | re.S)


def write_features(style: str) -> None:
    """One style's feature file: `¿` in `case`; an `ss04` rule for each
    new round twin; a class that holds a glyph holds its round twin
    after it, and the capital `¿` beside `¿`."""

    path = FEATURES / f"Swinter-{style}.fea"
    code = path.read_text(encoding="utf-8")
    assert code.count(CASE_RULE) == 1 and code.count("\n\n} ss04;") == 1
    code = code.replace(CASE_RULE, CASE_RULE
                        + f"sub questiondown by {CAPITAL};\n")
    new = (*STANDS_FOR, RAISED, *BUILT_ON, CAPITAL)
    code = code.replace("\n\n} ss04;", "\n" + "".join(
        f"sub {n} by {n}.round;\n" for n in new) + "\n} ss04;")

    def members(m: re.Match) -> str:
        out = []
        for name in m[2].split():
            out.append(name)
            if name in new:
                out.append(name + ".round")
            if name == "questiondown.round":
                out += [CAPITAL, CAPITAL + ".round"]
        return f"{m[1]}[ {' '.join(out)} ];"

    path.write_text(CLASS.sub(members, code), encoding="utf-8")


# ---------------------------------------------------------------------------


def masters(style: str) -> list[ufoLib2.Font]:
    doc = DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{style}.designspace")
    return [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]


def skip_in_designspaces(names: list[str]) -> None:
    """Name the parts no font holds in every designspace's lib, as the
    masters' libs do: behind those it names."""

    for path in sorted(SOURCES.glob("*.designspace")):
        text = path.read_text(encoding="utf-8")
        block = re.search(r"<key>public.skipExportGlyphs</key>\n(\s*)"
                          r"<array>\n(.*?)\n\s*</array>", text, re.S)
        indent = re.match(r"\s*", block[2])[0]
        old = re.findall(r"<string>(.*?)</string>", block[2])
        new = "\n".join(f"{indent}<string>{n}</string>"
                        for n in [*old, *names])
        path.write_text(text.replace(block[2], new), encoding="utf-8")


def main() -> None:
    if NARROW in ufoLib2.Font.open(SOURCES / "Swinter-Regular.ufo"):
        sys.exit(f"the sources have {NARROW}: run it on d4b003b2")
    for style in STYLES:
        for font in masters(style):
            narrow_dieresis(font)
            square_dots(font)
            capital_questiondown(font)
            ease_black(font)
            raise_tabular_colon(font)
            font.save(overwrite=True)
            print(Path(font.path).name)
        write_features(style)
    skip_in_designspaces([NARROW, NARROW + ".round"])


if __name__ == "__main__":
    main()
