"""SW-340, for the record: the second round of the dot job.

    uv run scripts/dot_round_two.py
    uv run scripts/complete_twins.py Roman ss04
    uv run scripts/complete_twins.py Italic ss04
    uv run scripts/dot_kerning.py --floors

Run once, on the sources of `dfefc59c`; it refuses sources whose comma
hangs lower already. Both styles, every master; the Italic takes the
Roman's numbers, leaning. What the maintainer chose, and the open
fonts each rule was measured on, are D-83 to D-95. `complete_twins.py`
draws the round twin of the combining comma below (step 10); its rule
in `ss04`, after `dotbelow`'s, is written by hand.

1. `ї Ї` (`yi`, `grouped`): the dots as wide as the dot of `i` to
   Regular and three quarters of the stem at Black, their own gap, a
   wider advance, and a pair for `її ЇЇ` that keeps the dots of two
   letters `GROUPED` gaps apart.
2. The full stop (`stop`): the square of `v0.2` again at text Regular,
   as tall as the dot of `i` at Display Black. The comma's head and
   what is built on the two follow by the rules of `quote_rules.py`.
3. The tail of the comma (`tail`): lower; the quotes follow.
4. `! ?` (`whole`, `stems`): the full stop whole, where Inter set it
   flattened; in the Black masters the stem keeps the white it had
   over the dot, cut higher or drawn longer.
5. The straight quotes (`stroke`): as long as the curly ones again,
   with the white of the new head (D-75).
6. The round dots (`circles`, `anchors`): each a circle, by the
   diameters of the round family's own rules; those of `ї` as large
   as its advance and pair hold, the gap never tighter than Inter's.
   `top` follows a dot it sat on (SW-31).
7. The round quote (`terminal`): its tail ends in an upright cut
   (SW-250).
8. The reversed quotes the Italic draws (`turned`, `extremes`): their
   model, turned over point for point, with a point more where a
   curve turns.
9. The glyph notes (`notes`): what must be redrawn together now.
10. The combining comma below (`below` of `quote_rules.py`): the
    comma below a letter, where Inter's wedge stood.

A leaning master is edited with the lean taken out about half the
x-height, where the Italic was sheared from the Roman.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import ufoLib2
from dot_geometry import NARROW, STYLES, masters, slant, weight
from dot_rules import bounds, dot_of, oval, reshape
from fontTools.misc.roundTools import otRound
from fontTools.pens.recordingPen import DecomposingRecordingPen
from quote_rules import below, comma, follow, step_of, stroke
from ufoLib2.objects import Contour, Glyph, Point

ROUND = ".round"
KERN1, KERN2 = "public.kern1.", "public.kern2."

# ---------------------------------------------------------------------------
# What the maintainer chose (D-83 to D-94), per master

YI = {"Thin": (46, 140, 0), "Regular": (180, 108, 114),
      "Black": (300, 88, 188), "DisplayThin": (46, 96, 22),
      "Display": (170, 80, 110), "DisplayBlack": (296, 72, 172)}
"""The narrow dieresis of `ї Ї` and the advance of `ї`: dot width, the
gap between the two dots, and how much wider than `i` the letter is.
`Ї` has the advance of `ї`, or of `I` where that is wider."""

GROUPED = 1.5
"""In `її` and `ЇЇ` the dots stand this many gaps apart across the two
letters, by a kerning pair where the advance holds less."""

LETTERS = ("yi-cy", "Yi-cy")
"""The letters that take the advance and the pair: the serif `Ї` of
`cv08` is wider than both already."""

STOP = {"Regular": (234, 232), "DisplayBlack": (400, 338)}
"""The full stop of the masters that change, width and height: text
Regular the square of `v0.2`, Display Black as tall as the dot of
`i`."""

TAIL = {"Thin": 40, "Regular": 40, "Black": 40,
        "DisplayThin": 30, "Display": 30, "DisplayBlack": 30}
"""How much lower the tail of the comma ends."""

ROUND_DOT = {"Thin": 106, "Regular": 250, "Black": 402,
             "DisplayThin": 94, "Display": 232, "DisplayBlack": 400}
"""The diameter of the round dot of `i`: wider than the stem in the
light weights, the stem at Black. Display keeps Inter's to Regular."""

ROUND_PAIR = {"Thin": 106, "Regular": 237, "Black": 352,
              "DisplayThin": 94, "Display": 232, "DisplayBlack": 402}
