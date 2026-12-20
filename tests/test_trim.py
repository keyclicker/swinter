"""`swinter.trim`: the record of a coverage trim, the cut of feature
code and designspaces, and the way back."""

from __future__ import annotations

import ast
import re
from pathlib import Path

import pytest

from swinter import trim
from swinter.paths import repo_root

FEA = """\
@All = [ a alpha b beta ];
@Marks = [
  acutecomb
  tonos dialytika
  gravecomb
];

# Greek: alpha goes to beta
lookup greek {
  sub alpha by beta; # both cut
  sub a' @Marks by a;
} greek;

feature aalt {
feature ss01;
feature ss04;
} aalt;

feature ss01 {
featureNames { name "Circled"; };
include(features/ss01.fea);
} ss01;

feature ss04 {
sub a by a.round;
} ss04;
"""

GONE = {"alpha", "beta", "tonos", "dialytika"}


def _restored(text: str, cut: trim.Cut) -> str:
    out, left = trim.restore_lines(
        text, cut.text, {n: line for n, (line, _) in cut.lines.items()},
        cut.names)
    assert left == []
    return out


def test_the_cut_takes_names_rules_comments_and_blocks():
    cut = trim.cut_features(FEA, GONE, {"ss01"})

    assert cut.problems == []
    assert cut.text == """\
@All = [ a b ];
@Marks = [
  acutecomb
  gravecomb
];

lookup greek {
  sub a' @Marks by a;
} greek;

feature aalt {
feature ss04;
} aalt;

feature ss04 {
sub a by a.round;
} ss04;
"""
    # A member line the cut empties goes, as names: each group its own
    assert cut.names == {1: ["alpha", "beta"], 4: ["tonos", "dialytika"]}
    assert {no: why for no, (_, why) in cut.lines.items()} == {
        8: {"alpha", "beta"},
        10: {"alpha", "beta"}, 15: {"ss01"}, 19: {"ss01"}, 20: {"ss01"},
        21: {"ss01"}, 22: {"ss01"}, 23: {"ss01"}}


def test_the_cut_comes_back_byte_for_byte():
    cut = trim.cut_features(FEA, GONE, {"ss01"})

    assert _restored(FEA, cut) == FEA


def test_names_come_back_between_the_names_that_stand():
    """A class line that gained a name since the cut takes the cut ones
    back beside their old neighbours."""

    cut = trim.cut_features(FEA, GONE)
    now = cut.text.replace("@All = [ a b ];", "@All = [ a aring b ];")
    out, left = trim.restore_lines(FEA, now, {}, cut.names)

    assert left == []
    assert out.split("\n")[0] == "@All = [ a alpha aring b beta ];"


def test_a_line_comes_back_after_the_line_before_it():
    """Lines added since stay where they are; the cut one goes after the
    line that stood before it then."""

    cut = trim.cut_features(FEA, GONE)
    now = cut.text.replace("  sub a' @Marks by a;\n",
                           "  sub a' @Marks by a;\n  sub b by b;\n")
    lines = {n: line for n, (line, _) in cut.lines.items()}
    out, left = trim.restore_lines(FEA, now, {10: lines[10]}, {})

    assert left == []
    assert "lookup greek {\n  sub alpha by beta; # both cut\n" \
           "  sub a' @Marks by a;\n  sub b by b;\n" in out


def test_one_group_of_two_comes_back():
    """Names of one group come back; the other's stay away."""

    cut = trim.cut_features(FEA, GONE)
    names = {no: [n for n in found if n == "beta"]
             for no, found in cut.names.items()}
    out, _ = trim.restore_lines(FEA, cut.text, {}, names)

    assert out.split("\n")[0] == "@All = [ a b beta ];"


@pytest.mark.parametrize(("code", "problem"), [
    ("sub [a alpha] by b;", "names alpha in brackets only"),
    ("sub a by\n  alpha;", "a statement over several lines names alpha"),
    ("@Greek = [ alpha ];", "the class is left empty"),
])
def test_what_the_cut_will_not_do(code, problem):
    cut = trim.cut_features(code, {"alpha"}, where="x.fea")

    assert [p.split(": ", 1)[1] for p in cut.problems] == [problem]


def test_a_rule_naming_a_cut_glyph_outside_brackets_goes():
    cut = trim.cut_features("sub [a b] alpha by c;\n", {"alpha"})

    assert cut.problems == [] and cut.text == ""


def test_skip_lists_lose_and_regain_lines():
    text = Path(__file__).parents[1].joinpath(
        "sources", "Swinter-Roman.designspace").read_text(encoding="utf-8")
    names = trim.skip_lines(text)
    gone = set(list(names.values())[2:5])
    cut = trim.cut_skip_list(text, gone)

    assert len(trim.skip_lines(cut)) == len(names) - 3
    back = {no: text.split("\n")[no - 1]
            for no, name in names.items() if name in gone}
    out, left = trim.restore_lines(text, cut, back, {})
    assert (out, left) == (text, [])


