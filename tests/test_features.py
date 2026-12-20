"""The feature set of D-15, final since SW-113, on the compiled fonts.

Pins the tags, no other, and the name of each switch; the compact `f`
and `t` (old `cv12`, `cv13`) are held in the sources but reach no font
(SW-152). `cv05`, the single-storey `a` (SW-251), reaches every `a`;
`test_sources` pins its twins. `ss04`, the round family (SW-19), has a
twin for every dot, comma and quote, and no default glyph draws a round
dot (SW-271).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.recordingPen import DecomposingRecordingPen
from fontTools.ttLib import TTFont

from away import CUT_FEATURES, here
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
SOURCES = ROOT / "sources"

SWITCHES = {
    "cv01", "cv02", "cv03", "cv04", "cv07", "cv08", "ss01", "ss02", "ss03",
    "ss04",
}
"""D-15's own switches, renumbered from 01 (SW-113): straight `l`,
serif `I`, alternate `ß`, footless tabular `1`; Inter's flat `t` and
its tail of `Q` (D-120; `cv06` waits for `R`); circled, squared,
arrows, round punctuation."""

UPRIGHT = {"roman": {"cv05"}, "italic": set()}
"""The single-storey `a` (SW-251), upright only: the Italic `a` is
single-storey already."""

STANDARD = {
    "aalt", "calt", "case", "ccmp", "dnom", "frac", "locl", "numr", "ordn",
    "sinf", "subs", "sups", "tnum", "zero",
}
"""Standard `GSUB` tags D-15 keeps, with their standard meaning."""

POSITIONING = {"cpsp", "kern", "mark", "mkmk"}
"""`GPOS` features of both styles."""

NAMES = {
    "cv01": "Lower-case L without tail",
    "cv02": "Upper-case i with serif",
    "cv03": "Alternate sharp s",
    "cv04": "Simplified tabular one",
    "cv05": "Single-story a",
    "cv07": "Lower-case t with flat top",
    "cv08": "Upper-case Q with steep tail",
    "ss01": "Circled characters",
    "ss02": "Squared characters",
    "ss03": "Arrows",
    "ss04": "Round punctuation",
}
"""The name each switch shows in a font menu (`cvParameters`,
`featureNames`)."""

HELD = {
    "f.1", "fdotaccent.1", "feng.1", "t.1", "tpalatalhook.1", "tcedilla.1",
    "tcaron.1", "tcommaaccent.1", "tdotaccent.1", "tdotbelow.1",
    "tlinebelow.1", "tcircumflexbelow.1", "tdieresis.1",
    "fdotaccent.1.round", "tcommaaccent.1.round", "tdieresis.1.round",
    "tdotaccent.1.round", "tdotbelow.1.round",
}
"""The compact `f` and `t`, kept for the maintainer to look at (SW-152):
in every master, in no font, named by no feature."""


def _tags(path: Path, table: str) -> set[str]:
    records = TTFont(path)[table].table.FeatureList.FeatureRecord
    return {rec.FeatureTag for rec in records}


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_the_fonts_have_d15s_features_only(style, request):
    font = request.getfixturevalue(style)

    assert _tags(font, "GSUB") == STANDARD | (
        SWITCHES | UPRIGHT[style]) - CUT_FEATURES
    assert _tags(font, "GPOS") == POSITIONING


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_every_switch_has_its_name(style, request):
    tt = TTFont(request.getfixturevalue(style))
    names = {}
    for rec in tt["GSUB"].table.FeatureList.FeatureRecord:
        params = rec.Feature.FeatureParams
        if params is not None:
            name_id = getattr(params, "UINameID", None) \
                or params.FeatUILabelNameID
            names[rec.FeatureTag] = tt["name"].getDebugName(name_id)

    assert names == {t: n for t, n in NAMES.items()
                     if t in (SWITCHES | UPRIGHT[style]) - CUT_FEATURES}


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_held_glyphs_reach_no_font(style, request):
    font = TTFont(request.getfixturevalue(style))
    assert not HELD & set(font.getGlyphOrder())


@pytest.mark.parametrize("ufo", sorted(SOURCES.glob("*.ufo")),
                         ids=lambda p: p.stem)
def test_held_glyphs_stay_in_every_master(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    held = set(here(ufo, HELD))
    assert set(font.keys()) >= held
    assert set(font.lib["public.skipExportGlyphs"]) >= held


def test_held_glyphs_are_skipped_by_every_designspace():
    for path in sorted(SOURCES.glob("*.designspace")):
        skipped = DesignSpaceDocument.fromfile(path).lib[
            "public.skipExportGlyphs"]
        assert set(skipped) >= set(here(path, HELD)), path.name


def test_no_feature_names_a_held_glyph():
    names = re.compile(r"[A-Za-z_.][\w.\-]*")
    for path in sorted((SOURCES / "features").glob("*.fea")):
        code = "\n".join(line.split("#")[0]
                         for line in path.read_text().splitlines())
        assert not HELD & set(names.findall(code)), path.name


# ---------------------------------------------------------------------------
# The single-storey `a` (SW-251)

TWIN_PARTS = {"ogonek.a.2": "ogonek.a.1"}
"""Parts drawn for one `a`, besides the letters `cv05` swaps: the
ogonek of the tailed `a` and of the single-storey one."""


def _parts(font: ufoLib2.Font, name: str) -> set[str]:
    """Every glyph ``name`` is built of, at any depth."""

    out: set[str] = set()
    for comp in font[name].components:
        out |= {comp.baseGlyph, *_parts(font, comp.baseGlyph)}
    return out


@pytest.mark.parametrize("ufo", [
    SOURCES / Path(s.path).name for s in DesignSpaceDocument.fromfile(
        SOURCES / "Swinter-Roman.designspace").sources],
    ids=lambda p: p.stem)
def test_every_a_has_a_single_storey_twin(ufo: Path, single_storey_rules):
    """Each exported glyph that is `a` or built on it has a `cv05` rule
    to a twin built on `a.1`, not on `a`: the twin holds its default's
    parts, each swapped by `cv05` itself (`ä.1` for `ä` in `ӓ.1`) or by
    `TWIN_PARTS`."""

    font = ufoLib2.Font.open(ufo)
    rules = single_storey_rules
    exported = set(font.keys()) - set(font.lib["public.skipExportGlyphs"])
    on_a = sorted(n for n in exported if n == "a" or "a" in _parts(font, n))

    assert [n for n in on_a if n not in rules] == []
    for name in on_a:
        twin = rules[name]
        assert twin in exported, name
        assert twin == "a.1" or "a.1" in _parts(font, twin), name
        assert "a" not in _parts(font, twin), name
        swapped = [rules.get(c.baseGlyph, TWIN_PARTS.get(c.baseGlyph,
                                                          c.baseGlyph))
                   for c in font[name].components]
        assert [c.baseGlyph for c in font[twin].components] == swapped, \
            name


# ---------------------------------------------------------------------------
# The round punctuation (SW-19)

SQUARED_DOTS = (
    "dieresiscomb.narrow", "divide", "commercialMinusSign", "referencemark",
    "warningSign", "uni037C", "uni037D", "uni0352", "uni1DC0", "uni1DC1",
    "uni034B", "uni0365", "uni1DF2", "uni1DF3", "uni1DF4", "i.sups",
    "i.numr", "j.sups", "candrabinducomb", "acutedotcomb.cn",
    "dieresistonos_narrow", "bullseye", "uni03FE", "uni03FF",
)
"""Square dots SW-296 drew: the narrow dieresis of `ї ϊ` and the
dots D-40 had left round (SW-271): `÷ ⁒ ※ ⚠ ͼ ͽ`, the combining
`͒ ᷀ ᷁ ͋ ͥ ᷲ ᷳ ᷴ`, the tittles of `ⁱ ʲ` and of the numerator `i`,
the candrabindu above, the dots of `Ṥ` and of `ΐ`. And the dot in
`ʘ Ͼ Ͽ`, which was the full stop until that grew tall (SW-326)."""

SQUARE_PARTS = {
    "Roman": ("period", "comma", "exclam", "question", "interrobang",
              "dotaccentcomb", "dieresistonos", "acutedotcomb.lc",
              *SQUARED_DOTS),
    "Italic": ("period", "comma", "exclam", "question", "interrobang",
               "dotaccentcomb", "dieresistonos", "acutedotcomb.lc",
               "dieresiscomb", "dialytikavaria", "quotereversed",
               "reversedsemicolon", *SQUARED_DOTS),
}
"""The square dots, commas and quotes drawn as contours: every other
default glyph that carries one is built on one of them."""

ROUND_IN_BOTH = ()
"""Round dots drawn as contours with no square form, round in both
families: none since SW-271 squared the 31 glyphs D-40 had listed. A
glyph named here may have no `ss04` rule; the contour search
(`_round_dots`) fails on any other round dot in default text."""

NOT_DOTS = ("blackSunWithRays", "sunWithRays", "currency", "emptyset",
            "philatin", "uni1DC3")
"""Round contours the search finds that are no dots: the discs of
`☀ ☼`, the rings of `¤ ∅ ɸ`, the suspension mark `᷃`."""


def _ss04(style: str) -> dict[str, str]:
    """`ss04`'s rules in ``style``'s feature code, ``sub X by Y;`` as X
    to Y."""

    code = (SOURCES / "features" / f"Swinter-{style}.fea").read_text()
    block = re.search(r"^feature ss04 \{(.*?)^\} ss04;", code,
                      re.S | re.M)
    assert block, f"no ss04 in Swinter-{style}.fea"
    return dict(re.findall(r"^\s*sub (\S+) by (\S+);", block[1], re.M))


def _contours(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """``name``'s contours, decomposed, as lists of on-curve points."""

    pen = DecomposingRecordingPen(font)
    font[name].draw(pen)
    out, points = [], []
    for op, args in pen.value:
        points += args[-1:]
        if op in ("closePath", "endPath"):
            out.append(points)
            points = []
    return out