"""The diameter of a dot of the round dieresis."""

ROUND_YI = {"Thin": (106, 92), "Regular": (215, 80), "Black": (325, 68),
            "DisplayThin": (94, 48), "Display": (195, 60),
            "DisplayBlack": (317, 55)}
"""The round dots of `ї`: diameter and gap. The gap is Inter's or
wider, never tighter; the diameter the largest the advance holds with
the dots of two letters `GROUPED` gaps apart, the pair counted, and no
larger than a dot of the round dieresis. Display Thin keeps Inter's
dots and gap."""

ROUND_STOP = {"Black": 410}
"""The diameter of a round full stop that was an oval: 412 by 406."""

BANGS = {"exclam": True, "question": True,
         "exclam" + ROUND: True, "question" + ROUND: True,
         "exclamdown" + ROUND: False, "exclamdown.case" + ROUND: False}
"""Each `! ?` that draws its stem, of both families, to whether its
dot is under the stem. The square inverted ones and the round `¿` are
these, turned over."""

SUPERSCRIPT = ("i.sups", "j.sups", "i.numr")
"""Their round dots, flattened ovals, become circles of the same ink."""

ROUNDING = 2
"""A round dot this close to a circle is one: Inter's rounding."""

NECK = 34
"""The stem of `?` ends in a neck this tall under its curve."""

HANDLE = 0.6
"""How far a handle of the round tail reaches to the corner it turns,
as in the square comma (0.57 to 0.65)."""

UPRIGHT = 0.55
"""The same for the handle over the head's rightmost point, as on a
circle."""

CUT = {"Thin": 40, "DisplayThin": 40}
"""How tall the cut of the round tail is where the tail is a hairline:
as the square comma's. The other masters keep the height of their
end."""

TURNED = {"quotereversed": "quoteright",
          "quotereversed" + ROUND: "quoteright" + ROUND,
          "quotedblreversed" + ROUND: "quoteright" + ROUND}
"""A glyph the Italic draws where the Roman turns a part over, to its
model. The double one is two of it, a step apart."""

NARROW_NOTES = {
    NARROW: "dots of its own width, closer than those of /dieresiscomb. "
            "/yi-cy and /Yi-cy take their advance and their pair from it: "
            "change them together.",
    NARROW + ROUND: "circles of its own diameter, closer than those of "
                    "/dieresiscomb.round. They fill the advance /yi-cy and "
                    "/Yi-cy take from /dieresiscomb.narrow: change them "
                    "together.",
}
"""The note of each narrow dieresis, after the letters it names."""

NOTES = {
    "exclam": "The dot is /period, whole. At Black the stem keeps "
              "Inter's white over it: redraw together with /period.",
    "question": "The dot is /period, whole. At Black the stem keeps "
                "Inter's white over it: redraw together with /period.",
    "exclam" + ROUND: "The dot is the circle of /period.round, drawn "
                      "again: redraw together with /period.round.",
    "question" + ROUND: "The dot is the circle of /period.round, drawn "
                        "again: redraw together with /period.round.",
    "quoteright" + ROUND: "The tail ends in an upright cut, as the tail "
                          "of /comma. /comma.round and the round quotes "
                          "are built on it.",
}
"""The notes of the glyphs whose rule no component holds."""

TURNED_NOTE = ("Drawn as /{0} turned over, with a point more where a "
               "curve turns: redraw together with /{0}.")
"""The note of a glyph of `TURNED`, where it is drawn."""

PAST = 0.5
"""A curve that passes both its ends by more than this, across or up,
in some master gets a point where it turns."""

GUARD = ("Regular", "comma", -273)
"""Where the comma of a master ends on sources this has not run on."""


# ---------------------------------------------------------------------------
# Measuring


def pivot(font: ufoLib2.Font) -> float:
    """The height the Italic was sheared about."""

    return font.info.xHeight / 2


def dots_of(font: ufoLib2.Font, glyph: Glyph) -> list[tuple]:
    """The boxes of the two highest contours of ``glyph``, parts
    included, left to right, the lean taken out: its two dots."""

    lean = slant(font)
    pen = DecomposingRecordingPen(font)
    glyph.draw(pen)
    boxes, points = [], []
    for op, args in pen.value:
        if op in ("closePath", "endPath"):
            flat = [x - y * lean for x, y in points]
            boxes.append((min(flat), min(y for _, y in points),
                          max(flat), max(y for _, y in points)))
            points = []
        else:
            points += [p for p in args if p is not None]
    return sorted(sorted(boxes, key=lambda b: b[1])[-2:])


