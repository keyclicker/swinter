"""The dot geometry of SW-296: what it must keep true.

- Nothing touches the dieresis of `ї Ї ϊ`: the apostrophe of `зʼїзд`
  (SW-20), a quote, a bracket, the next `Ї` (SW-55, SW-41). On the
  built fonts, at every master and at `wght` 700, both families.
- `її` is set without kerning, and its dots stand further apart across
  the two letters than inside one, in every master: each pair of dots
  stays with its stem.
- A capital whose arm reaches over the narrow dots keeps the floor of
  D-55 from them.
- `case` raises `¿` as it raises `¡` (SW-278): the dot on the capital
  height.
- In the Black masters the dots of `ỵ Ͼ Ͽ ʘ` stand 80 units from the
  letter (SW-277); the round tabular colon rises as the proportional
  one (SW-293).

On the built fonts a distance is `gap` of `swinter shape`: the least
horizontal distance between the ink of two neighbours, over the heights
both have ink at. On the sources it is the least distance between two
outlines, any direction.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import ufoLib2
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.recordingPen import DecomposingRecordingPen, RecordingPen
from fontTools.pens.transformPen import TransformPen

from swinter.geometry import OpsPen, Polyline, flatten
from swinter.paths import repo_root
from swinter.shape.shaper import open_font, shape_line

ROOT = repo_root(Path(__file__).parent)
UFOS = sorted((ROOT / "sources").glob("*.ufo"))
BLACK = [ufo for ufo in UFOS if "Black" in ufo.stem]

LOCATIONS = [{"wght": wght, "opsz": opsz}
             for opsz in (14, 32) for wght in (100, 400, 700, 900)]
"""The six masters of a style, and `wght` 700 between them."""

FAMILIES = ({}, {"ss04": 1})
"""Square, the default, and round."""

CLEAR = {"ʼї": 80, "\u2019ї": 80, "\u201cї": 80, "ЇЇ": 50, "її": 50,
         "(ї": 50, "ї)": 50, "\u2019ϊ": 25}
"""Text to the least gap after its first glyph, in font units; U+2019
and U+201C are the quotes. Before SW-296 all but `її`, which a kerning
pair held apart, touched at some weight: `ʼї` by 82 units, `ЇЇ` by
294, the quote before `ϊ` by 210."""

GROUPED = 1.15
"""In `її` and `ЇЇ` the dots across the two letters stand at least this
many times as far apart as the two dots of one letter."""

FLOOR = {"text": 100, "Display": 80}
"""D-55: the least distance from a capital to the narrow dots after it."""

FLOORED = (("U-cy", "yi-cy"), ("Upsilon", "iotadieresis"),
           ("Epsilon", "iotadieresis"))
"""A capital whose arm reaches over the dots, and the letter: `Уї`,
then the Greek upsilon and epsilon before `ϊ`."""

INNER_DOTS = {"ydotbelow": "dotbelow", "uni03FE": "period",
              "uni03FF": "period", "bullseye": "period"}
"""`ỵ Ͼ Ͽ ʘ`: the part that is the dot."""


def _glyphs(path: Path, text: str, location: dict, features: dict):
    return shape_line(open_font(path), path.stem, text, location, features,
                      None, None, None).glyphs


# ---------------------------------------------------------------------------
# The narrow dieresis


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_nothing_touches_the_narrow_dieresis(style, request):
    path = request.getfixturevalue(style)
    tight = []
    for location in LOCATIONS:
        for features in FAMILIES:
            for text, least in CLEAR.items():
                gap = _glyphs(path, text, location, features)[0].gap
                if gap < least:
                    tight.append((text, location, features, gap))

    assert tight == []


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_no_kerning_holds_two_yi_apart(style, request):
    path = request.getfixturevalue(style)
    for location in LOCATIONS:
        for text in ("її", "ії", "ЇЇ"):
            first, _ = _glyphs(path, text, location, {})
            (alone,) = _glyphs(path, text[0], location, {})
            assert first.advance == alone.advance, (text, location)


def _upright_boxes(font: ufoLib2.Font, name: str) -> list[tuple]:
    """The box of each contour of ``name``, parts included, with the
    italic lean taken out: a leaning dot measures as wide as its foot."""

    lean = math.tan(math.radians(-(font.info.italicAngle or 0)))
    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    boxes, contour = [], RecordingPen()
    for op in pen.value:
        contour.value.append(op)
        if op[0] in ("closePath", "endPath"):
            bounds = BoundsPen(None)
            contour.replay(TransformPen(bounds, Transform(1, 0, -lean, 1)))
            boxes.append(bounds.bounds)
            contour = RecordingPen()
    return boxes


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
@pytest.mark.parametrize("name", ["yi-cy", "Yi-cy", "yi-cy.round",
                                  "Yi-cy.round"])
def test_the_dots_of_two_yi_stay_with_their_stems(ufo: Path, name: str):
    """Two of the letter side by side: the white between the dots of
    one, and between the last dot of the first and the first dot of
    the second, both along the lean."""

    font = ufoLib2.Font.open(ufo)
    left, right = sorted(sorted(_upright_boxes(font, name),
                                key=lambda b: b[1])[-2:])
    inside = right[0] - left[2]
    across = left[0] + font[name].width - right[2]

    assert across >= GROUPED * inside, (inside, across)


# ---------------------------------------------------------------------------
# Distances in the sources


def _lines(font: ufoLib2.Font, name: str, dx: float = 0,
           part: str | None = None, without: str | None = None
           ) -> list[Polyline]:
    """The outlines of ``name`` as polylines, ``dx`` units right: all
    of it, only its component ``part``, or all ``without`` one."""

    pen = OpsPen(font)
    glyph = font[name]
    if part is None and without is None:
        glyph.draw(pen)
    for comp in glyph.components:
        if comp.baseGlyph == part or (without and comp.baseGlyph != without):
            comp.draw(pen)
    return [[(x + dx, y) for x, y in line] for line in flatten(pen.ops, 0.5)]


def _to_segment(p: tuple, a: tuple, b: tuple) -> float:
    ax, ay, bx, by = b[0] - a[0], b[1] - a[1], p[0] - a[0], p[1] - a[1]
    length = ax * ax + ay * ay
    t = max(0.0, min(1.0, (ax * bx + ay * by) / length)) if length else 0.0
    return math.hypot(bx - t * ax, by - t * ay)


def _distance(one: list[Polyline], other: list[Polyline]) -> float:
    """The least distance between two inks that do not cross."""

    best = math.inf
    for a_line in one:
        for a, b in zip(a_line, a_line[1:] + a_line[:1], strict=True):
            for c_line in other:
                for c, d in zip(c_line, c_line[1:] + c_line[:1],
                                strict=True):
                    best = min(best, _to_segment(a, c, d),
                               _to_segment(c, a, b))
    return best


def _kerning(font: ufoLib2.Font, left: str, right: str) -> float:
    """The pair as the sources kern it: glyphs before groups."""

    def names(name: str, side: str) -> list[str]:
        return [name, *(g for g, members in font.groups.items()
                        if g.startswith(side) and name in members)]

    for first in names(left, "public.kern1."):
        for second in names(right, "public.kern2."):
            if (first, second) in font.kerning:
                return font.kerning[(first, second)]
    return 0


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_capitals_keep_the_floor_from_the_narrow_dots(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    least = FLOOR["Display" if "Display" in ufo.stem else "text"]
    for left, letter in FLOORED:
        for right in (letter, letter + ".round"):
            at = font[left].width + _kerning(font, left, right)
            room = _distance(_lines(font, left), _lines(font, right, at))
            assert room >= least - 1, (left, right, room)


@pytest.mark.parametrize("ufo", BLACK, ids=lambda p: p.stem)
def test_inner_dots_stand_off_their_letter_at_black(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for name, dot in INNER_DOTS.items():
        room = _distance(_lines(font, name, part=dot),
                         _lines(font, name, without=dot))
        assert room >= 79, (name, room)


# ---------------------------------------------------------------------------
# Raised forms


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_case_raises_both_inverted_marks(style, request):
    """`¡HOLA!` and `¿QUÉ?`: each inverted mark has its dot on the
    capital height, as `! ?` have theirs on the baseline; the bowl of
    `¿` overshoots the baseline as that of `?` does the capitals."""

    path = request.getfixturevalue(style)
    for location in LOCATIONS:
        exclam, question, cap = _glyphs(path, "¡¿H", location, {"case": 1})
        height = cap.ink[3]

        assert (exclam.name, question.name) == ("exclamdown.case",
                                                "questiondown.case")
        assert (exclam.ink[1], exclam.ink[3]) == (0, height), location
        assert question.ink[3] == height, location
        assert -30 <= question.ink[1] < 0, location

        _, round_question, _ = _glyphs(path, "¡¿H", location,
                                       {"case": 1, "ss04": 1})
        assert round_question.name == "questiondown.case.round"


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_the_round_tabular_colon_rises_as_the_proportional_one(style,
                                                               request):
    path = request.getfixturevalue(style)
    for location in LOCATIONS:
        (colon,) = _glyphs(path, ":", location, {"ss04": 1, "case": 1})
        (tabular,) = _glyphs(path, ":", location,
                             {"ss04": 1, "case": 1, "tnum": 1})

        assert (colon.name, tabular.name) == ("colon.case.round",
                                              "colon.case.tf.round")
        assert tabular.ink[1] == colon.ink[1], location
        assert tabular.ink[3] == colon.ink[3], location
