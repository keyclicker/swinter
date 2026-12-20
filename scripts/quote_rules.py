"""SW-326, for the record: the quote rules, the last PR of the dot job.

    uv run scripts/quote_rules.py

Run once, on the sources of `a70f0f32`; it refuses sources whose Thin
full stop is as tall as the dot of `i` already. Both styles, every
master. The numbers, and the open fonts each rule was measured on, are
D-74 to D-82.

1. The full stop (`stop`): from Thin to Regular as tall as the dot of
   `i` and as wide in stems as at Regular; Black as it was.
2. The comma (`comma`): its head is the full stop, its tail as drawn.
3. What is built on the two (`follow`): a quote is the comma with its
   head's top on the capital height; the colon keeps its top, the
   middle dot its middle, the comma below a letter its distance.
   `ʘ Ͼ Ͽ` keep Inter's dot, drawn into them (`own_dot`): a dot in a
   ring is no full stop. The reversed quotes and the reversed
   semicolon (U+201B, U+201F, U+204F), which the Italic draws where
   the Roman turns a part over, follow their model point by point
   (`mirror`).
4. The straight quotes (`stroke`): as long as the curly quote, with
   the side bearings of its head; `"` is two of them, a step apart:
   the Roman's, which the Italic takes too.
5. Their kerning (`straight_pairs`): the Greek raised dot, which
   shared their group, gets a group of its own with the same pairs;
   Inter's pairs for the stroke move by what its side bearings lose,
   so the white is the one Inter drew.
6. The round family (`round_middle_dot`, `round_tabular`): `Ŀ` takes
   the round raised full stop of `ŀ`; the round tabular comma and
   semicolon stand where the round tabular full stop does (SW-305).

7. The tucks of D-63 and the floors, as `dot_kerning.py --floors`
   sets them: the pairs the square quotes took from Inter's default
   ones are taken again from their record, `tucked-pairs.toml`, by the
   new quotes' side bearings and to the level Inter's own pairs keep
   with them now.

A leaning master is edited with the lean taken out about half the
x-height, where the Italic was sheared from the Roman.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import dot_kerning
import ufoLib2
from dot_geometry import STYLES, masters, slant, weight
from dot_rules import bounds, dot_of, reshape, tittle_of
from fontTools.misc.roundTools import otRound
from fontTools.pens.recordingPen import DecomposingRecordingPen
from ufoLib2.objects import Component, Contour, Point

from swinter.geometry import OpsPen, flatten

ROUND = ".round"
KERN1, KERN2 = "public.kern1.", "public.kern2."

STOP = {"Thin": (56, 196), "Regular": (220, 196), "DisplayThin": (58, 216)}
"""The full stop of the masters that change: width and height. As
tall as the dot of `i`; 1.22 stems wide in text and 1.27 in Display,
as Regular has it. Display Regular is 216 by 216 already; the Black
masters keep a full stop 1.14 to 1.48 dots tall."""

KEEP_TOP = ("colon", "semicolon", "anoteleia")
"""A full stop set above the line whose top stays where it was: the
upper dot of `: ;` and the Greek raised dot, at the x-height."""

KEEP_MIDDLE = ("periodcentered",)
"""One whose middle stays: the middle dot."""

OWN_DOT = ("bullseye", "uni03FE", "uni03FF")
"""`ʘ Ͼ Ͽ`: the dot inside is no full stop, and as tall as the dot of
`i` it would be a bar. It keeps Inter's drawing as a contour of its
own, as the small `ͼ ͽ` have theirs."""

MIRRORED = {"quotereversed": "quoteright", "reversedsemicolon": "semicolon"}
"""A glyph the Italic draws, where the Roman turns its model over:
the model mirrored upright, leaning as the rest."""

KEEP_FOOT = ("period.numr", "threedotsabovecomb", "fourdotsabovecomb")
"""One that stands on a line of its own."""

HUNG = {"commaaccent": "comma", "tripleunderdotcomb": "ellipsis"}
"""A part hung under the baseline: its top stays, it grows downward."""

SET_BELOW = {"commabelowcmb": "commaaccent"}
"""The combining comma below (U+0326) to the comma below a letter: the
same part, on the mark's own anchor (SW-340, `below`)."""

LOWERED = ("quoteright", "quotedblright")
"""The low quotes are these, moved down to the comma's place."""

GROUP = "quotedbl"
"""The kerning group of the straight quotes, both sides."""

RAISED_DOT = ("anoteleia", "anoteleia" + ROUND)
"""The Greek raised dot shared that group; it gets `anoteleia`."""

MIDDLE = ("Ldot" + ROUND, "periodcentered" + ROUND, "dotaccentcomb" + ROUND)
TABULAR = (("comma.tf", "comma"), ("semicolon.tf", "semicolon"))
"""A round tabular sign and the glyph it sets in its cell: its head,
or its upper dot, goes where `period.tf.round` stands."""