def _box(points: list[tuple]) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def _inside(point: tuple, polygon: list[tuple]) -> bool:
    """Even-odd: True if ``point`` lies inside ``polygon``."""

    x, y = point
    hit = False
    for (x0, y0), (x1, y1) in zip(polygon, polygon[-1:] + polygon[:-1],
                                  strict=True):
        if (y0 > y) != (y1 > y) \
                and x < x0 + (y - y0) * (x1 - x0) / (y1 - y0):
            hit = not hit
    return hit


def _round_dots(font: ufoLib2.Font, name: str, width: float) -> int:
    """How many round dots ``name`` holds as ink: contours whose points
    lie on an ellipse of aspect 0.8 to 1.25 within 10 %, 0.3 to 1.5
    times ``width`` wide, inside an even number of other contours and
    holding none."""

    contours = _contours(font, name)
    found = 0
    for i, points in enumerate(contours):
        x0, y0, x1, y1 = _box(points)
        w, h = x1 - x0, y1 - y0
        if not h or not 0.3 * width <= w <= 1.5 * width \
                or not 0.8 <= w / h <= 1.25:
            continue
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if any(not 0.9 <= ((x - cx) ** 2 / (w / 2) ** 2
                           + (y - cy) ** 2 / (h / 2) ** 2) ** 0.5 <= 1.1
               for x, y in points):
            continue
        others = [c for j, c in enumerate(contours) if j != i]
        if any(_inside(c[0], points) for c in others):
            continue
        found += sum(_inside((cx, cy), c) for c in others) % 2 == 0
    return found


