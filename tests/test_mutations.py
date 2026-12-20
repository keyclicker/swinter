"""Break one thing in a built font: ``swinter diff`` must report it.

Takes Roman compiled from `sources/` (fixture `roman`), applies every
mutation below to one copy, and diffs the copy against the build once
(about 7 s). Each mutation touches a different place, so each test
checks that its own difference shows up, at its own id.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables._g_l_y_f import flagOnCurve, flagOverlapSimple

from away import FLOORS
from swinter.diff.engine import run_diff
from swinter.diff.report import Report

# ---------------------------------------------------------------------------
# Mutations: each changes one rule of the compiled font


def _lookups(font: TTFont, table: str, feature: str) -> list:
    """The lookups of ``feature``, extension subtables unwrapped."""

    t = font[table].table
    indices = sorted({
        li for rec in t.FeatureList.FeatureRecord
        if rec.FeatureTag == feature for li in rec.Feature.LookupListIndex
    })
    return [t.LookupList.Lookup[li] for li in indices]


def _subtables(lookup) -> list:
    ext = 9 if hasattr(lookup.SubTable[0], "ExtSubTable") else None
    return [st.ExtSubTable if ext else st for st in lookup.SubTable]


def shift_cpsp(font: TTFont) -> None:
    """The reviewer's mutation: +300 placement, +600 advance in `cpsp`."""

    (lookup,) = _lookups(font, "GPOS", "cpsp")
    for st in _subtables(lookup):
        st.Value.XPlacement += 300
        st.Value.XAdvance += 600


def raise_top_anchor_of_o(font: TTFont) -> None:
    """Move every mark anchor of `o` up by 50 units, one lookup only."""

    for lookup in _lookups(font, "GPOS", "mark"):
        for st in _subtables(lookup):
            if "o" not in st.BaseCoverage.glyphs:
                continue
            record = st.BaseArray.BaseRecord[
                st.BaseCoverage.glyphs.index("o")]
            for anchor in record.BaseAnchor:
                if anchor is not None:
                    anchor.YCoordinate += 50
            return
    raise AssertionError("no mark lookup has o as a base")


def loosen_T_o(font: TTFont) -> None:
    """Add 50 units to the class kerning of `T` with `o`."""

    for lookup in _lookups(font, "GPOS", "kern"):
        for st in _subtables(lookup):
            if st.Format != 2 or "T" not in st.Coverage.glyphs:
                continue
            c1 = st.ClassDef1.classDefs.get("T", 0)
            c2 = st.ClassDef2.classDefs.get("o", 0)
            value = st.Class1Record[c1].Class2Record[c2].Value1
            if value is not None and value.XAdvance:
                value.XAdvance += 50
                return
    raise AssertionError("no class kerning for T o")


def swap_slashed_zero(font: TTFont) -> None:
    """Make `zero` substitute `zero` by `O` instead of the slashed zero."""

    for lookup in _lookups(font, "GSUB", "zero"):
        for st in lookup.SubTable:
            if "zero" in st.mapping:
                st.mapping["zero"] = "O"
                return
    raise AssertionError("zero has no single substitution of zero")


def relabel_cv05(font: TTFont) -> None:
    """Give `cv05` the UI label of `ss03`."""

    records = {r.FeatureTag: r.Feature
               for r in font["GSUB"].table.FeatureList.FeatureRecord}
    ss03 = records["ss03"].FeatureParams.UINameID
    records["cv05"].FeatureParams.FeatUILabelNameID = ss03


MUTATIONS = (shift_cpsp, raise_top_anchor_of_o, loosen_T_o,
             swap_slashed_zero, relabel_cv05)


# ---------------------------------------------------------------------------
# Fixtures


@pytest.fixture(scope="module")
def report(roman: Path) -> Report:
    """The diff of the mutated copy against the build."""

    font = TTFont(roman)
    for mutate in MUTATIONS:
        mutate(font)
    mutated = roman.with_name("mutated.ttf")
    font.save(mutated)
    return run_diff(mutated, roman)


def _ids(report: Report, check: str) -> dict[str, dict]:
    return {d.id: d.detail for d in report.differences if d.check == check}


# ---------------------------------------------------------------------------
# Tests


def test_components_are_flat(roman: Path):
    assert TTFont(roman)["maxp"].maxComponentDepth == 1


def test_cpsp_change_is_found(report: Report):
    shaping = _ids(report, "shaping")
    assert "shaping:cpsp=on:H" in shaping
    assert shaping["shaping:cpsp=on:H"]["max_delta"] == 300


def test_moved_anchor_is_found_on_its_base(report: Report):
    on_o = {k: v for k, v in _ids(report, "marks").items()
            if k.startswith("marks:o")}
    assert on_o
    assert {v["max_delta"] for v in on_o.values()} == {50}


def test_kerning_change_is_found(report: Report):
    assert _ids(report, "kerning")["kerning:To"]["max_delta"] == 50


def test_substitution_change_is_found(report: Report):
    assert _ids(report, "shaping")["shaping:zero=on:0"]["kind"] == "glyphs"