def lean_of(font: ufoLib2.Font) -> tuple[float, float]:
    """The lean of a master and the height it was sheared about."""

    return slant(font), font.info.xHeight / 2


def box(font: ufoLib2.Font, name: str) -> tuple[float, float, float, float]:
    return bounds(font, font[name])


def slide(part: Component, dy: float, lean: float) -> None:
    """Move a part ``dy`` up, along the lean."""

    t = part.transformation
    part.transformation = (t.xx, t.xy, t.yx, t.yy,
                           t.dx + otRound(dy * lean), t.dy + otRound(dy))


# ---------------------------------------------------------------------------
# 1, 2. The full stop and the comma's head


def stop(font: ufoLib2.Font) -> tuple[tuple, tuple]:
    """Step 1 in one master: the full stop before and after, as
    (left, width, height) with the lean taken out."""

    lean = slant(font)
    contour = font["period"].contours[0]
    left, _, width, height = dot_of(contour, lean)
    now = STOP.get(weight(font))
    if now is None:
        return (left, width, height), (left, width, height)
    reshape(contour, left + (width - now[0]) / 2, 0, now[0], now[1], lean)
    return (left, width, height), (left + (width - now[0]) / 2, *now)


def comma(font: ufoLib2.Font, was: tuple, now: tuple) -> None:
    """Step 2 in one master: the head takes the full stop's box; the
    tail keeps its drawing and moves with the head's right side."""

    lean = slant(font)
    height, tall = was[2], now[2]
    narrower = now[0] - was[0]
    (contour,) = font["comma"].contours
    top = sorted((p for p in contour if p.y == height), key=lambda p: p.x)
    foot = min((p for p in contour if p.y == 0), key=lambda p: p.x)
    assert len(top) == 2, font.path
    for p in contour:
        left_side = p is top[0] or p is foot
        p.x = otRound(p.x + (narrower if left_side else -narrower)
                      + ((tall - height) * lean if p in top else 0))
        if p in top:
            p.y = tall


# ---------------------------------------------------------------------------
# 3. What is built on them


def follow(font: ufoLib2.Font, was: tuple, now: tuple) -> list[str]:
    """Step 3 in one master. Every glyph that sets a full stop or a
    comma off the baseline has its rule here, or the script stops."""

    lean = slant(font)
    cap = font.info.capHeight
    grew = now[2] - was[2]
    moved = []
    for glyph in font:
        if glyph.name.endswith(ROUND) or ROUND + "." in glyph.name:
            continue
        for part in glyph.components:
            t = part.transformation
            base = part.baseGlyph
            if base == "comma" and (t.xx, t.yy) == (1, 1) \
                    and t.dy == cap - was[2]:
                slide(part, -grew, lean)       # a quote: the top stays
            elif base in LOWERED and t.dy == was[2] - cap:
                slide(part, grew, lean)        # a low quote: the comma
            elif HUNG.get(glyph.name) == base:
                slide(part, -grew * t.yy, lean)
            elif base == "period" and t.dy and glyph.name in KEEP_TOP:
                slide(part, -grew, lean)
            elif base == "period" and t.dy and glyph.name in KEEP_MIDDLE:
                slide(part, -grew * t.yy / 2, lean)
            elif base in ("period", "comma", *LOWERED) and t.dy \
                    and glyph.name not in KEEP_FOOT \
                    and (t.xx, t.yy) != (-1, -1):
                sys.exit(f"{glyph.name}: no rule for its {base}")
            else:
                continue
            moved.append(glyph.name)
    return moved


def below(font: ufoLib2.Font) -> list[str]:
    """The marks of `SET_BELOW` in one master: the drawing goes and
    the comma below a letter comes as a part, its `_bottom` on the
    mark's own. The mark keeps its anchor and its advance. Not a step
    of this script: `dot_round_two.py` runs it (D-95)."""

    def bottom(name: str):
        (anchor,) = [a for a in font[name].anchors if a.name == "_bottom"]
        return anchor

    for name, model in SET_BELOW.items():
        own, its = bottom(name), bottom(model)
        glyph = font[name]
        glyph.contours.clear()
        glyph.components.clear()
        glyph.components.append(Component(
            model, (1, 0, 0, 1, own.x - its.x, own.y - its.y)))
    return list(SET_BELOW)


def own_dot(font: ufoLib2.Font) -> None:
    """Step 3 for `OWN_DOT`, before the full stop changes: the part
    becomes a contour, where it stands and as large as it is."""

    for name in OWN_DOT:
        glyph = font[name]
        (part,) = [c for c in glyph.components if c.baseGlyph == "period"]
        t = part.transformation
        (dot,) = font["period"].contours
        glyph.contours.append(Contour([
            Point(otRound(t.xx * p.x + t.yx * p.y + t.dx),
                  otRound(t.xy * p.x + t.yy * p.y + t.dy), p.type, p.smooth)
            for p in dot]))
        glyph.components.remove(part)


