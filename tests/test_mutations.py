"""Break one thing in a built font: ``swinter diff`` must report it.

Builds Roman from `sources/` (about half a second), applies every
mutation below to one copy, and diffs the copy against the build once
(about 7 s). Each mutation touches a different place, so each test
checks that its own difference shows up, at its own id.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from swinter.build import compile_font
from swinter.diff.engine import run_diff
from swinter.diff.report import Report
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
SOURCE = ROOT / "sources" / "Inter-Roman.designspace"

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


def relabel_cv01(font: TTFont) -> None:
    """Give `cv01` the UI label of `ss01`."""

    records = {r.FeatureTag: r.Feature
               for r in font["GSUB"].table.FeatureList.FeatureRecord}
    ss01 = records["ss01"].FeatureParams.UINameID
    records["cv01"].FeatureParams.FeatUILabelNameID = ss01


MUTATIONS = (shift_cpsp, raise_top_anchor_of_o, loosen_T_o,
             swap_slashed_zero, relabel_cv01)


# ---------------------------------------------------------------------------
# Fixtures


@pytest.fixture(scope="module")
def built(tmp_path_factory) -> Path:
    """Roman, compiled from the sources."""

    work = tmp_path_factory.mktemp("build")
    out = work / "InterVariable.ttf"
    compile_font(SOURCE, out, work / "fontc")
    return out


@pytest.fixture(scope="module")
def report(built: Path) -> Report:
    """The diff of the mutated copy against the build."""

    font = TTFont(built)
    for mutate in MUTATIONS:
        mutate(font)
    mutated = built.with_name("mutated.ttf")
    font.save(mutated)
    return run_diff(mutated, built)


def _ids(report: Report, check: str) -> dict[str, dict]:
    return {d.id: d.detail for d in report.differences if d.check == check}


# ---------------------------------------------------------------------------
# Tests


def test_components_are_flat(built: Path):
    assert TTFont(built)["maxp"].maxComponentDepth == 1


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
    assert "features:GSUB cv01 params" in _ids(report, "features")


def test_nothing_else_differs(report: Report):
    """The mutations stay where they were made, and every lookup is hit."""

    checks = {d.check for d in report.differences}
    assert checks == {"shaping", "marks", "kerning", "features",
                      "coverage"}
    coverage = _ids(report, "coverage")
    assert all(d["dead"] for d in coverage.values()), coverage
