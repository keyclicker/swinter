"""The quote rules of SW-326: what a later change must keep true.

On the sources, every master, both styles:

- The full stop has the size decided for its master (D-74): from Thin
  to Regular as tall as the dot of `i`, in the Black masters as Inter
  drew it; never narrower than the dot.
- What is built on it keeps its line: the colon and the semicolon
  their top, the Greek raised dot the x-height, the middle dot its
  middle.
- The dot inside `ʘ Ͼ Ͽ` is no full stop: a contour of its own, no
  taller than wide (D-82).
- A quote is the comma with its head's top on the capital height; a
  low quote is that quote on the baseline; a reversed quote is as
  long as the others, drawn or built.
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

import pytest
import ufoLib2
from fontTools.pens.boundsPen import BoundsPen

from away import here, need
from swinter.geometry import OpsPen, flatten
from test_dot_rules import (
    UFOS,
    _built_on,
    _contours,
    _dots,
    _lean,
    _runs,
    _tittle,
)

STOP = {"Thin": (56, 196), "Regular": (220, 196), "Black": (408, 384),
        "DisplayThin": (58, 216), "Display": (216, 216),
        "DisplayBlack": (400, 384)}
"""A master to its full stop, width and height (D-74)."""

AS_THE_DOT = ("Thin", "Regular", "DisplayThin", "Display")
"""Where the full stop is as tall as the dot of `i`."""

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

MIRRORED = {"quotereversed": "quoteright", "reversedsemicolon": "semicolon"}
"""A reversed sign to its model."""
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


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_a_reversed_sign_is_its_model_turned_over(ufo: Path):
    """The reversed quote and the reversed semicolon, a part turned
    over in the Roman and a drawing in the Italic: point for point
    the model's outline mirrored, the lean taken out, each contour
    about an axis of its own."""

    font = ufoLib2.Font.open(ufo)
    lean = _lean(font)

    def shapes(name: str, mirrored: bool) -> list[list[tuple]]:
        out = []
        for contour in _contours(font, name):
            flat = [(x - y * lean, y) for (x, y), _ in contour]
            left, right = (min(x for x, _ in flat), max(x for x, _ in flat))
            out.append(sorted((y, right - x if mirrored else x - left)
                              for x, y in flat))
        return sorted(out)

    for name in here(ufo, MIRRORED):
        model = MIRRORED[name]
        drawn, turned = shapes(name, False), shapes(model, True)
        assert len(drawn) == len(turned), name
        for one, other in zip(drawn, turned, strict=True):
            assert len(one) == len(other), name
            assert all(a[0] == b[0] and abs(a[1] - b[1]) <= 2
                       for a, b in zip(one, other, strict=True)), name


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