def flat_points(font: ufoLib2.Font, name: str) -> list[tuple[float, float]]:
    """Every point of ``name``, parts included, in drawing order, with
    the lean taken out."""

    lean = slant(font)
    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    return [(x - y * lean, y) for _, args in pen.value for x, y in args]


def mirror(font: ufoLib2.Font, name: str, before: list[tuple]) -> None:
    """Step 3 for a glyph of `MIRRORED` that is drawn: each point goes
    where its point of the model went, mirrored. ``before`` are the
    model's points before the edit. Each contour has an axis of its
    own: Inter set the dot of the reversed semicolon by hand."""

    lean = slant(font)
    moves = [(old, (new[0] - old[0], new[1] - old[1])) for old, new
             in zip(before, flat_points(font, MIRRORED[name]), strict=True)]

    def places(contour: Contour, axis: float) -> list[tuple] | None:
        found = []
        for p in contour:
            x, y = p.x - p.y * lean, p.y
            twins = {move for old, move in moves
                     if abs(axis - old[0] - x) <= 1.5 and old[1] == y}
            if len(twins) != 1:
                return None
            found.append(*twins)
        return found

    for contour in font[name].contours:
        first = contour[0]
        axes = {first.x - first.y * lean + old[0] for old, _ in moves
                if old[1] == first.y}
        fits = [found for axis in sorted(axes)
                if (found := places(contour, axis))]
        if not fits or any(fit != fits[0] for fit in fits):
            sys.exit(f"{name}: a contour is no mirror of {MIRRORED[name]}")
        for p, (dx, dy) in zip(contour, fits[0], strict=True):
            x = p.x - p.y * lean
            p.y = otRound(p.y + dy)
            p.x = otRound(x - dx + p.y * lean)


# ---------------------------------------------------------------------------
# 4. The straight quotes


def stroke(font: ufoLib2.Font, head: float, step: int
           ) -> tuple[float, float]:
    """Step 4 in one master: `quotesingle` ends where `quoteright`
    ends and has the side bearings of its head, ``head`` wide; the
    second stroke of `quotedbl` stands ``step`` after the first.
    Returns what the left and the right side bearing lost."""

    lean, pivot = lean_of(font)
    curly = font["quoteright"]
    bearing = (curly.width - head) / 2
    bottom = box(font, "quoteright")[1]

    glyph = font["quotesingle"]
    (contour,) = glyph.contours
    low = min(p.y for p in contour)
    flat = {id(p): p.x - (p.y - pivot) * lean for p in contour}
    left, right = min(flat.values()), max(flat.values())
    lost = left - bearing, glyph.width - right - bearing
    for p in contour:
        if p.y == low:
            p.y = otRound(bottom)
        p.x = otRound(flat[id(p)] - lost[0] + (p.y - pivot) * lean)
    glyph.width = otRound(2 * bearing + right - left)

    double = font["quotedbl"]
    assert [c.baseGlyph for c in double.components] == ["quotesingle"] * 2
    double.components[1].transformation = (1, 0, 0, 1, step, 0)
    double.width = otRound(glyph.width + step)
    return lost


def step_of(font: ufoLib2.Font) -> int:
    """How far the second stroke of `quotedbl` stands after the first."""

    return otRound(font["quotedbl"].components[1].transformation.dx)


def straight_pairs(font: ufoLib2.Font, lost: tuple[float, float]) -> int:
    """Step 5 in one master; returns the pairs it moved."""

    for side in (KERN1, KERN2):
        members = font.groups[side + GROUP]
        font.groups[side + "anoteleia"] = [n for n in members
                                           if n in RAISED_DOT]
        font.groups[side + GROUP] = [n for n in members
                                     if n not in RAISED_DOT]

    moved = 0
    for (first, second), value in list(font.kerning.items()):
        assert (first, second) != (KERN1 + GROUP, KERN2 + GROUP)
        if first == KERN1 + GROUP:
            font.kerning[(KERN1 + "anoteleia", second)] = value
            gain = lost[1]
        elif second == KERN2 + GROUP:
            font.kerning[(first, KERN2 + "anoteleia")] = value
            gain = lost[0]
        else:
            continue
        if value:
            font.kerning[(first, second)] = otRound(value + gain) \
                if value > 0 else min(0, otRound(value + gain))
            moved += 1
    return moved


# ---------------------------------------------------------------------------
# 6. The round family


