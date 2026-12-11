"""The quote rules of SW-326: what a later change must keep true.

On the sources, every master, both styles:

- The full stop has the size decided for its master (D-74, D-86): as
  tall as the dot of `i` but at text Regular, the square of `v0.2`,
  and at text Black, as Inter drew it; never narrower than the dot.
- The comma hangs to the line of its master (D-87); the comma below
  a letter stays over the lowest sign of the fonts.
- `! ?` hold the full stop whole, and in the Black masters their
  stems keep Inter's white over it (D-88).
- What is built on it keeps its line: the colon and the semicolon
  their top, the Greek raised dot the x-height, the middle dot its
  middle.
- The dot inside `ʘ Ͼ Ͽ` is no full stop: a contour of its own, no
  taller than wide (D-82).
- A quote is the comma with its head's top on the capital height; a
  low quote is that quote on the baseline; a reversed quote is as
  long as the others, drawn or built.
- The tail of the round quote ends in an upright cut, both its edges
  level there and upright at the head (D-92); the reversed quotes the
  Italic draws are their models turned over, to the unit (D-93).
- The straight quote ends where the curly one ends and has the side
  bearings of its head; `"` is two of them, the same step apart in
  the Roman and the Italic (D-75).
- The comma below a letter is the comma, nine tenths of it and seven
  in the Black masters, hung where Inter hung it (D-77).
- The Greek raised dot kerns by a group of its own, with a pair for
  each the straight quotes' group has, at Inter's value; the straight
  quotes' pairs stand off it by one amount per side, what the stroke's
  side bearing lost, and never past 0 (D-79).
- With `ss04`, `ŀ Ŀ` carry the round raised full stop, and the round
  tabular comma and semicolon stand over the round tabular full stop
  (D-78).

The floor between a quote and the letter beside it is
`tests/test_floors.py`; the head of the comma, `tests/test_dot_rules.py`.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
import pytest
import ufoLib2
from fontTools.misc.bezierTools import calcCubicBounds
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import RecordingPen
from fontTools.pens.transformPen import TransformPen

from away import here, need
from swinter.geometry import OpsPen, Polyline, flatten
from test_dot_rules import (
    UFOS,
    _built_on,
    _contours,
    _dots,
    _lean,
    _runs,
    _tittle,
)

STOP = {"Thin": (56, 196), "Regular": (234, 232), "Black": (408, 384),
        "DisplayThin": (58, 216), "Display": (216, 216),
        "DisplayBlack": (400, 338)}
"""A master to its full stop, width and height (D-74, D-86)."""

AS_THE_DOT = ("Thin", "DisplayThin", "Display", "DisplayBlack")
"""Where the full stop is as tall as the dot of `i`."""

TAIL = {"Thin": -313, "Regular": -313, "Black": -394,
        "DisplayThin": -303, "Display": -303, "DisplayBlack": -368}
"""Where the tail of the comma ends (D-87)."""

LOWEST = "blackLargeCircle"
"""The lowest sign of the fonts: it sets their bounds, not a comma
below a letter."""

BANGS = ("exclam", "question")
"""Built on the full stop, under a stem of their own."""

BANG_GAP = {"Black": 115, "DisplayBlack": 88}
"""The white between the full stop of `! ?` and their stem in the
Black masters, Inter's (D-88)."""

ROUND_BANG_GAP = {"Black": (92, 92), "DisplayBlack": (75, 75),
                  "BlackItalic": (84, 92), "DisplayBlackItalic": (75, 99)}
"""The same in the round family, whose dot is a circle, by the name of
the master: under `!` and under `?`. The Italic has Inter's too, which
are not the Roman's (SW-343)."""

ROUND_DOT = 12
"""The points of a round dot: no stem of `! ?` has as many."""

COLON_TOP = {"Thin": 1053, "Regular": 1055, "Black": 1066,
             "DisplayThin": 1056, "Display": 1056, "DisplayBlack": 1056}
"""The top of the colon and the semicolon, Inter's."""

MIDDLE = {"Thin": 697, "Regular": 704, "Black": 704,
          "DisplayThin": 693, "Display": 708, "DisplayBlack": 704}
"""The middle of the middle dot, Inter's."""

HUNG = {"Thin": -174, "Regular": -160, "Black": -107,
        "DisplayThin": -172, "Display": -134, "DisplayBlack": -123}