def test_feature_param_change_is_found(report: Report):
    assert "features:GSUB cv05 params" in _ids(report, "features")


def test_the_table_gate_finds_each_value(report: Report):
    """`cpsp` of every glyph it moves, the class kerning of `T` (and its
    class) with `o`, the anchors of `o`: by glyph, whatever text tests."""

    gate = _ids(report, "GPOS")
    assert gate["GPOS:cpsp:H"]["max_delta"] == 600
    kern = gate["GPOS:kern:T:flags=16"]
    assert "o" in kern["seconds"] and kern["max_delta"] == 50
    assert gate["GPOS:mark:o"]["max_delta"] == 50


def test_every_target_is_set_or_counted(report: Report):
    """Each glyph pair and mark attachment the reference's tables give
    is set by a shaped test, or counted not reachable by text, with a
    reason. At least the trim's counts (`away.FLOORS`); measured on
    SW-296's sources, before the trim, Roman: 73,692
    pairs, 51,414 set merged, 6,513 isolated, 568 respelled, 15,196 of
    two scripts, 1 other; 46,133 attachments, 40,900 merged, 2,086
    isolated, 582 respelled, 2,450 composed, 115 other. The 115: a round
    mark below a square letter (`Ậ` and `dotbelow.round`), which no text
    sets since every dotted letter has a round twin of its own (SW-19).
    The share set merged was 70.0% before SW-296 gave the square quotes
    their pairs with Greek and Cyrillic groups, 190 more of two scripts.
    After the trim (D-100): 38,660 pairs and 13,582 attachments, 97
    other. `commabelowcmb.round` (D-95) is a second round mark below
    and brings 124 more of the same: 221. Pinyin back (D-112) brings 16
    more, its letters and their round twins: 237."""

    for kind, reasons in (("kerning", {"two scripts", "other glyphs"}),
                          ("marks", {"composed", "other glyphs"})):
        reach = report.coverage[kind].extra["reach"]["reference"]
        by_reason = {k: v["count"] for k, v in
                     reach["unreachable_by_reason"].items()}
        assert reach["targets"] >= FLOORS["reach targets"][kind]
        assert reach["merged"] + reach["isolated"] + reach["respelled"] \
            + reach["unreachable"] == reach["targets"]
        assert reach["unreachable"] == sum(by_reason.values())
        assert set(by_reason) <= reasons, by_reason
        assert reach["merged"] > 0.69 * reach["targets"]
        assert reach["unreachable"] < 0.25 * reach["targets"]
        assert by_reason.get("other glyphs", 0) <= 240


def test_nothing_else_differs(report: Report):
    """The mutations stay where they were made, and every lookup is hit:
    no `coverage` record (the dead `sub_tt2` went in SW-150)."""

    checks = {d.check for d in report.differences}
    assert checks == {"shaping", "marks", "kerning", "features", "GPOS"}
    gate = {d.id.split(":")[1] for d in report.differences
            if d.check == "GPOS"}
    assert gate == {"cpsp", "kern", "mark"}
    assert {d.id for d in report.differences if d.id.startswith(
        "GPOS:mark")} == {"GPOS:mark:o"}


# ---------------------------------------------------------------------------
# Static fonts, exact: every change, however small, and what steers
# rasterizing without changing the outline


def _redraw(font: TTFont, name: str, edit) -> None:
    """Replace a simple glyph by ``edit(contours)``.

    Contours are `RecordingPen` value lists, one per contour.
    """

    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.ttGlyphPen import TTGlyphPen

    rec = RecordingPen()
    font.getGlyphSet()[name].draw(rec)
    contours, current = [], []
    for op in rec.value:
        current.append(op)
        if op[0] == "closePath":
            contours.append(current)
            current = []

    pen = TTGlyphPen(None)
    for contour in edit(contours):
        for op, args in contour:
            getattr(pen, op)(*args)
    glyf = font["glyf"]
    glyf[name] = pen.glyph()
    glyf[name].recalcBounds(glyf)


def fill_counter_of_o(font: TTFont) -> None:
    """Draw the counter of `o` the outer contour's way round."""

    from fontTools.pens.recordingPen import RecordingPen
    from fontTools.pens.reverseContourPen import ReverseContourPen

    def edit(contours):
        outer, counter = contours
        rec = RecordingPen()
        reverse = ReverseContourPen(rec)
        for op, args in counter:
            getattr(reverse, op)(*args)
        return [outer, rec.value]

    _redraw(font, "o", edit)


def raise_crossbar_of_H(font: TTFont, by: int = 10) -> None:
    """Raise the top corners of the crossbar of `H` by ``by`` units."""

    def edit(contours):
        (contour,) = contours
        top = max(p[1] for op, args in contour for p in args
                  if 0 < p[1] < 1490)
        return [[(op, tuple((x, y + by) if y == top else (x, y)
                            for x, y in args)) for op, args in contour]]

    _redraw(font, "H", edit)