def round_middle_dot(font: ufoLib2.Font) -> None:
    """`Ŀ` with `ss04`: the round raised full stop on the middle of
    the dot it drew, as the square one has it since D-72."""

    name, stop_, dot = MIDDLE
    glyph = font[name]
    (old,) = [c for c in glyph.components if c.baseGlyph == dot]
    x0, y0, x1, y1 = bounds(font, old)
    a0, b0, a1, b1 = box(font, stop_)
    dx = otRound((x0 + x1 - a0 - a1) / 2)
    dy = otRound((y0 + y1 - b0 - b1) / 2)
    glyph.components[glyph.components.index(old)] = Component(
        stop_, (1, 0, 0, 1, dx, dy))
    for anchor in glyph.anchors:
        if anchor.name == "top" and abs(anchor.y - y1) <= 1:
            anchor.y = otRound(b1 + dy)


def head_middle(font: ufoLib2.Font, name: str, tall: float) -> float:
    """The middle of the widest ink of ``name`` on any line from the
    baseline up to ``tall``, the lean taken out there: the middle of a
    round head or dot, be it drawn upright or leaning."""

    lean = slant(font)
    pen = OpsPen(font)
    font[name].draw(pen)
    edges = [(a, b) for points in flatten(pen.ops, 0.5)
             for a, b in zip(points, points[1:] + points[:1], strict=True)]
    widest = (0.0, 0.0)
    for y in (step + 0.5 for step in range(math.ceil(tall))):
        cuts = sorted(a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                      for a, b in edges if (a[1] <= y) != (b[1] <= y))
        for left, right in zip(cuts[::2], cuts[1::2], strict=True):
            widest = max(widest, (right - left, (left + right) / 2 - y * lean))
    return widest[1]


def round_tabular(font: ufoLib2.Font) -> None:
    """SW-305: the head of the round tabular comma over the middle of
    the round tabular full stop, as the square ones stand. The
    semicolon moves as the comma: its comma is that comma, and its dot
    stays where Inter set it over the head."""

    tall = box(font, "period.tf" + ROUND)[3]
    place = head_middle(font, "period.tf" + ROUND, tall)
    comma_, semicolon = (font[name + ROUND] for name, _ in TABULAR)
    for glyph, (_, model) in zip((comma_, semicolon), TABULAR, strict=True):
        (part,) = glyph.components
        assert part.baseGlyph == model + ROUND, glyph.name
    assert comma_.components[0].transformation \
        == semicolon.components[0].transformation
    (lower,) = [c for c in font["semicolon" + ROUND].components
                if c.baseGlyph == "comma" + ROUND]
    assert tuple(lower.transformation) == (1, 0, 0, 1, 0, 0)

    dx = otRound(place - head_middle(font, "comma" + ROUND, tall))
    for glyph in (comma_, semicolon):
        dy = glyph.components[0].transformation.dy
        glyph.components[0].transformation = (1, 0, 0, 1, dx, dy)


# ---------------------------------------------------------------------------


def edit(font: ufoLib2.Font, step: int) -> None:
    own_dot(font)
    drawn = {name: flat_points(font, model)
             for name, model in MIRRORED.items() if font[name].contours}
    was, now = stop(font)
    built = []
    if was != now:
        comma(font, was, now)
        built = follow(font, was, now)
        for name, before in drawn.items():
            mirror(font, name, before)
        built += list(drawn)
    lost = stroke(font, now[1], step)
    pairs = straight_pairs(font, lost)
    round_middle_dot(font)
    round_tabular(font)
    q = font["quotesingle"]
    print(f"{Path(font.path).stem:27} full stop {was[1]:.0f} x {was[2]:.0f}"
          f" -> {now[1]:.0f} x {now[2]:.0f}  built on it {len(built)}  "
          f"' ends at {box(font, 'quotesingle')[1]:.0f}, advance "
          f"{q.width}, side bearings lost {lost[0]:.0f} {lost[1]:.0f}, "
          f"pairs {pairs}")


# ---------------------------------------------------------------------------
def main() -> None:
    steps = {}  # of the Roman, by master: the Italic takes them
    for style in STYLES:
        fonts = masters(style)
        thin = next(f for f in fonts if weight(f) == "Thin")
        tall = tittle_of(thin)[2] - tittle_of(thin)[1]
        if dot_of(thin["period"].contours[0], slant(thin))[3] == tall:
            sys.exit("the Thin full stop is as tall as the dot of i: "
                     "run it on a70f0f32")
        for font in fonts:
            master = Path(font.path).stem.removesuffix("Italic")
            edit(font, steps.setdefault(master.replace(
                "Swinter-", "") or "Regular", step_of(font)))
        for font in fonts:
            font.save(overwrite=True)

    # 7. The tucks and the floors
    for style in STYLES:
        fonts, lines = dot_kerning.lines_of(style)
        dot_kerning.tucks(fonts, lines, dot_kerning.retaken(fonts))
        dot_kerning.floors(fonts, lines)
        for font in fonts:
            font.save(overwrite=True)


if __name__ == "__main__":
    main()