"""The top of the comma below a letter, Inter's to the unit."""

OWN_DOT = ("bullseye", "uni03FE", "uni03FF")
"""`ʘ Ͼ Ͽ`: Inter's dot, drawn into each."""

CURLY = ("quoteright", "quoteleft", "quotedblright", "quotedblleft")
REVERSED = ("quotereversed", "quotedblreversed")
"""Built on the comma in the Roman, drawn in the Italic."""

MIRRORED = {"quotereversed": "quoteright", "reversedsemicolon": "semicolon",
            "quotedblreversed": "quotedblright",
            "quotereversed.round": "quoteright.round",
            "quotedblreversed.round": "quotedblright.round"}
"""A reversed sign to its model."""

TURNED_OFF = 1
"""How far a drawn reversed sign may stand from its model turned over,
in units: its leaning points are rounded to whole units, half a unit
at most, and the point more where a curve turns moves that curve by
half a unit at most (D-93). The masters need 0.95. A part turned over
is exact."""

DRAWN = ("quotereversed", "quotereversed.round", "quotedblreversed.round")
"""The reversed quotes the Italic draws."""

SET_BELOW = {"commabelowcmb": "commaaccent"}
"""The combining comma below to the comma below a letter (D-95)."""
LOW = {"quotesinglbase": "quoteright", "quotedblbase": "quotedblright"}
STRAIGHT = ("quotesingle", "quotedbl")

KERN = ("public.kern1.", "public.kern2.")
RAISED_DOT = {"anoteleia", "anoteleia.round"}

ROUND_RAISED = ("ldot.round", "Ldot.round")
ROUND_TABULAR = ("comma.tf.round", "semicolon.tf.round")


def _master(ufo: Path) -> str:
    return ufo.stem.removeprefix("Swinter-").removesuffix("Italic") \
        or "Regular"


def _box(font: ufoLib2.Font, name: str) -> tuple:
    pen = BoundsPen(font)
    font[name].draw(pen)
    return pen.bounds


def _stop(font: ufoLib2.Font) -> tuple:
    (stop,) = _dots(font, "period")
    return stop


def _run(font: ufoLib2.Font, name: str, height: float) -> tuple:
    """The ink of ``name`` on a line at ``height``, the lean taken
    out: its left and its right end."""

    runs = _runs(font, _contours(font, name), height)
    return runs[0][0], runs[-1][1]


def _head_middle(font: ufoLib2.Font, name: str, tall: float) -> float:
    """The middle of the widest ink of ``name`` on any line from the
    baseline up to ``tall``, curves followed, the lean taken out: the
    middle of a round head or dot."""

    pen = OpsPen(font)
    font[name].draw(pen)
    edges = [(a, b) for points in flatten(pen.ops, 0.5)
             for a, b in zip(points, points[1:] + points[:1], strict=True)]
    widest = (0.0, 0.0)
    for y in (step + 0.5 for step in range(math.ceil(tall))):
        cuts = sorted(a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                      for a, b in edges if (a[1] <= y) != (b[1] <= y))
        for left, right in zip(cuts[::2], cuts[1::2], strict=True):
            widest = max(widest, (right - left,
                                  (left + right) / 2 - y * _lean(font)))
    return widest[1]