@pytest.mark.parametrize("ufo", [
    SOURCES / Path(s.path).name
    for style in ("Roman", "Italic")
    for s in DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{style}.designspace").sources],
    ids=lambda p: p.stem)
def test_every_dot_comma_and_quote_has_a_round_twin(ufo: Path):
    """Each glyph that is or holds a square part (`SQUARE_PARTS`) has an
    `ss04` rule to a twin built as it is with each square part swapped
    for a round one: the same parts once both lose their dots, commas
    and quotes (a rule to another letter's twin fails); a skipped glyph
    (SW-152), which no feature names, has its twin `X.round` all the
    same. No default glyph holds a round part, and none but those of
    `ROUND_IN_BOTH`, empty today, draws a round dot."""

    style = "Italic" if "Italic" in ufo.stem else "Roman"
    font = ufoLib2.Font.open(ufo)
    rules = _ss04(style)
    square = set(here(ufo, SQUARE_PARTS[style]))
    skipped = set(font.lib["public.skipExportGlyphs"])
    # a part no font holds has its round twin by name, as any skipped glyph
    round_ = set(rules.values()) | {p + ".round" for p in square & skipped}
    assert all(font[p].contours for p in square)

    def holds(name: str, parts: set[str]) -> bool:
        return name in parts or bool(parts & _parts(font, name))

    carriers = [g.name for g in font
                if g.name not in round_ and holds(g.name, square)]
    twins = {n: rules.get(n) or (n + ".round" if n in skipped else None)
             for n in carriers}
    assert [n for n, twin in twins.items() if twin not in font] == []
    assert [twin for twin in twins.values() if holds(twin, square)] == []
    assert [twin for twin in twins.values()
            if not holds(twin, round_)] == []
    assert sorted(set(rules) - set(carriers)) == []
    assert [n for n in ROUND_IN_BOTH if n in rules or n not in font] == []

    # the same glyph, its dots, commas and quotes aside
    drawn = {n for n in (*carriers, *twins.values()) if font[n].contours}

    def rest(name: str) -> list[str]:
        return sorted(p for p in (name, *_parts(font, name))
                      if font[p].contours and p not in drawn)

    assert [n for n, twin in twins.items() if rest(n) != rest(twin)] == []

    # no mixed family: a default glyph holds no round part
    back = set(twins.values())
    assert [g.name for g in font if g.name not in back
            and _parts(font, g.name) & back] == []

    # every round dot left in default text is a stated one
    width = (lambda b: b[2] - b[0])(_box(_contours(font, "period.round")[0]))
    found = [g.name for g in font if g.name not in back
             and g.name not in skipped and _round_dots(font, g.name, width)]
    assert sorted(set(found) - set(ROUND_IN_BOTH) - set(NOT_DOTS)) == []
