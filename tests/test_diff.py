"""``swinter diff`` on small fonts with known differences."""

from __future__ import annotations

import json
from pathlib import Path

from swinter.cli import main
from swinter.diff.engine import run_diff
from swinter.diff.outlines import compare_outlines
from swinter.diff.report import AcceptRule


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
    assert ids["outline"] == ["outline:a"]
    diff = next(d for d in report.differences if d.id == "outline:a")
    assert diff.detail["glyph"]["codepoints"] == ["U+0061"]
    assert diff.locations[0]["ink_difference_units2"] > 0
    # The mark anchor did not move, the base did not change its anchor:
    # nothing else differs.
    assert set(ids) == {"outline"}


def test_accept_rules_mark_differences():
    from swinter.diff.report import Difference, Report

    report = Report(font={}, reference={}, tolerances={})
    report.add(Difference("name", "name:3/1/0x409/1", "x"))
    report.add(Difference("kerning", "kerning:AV", "y"))
    rule = AcceptRule("name:*", "old-pipeline", "renamed by bake-vf.py")
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["kerning:AV"]
    assert rule.hits == 1


def test_accept_rules_can_require_detail_values():
    from swinter.diff.report import Difference, Report

    report = Report(font={}, reference={}, tolerances={})
    report.add(Difference("marks", "marks:a", "x", {"kind": "trailing"}))
    report.add(Difference("marks", "marks:b", "y", {"kind": "positions"}))
    rule = AcceptRule("marks:*", "compiler", "test", {"kind": "trailing"})
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["marks:b"]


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
    accept.write_text(
        '[[accept]]\nmatch = "kerning:AV"\nkind = "compiler"\n'
        'cause = "test"\n'
    )
    args = ["diff", str(tight), str(base), "--json", str(out),
            "--accept", str(accept)]
    assert main(args) == 0