def test_the_record_reads_what_it_writes(tmp_path: Path):
    path = tmp_path / trim.RECORD
    groups = [trim.Group(
        id="greek", name="Greek \"modern\"", cut_at="0" * 40,
        codepoints=[0x391, 0xE000], features=["ss01"],
        files=["sources/features/ss01.fea"],
        glyphs={"Roman": ["Alpha", "alpha"], "Italic": ["alpha"]},
        notes=[trim.Note("Roman", "Ge-cy", "See Gamma (trimmed: greek)\nx")],
        edits=[trim.Edit("sources/features/ccmp.fea", 4, text="  sub x;"),
               trim.Edit("sources/features/ccmp.fea", 9,
                         names=["alpha", "beta"])],
        skipped={"Roman": ["Lambda"], "Italic": []},
        production={"Roman": {"Alpha": "uni0391"}, "Italic": {}},
        thinned={"Roman": {"public.kern1.A": ["A", "Alpha"]},
                 "Italic": {}},
        unbuilt={"Roman": ["_part.tail"], "Italic": []},
        unmapped={"Roman": [], "Italic": [0xE000]},
    )]
    trim.dump(groups, path)

    assert trim.load(path) == groups
    assert max(map(len, path.read_text().split("\n"))) <= 80
    assert trim.load(tmp_path / "none.toml") == []


def test_every_feature_file_knows_its_styles():
    root = Path(__file__).parents[1] / "sources"
    styles = trim.feature_styles(root)

    assert styles["sources/features/Swinter-Roman.fea"] == {"Roman"}
    assert styles["sources/features/ccmp.fea"] == {"Roman", "Italic"}
    assert styles["sources/features/cv05-single-storey-a.fea"] == {"Roman"}


def test_a_declaration_is_per_style():
    """A style may keep a part the other cut: the diff of an Italic
    reads the Italic's names."""

    declared = trim.Declared({0x3B2: "greek"},
                             {"Roman": {"beta": "greek"},
                              "Italic": {"beta": "greek", "r.sc": "ipa"}})

    assert declared.glyphs(italic=False) == {"beta": "greek"}
    assert "r.sc" in declared.glyphs(italic=True)


def test_the_declaration_is_what_the_fonts_held(tmp_path: Path):
    """The diff sees the built fonts: production names, the switches,
    and no part that no font held before the cut."""

    path = tmp_path / trim.RECORD
    trim.dump([trim.Group(
        "greek", "Greek", "0" * 40, [0x3B2], {"Roman": ["beta", "_tail"]},
        features=["ss09"], skipped={"Roman": ["lam"]},
        production={"Roman": {"beta": "uni03B2"}},
        unbuilt={"Roman": ["_tail"]}, unmapped={"Roman": [0xE000]})],
        path)
    declared = trim.declared(path)

    assert declared.glyphs(italic=False) == {"uni03B2": "greek",
                                             "lam": "greek"}
    assert declared.features == {"ss09": "greek"}
    assert declared.unmapped_in(italic=False) == {0xE000}
    assert declared and not trim.Declared()


def test_the_record_is_as_trim_writes_it(tmp_path: Path):
    """`trimmed.toml` is what `trim.dump` writes of it, header and all:
    one source for its format, and no entry edited by hand out of it."""

    path = repo_root(Path(__file__).parent) / trim.RECORD
    trim.dump(trim.load(path), tmp_path / trim.RECORD)

    text = path.read_text(encoding="utf-8")
    assert text.startswith(trim.HEADER)
    assert (tmp_path / trim.RECORD).read_text(encoding="utf-8") == text


def test_what_reads_the_record_needs_no_history():
    """The tests that pass over what a trim holds, and `dot_kerning.py
    --floors`, read the record only: they hold in a shallow clone, and
    after landing rewrites `cut_at`. None of them runs git."""

    root = repo_root(Path(__file__).parent)
    readers = [root / "tools/swinter/trim.py", root / "tests/away.py",
               root / "scripts/dot_kerning.py"]
    readers += [p for p in sorted((root / "tests").glob("test_*.py"))
                if re.search(r"^from away import", p.read_text(
                    encoding="utf-8"), re.M)]

    for path in readers:
        tree = ast.parse(path.read_text(encoding="utf-8"))
        imported = {a.name.split(".")[0] for node in ast.walk(tree)
                    if isinstance(node, ast.Import) for a in node.names}
        imported |= {node.module.split(".")[0] for node in ast.walk(tree)
                     if isinstance(node, ast.ImportFrom) and node.module}
        assert not imported & {"subprocess", "pygit2", "git"}, path.name
    assert len(readers) > 3