# ---------------------------------------------------------------------------
# 1. `ї Ї`


def shift(glyph: Glyph, dx: int) -> None:
    """Move all of ``glyph`` but its advance ``dx`` units right."""

    for contour in glyph.contours:
        for point in contour.points:
            point.x += dx
    for part in glyph.components:
        xx, xy, yx, yy, x, y = part.transformation
        part.transformation = (xx, xy, yx, yy, x + dx, y)
    for anchor in glyph.anchors:
        anchor.x += dx


def yi(font: ufoLib2.Font) -> None:
    """The narrow dieresis: two dots of the new width, the new gap
    apart, on the middle they had. Each letter takes the new advance,
    or keeps a wider one, its stem in the middle."""

    lean = slant(font)
    width, gap, wider = YI[weight(font)]
    left, right = sorted(font[NARROW].contours,
                         key=lambda c: dot_of(c, lean)[0])
    a, b = dot_of(left, lean), dot_of(right, lean)
    middle = (a[0] + b[0] + b[2]) / 2
    reshape(left, middle - gap / 2 - width, a[1], width, a[3], lean)
    reshape(right, middle + gap / 2, b[1], width, b[3], lean)

    advance = font["idotless"].width + wider
    for name in LETTERS:
        plain = font[font[name].components[0].baseGlyph].width
        for twin in ("", ROUND):
            glyph = font[name + twin]
            grows = max(advance, plain) - glyph.width
            shift(glyph, otRound(grows / 2))
            glyph.width += grows


def grouped(font: ufoLib2.Font) -> dict[str, int]:
    """The pair of two `ї`, and of two `Ї`: what the white between the
    dots of the two letters lacks of `GROUPED` gaps, 0 where it lacks
    nothing: a pair is in every master. Both families take the square
    one's (D-62). Returns the pairs it set."""

    pairs = {}
    for name in LETTERS:
        left, right = dots_of(font, font[name])
        inside = right[0] - left[2]
        across = left[0] + font[name].width - right[2]
        pairs[name] = max(0, math.ceil(round(GROUPED * inside - across, 3)))
        for first in ("", ROUND):
            for second in ("", ROUND):
                font.kerning[(name + first, name + second)] = pairs[name]
    return pairs


# ---------------------------------------------------------------------------
# 2, 3. The full stop, the comma and its tail


def stop(font: ufoLib2.Font) -> tuple[tuple, tuple]:
    """Step 2 in one master: the full stop before and after, as (left,
    width, height) with the lean taken out. It keeps its middle."""

    lean = slant(font)
    contour = font["period"].contours[0]
    left, _, width, height = dot_of(contour, lean)
    now = STOP.get(weight(font), (width, height))
    place = left + (width - now[0]) / 2
    reshape(contour, place, 0, now[0], now[1], lean)
    return (left, width, height), (place, *now)


def tail(font: ufoLib2.Font) -> None:
    """Step 3 in one master: every point of the comma under the
    baseline moves down along the lean, so the stroke from the head is
    longer and the hook as drawn. A comma turned over, the opening
    quote, keeps its top on the capital height."""

    lean = slant(font)
    lower = TAIL[weight(font)]
    (contour,) = font["comma"].contours
    for p in contour:
        if p.y < 0:
            p.y -= lower
            p.x = otRound(p.x - lower * lean)

    for glyph in font:
        for part in glyph.components:
            t = part.transformation
            if part.baseGlyph == "comma" and (t.xx, t.yy) == (-1, -1):
                part.transformation = (t.xx, t.xy, t.yx, t.yy,
                                       t.dx - otRound(lower * lean),
                                       t.dy - lower)


# ---------------------------------------------------------------------------
# 4. `! ?` at Black


