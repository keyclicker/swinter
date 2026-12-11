"""The dot rules of SW-325: what a later change must keep true.

On the sources, every master, both styles:

- The dot of `i` is as wide as the stem of `i` and stands flush on it;
  its top is on the capital height; from Thin to Regular it keeps one
  height and one place; the gap over the stem never goes under 112
  units in text and 96 in Display.
- The dots on top sit on one line: those of `i j ä ї ё ė ż`, of the
  Greek dialytika with and without tonos, and of a dieresis under a
  second accent (lowered in two Display masters, as Inter has it); the
  capitals' one lift higher.
- One part above, one on the line: `j`, the dieresis and the dots
  below carry the dot of `i`; `: ; ! ? … ·`, `ŀ Ŀ` and the heads of
  comma and quotes the full stop.
- The dots of `ї` are as wide as the dot of `i` from Thin to Regular
  and three quarters of the stem at Black, their own gap apart
  (D-83).
- A round dot is a circle, wherever a round glyph draws or sets one;
  the round dot of `i`, the round dieresis and the round dots of `ї`
  have the diameter of their master, the last two on one line (D-89
  to D-91).

A leaning dot is measured with the lean taken out; its corners are
whole units, so it agrees with its stem to the unit.
"""

from __future__ import annotations

import math
from pathlib import Path

import pytest
import ufoLib2
from fontTools.pens.recordingPen import DecomposingRecordingPen

from away import FLOORS, here, kept, need
from swinter.paths import repo_root
from swinter.trim import style_of

ROOT = repo_root(Path(__file__).parent)
UFOS = sorted((ROOT / "sources").glob("*.ufo"))

TITTLE = "dotaccentcomb"

GAP = {"text": 112, "Display": 96}
"""The least white between the stem of `i` and its dot."""

SMALL = "ijäöüëïїёėżċġϊΐϋΰĳ"
CAPITALS = "ÄÖÜËÏЇЁİŻĊĠĖΪΫḦŸ"
"""Letters whose dots sit on the line of the dot of `i`, and on the
capitals' line."""

STACKED = ("ǘǚǜǖǟǡȫȱḯ", "ǗǕǞ")
"""Small letters and capitals with a dieresis or a dot under a second
accent: on the same lines, but in Display Thin and Regular, where
Inter lowers them to keep the stack short."""

LOWERED = {"DisplayThin": 42, "Display": 42}
"""By how much, in those masters: the foot Display Regular had."""

FLUSH = {"i": 0, "j": 1, "iogonek": 0, "idotbelow": 0}
"""A letter to the units its dot may stand off its stem's edges: the
stem of `j` is a unit wider than that of `i` in the Regular masters,
as Inter drew it."""

ON_THE_LINE = {"colon": 2, "semicolon": 1, "exclam": 1, "question": 1,
               "ellipsis": 3, "periodcentered": 1, "ldot": 1, "Ldot": 1}
"""A glyph to the full stops it is built on."""

CARRY = ("j", "dotbelow", "dieresis.three", "edotaccent", "Idotaccent")
"""Glyphs built on the dot of `i` itself."""

SUPERSCRIPT = ("i.sups", "j.sups", "i.numr")

PARTS = ("dotaccentcomb", "dieresiscomb", "dieresiscomb.narrow")
"""The dot of `i`, the dieresis and the narrow one: with their round
twins, every part a glyph sets dots on top with."""

UNDER_AN_ACCENT = ("dieresisacutecomb.lc", "dieresiscaroncomb.lc",
                   "dieresisgravecomb.lc", "dieresismacroncomb.lc",
                   "dotmacron.lc", "dialytikaperispomeni")
"""The stacks of `ǖ ǘ ǚ ǜ ǟ ǡ ȫ ȱ ḯ ῗ ῧ` and their capitals, 34
letters: on the line, but `LOWERED` in two Display masters."""

