"""``swinter diff`` on small fonts with known differences."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from swinter.cli import main
from swinter.diff.engine import run_diff
from swinter.diff.outlines import compare_outlines
from swinter.diff.report import AcceptRule, Difference, load_accept_rules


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