def cut_stem(font: ufoLib2.Font, contour: Contour, by: float,
             up: bool = True) -> None:
    """End a stem ``by`` units further from the dot under it, or over
    it. A cut straight across slides along the stem's edges, which stay
    where they are. A neck under a curve, that of `?`, moves whole: the
    curve into it keeps its other end and that end's handle, and the
    handle at the neck its share of the curve's rise."""

    lean, about = slant(font), pivot(font)
    sign = 1 if up else -1
    points = list(contour)
    count = len(points)
    flat = [(p.x - (p.y - about) * lean, p.y) for p in points]
    end = min(sign * y for _, y in flat)
    foot = [i for i, (_, y) in enumerate(flat) if sign * y <= end + NECK]

    def put(i: int, x: float, y: float) -> None:
        points[i].x = otRound(x + (y - about) * lean)
        points[i].y = otRound(y)

    for i in foot:
        x, y = flat[i]
        moved = y + sign * by
        for step in (-1, 1):
            j = (i + step) % count
            if j in foot:
                continue
            far = flat[j]
            if points[j].type is None:
                # The handle of a curve that ends in the neck
                beyond = flat[(i + 3 * step) % count]
                share = (beyond[1] - moved) / (beyond[1] - y)
                put(j, far[0], moved + (far[1] - y) * share)
            else:
                # A straight edge: the cut slides along it
                x += sign * by * (far[0] - x) / (far[1] - y)
        put(i, x, moved)


def dot_and_stem(font: ufoLib2.Font, name: str) -> tuple:
    """The dot of a `! ?`, a part or a round contour, and its stem."""

    glyph = font[name]
    (stem,) = [c for c in glyph.contours if not is_dot(c)]
    (dot,) = [c for c in glyph.contours if is_dot(c)] + glyph.components
    return dot, stem


def apart(font: ufoLib2.Font, name: str) -> float:
    """The white between the dot of a `! ?` and its stem."""

    dot, stem = (bounds(font, shape) for shape in dot_and_stem(font, name))
    return max(stem[1] - dot[3], dot[1] - stem[3])


def whole(font: ufoLib2.Font) -> None:
    """Step 4 in one master: a full stop set flattened into `! ?` is
    set whole."""

    for name in BANGS:
        dot, _ = dot_and_stem(font, name)
        if not isinstance(dot, Contour):
            t = dot.transformation
            dot.transformation = (t.xx, t.xy, t.yx, 1, t.dx, t.dy)


def stems(font: ufoLib2.Font, gaps: dict[str, float]) -> dict[str, int]:
    """Step 4 in a Black master: the stem of each `! ?` keeps the
    white of ``gaps`` over its dot, the one it had, as the dot grew or
    shrank. Returns how much further each ends."""

    moved = {}
    for name, under in BANGS.items():
        by = otRound(gaps[name] - apart(font, name))
        if by:
            _, stem = dot_and_stem(font, name)
            cut_stem(font, stem, by, up=under)
            moved[name] = by
    return moved


# ---------------------------------------------------------------------------
# 5. The straight quotes


def straight(font: ufoLib2.Font) -> None:
    """Step 5 in one master: D-75 again, on the new curly quote. `'`
    ends where it ends and has the side bearings of its head; Inter's
    pairs for it move by what the bearings lose, never past 0."""

    head = dot_of(font["period"].contours[0], slant(font))[2]
    lost = stroke(font, head, step_of(font))
    for (first, second), value in list(font.kerning.items()):
        if first == KERN1 + "quotedbl":
            gain = lost[1]
        elif second == KERN2 + "quotedbl":
            gain = lost[0]
        else:
            continue
        if value:
            font.kerning[(first, second)] = otRound(value + gain) \
                if value > 0 else min(0, otRound(value + gain))


# ---------------------------------------------------------------------------
# 6. The round dots


def is_dot(contour: Contour) -> bool:
    """A round dot: twelve points, four of them on the curve, and no
    stem: the superscript `j` draws its stem the same way."""

    box = oval(contour, 0)
    return len(contour) == 12 and box[3] < 2 * box[2] \
        and sum(1 for p in contour if p.type) == 4


def circle(contour: Contour, lean: float, wide: float,
           cx: float | None = None, foot: float | None = None,
           head: float | None = None) -> None:
    """Make a round dot a true circle ``wide`` across. It keeps its
    centre and its lean, or takes the centre ``cx``; with ``foot`` or
    ``head`` its lowest or highest point stays on that line."""

    x0, y0, full, tall = oval(contour, lean)
    cx = x0 if cx is None else cx
    cy = y0
    if foot is not None:
        cy = foot + wide / 2
    if head is not None:
        cy = head - wide / 2

    for p in contour:
        along = (p.x - (p.y - y0) * lean - x0) * wide / full
        up = (p.y - y0) * wide / tall
        p.x = otRound(cx + along + up * lean)
        p.y = otRound(cy + up)


