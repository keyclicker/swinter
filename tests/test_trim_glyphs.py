"""`scripts/trim_glyphs.py` and `scripts/restore_glyphs.py --group` on a
small repository: cut two groups, bring them back, in either order,
and every byte of the sources is what it was."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest
import ufoLib2
from fontTools.designspaceLib import (
    AxisDescriptor,
    DesignSpaceDocument,
    SourceDescriptor,
)
from ufoLib2.objects import Component, Contour, Point

from swinter import trim
from swinter.notes import note_refs
from swinter.paths import repo_root

SCRIPTS = repo_root(Path(__file__).parent) / "scripts"

ROMAN_FEA = """\
languagesystem DFLT dflt;

@All = [ a alpha b beta mu circ.a lam aus ];
@Pair = [ a
  alpha circ.a
  b ];

feature aalt {
feature ss01;
} aalt;

# alpha to beta, for the test
lookup greek {
  sub alpha by beta;
  sub a' alpha by a;
  sub alpha circ.a by beta;
} greek;

feature ss01 {
featureNames { name "Circled"; };
include(features/ss01.fea);
} ss01;

feature salt {
sub b by beta;
} salt;
"""


def _master(path: Path) -> None:
    """`a b mu` stay; `alpha beta` and their part `_tail` are Greek;
    `circ.a` the circled group's. `mu` holds Greek mu's code point too;
    `b`'s note names `/alpha`, `a`'s both groups. `aus`, a sign that
    stays, is built on `lam`, a Greek letter, whose note names
    `/circ.a`."""

    font = ufoLib2.Font()
    for name, codes in (("a", [0x61]), ("alpha", [0x3B1]),
                        ("_tail", []), ("b", [0x62]),
                        ("beta", [0x3B2, 0xE000]),
                        ("mu", [0xB5, 0x3BC]), ("circ.a", [0xE001]),
                        ("lam", [0x39B]), ("aus", [0x20B3])):
        glyph = font.newGlyph(name)
        glyph.unicodes = codes
        glyph.width = 500
        if name != "beta":
            glyph.contours.append(Contour([Point(0, 0, "line"),
                                           Point(100, 0, "line"),
                                           Point(100, len(name) * 100,
                                                 "line")]))
    font["beta"].components.append(Component("_tail"))
    font["beta"].note = "Its tail is /circ.a's."
    font["circ.a"].components.append(Component("_tail"))
    font["aus"].components.append(Component("lam"))
    font["b"].note = "Keep in step with /alpha."
    font["lam"].note = "Bar of /circ.a."
    font["a"].note = "See /alpha and /circ.a."
    font.newLayer("public.background").newGlyph("alpha")
    font.lib["public.glyphOrder"] = list(font.keys())
    font.lib["public.skipExportGlyphs"] = ["_tail"]
    font.lib["public.postscriptNames"] = {"circ.a": "uni24D0"}
    font.groups["public.kern1.a"] = ["a", "alpha", "mu"]
    font.groups["public.kern1.greek"] = ["beta", "circ.a"]
    font.groups["public.kern2.b"] = ["b", "beta"]
    font.kerning[("public.kern1.greek", "public.kern2.b")] = -20
    font.kerning[("alpha", "b")] = -10
    font.kerning[("beta", "circ.a")] = -5
    font.kerning[("a", "public.kern2.b")] = 7
    font.save(path)


def _repo(root: Path) -> None:
    sources = root / "sources"
    (sources / "features").mkdir(parents=True)
    for style in trim.STYLES:
        ufo = sources / trim.MASTERS[style]
        _master(ufo)
        for suffix in ("", "-Static"):
            doc = DesignSpaceDocument()
            axis = AxisDescriptor()
            axis.tag, axis.name = "wght", "Weight"
            axis.minimum = axis.default = axis.maximum = 400
            doc.addAxis(axis)
            src = SourceDescriptor()
            src.path, src.location = str(ufo), {"Weight": 400}
            doc.addSource(src)
            doc.lib["public.skipExportGlyphs"] = ["_tail", "mu"]
            doc.write(sources / f"Swinter-{style}{suffix}.designspace")
        (sources / "features" / f"Swinter-{style}.fea").write_text(ROMAN_FEA)
    (sources / "features" / "ss01.fea").write_text("sub a by circ.a;\n")

    _git(root, "init", "-q")
    _git(root, "add", ".")
    _git(root, "-c", "user.name=t", "-c", "user.email=t@t", "-c",
         "commit.gpgsign=false", "commit", "-qm", "base")
    head = _git(root, "rev-parse", "HEAD")
    glyphs = {s: ["alpha", "beta", "_tail"] for s in trim.STYLES}
    trim.dump([
        # Greek files circ.a's private-use code point, as `pua` does.
        trim.Group("greek", "Greek", head,
                   [0x39B, 0x3B1, 0x3B2, 0x3BC, 0xE000, 0xE001],
                   glyphs,
                   notes=[note for s in trim.STYLES for note in (
                       trim.Note(s, "b", "Keep in step with alpha "
                                 "(trimmed: greek)."),
                       trim.Note(s, "a", "See alpha (trimmed: greek) and "
                                 "circ.a (trimmed: circled)."))],
                   skipped={s: ["lam"] for s in trim.STYLES}),
        # Greek skips `lam`: its note comes back with circled all the same
        trim.Group("circled", "Circled", head, [],
                   {s: ["circ.a", "_tail"] for s in trim.STYLES},
                   features=["ss01"],
                   notes=[trim.Note(s, "lam", "Bar of circ.a (trimmed: "
                                    "circled).") for s in trim.STYLES]),
    ], root / trim.RECORD)


def _git(root: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(root), *args],
                          capture_output=True, text=True,
                          check=True).stdout.strip()


def _run(root: Path, script: str, *args: str) -> str:
    done = subprocess.run([sys.executable, str(SCRIPTS / script), *args],
                          cwd=root, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    return done.stdout


@pytest.fixture
def cut(tmp_path: Path) -> Path:
    _repo(tmp_path)
    _run(tmp_path, "trim_glyphs.py", "greek", "circled")
    return tmp_path


def test_the_cut_takes_every_trace(cut: Path):
    font = ufoLib2.Font.open(cut / "sources" / trim.MASTERS["Roman"])

    assert sorted(font.keys()) == ["a", "aus", "b", "lam", "mu"]
    assert font["mu"].unicodes == [0xB5] and font["lam"].unicodes == []
    assert font["b"].note == "Keep in step with alpha (trimmed: greek)."
    assert font.lib["public.skipExportGlyphs"] == ["lam"]
    assert dict(font.groups) == {"public.kern1.a": ["a", "mu"],
                                 "public.kern2.b": ["b"]}
    assert dict(font.kerning) == {("a", "public.kern2.b"): 7}
    fea = (cut / "sources/features/Swinter-Roman.fea").read_text()
    assert fea == """\
