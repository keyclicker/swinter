"""``swinter diff`` on small fonts with known differences."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from swinter.accept import AcceptRule, load_accept_rules
from swinter.cli import main
from swinter.diff.engine import OTHER_COMPILER, run_diff
from swinter.diff.outlines import compare_outlines
from swinter.diff.report import Difference


def _checks(report) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for d in report.differences:
        out.setdefault(d.check, []).append(d.id)
    return out


def test_same_font_has_no_differences(make_font):
    font = make_font()
    report = run_diff(font, font)

    assert report.differences == []
    assert report.coverage["kerning"].compared > 0
    assert report.coverage["marks"].compared > 0
    lookups = report.coverage["lookups"].extra
    assert lookups["font"]["reached"] == lookups["font"]["lookups"] > 0
    assert len(report.locations) == 2


def test_renamed_glyphs_only_change_names(make_font):
    base = make_font("base")
    renamed = make_font("renamed", names={"a.ss01": "a.alt", "V": "vee"})
    report = run_diff(renamed, base)

    assert _checks(report) == {"glyphset": ["glyphset:names"]}
    pairs = report.differences[0].detail["pairs"]
    assert sorted(pairs) == [["a.alt", "a.ss01"], ["vee", "V"]]


def test_kerning_change_is_found_at_every_location(make_font):
    report = run_diff(make_font("tight", kern=-120), make_font("base"))

    kerning = [d for d in report.differences if d.check == "kerning"]
    assert [d.id for d in kerning] == ["kerning:AV"]
    assert {loc["max_delta"] for loc in kerning[0].locations} == {40}
    assert len(kerning[0].locations) == 2


def test_outline_change_is_found_with_glyph_info(make_font):
    report = run_diff(make_font("wide", wide_a=30), make_font("base"))

    ids = _checks(report)
    assert ids["outline"] == ["outline:a", "outline:aacute"]
    diff = next(d for d in report.differences if d.id == "outline:a")
    assert diff.detail["glyph"]["codepoints"] == ["U+0061"]
    assert diff.locations[0]["ink_difference_units2"] > 0
    # The mark anchor did not move, the base did not change its anchor:
    # nothing else differs.
    assert set(ids) == {"outline"}


def _report_with(*diffs):
    from swinter.diff.report import Report

    report = Report(font={}, reference={}, tolerances={})
    for d in diffs:
        report.add(d)
    return report


def test_accept_rules_take_exact_ids():
    report = _report_with(
        Difference("name", "name:3/1/0x409/1", "x"),
        Difference("name", "name:3/1/0x409/2", "y"),
    )
    rule = AcceptRule(("name:3/1/0x409/1",), 1, "old-pipeline", "test")
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["name:3/1/0x409/2"]
    assert rule.matched == ["name:3/1/0x409/1"]
    assert rule.problems() == []


def test_accept_rules_fail_on_another_count():
    report = _report_with(Difference("kerning", "kerning:AV", "x"))
    stale = AcceptRule(("kerning:AV", "kerning:To"), 2, "compiler", "test")
    report.apply_accept_rules([stale])

    assert report.open_differences == []
    assert not report.passed
    assert any("expected 2" in p for p in report.rule_problems)
    assert any("kerning:To" in p for p in report.rule_problems)


def test_accept_rules_can_require_detail_values():
    report = _report_with(
        Difference("glyf", "glyf:use_my_metrics", "x",
                   {"font": 0, "reference": 3}),
    )
    rule = AcceptRule(("glyf:use_my_metrics",), 1, "compiler", "test",
                      {"font": 0, "reference": 2})
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["glyf:use_my_metrics"]


def test_accept_file_rejects_patterns(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    accept.write_text('[[accept]]\nmatch = "name:*"\nkind = "x"\n'
                      'cause = "y"\n')
    with pytest.raises(ValueError, match="keys must be"):
        load_accept_rules(accept)


def test_accept_file_keeps_rules_of_this_font(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    rule = ('[[accept]]\nids = ["a"]\nhits = 1\nkind = "x"\n'
            'cause = "y"\n')
    accept.write_text(rule + 'font = "Roman"\n' + rule)

    assert len(load_accept_rules(accept, "Roman")) == 2
    assert len(load_accept_rules(accept, "Italic")) == 1


# ---------------------------------------------------------------------------
# What each check sees


def test_single_positioning_change_is_found(make_font):
    report = run_diff(make_font("wide", cpsp=60), make_font("base"))

    diff = next(d for d in report.differences
                if d.id == "shaping:cpsp=on:A")
    assert diff.detail["kind"] == "trailing"
    assert diff.detail["max_delta"] == 50


def test_feature_param_change_is_found(make_font):
    report = run_diff(make_font("label", cv01_label="Other a"),
                      make_font("base"))

    assert _checks(report)["features"] == ["features:GSUB cv01 params"]


def test_component_depth_is_found(make_font):
    report = run_diff(make_font("nested", nested=True), make_font("base"))

    # Same outline, one level deeper: only the glyf check can tell.
    assert _checks(report) == {"glyf": ["glyf:depth:aacute"]}
    assert report.coverage["glyf"].extra["max_component_depth"] == {
        "font": 2, "reference": 1}


def test_unreached_lookup_fails(make_font):
    report = run_diff(make_font("dead", dead_lookup=True),
                      make_font("base"))

    coverage = [d for d in report.differences if d.check == "coverage"]
    assert len(coverage) == 1
    assert coverage[0].detail["dead"] is True
    assert coverage[0].id.startswith("coverage:font:GSUB:")


def test_contour_order_and_start_do_not_matter():
    square = [("M", ((0, 0),)), ("L", ((0, 10),)), ("L", ((10, 10),)),
              ("L", ((10, 0),)), ("Z", ())]
    rotated = [("M", ((10, 10),)), ("L", ((10, 0),)), ("L", ((0, 0),)),
               ("L", ((0, 10),)), ("Z", ())]
    shifted = [(op, tuple((x + 2, y) for x, y in pts))
               for op, pts in square]

    assert compare_outlines(square, rotated, 1.0).equal
    assert compare_outlines(square, rotated, 1.0).reordered
    assert not compare_outlines(square, shifted, 1.0).equal


def test_cli_writes_json_and_sets_exit_code(make_font, tmp_path: Path):
    base = make_font("base")
    tight = make_font("tight", kern=-120)
    out = tmp_path / "diff.json"

    assert main(["diff", str(base), str(base), "--json", str(out)]) == 0
    assert main(["diff", str(tight), str(base), "--json", str(out)]) == 1

    data = json.loads(out.read_text())
    assert data["schema"] == "swinter-diff/1"
    assert data["summary"]["open"] == 1
    kern = data["differences"][0]
    assert kern["detail"]["codepoints"] == ["U+0041", "U+0056"]

    accept = tmp_path / "accept.toml"
    args = ["diff", str(tight), str(base), "--json", str(out),
            "--accept", str(accept)]
    rule = ('[[accept]]\nids = ["kerning:AV"]\nhits = {}\n'
            'kind = "compiler"\ncause = "test"\n')
    accept.write_text(rule.format(1))
    assert main(args) == 0
    accept.write_text(rule.format(2))
    assert main(args) == 1


# ---------------------------------------------------------------------------
# Static fonts: shapes, bounding boxes, folders


def _static(make_font, name: str, **options) -> Path:
    """A static copy of the test font, cut at Bold."""

    from fontTools.ttLib import TTFont

    from swinter.static import StaticInstance, cut_instance

    bold = StaticInstance("Test-Bold", "Test", "Bold", "Test", "bold",
                          (("wght", 700),))
    path = make_font(name, **options)
    cut_instance(TTFont(path), bold).save(path)
    return path


def _redraw(path: Path, glyph: str, contours, out: Path) -> Path:
    """Save ``path`` as ``out`` with ``glyph`` drawn from point lists.

    Each contour is a list of on-curve points, joined by lines. The
    bounding box fields of `head` and `hhea` are kept as they were.
    """

    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    font = TTFont(path, recalcBBoxes=False)
    pen = TTGlyphPen(None)
    for points in contours:
        pen.moveTo(points[0])
        for p in points[1:]:
            pen.lineTo(p)
        pen.closePath()
    glyf = font["glyf"]
    glyf[glyph] = pen.glyph()
    glyf[glyph].recalcBounds(glyf)
    font.save(out)
    return out


# The `A` of the Bold test font: a box, 20..440 x 0..700, drawn as the
# test font draws it, and the same box with a counter.
A_BOX = [(20, 0), (20, 700), (440, 700), (440, 0)]
A_COUNTER = [(100, 100), (300, 100), (300, 600), (100, 600)]


def _outline_diffs(report) -> dict:
    return {d.id: d for d in report.differences if d.check == "outline"}


def test_exact_diff_finds_sub_unit_and_one_unit_changes(make_font,
                                                        tmp_path):
    base = _static(make_font, "base")
    # A speck of 0.5 unit² beside the box, as overlap removal leaves
    # or drops them.
    speck = _redraw(base, "A", [A_BOX, [(500, 300), (500, 301),
                                        (501, 300)]],
                    tmp_path / "speck.ttf")
    moved = _redraw(base, "A", [[(20, 0), (20, 700), (441, 700),
                                 (440, 0)]], tmp_path / "moved.ttf")

    for font, ink in ((speck, 0.5), (moved, 350.0)):
        report = run_diff(font, base)
        outline = _outline_diffs(report)
        assert list(outline) == ["outline:A"]
        assert outline["outline:A"].locations[0][
            "ink_difference_units2"] == pytest.approx(ink)
        assert report.tolerances["shape_units"] == 0


def test_exact_diff_finds_a_unit_in_a_variable_font(make_font):
    report = run_diff(make_font("one", wide_a=1, kern=-81),
                      make_font("base"))

    outline = _outline_diffs(report)
    assert set(outline) == {"outline:a", "outline:aacute"}
    assert {loc["max_point_delta"]
            for loc in outline["outline:a"].locations} == {1.0}
    assert "kerning:AV" in {d.id for d in report.differences}


def test_static_outline_of_other_points_matches_by_shape(make_font,
                                                         tmp_path):
    base = _static(make_font, "base")
    split = [(20, 0), (20, 350), (20, 700), (440, 700), (440, 0)]
    other = _redraw(base, "A", [split], tmp_path / "split.ttf")

    exact = run_diff(other, base)
    loose = run_diff(other, base, OTHER_COMPILER)

    # Exact: a point more is a difference, though the ink is the same.
    (where,) = _outline_diffs(exact)["outline:A"].locations
    assert where["ink_difference_units2"] == 0
    assert loose.differences == []
    assert loose.coverage["outlines"].extra["same_shape"] == 1
    assert loose.tolerances["shape_units"] == 4


def test_static_shape_change_is_found(make_font, tmp_path):
    base = _static(make_font, "base")
    holed = _redraw(base, "A", [A_BOX, A_COUNTER], tmp_path / "holed.ttf")
    # Same contours, the counter drawn the outer box's way: filled.
    filled = _redraw(base, "A", [A_BOX, A_COUNTER[::-1]],
                     tmp_path / "filled.ttf")
    nudged = _redraw(base, "A", [[(20, 0), (20, 700), (450, 700),
                                  (440, 0)]], tmp_path / "nudged.ttf")

    hole = run_diff(holed, filled, OTHER_COMPILER)
    nudge = run_diff(nudged, base, OTHER_COMPILER)

    (diff,) = _outline_diffs(hole).values()
    assert diff.id == "outline:A"
    assert diff.locations[0]["shape_mismatch_units"] >= 64
    assert diff.locations[0]["ink_difference_units2"] == 200 * 500
    (diff,) = _outline_diffs(nudge).values()
    assert 4 < diff.locations[0]["shape_mismatch_units"] <= 10


def test_shape_tolerance_is_for_static_fonts_only(make_font):
    # 3 units wider `a`: other points, within the shape tolerance.
    static = run_diff(_static(make_font, "s3", wide_a=3),
                      _static(make_font, "s0"), OTHER_COMPILER)
    variable = run_diff(make_font("v3", wide_a=3), make_font("v0"),
                        OTHER_COMPILER)

    assert static.differences == []
    assert static.coverage["outlines"].extra["same_shape"] == 2  # a, aacute
    assert "outline:a" in {d.id for d in variable.differences}
    assert "shape_units" not in variable.tolerances


def test_static_bounding_box_may_differ_as_much_as_shapes(make_font,
                                                          tmp_path):
    from fontTools.ttLib import TTFont

    base = _static(make_font, "base")

    def with_xmax(delta: int) -> Path:
        font = TTFont(base, recalcBBoxes=False)
        font["head"].xMax += delta
        out = tmp_path / f"xmax{delta}.ttf"
        font.save(out)
        return out

    near = run_diff(with_xmax(4), base, OTHER_COMPILER)
    far = run_diff(with_xmax(5), base, OTHER_COMPILER)
    exact = run_diff(with_xmax(1), base)

    assert near.differences == []
    assert near.coverage["tables"].extra[
        "bbox_fields_within_shape_tolerance"] == 1
    assert [d.id for d in far.differences] == ["head:xMax"]
    assert [d.id for d in exact.differences] == ["head:xMax"]


def test_cli_tolerances_are_exact_unless_asked(make_font, tmp_path):
    base = _static(make_font, "base")
    moved = _redraw(base, "A", [[(20, 0), (20, 700), (441, 700),
                                 (440, 0)]], tmp_path / "moved.ttf")
    out = tmp_path / "diff.json"

    def diff(*flags: str) -> dict:
        args = ["diff", str(moved), str(base), "--json", str(out), *flags]
        return main(args), json.loads(out.read_text())["tolerances"]

    assert diff() == (1, {"coordinate_units": 0, "position_units": 0,
                          "shape_units": 0})
    code, tolerances = diff("--other-compiler")
    assert code == 0
    assert tolerances["shape_units"] == 4
    code, tolerances = diff("--other-compiler", "--tolerance", "0",
                            "--shape-tolerance", "0")
    assert code == 1
    assert tolerances["position_units"] == 1


def test_accept_rule_may_name_several_fonts(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    accept.write_text('[[accept]]\nids = ["a"]\nhits = 1\nkind = "x"\n'
                      'cause = "y"\nfont = ["Roman", "Bold"]\n')

    assert len(load_accept_rules(accept, "Bold")) == 1
    assert load_accept_rules(accept, "Italic") == []


def test_cli_diffs_folders_by_file_name(make_font, tmp_path: Path):
    import shutil

    fonts, refs = tmp_path / "fonts", tmp_path / "refs"
    fonts.mkdir()
    refs.mkdir()
    for name in ("one", "two"):
        shutil.copy(make_font(name), fonts / f"{name}.ttf")
        shutil.copy(make_font(name), refs / f"{name}.ttf")
    args = ["diff", str(fonts), str(refs), "--json", str(tmp_path / "json")]

    assert main(args) == 0
    assert (tmp_path / "json" / "two.json").is_file()

    shutil.copy(make_font("three"), refs / "three.ttf")
    assert main(args) == 1