def split_stem_of_l(font: TTFont) -> None:
    """Add a point in the middle of the right edge of `l`: same shape."""

    def edit(contours):
        (contour,) = contours
        (x, y0), (_, y1) = contour[0][1][0], contour[1][1][0]
        return [[contour[0], ("lineTo", ((x, (y0 + y1) // 2),)),
                 *contour[1:]]]

    _redraw(font, "l", edit)


def widen_head_bbox(font: TTFont) -> None:
    """Claim a bounding box 10 units wider than the outlines'."""

    font["head"].xMax += 10


def _move_point(font: TTFont, name: str, on_curve: bool) -> None:
    """Move the first on- or off-curve point of ``name`` 1 unit right."""

    glyf = font["glyf"]
    glyph = glyf[name]
    i = next(i for i, flag in enumerate(glyph.flags)
             if bool(flag & flagOnCurve) == on_curve)
    x, y = glyph.coordinates[i]
    glyph.coordinates[i] = (x + 1, y)
    glyph.recalcBounds(glyf)


def move_point_of_n(font: TTFont) -> None:
    """Move an on-curve point of `n` by one unit."""

    _move_point(font, "n", on_curve=True)


def bend_curve_of_c(font: TTFont) -> None:
    """Move an off-curve point of `c` by one unit: the curve, by less."""

    _move_point(font, "c", on_curve=False)


def flag_overlap_of_e(font: TTFont) -> None:
    """Set OVERLAP_SIMPLE on `e`: no point moves."""

    font["glyf"]["e"].flags[0] |= flagOverlapSimple


def hint_x(font: TTFont) -> None:
    """Give `x` a glyph program and the font a `gasp` table."""

    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import ttProgram

    program = ttProgram.Program()
    program.fromAssembly(["SVTCA[0]", "PUSHB[ ] 0 64", "SHPIX[ ]"])
    font["glyf"]["x"].program = program
    gasp = newTable("gasp")
    gasp.version, gasp.gaspRange = 1, {0xFFFF: 0x000F}
    font["gasp"] = gasp


STATIC_MUTATIONS = (fill_counter_of_o, raise_crossbar_of_H, split_stem_of_l,
                    widen_head_bbox, move_point_of_n, bend_curve_of_c,
                    flag_overlap_of_e, hint_x)


@pytest.fixture(scope="module")
def static_report(swinter_bold: Path) -> Report:
    """The diff of a mutated Swinter Bold against the static build, exact:
    the way a PR's list compares."""

    font = TTFont(swinter_bold, recalcBBoxes=False)
    for mutate in STATIC_MUTATIONS:
        mutate(font)
    mutated = swinter_bold.with_name("mutated.ttf")
    font.save(mutated)
    return run_diff(mutated, swinter_bold)


def _users_of(font: Path, *bases: str) -> set[str]:
    """Glyphs that are or contain one of ``bases``."""

    font = TTFont(font)
    glyf = font["glyf"]

    def uses(name: str) -> bool:
        glyph = glyf[name]
        return glyph.isComposite() and any(
            c.glyphName in bases for c in glyph.components)

    return {n for n in font.getGlyphOrder() if n in bases or uses(n)}


def _outline(report: Report, glyph: str) -> dict:
    """The one location of a static outline difference."""

    (where,) = next(d for d in report.differences
                    if d.id == f"outline:{glyph}").locations
    return where


def test_filled_counter_is_found(static_report: Report):
    assert _outline(static_report, "o")["ink_difference_units2"] > 10_000


def test_moved_edge_is_found(static_report: Report):
    assert _outline(static_report, "H")["max_point_delta"] == 10


def test_one_unit_move_is_found(static_report: Report):
    assert _outline(static_report, "n")["max_point_delta"] == 1


def test_sub_unit_bend_is_found(static_report: Report):
    # The curve moves by half a unit at most: thinner than the old
    # raster's pixel, which saw nothing.
    where = _outline(static_report, "c")
    assert where["max_point_delta"] == 1
    assert 0 < where["ink_difference_units2"] < 200


def test_same_shape_of_other_points_shows_as_zero_ink(
        static_report: Report, swinter_bold: Path):
    for glyph in _users_of(swinter_bold, "l"):
        where = _outline(static_report, glyph)
        assert where["structure"] == "differs"
        assert where["ink_difference_units2"] == 0


def test_bounding_box_is_found(static_report: Report):
    head = [d for d in static_report.differences if d.check == "head"]
    assert [d.id for d in head] == ["head:xMax"]


def test_overlap_flag_is_found(static_report: Report):
    flags = _ids(static_report, "glyf")
    assert flags["glyf:overlap_simple"]["only_in_font"] == ["e"]


def test_hinting_is_found(static_report: Report):
    hinting = _ids(static_report, "hinting")
    assert set(hinting) == {"hinting:gasp", "hinting:instructions"}
    assert hinting["hinting:instructions"]["glyphs"] == ["x"]


def test_static_mutations_stay_where_they_were_made(static_report: Report,
                                                    swinter_bold: Path):
    expected = {f"outline:{g}" for g in _users_of(
        swinter_bold, "o", "H", "l", "n", "c")}
    outline = {d.id for d in static_report.differences
               if d.check == "outline"}

    assert outline == expected
    assert {d.check for d in static_report.differences} == {
        "outline", "head", "glyf", "hinting"}