languagesystem DFLT dflt;

@All = [ a b mu aus ];
@Pair = [ a
  b ];

feature aalt {
} aalt;

lookup greek {
} greek;

feature salt {
} salt;
"""
    assert not (cut / "sources/features/ss01.fea").exists()
    designspace = (cut / "sources/Swinter-Roman.designspace").read_text()
    assert list(trim.skip_lines(designspace).values()) == ["mu", "lam"]

    groups = {g.id: g for g in trim.load(cut / trim.RECORD)}
    assert groups["circled"].files == ["sources/features/ss01.fea"]
    lines = {(e.file.split("/")[-1], e.line)
             for e in groups["greek"].edits if e.text is not None}
    assert ("Swinter-Roman.fea", 14) in lines   # sub alpha by beta;
    assert ("Swinter-Roman.fea", 25) in lines   # sub b by beta;
    # @All, and the line of @Pair the cut emptied, in each style
    names = [e.names for e in groups["circled"].edits if e.names]
    assert names == [["circ.a"]] * 4
    assert [e.names for e in groups["greek"].edits
            if e.line == 5] == [["alpha"]] * 2
    assert groups["greek"].unbuilt["Roman"] == ["_tail"]
    assert groups["greek"].unmapped["Roman"] == []


def test_the_cut_names_what_it_needs_once(tmp_path: Path):
    """Cut alone, circled would take `_tail` from Greek's `beta` and lose
    U+E001, which greek lists: Greek must go with it. Each fact once for
    all masters and both styles, under the groups it names."""

    _repo(tmp_path)
    done = subprocess.run([sys.executable, str(SCRIPTS / "trim_glyphs.py"),
                           "circled"], cwd=tmp_path, capture_output=True,
                          text=True)

    assert done.returncode != 0
    assert done.stderr.split("\n")[1:] == [
        "  a names in its note circ.a (circled), and stays",
        "  circled needs greek cut with it: beta holds _tail; beta names "
        "in its note circ.a; circ.a holds U+E001, greek's", ""]
    assert _git(tmp_path, "status", "--porcelain", "--", "sources") == ""


def test_the_restore_refuses_a_group_never_cut(tmp_path: Path):
    _repo(tmp_path)
    done = subprocess.run([sys.executable, str(SCRIPTS / "restore_glyphs.py"),
                           "--group", "greek"], cwd=tmp_path,
                          capture_output=True, text=True)

    assert done.returncode != 0 and "never cut" in done.stderr


def test_the_cut_refuses_twice(cut: Path):
    done = subprocess.run([sys.executable, str(SCRIPTS / "trim_glyphs.py"),
                           "greek"], cwd=cut, capture_output=True, text=True)

    assert done.returncode != 0 and "cut already" in done.stderr


@pytest.mark.parametrize("order", [("greek", "circled"),
                                   ("circled", "greek")])
def test_every_byte_comes_back(cut: Path, order: tuple[str, str]):
    first = _run(cut, "restore_glyphs.py", "--group", order[0])
    if order[0] == "greek":
        # beta's pair with circ.a waits for circ.a, its group's pair for
        # circ.a's group; `salt` sets beta, so it comes back now. The rule
        # and `a`'s note name circ.a: they move to circled's entry.
        assert "1 pairs waiting" in first
        assert "waits for circled, comes back with it:" in first
    # Between the two: what the record holds is out, notes name glyphs
    # that are there
    font = ufoLib2.Font.open(cut / "sources" / trim.MASTERS["Roman"])
    if order[0] == "circled":
        # circ.a is back, greek's private-use code point on it is not
        assert font["circ.a"].unicodes == []
        (greek,) = trim.load(cut / trim.RECORD)
        assert 0xE001 in greek.codepoints
    assert trim.away(cut)["Roman"] & set(font.keys()) == set()
    assert all(note_refs(g.note) <= set(font.keys()) for g in font)
    _run(cut, "restore_glyphs.py", "--group", order[1])

    assert _git(cut, "status", "--porcelain", "--", "sources") == ""
    assert trim.load(cut / trim.RECORD) == []


def test_what_is_left_is_printed(cut: Path):
    out = _run(cut, "restore_glyphs.py", "--group", "circled")
    assert "sources/features/README.md" in out
    assert "drawn glyphs are as they were" not in out

    # The sources changed since the cut: a hand checks the drawings.
    _git(cut, "add", ".")
    _git(cut, "-c", "user.name=t", "-c", "user.email=t@t", "-c",
         "commit.gpgsign=false", "commit", "-qm", "cut")
    out = _run(cut, "restore_glyphs.py", "--group", "greek")

    assert "drawn glyphs are as they were" in out and "alpha" in out
    assert "dot_kerning.py --floors" in out