def circles(font: ufoLib2.Font) -> None:
    """Step 6 in one master: the round dot of `i`, the round dieresis
    and the round dots of `ї` by their diameters; the round full stop
    where it was an oval; the round dot of a superscript `i j` as a
    circle of the ink it had; the dot of a round `! ?` that Inter
    flattened as the round full stop, its edge away from the stem
    where it was."""

    master = weight(font)
    lean = slant(font)

    circle(font["dotaccentcomb" + ROUND].contours[0], lean,
           ROUND_DOT[master])
    for contour in font["dieresiscomb" + ROUND].contours:
        circle(contour, lean, ROUND_PAIR[master])

    wide, gap = ROUND_YI[master]
    pair = sorted(font[NARROW + ROUND].contours,
                  key=lambda c: oval(c, lean)[0])
    middle = sum(oval(c, lean)[0] for c in pair) / 2
    for side, contour in zip((-1, 1), pair, strict=True):
        circle(contour, lean, wide, middle + side * (wide + gap) / 2)

    if master in ROUND_STOP:
        (contour,) = font["period" + ROUND].contours
        circle(contour, lean, ROUND_STOP[master],
               foot=bounds(font, contour)[1])

    for name in SUPERSCRIPT:
        for contour in font[name + ROUND].contours:
            if is_dot(contour):
                _, _, full, tall = oval(contour, lean)
                circle(contour, lean, otRound(math.sqrt(full * tall)))

    wide = oval(font["period" + ROUND].contours[0], lean)[2]
    for name, under in BANGS.items():
        dot, _ = dot_and_stem(font, name)
        if not isinstance(dot, Contour):
            continue
        _, _, full, tall = oval(dot, lean)
        if abs(full - tall) > ROUNDING:
            box = bounds(font, dot)
            circle(dot, lean, wide, **({"foot": box[1]} if under
                                       else {"head": box[3]}))


def tops_of(font: ufoLib2.Font) -> dict[str, float]:
    """The highest point of each round glyph that has a `top`."""

    return {glyph.name: bounds(font, glyph)[3] for glyph in font
            if ROUND in glyph.name and (glyph.contours or glyph.components)
            and any(anchor.name == "top" for anchor in glyph.anchors)}


def anchors(font: ufoLib2.Font, tops: dict[str, float]) -> int:
    """Step 6 in one master: `top` follows the highest point of a round
    glyph it sat on, or a unit under, as far as that point moved
    (SW-31). ``tops`` are those points before the edit. Returns how
    many moved."""

    lean, moved = slant(font), 0
    for name, was in tops.items():
        rise = bounds(font, font[name])[3] - was
        for anchor in font[name].anchors:
            if anchor.name == "top" and abs(anchor.y - was) <= 1 and rise:
                anchor.x += otRound(rise * lean)
                anchor.y += otRound(rise)
                moved += 1
    return moved


# ---------------------------------------------------------------------------
# 7. The round quote


def rightmost(curve: list) -> tuple[float, float]:
    """The point of a cubic curve, four points, that is farthest
    right."""

    def at(t: float) -> tuple[float, float]:
        weights = ((1 - t) ** 3, 3 * (1 - t) ** 2 * t, 3 * (1 - t) * t ** 2,
                   t ** 3)
        return (sum(w * p.x for w, p in zip(weights, curve, strict=True)),
                sum(w * p.y for w, p in zip(weights, curve, strict=True)))

    return max(at(step / 1000) for step in range(1001))


def terminal(font: ufoLib2.Font) -> int:
    """Step 7 in one master: the tail of the round quote ends in an
    upright cut, as the square comma's. Its lower end moves under the
    upper one, and both edges of the tail arrive level and leave the
    head upright: where the outer one left it aslant, in the Thin
    masters, it starts at the head's rightmost point. The head, the
    depth and the points stay; what is built on it follows. Returns
    the height of the cut."""

    lean, about = slant(font), pivot(font)
    points = font["quoteright" + ROUND].contours[0].points
    for p in points:
        p.x -= (p.y - about) * lean

    low, out1, out2, east, over, _, crown = points[:7]
    top, in1, in2, high = points[19:23]

    if abs(over.x - east.x) > 0.5:
        east.x, east.y = rightmost(points[3:7])
        over.x, over.y = east.x, east.y + UPRIGHT * (crown.y - east.y)

    low.x = high.x
    high.y = low.y + CUT.get(weight(font), high.y - low.y)
    out1.x, out1.y = low.x + HANDLE * (east.x - low.x), low.y
    out2.x, out2.y = east.x, east.y - HANDLE * (east.y - low.y)
    in1.x, in1.y = top.x, top.y - HANDLE * (top.y - high.y)
    in2.x, in2.y = high.x + HANDLE * (top.x - high.x), high.y

    for p in points:
        p.y = otRound(p.y)
        p.x = otRound(p.x + (p.y - about) * lean)
    return high.y - low.y