OVER = ("acutedotcomb.lc", "carondot.lc", "macrondieresiscomb.lc",
        "tildedieresiscomb.lc", "bdotaccent", "ddotaccent", "fdotaccent",
        "fdotaccent.1", "slongdotaccent", "tdieresis", "tdieresis.1",
        "tdotaccent", "tdotaccent.1")
"""A dot over a second mark or beside an ascender: it has a foot of
its own (D-72)."""

MOVED_DOWN = ("dotbelow", "dotdblsubcomb")
"""The dots below."""

ROUND_AS_INTER = {"Ldot": None, "Bdotaccent": {"DisplayThin": 423}}
"""Round twins the round family keeps as Inter set them (D-71): `Ŀ`
with the dot of `i` moved down for its middle dot, and `Ḃ` 11 units
under the capitals' line in Display Thin. Under an accent Inter
lowers the round dots in every master, by up to `ROUND_LOWERED`."""

ROUND_LOWERED = 50

TONOS = {"DisplayBlack": 55}
"""The least room between the tonos of `ΐ` and its dots where it is
under 70 units: Display Black, as Inter has it."""

YI = {"Thin": (46, 140), "Regular": (180, 108), "Black": (300, 88),
      "DisplayThin": (46, 96), "Display": (170, 80), "DisplayBlack": (296, 72)}
"""The square dots of `ї`: width and gap (D-83)."""

ROUND = {"Thin": (106, 106, 106, 92), "Regular": (250, 237, 215, 80),
         "Black": (402, 352, 325, 68), "DisplayThin": (94, 94, 94, 48),
         "Display": (232, 232, 195, 60), "DisplayBlack": (400, 402, 317, 55)}
"""The round dots, by diameter: the dot of `i`, a dot of the dieresis,
a dot of `ї` and the gap between its two (D-89 to D-91)."""

INTERS_GAP = {"Thin": 80, "Regular": 80, "Black": 68,
              "DisplayThin": 48, "Display": 60, "DisplayBlack": 52}
"""The gap Inter left between the round dots of `ї`: ours is never
tighter (D-91)."""

DRAWN_ROUND = 16
"""The round dots the sources draw, at the least: a group that comes
back brings more."""

ROUND_PARTS = ("dotaccentcomb.round", "dieresiscomb.round",
               "dieresiscomb.narrow.round", "period.round")
"""The parts that are round dots: set at one scale both ways."""


def _lean(font: ufoLib2.Font) -> float:
    return math.tan(math.radians(-(font.info.italicAngle or 0)))


def _unit(font: ufoLib2.Font) -> float:
    """What two leaning edges may differ by: their corners are rounded."""

    return 1 if _lean(font) else 0.01