# ---------------------------------------------------------------------------
# The full stop and what is built on it


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_full_stop_has_the_size_of_its_master(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    _, bottom, width, height = _stop(font)
    dot = _tittle(font)

    assert bottom == 0
    assert (width, height) == pytest.approx(STOP[_master(ufo)], abs=1)
    assert width >= dot[2] - 1
    if _master(ufo) in AS_THE_DOT:
        assert height == dot[3]
    else:
        assert height > dot[3]


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_comma_hangs_to_the_line_of_its_master(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    lowest = _box(font, LOWEST)[1]

    assert _box(font, "comma")[1] == TAIL[_master(ufo)]
    for glyph in font:
        if _built_on(font, glyph.name, "commaaccent") \
                or _built_on(font, glyph.name, "commaaccent.round"):
            assert _box(font, glyph.name)[1] > lowest, glyph.name


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_marks_hold_the_full_stop_whole(ufo: Path):
    """`! ?`, and through them `¡ ¿`: the full stop as it is, and in
    the Black masters Inter's white between it and the stem, in the
    round family too."""

    font = ufoLib2.Font.open(ufo)
    master = _master(ufo)
    top = _stop(font)[3]
    for name in BANGS:
        (part,) = font[name].components
        assert part.baseGlyph == "period", name
        assert tuple(part.transformation)[:4] == (1, 0, 0, 1), name
        assert part.transformation.dy == 0, name

        (stem,) = font[name].contours
        white = min(p.y for p in stem) - top
        assert white >= 0
        if master in BANG_GAP:
            assert white == BANG_GAP[master], name

        contours = font[name + ".round"].contours
        (dot,) = [c for c in contours if len(c) == ROUND_DOT]
        (stem,) = [c for c in contours if c is not dot]
        white = min(p.y for p in stem) - max(p.y for p in dot)
        if master in BANG_GAP:
            kept = ROUND_BANG_GAP[ufo.stem.removeprefix("Swinter-")]
            assert white == pytest.approx(kept[BANGS.index(name)],
                                          abs=1), name


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_what_stands_on_the_full_stop_keeps_its_line(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    height = _stop(font)[3]

    for name in ("colon", "semicolon"):
        assert _box(font, name)[3] == COLON_TOP[_master(ufo)], name
    for name in here(ufo, ["anoteleia"]):
        assert _box(font, name)[3] == font.info.xHeight
        assert _box(font, name)[1] == font.info.xHeight - height

    _, low, _, high = _box(font, "periodcentered")
    assert high - low == height
    assert (low + high) / 2 == pytest.approx(MIDDLE[_master(ufo)], abs=0.5)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dot_in_a_ring_is_no_full_stop(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for name in here(ufo, OWN_DOT):
        assert _built_on(font, name, "period") == 0, name
        (dot,) = _dots(font, name)
        assert dot[3] <= dot[2] + 1, name


# ---------------------------------------------------------------------------
# The quotes


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_a_quote_is_the_comma_on_the_capital_height(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    _, bottom, _, top = _box(font, "comma")

    for name in CURLY:
        assert _built_on(font, name, "comma") == 1 + ("dbl" in name), name
        box = _box(font, name)
        assert box[3] == font.info.capHeight, name
        assert box[3] - box[1] == top - bottom, name
    for name in REVERSED:
        box = _box(font, name)
        assert box[3] == font.info.capHeight, name
        assert box[3] - box[1] == top - bottom, name
    for name in here(ufo, ["reversedsemicolon"]):
        assert _box(font, name)[1::2] == _box(font, "semicolon")[1::2]
    for name, high in LOW.items():
        assert _built_on(font, name, high) == 1, name
        assert (_box(font, name)[1], _box(font, name)[3]) == (bottom, top)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_straight_quote_ends_on_the_line_of_the_curly_one(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    stroke, curly = font["quotesingle"], font["quoteright"]

    box = _box(font, stroke.name)
    assert box[3] == font.info.capHeight
    assert box[1] == _box(font, curly.name)[1]

    # The side bearings of the curly quote's head, at the top, where
    # a tapered stroke is widest
    across = font.info.capHeight - 1
    left, right = _run(font, stroke.name, across)
    head = _run(font, curly.name, across)
    assert left == pytest.approx(head[0], abs=1.5)
    assert stroke.width - right == pytest.approx(curly.width - head[1],
                                                 abs=1.5)
    assert right - left <= head[1] - head[0]


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_double_straight_quote_is_two_strokes(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    double = font["quotedbl"]
    first, second = double.components

    assert not double.contours
    assert (first.baseGlyph, second.baseGlyph) == ("quotesingle",) * 2
    assert tuple(first.transformation) == (1, 0, 0, 1, 0, 0)
    step = second.transformation.dx
    assert tuple(second.transformation) == (1, 0, 0, 1, step, 0)
    assert double.width == font["quotesingle"].width + step

    # The strokes stand apart
    left, right = _run(font, "quotesingle", font.info.capHeight - 1)
    assert step > right - left


@pytest.mark.parametrize("roman", [u for u in UFOS if "Italic" not in u.stem],
                         ids=lambda p: p.stem)
def test_the_italic_double_quote_has_the_step_of_the_roman(roman: Path):
    name = roman.stem.replace("Regular", "") + "Italic"
    italic = ufoLib2.Font.open(roman.with_name(name + ".ufo"))
    steps = [font["quotedbl"].components[1].transformation.dx
             for font in (ufoLib2.Font.open(roman), italic)]
    assert steps[0] == steps[1]


def _upright(font: ufoLib2.Font, name: str) -> list[Polyline]:
    """The contours of ``name``, parts included, with the lean taken
    out: each as a polyline, within 0.05 units of its outline."""

    pen = OpsPen(font)
    font[name].draw(TransformPen(pen, Transform(1, 0, -_lean(font), 1)))
    return flatten(pen.ops, 0.05)


def _far(one: np.ndarray, other: np.ndarray) -> float:
    """How far the corner of the polyline ``one`` furthest from the
    polyline ``other`` stands from it."""

    start, along = other, np.roll(other, -1, axis=0) - other
    length = (along ** 2).sum(axis=1)
    off = one[:, None, :] - start[None]
    t = np.clip((off * along).sum(axis=2) / np.where(length, length, 1), 0, 1)
    apart = np.hypot(*np.moveaxis(off - t[..., None] * along, 2, 0))
    return float(apart.min(axis=1).max())


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_a_reversed_sign_is_its_model_turned_over(ufo: Path):
    """The reversed quotes of both families and the reversed semicolon,
    parts turned over in the Roman and drawings in the Italic: the
    model's outline mirrored, the lean taken out, each contour about
    the middle of its own box. The whole outline, its curves with it,
    both ways: no corner of one further than `TURNED_OFF` from the
    other; a part turned over stands on it."""

    font = ufoLib2.Font.open(ufo)
    allowed = TURNED_OFF if _lean(font) else 0.01

    def shapes(name: str, mirrored: bool) -> list[np.ndarray]:
        """Each contour from the edge of its box, left to right, or
        from the right one leftwards."""

        out = []
        for points in map(np.array, _upright(font, name)):
            xs = points[:, 0]
            out.append(np.column_stack(
                [xs.max() - xs if mirrored else xs - xs.min(), points[:, 1]]))
        return sorted(out, key=lambda c: (c[:, 1].min(), c[:, 1].max()))

    for name in here(ufo, MIRRORED):
        drawn, turned = shapes(name, False), shapes(MIRRORED[name], True)
        assert len(drawn) == len(turned), name
        for one, other in zip(drawn, turned, strict=True):
            assert max(_far(one, other), _far(other, one)) <= allowed, name


@pytest.mark.parametrize("ufo", [u for u in UFOS if "Italic" in u.stem],
                         ids=lambda p: p.stem)
def test_a_drawn_reversed_quote_has_a_point_where_a_curve_turns(ufo: Path):
    """The Italic draws them leaning the other way than their model's
    points lie: no curve passes its two ends, across or up, by more
    than a unit (D-93)."""

    font = ufoLib2.Font.open(ufo)
    for name in DRAWN:
        pen = RecordingPen()
        font[name].draw(pen)
        start = None
        for step, args in pen.value:
            if step == "curveTo":
                x0, y0, x1, y1 = calcCubicBounds(start, *args)
                (ax, ay), (bx, by) = start, args[-1]
                assert max(min(ax, bx) - x0, x1 - max(ax, bx),
                           min(ay, by) - y0, y1 - max(ay, by)) <= 1, name
            if args:
                start = args[-1]


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_round_quote_ends_in_an_upright_cut(ufo: Path):
    """The tail of the round quote, the lean taken out: its two ends
    stand over each other, both edges arrive level there, and both
    leave the head upright."""

    font = ufoLib2.Font.open(ufo)
    lean = _lean(font)
    (contour,) = font["quoteright.round"].contours
    flat = [(p.x - p.y * lean, p.y) for p in contour]
    low, out1, out2, east, over = flat[:5]
    top, in1, in2, high = flat[19:23]

    def same(*values: float) -> bool:
        return max(values) - min(values) <= 1

    assert same(low[0], high[0]) and high[1] - low[1] >= 40
    assert out1[1] == low[1] and in2[1] == high[1]
    assert same(out2[0], east[0], over[0]) and same(in1[0], top[0])


@pytest.mark.parametrize("ufo", [u for u in UFOS if "Italic" in u.stem],
                         ids=lambda p: p.stem)
def test_the_drawn_double_reversed_quote_is_two_single_ones(ufo: Path):
    """The round one, which the Italic draws: the single one and a
    second, the two glyphs' difference in advance after it."""

    font = ufoLib2.Font.open(ufo)
    single, double = (font[name + ".round"]
                      for name in ("quotereversed", "quotedblreversed"))
    step = double.width - single.width
    (model,) = single.contours

    assert sorted(
        [(p.x, p.y) for p in contour] for contour in double.contours
    ) == sorted([(p.x + by, p.y) for p in model] for by in (0, step))


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_straight_quotes_pairs_keep_inters_white(ufo: Path):
    """Each pair of the straight quotes' group against the copy the
    raised dot's group holds, Inter's value: one amount more on each
    side, what the stroke's side bearing lost; a pair that tucked by
    less than that is 0, and none passes 0 that did not."""

    need(ufo, "anoteleia")
    font = ufoLib2.Font.open(ufo)
    for side, kern in enumerate(KERN):
        moved = {}
        for pair, inter in font.kerning.items():
            if pair[side] != kern + "anoteleia":
                continue
            now = font.kerning[tuple(
                kern + "quotedbl" if name == pair[side] else name
                for name in pair)]
            moved[pair[1 - side]] = (inter, now)

        gains = {now - inter for inter, now in moved.values()
                 if inter > 0 or now < 0}
        assert len(gains) == 1, (kern, gains)
        (gain,) = gains
        for other, (inter, now) in moved.items():
            assert now == (inter + gain if inter > 0
                           else min(0, inter + gain) if inter else 0), other


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_comma_below_a_letter_is_the_comma(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    (part,) = font["commaaccent"].components
    t = part.transformation

    assert part.baseGlyph == "comma" and not font["commaaccent"].contours
    scale = 0.7 if "Black" in ufo.stem else 0.9
    assert (t.xx, t.xy, t.yx, t.yy) == (scale, 0, 0, scale)
    assert _box(font, "commaaccent")[3] == pytest.approx(
        HUNG[_master(ufo)], abs=1)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_combining_comma_below_is_the_comma_below_a_letter(ufo: Path):
    """U+0326, set under a letter that has no glyph with the comma
    (`k̦ d̦`): the part of `ķ ș`, its anchor on the mark's own."""

    font = ufoLib2.Font.open(ufo)
    for name, model in SET_BELOW.items():
        (part,) = font[name].components
        t = part.transformation
        (own,) = [a for a in font[name].anchors if a.name == "_bottom"]
        (its,) = [a for a in font[model].anchors if a.name == "_bottom"]

        assert part.baseGlyph == model and not font[name].contours
        assert (t.xx, t.xy, t.yx, t.yy) == (1, 0, 0, 1)
        assert (its.x + t.dx, its.y + t.dy) == (own.x, own.y)
        assert _box(font, name)[1::2] == _box(font, model)[1::2]


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_raised_dot_kerns_by_a_group_of_its_own(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for kern in KERN:
        assert set(font.groups[kern + "quotedbl"]) == set(STRAIGHT)

    need(ufo, "anoteleia")
    for side, kern in enumerate(KERN):
        assert set(font.groups[kern + "anoteleia"]) == RAISED_DOT
        quotes = {pair[1 - side] for pair in font.kerning
                  if pair[side] == kern + "quotedbl"
                  and pair[1 - side].startswith("public.")}
        dot = {pair[1 - side] for pair in font.kerning
               if pair[side] == kern + "anoteleia"}
        assert quotes and quotes <= dot


# ---------------------------------------------------------------------------
# The round family


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_round_ldot_carries_the_round_raised_full_stop(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for name in ROUND_RAISED:
        assert _built_on(font, name, "periodcentered.round") == 1, name
        assert _built_on(font, name, "dotaccentcomb.round") == 0, name


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_round_tabular_signs_stand_over_the_tabular_full_stop(ufo: Path):
    """The head of the comma, and of the semicolon's comma, over the
    middle of the full stop: a column of `1,5` and `1.5` lines up."""

    font = ufoLib2.Font.open(ufo)
    tall = _box(font, "period.tf.round")[3]
    place = _head_middle(font, "period.tf.round", tall)

    for name in ROUND_TABULAR:
        assert font[name].width == font["period.tf.round"].width
        assert _head_middle(font, name, tall) == pytest.approx(
            place, abs=1), name