# ---------------------------------------------------------------------------
# 8. The reversed quotes of the Italic


def outline(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """The points of each contour of ``name``, parts included, with
    the lean taken out about the pivot."""

    lean, about = slant(font), pivot(font)
    glyph = font[name]
    out = [[(p.x - (p.y - about) * lean, p.y) for p in contour]
           for contour in glyph.contours]
    for part in glyph.components:
        t = part.transformation
        assert tuple(t)[:4] == (1, 0, 0, 1), name
        out += [[(x + t.dx - t.dy * lean, y + t.dy) for x, y in contour]
                for contour in outline(font, part.baseGlyph)]
    return out


def turned_over(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """Where the points of a glyph the Italic draws belong, contour by
    contour as the glyph has them: its model's, mirrored about the
    middle of the single glyph's advance with the lean taken out,
    point for point backwards, as the Roman turns the part over. The
    left contour of a double glyph is the single one, the other a step
    after it."""

    lean, about = slant(font), pivot(font)
    (model,) = outline(font, TURNED[name])
    glyph = font[name]
    single = font[name.replace("dbl", "")].width
    step = glyph.width - single
    count = len(model)
    lefts = sorted(min(p.x for p in contour) for contour in glyph.contours)

    places = []
    for contour in glyph.contours:
        after = lefts.index(min(p.x for p in contour)) * step
        places.append([
            (single - x + after + (y - about) * lean, y)
            for x, y in (model[(count - i) % count] for i in range(count))])
    return places


def off(font: ufoLib2.Font, name: str) -> float:
    """How far the farthest point of a drawn glyph is from its place."""

    return max(max(abs(p.x - x), abs(p.y - y))
               for contour, places in zip(font[name].contours,
                                          turned_over(font, name),
                                          strict=True)
               for p, (x, y) in zip(contour, places, strict=True))


def turned(font: ufoLib2.Font, name: str) -> None:
    """Step 8 for one glyph: each point goes to its place."""

    for contour, places in zip(font[name].contours,
                               turned_over(font, name), strict=True):
        for p, (x, y) in zip(contour, places, strict=True):
            p.x, p.y = otRound(x), otRound(y)


def turns(contour: Contour, end: int) -> list[tuple[float, int, float]]:
    """Where the curve that ends at the point ``end`` of ``contour``
    turns between its ends: each as (how far along, the axis, how far
    past the nearer end)."""

    curve = [contour[(end + i) % len(contour)] for i in (-3, -2, -1, 0)]
    out = []
    for axis in (0, 1):
        a, b, c, d = ((p.x, p.y)[axis] for p in curve)
        # The derivative of the curve, a quadratic in t
        roots = _roots(-a + 3 * b - 3 * c + d, 2 * (a - 2 * b + c), b - a)
        for t in roots:
            if 0 < t < 1:
                at = (a * (1 - t) ** 3 + 3 * b * (1 - t) ** 2 * t
                      + 3 * c * (1 - t) * t ** 2 + d * t ** 3)
                out.append((t, axis, max(min(a, d) - at, at - max(a, d))))
    return out


def _roots(a: float, b: float, c: float) -> list[float]:
    """The real roots of `a t^2 + b t + c`."""

    if abs(a) < 1e-9:
        return [-c / b] if abs(b) > 1e-9 else []
    inside = b * b - 4 * a * c
    if inside < 0:
        return []
    return [(-b + sign * math.sqrt(inside)) / (2 * a) for sign in (-1, 1)]


def split(contour: Contour, end: int, t: float, axis: int) -> None:
    """Cut the curve that ends at the point ``end`` in two at ``t``,
    where it turns along ``axis``: the same curve, with a smooth point
    there and both its handles square to the axis."""

    def between(one: tuple, other: tuple) -> tuple:
        return tuple(a + (b - a) * t for a, b in zip(one, other, strict=True))

    # The curve first: its start, two handles, its end
    points = list(contour.points)
    start = (end - 3) % len(points)
    first = points[0]
    points = points[start:] + points[:start]
    p0, p1, p2, p3 = ((p.x, p.y) for p in points[:4])

    a, b, c = between(p0, p1), between(p1, p2), between(p2, p3)
    d, e = between(a, b), between(b, c)
    on = between(d, e)
    d, e = (tuple(on[i] if i == axis else v[i] for i in (0, 1))
            for v in (d, e))
    points[1:3] = [Point(otRound(x), otRound(y), kind, smooth)
                   for (x, y), kind, smooth in (
                       (a, None, False), (d, None, False),
                       (on, "curve", True),
                       (e, None, False), (c, None, False))]

    # The contour starts where it did
    at = next(i for i, p in enumerate(points) if p is first)
    contour.points = points[at:] + points[:at]


def extremes(fonts: list[ufoLib2.Font], name: str) -> int:
    """Step 8 for one glyph, in every master of a style at once: a
    glyph turned over leans the other way under its points, so its
    curves pass them, up to 19 units at Thin. Each curve that passes
    its ends by more than `PAST` in some master gets a point where it
    turns, in every master on its own curve: no shape changes and the
    masters stay compatible. Returns the points added to a contour."""

    added = 0
    for index in range(len(fonts[0][name].contours)):
        contours = [font[name].contours[index] for font in fonts]
        ends = [i for i, p in enumerate(contours[0]) if p.type == "curve"]
        for end in sorted(ends, reverse=True):
            found = [turns(contour, end) for contour in contours]
            for axis in (0, 1):
                each = [[turn for turn in master if turn[1] == axis]
                        for master in found]
                if not any(turn[2] > PAST for master in each
                           for turn in master):
                    continue
                assert all(len(master) == 1 for master in each), (name, end)
                for contour, ((t, _, _),) in zip(contours, each, strict=True):
                    split(contour, end, t, axis)
                added += 1
                break
    return added


# ---------------------------------------------------------------------------
# 9. The glyph notes


def notes(font: ufoLib2.Font) -> None:
    """Step 9 in one master: each note says what the glyph follows
    now. A narrow dieresis keeps the letters its note names."""

    for name, text in NARROW_NOTES.items():
        letters = font[name].note.split("): ")[0]
        font[name].note = f"{letters}): {text}"

    for name, text in NOTES.items():
        font[name].note = text

    for name, model in TURNED.items():
        if font[name].contours:
            font[name].note = TURNED_NOTE.format(model)


# ---------------------------------------------------------------------------


def edit(font: ufoLib2.Font) -> None:
    drawn = {name: off(font, name) for name in TURNED
             if font[name].contours}
    gaps = {name: apart(font, name) for name in BANGS}
    tops = tops_of(font)

    yi(font)
    pairs = grouped(font)

    was, now = stop(font)
    if was != now:
        comma(font, was, now)
        follow(font, was, now)
    tail(font)
    straight(font)

    whole(font)
    circles(font)
    lifted = anchors(font, tops)
    moved = stems(font, gaps) if weight(font).endswith("Black") else {}

    cut = terminal(font)
    for name in drawn:
        turned(font, name)
    notes(font)
    below(font)

    left, right = dots_of(font, font[LETTERS[0]])
    print(f"{Path(font.path).stem:27} ї {left[2] - left[0]:.0f} gap "
          f"{right[0] - left[2]:.0f} advance {font[LETTERS[0]].width} "
          f"pairs {pairs}  full stop {now[1]:.0f} x {now[2]:.0f}  comma "
          f"to {bounds(font, font['comma'])[1]:.0f}  stems {moved}  "
          f"round cut {cut:.0f}  anchors {lifted}  turned, off before "
          f"{drawn}")


def main() -> None:
    master, name, low = GUARD
    for style in STYLES:
        fonts = masters(style)
        first = next(f for f in fonts if weight(f) == master)
        if bounds(first, first[name])[1] != low:
            sys.exit("the comma hangs lower already: run it on dfefc59c")
        for font in fonts:
            edit(font)

        # The turned quotes get their extremes, the masters together
        for drawn in TURNED:
            if fonts[0][drawn].contours:
                print(f"{style:27} {drawn}: {extremes(fonts, drawn)} "
                      f"points more")

        for font in fonts:
            font.save(overwrite=True)


if __name__ == "__main__":
    main()