def _contours(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """``name``'s outlines, parts included: each a list of its
    on-curve points, or None where a curve runs."""

    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    out, points = [], []
    for op, args in pen.value:
        if op in ("moveTo", "lineTo"):
            points.append((args[0], True))
        elif op in ("curveTo", "qCurveTo"):
            points.append((args[-1], False))
        else:
            out.append(points)
            points = []
    return out


def _dots(font: ufoLib2.Font, name: str) -> list[tuple]:
    """Every rectangle of ``name``: left, bottom, width, height."""

    lean, out = _lean(font), []
    for contour in _contours(font, name):
        if len(contour) != 4 or not all(line for _, line in contour):
            continue
        flat = [(x - y * lean, y) for (x, y), _ in contour]
        ys = sorted({y for _, y in flat})
        xs = sorted(x for x, _ in flat)
        if len(ys) == 2 and abs(xs[0] - xs[1]) <= 3 \
                and abs(xs[2] - xs[3]) <= 3:
            out.append((xs[0], ys[0], xs[3] - xs[0], ys[1] - ys[0]))
    return sorted(out)


def _tittle(font: ufoLib2.Font) -> tuple:
    (dot,) = _dots(font, TITTLE)
    return dot


def _runs(font: ufoLib2.Font, contours: list, height: float) -> list[tuple]:
    """The ink of ``contours`` along a line at ``height``."""

    lean, cuts = _lean(font), []
    for contour in contours:
        points = [p for p, _ in contour]
        for a, b in zip(points, points[1:] + points[:1], strict=True):
            if (a[1] <= height) != (b[1] <= height):
                share = (height - a[1]) / (b[1] - a[1])
                cuts.append(a[0] + share * (b[0] - a[0]) - height * lean)
    cuts.sort()
    return list(zip(cuts[::2], cuts[1::2], strict=True))


def _name(font: ufoLib2.Font, char: str) -> str:
    return next(g.name for g in font if ord(char) in g.unicodes)


def _built_on(font: ufoLib2.Font, name: str, part: str) -> int:
    """How many times ``name`` holds ``part``, at any depth."""

    return sum(1 if c.baseGlyph == part else _built_on(font, c.baseGlyph,
                                                       part)
               for c in font[name].components)


# ---------------------------------------------------------------------------
# The dot of `i`


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dot_of_i_is_as_wide_as_its_stem(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    (stem,) = _dots(font, "idotless")

    assert _tittle(font)[2] == pytest.approx(stem[2], abs=_unit(font))


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dot_stands_flush_on_its_stem(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    _, bottom, width, height = _tittle(font)
    for name, off in FLUSH.items():
        contours = _contours(font, name)
        (dot,) = [d for d in _dots(font, name)
                  if (d[1], d[3]) == (bottom, height)]
        rest = [c for c in contours
                if max(y for (_, y), _ in c) < bottom]
        a, b = min(_runs(font, rest, font.info.xHeight - 40),
                   key=lambda run: abs(sum(run) / 2 - dot[0] - width / 2))

        slack = off + _unit(font)
        assert abs(dot[0] - a) <= slack, (name, dot[0] - a)
        assert abs(dot[0] + width - b) <= slack, (name, dot[0] + width - b)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dot_ends_on_the_capital_height(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    _, bottom, _, height = _tittle(font)
    least = GAP["Display" if "Display" in ufo.stem else "text"]

    assert bottom + height == font.info.capHeight
    assert bottom - font.info.xHeight >= least


@pytest.mark.parametrize("pair", [("Thin", "Regular"),
                                  ("DisplayThin", "Display")],
                         ids=lambda p: p[1])
@pytest.mark.parametrize("slope", ["", "Italic"], ids=["roman", "italic"])
def test_thin_and_regular_have_one_dot_height(pair, slope: str):
    """Only the width follows the stem."""

    names = [name + slope if (name, slope) != ("Regular", "Italic")
             else slope for name in pair]
    thin, regular = (_tittle(ufoLib2.Font.open(
        ROOT / "sources" / f"Swinter-{name}.ufo")) for name in names)

    assert (thin[1], thin[3]) == (regular[1], regular[3])


# ---------------------------------------------------------------------------
# One line, one part


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dots_on_top_sit_on_one_line(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    _, bottom, width, height = _tittle(font)
    lift = font.info.capHeight - font.info.xHeight

    low = LOWERED.get(ufo.stem.removeprefix("Swinter-")
                      .removesuffix("Italic"), 0)
    for chars, floor, rise in ((SMALL, font.info.xHeight, 0),
                               (CAPITALS, font.info.capHeight, lift),
                               (STACKED[0], font.info.xHeight, -low),
                               (STACKED[1], font.info.capHeight,
                                lift - low)):
        for char in kept(chars):
            dots = [d for d in _dots(font, _name(font, char))
                    if d[1] > floor and d[3] == height
                    and d[2] <= width + 1]
            assert dots, char
            assert {d[1] for d in dots} == {bottom + rise}, char


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_every_glyph_sets_its_dots_on_the_line(ufo: Path):
    """Each glyph that holds a dot part, square or round: unscaled in
    height, on the line of the small letters or of the capitals. But a
    dot below, a dot with a foot of its own, and the stacks under an
    accent where they are lowered."""

    font = ufoLib2.Font.open(ufo)
    master = ufo.stem.removeprefix("Swinter-").removesuffix("Italic") \
        or "Regular"
    lift = font.info.capHeight - font.info.xHeight
    seen = 0
    for glyph in font:
        twin = glyph.name.endswith(".round")
        name = glyph.name.removesuffix(".round")
        for part in glyph.components:
            if part.baseGlyph.removesuffix(".round") not in PARTS:
                continue
            seen += 1
            t = part.transformation
            if name in (*MOVED_DOWN, *OVER):
                continue
            if name in UNDER_AN_ACCENT:
                if twin:
                    assert -ROUND_LOWERED <= t.dy <= 1, glyph.name
                else:
                    assert (t.dy, t.yy) == (-LOWERED.get(master, 0), 1), \
                        glyph.name
                continue
            if twin and name in ROUND_AS_INTER:
                kept = ROUND_AS_INTER[name]
                if kept is None or master in kept:
                    assert kept is None or t.dy == kept[master], glyph.name
                    continue
            assert t.dy in (0, lift) and t.yy == 1, (glyph.name, t.dy, t.yy)
    assert seen >= FLOORS["dot parts"][style_of(ufo)]


def _to_segment(p: tuple, a: tuple, b: tuple) -> float:
    ax, ay, bx, by = b[0] - a[0], b[1] - a[1], p[0] - a[0], p[1] - a[1]
    length = ax * ax + ay * ay
    share = max(0.0, min(1.0, (ax * bx + ay * by) / length)) if length else 0
    return math.hypot(bx - share * ax, by - share * ay)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_tonos_keeps_its_room_from_the_dots(ufo: Path):
    """`ΐ`: its dots are on the line of the dieresis and the tonos
    stands between or over them, 70 units off."""

    need(ufo, "dieresistonos_narrow")
    font = ufoLib2.Font.open(ufo)
    master = ufo.stem.removeprefix("Swinter-").removesuffix("Italic")
    contours = [[p for p, _ in c]
                for c in _contours(font, "dieresistonos_narrow")]
    foot = _tittle(font)[1]
    dots = [c for c in contours if min(y for _, y in c) == foot
            and max(y for _, y in c) == font.info.capHeight]
    (tonos,) = [c for c in contours if c not in dots]
    room = min(
        min(_to_segment(p, a, b), _to_segment(a, p, q))
        for dot in dots
        for p, q in zip(dot, dot[1:] + dot[:1], strict=True)
        for a, b in zip(tonos, tonos[1:] + tonos[:1], strict=True))

    assert len(dots) == 2
    assert room >= TONOS.get(master, 70), room


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_one_part_above_and_one_on_the_line(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for name in here(ufo, CARRY):
        assert _built_on(font, name, TITTLE) >= 1, name
    for name, stops in ON_THE_LINE.items():
        assert _built_on(font, name, "period") == stops, name
    for name in ("quoteright", "quoteleft", "quotesinglbase"):
        assert _built_on(font, name, "comma") == 1, name

    # The dieresis: the dot of `i`, narrower in the Black masters
    _, bottom, width, height = _tittle(font)
    dots = _dots(font, "dieresiscomb")
    assert len(dots) == 2
    assert all((d[1], d[3]) == (bottom, height) and d[2] <= width + 0.5
               for d in dots)

    # The head of the comma is the full stop
    lean = _lean(font)
    (stop,) = _dots(font, "period")
    (comma,) = _contours(font, "comma")
    top = max(y for (_, y), _ in comma)
    head = sorted(x - y * lean for (x, y), on in comma if on and y == top)
    foot = [x - y * lean for (x, y), on in comma if on and y == 0]

    assert top == stop[3]
    assert head[-1] - head[0] == pytest.approx(stop[2], abs=1)
    assert min(foot) == pytest.approx(head[0], abs=1)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dot_of_a_superscript_i_is_as_wide_as_its_stem(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    for name in here(ufo, SUPERSCRIPT):
        contours = sorted(_contours(font, name),
                          key=lambda c: min(y for (_, y), _ in c))
        low = contours[0]
        dot = max(_dots(font, name), key=lambda d: d[1])
        head = max(y for (_, y), _ in low)
        a, b = min(_runs(font, [low], head - 40),
                   key=lambda run: abs(sum(run) / 2 - dot[0] - dot[2] / 2))

        assert dot[0] == pytest.approx(a, abs=1), name
        assert dot[0] + dot[2] == pytest.approx(b, abs=1), name


# ---------------------------------------------------------------------------
# The dots of `ї`; the round dots


def _master(ufo: Path) -> str:
    return ufo.stem.removeprefix("Swinter-").removesuffix("Italic") \
        or "Regular"


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_dots_of_yi_have_the_size_of_their_master(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    wide, gap = YI[_master(ufo)]
    left, right = _dots(font, "dieresiscomb.narrow")
    dot = _tittle(font)
    unit = _unit(font)

    assert (left[2], right[2]) == pytest.approx((wide, wide), abs=unit)
    assert right[0] - left[0] - left[2] == pytest.approx(gap, abs=unit)
    assert left[1::2] == right[1::2] == dot[1::2]
    if "Black" in ufo.stem:
        assert 0.7 <= wide / dot[2] <= 0.8
    else:
        assert wide == pytest.approx(dot[2], abs=unit)


def _ovals(font: ufoLib2.Font, name: str) -> list[tuple]:
    """Each round dot ``name`` draws, left to right: its middle along
    the lean and its height, its width along the lean and its height.
    A round dot has twelve points, four on the curve, and is no stem."""

    lean, out = _lean(font), []
    for contour in font[name].contours:
        on = [(p.x, p.y) for p in contour if p.type]
        bottom, top = min(y for _, y in on), max(y for _, y in on)
        middle = (bottom + top) / 2
        flat = [x - (y - middle) * lean for x, y in on]
        wide = max(flat) - min(flat)
        if len(contour) == 12 and len(on) == 4 and top - bottom < 2 * wide:
            out.append(((min(flat) + max(flat)) / 2, middle, wide,
                        top - bottom))
    return sorted(out)


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_a_round_dot_is_a_circle(ufo: Path):
    """As wide as tall to two units, Inter's rounding, and one more
    along a lean, in every round glyph that draws one; and no glyph
    flattens a round part."""

    font = ufoLib2.Font.open(ufo)
    seen = 0
    for glyph in font:
        if ".round" not in glyph.name:
            continue
        for _, _, wide, tall in _ovals(font, glyph.name):
            assert abs(wide - tall) <= 2 + _unit(font), glyph.name
            seen += 1
        for part in glyph.components:
            t = part.transformation
            if part.baseGlyph in ROUND_PARTS:
                assert abs(t.xx) == abs(t.yy), glyph.name

    assert seen >= DRAWN_ROUND


@pytest.mark.parametrize("ufo", UFOS, ids=lambda p: p.stem)
def test_the_round_dots_have_the_diameter_of_their_master(ufo: Path):
    """The round dot of `i`, the round dieresis and the round dots of
    `ї`, which stand on the line of the round dieresis."""

    font = ufoLib2.Font.open(ufo)
    dot, pair, narrow, gap = ROUND[_master(ufo)]
    (tittle,) = _ovals(font, "dotaccentcomb.round")
    wide = _ovals(font, "dieresiscomb.round")
    left, right = _ovals(font, "dieresiscomb.narrow.round")

    assert tittle[2] == pytest.approx(dot, abs=1)
    assert [oval[2] for oval in wide] == pytest.approx([pair, pair], abs=1)
    assert (left[2], right[2]) == pytest.approx((narrow, narrow), abs=1)
    assert right[0] - left[0] - narrow == pytest.approx(gap, abs=1)
    assert gap >= INTERS_GAP[_master(ufo)]
    assert narrow <= pair
    assert (left[1], right[1]) == pytest.approx((wide[0][1],) * 2, abs=0.5)
