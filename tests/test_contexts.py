"""The context rules on the compiled fonts: `calt`, `ss03`, `case`.

`calt` keeps one rule of Inter's (D-15, SW-113): the colon between two
figures rises, `12:30`. The raised signs beside capitals and figures
are `case`'s, on request; the arrows from `->` are `ss03`'s.

Both are pinned as compiled rules, not by sample texts: `calt` is
exactly the one rule, and `ss03` is what `ss03-arrows.fea` compiles to,
that file holding Inter's 36 arrow statements unchanged. Shaping then
proves the colon over every pair of characters. The planted faults at
the end are the ones a review found that `swinter diff` cannot see
(SW-291): each must fail a check here.
"""

from __future__ import annotations

import hashlib
import plistlib
import re
from collections.abc import Callable, Iterable
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.feaLib.builder import addOpenTypeFeaturesFromString
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont

from away import AWAY, CUT, need_text
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
FEATURES = ROOT / "sources" / "features"
STYLES = {"roman": "Roman", "italic": "Italic"}
MASTER = {"roman": "Swinter-Black.ufo", "italic": "Swinter-BlackItalic.ufo"}

COLON = 0x3A
FIGURE_NAMES = ("zero", "one", "two", "three", "four", "five", "six",
                "seven", "eight", "nine")

FIGURE_GLYPHS = frozenset(f"{n}{s}" for s in ("", ".tf")
                          for n in FIGURE_NAMES)
"""The figures the colon rises between, the tabular ones too."""

FIGURES = {code: glyph for code, glyph in (
    *zip(range(0x30, 0x3A), FIGURE_NAMES, strict=True),
    *zip(range(0xE071, 0xE07B), (f"{n}.tf" for n in FIGURE_NAMES),
         strict=True)) if code not in CUT}
"""The characters of `FIGURE_GLYPHS`: `0`-`9` and, where no trim cut
them, their private-use tabular forms."""

ARROW_STATEMENTS = 36
ARROW_SHA256 = \
    "c37955e6aaac5afcff461e571689761fa113d2638a40ab237308c5599726394a"
"""Inter's arrow statements, as its `calt` held them (`21a3b8cc`): the
`sub` and `ignore sub` lines of `ss03-arrows.fea`, comments stripped,
joined by newlines."""


# ---------------------------------------------------------------------------
# Shaping


def _shaper(path: Path) -> Callable[..., list[str]]:
    font = hb.Font(hb.Face(path.read_bytes()))
    order = TTFont(path).getGlyphOrder()

    def shape(text: str, **features: int) -> list[str]:
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf, features)
        return [order[i.codepoint] for i in buf.glyph_infos]

    return shape


@pytest.fixture(params=STYLES)
def shape(request):
    return _shaper(request.getfixturevalue(request.param))


def calt_changes(path: Path, units: Iterable[tuple[int, ...]]
                 ) -> set[tuple[int, ...]]:
    """The units whose glyphs `calt` changes, each shaped alone, many
    to a buffer (a space between them)."""

    font = hb.Font(hb.Face(path.read_bytes()))
    units = list(units)
    changed = set()
    for start in range(0, len(units), 4000):
        chunk = units[start:start + 4000]
        cps, starts = [], []
        for u in chunk:
            starts.append(len(cps))
            cps += [*u, 0x20]
        out = []
        for calt in (1, 0):
            buf = hb.Buffer()
            buf.add_codepoints(cps)
            buf.guess_segment_properties()
            hb.shape(font, buf, {"calt": calt})
            out.append([(i.cluster, i.codepoint) for i in buf.glyph_infos])
        if out[0] == out[1]:
            continue
        by_cluster: tuple[dict, dict] = ({}, {})
        for side, glyphs in zip(by_cluster, out, strict=True):
            for cluster, gid in glyphs:
                side.setdefault(cluster, []).append(gid)
        for u, first in zip(chunk, starts, strict=True):
            span = range(first, first + len(u))
            if [by_cluster[0].get(c) for c in span] \
                    != [by_cluster[1].get(c) for c in span]:
                changed.add(u)
    return changed


# ---------------------------------------------------------------------------
# Compiled rules, in one form for any subtable format


def _subtables(lookup) -> tuple[int, list]:
    if lookup.LookupType == 7:
        return (lookup.SubTable[0].ExtensionLookupType,
                [st.ExtSubTable for st in lookup.SubTable])
    return lookup.LookupType, list(lookup.SubTable)


def _lookup(gsub, index: int, n: Callable[[str], str]) -> tuple:
    """``(type, rules)`` of one lookup, nested lookups resolved, each
    glyph name through ``n``."""

    kind, subtables = _subtables(gsub.LookupList.Lookup[index])

    def cover(glyphs) -> frozenset[str]:
        return frozenset(n(g) for g in glyphs)

    rules: list = []
    for st in subtables:
        if kind == 1:
            rules += [(n(g), n(x)) for g, x in st.mapping.items()]
        elif kind == 4:
            rules += [tuple(map(n, (first, *lig.Component, lig.LigGlyph)))
                      for first, ligs in st.ligatures.items()
                      for lig in ligs]
        elif kind == 6 and st.Format == 3:
            rules.append((
                tuple(cover(c.glyphs) for c in st.BacktrackCoverage),
                tuple(cover(c.glyphs) for c in st.InputCoverage),
                tuple(cover(c.glyphs) for c in st.LookAheadCoverage),
                tuple((r.SequenceIndex, _lookup(gsub, r.LookupListIndex, n))
                      for r in st.SubstLookupRecord)))
        elif kind == 6 and st.Format == 1:
            for first, rule_set in zip(st.Coverage.glyphs,
                                       st.ChainSubRuleSet, strict=True):
                for rule in rule_set.ChainSubRule:
                    rules.append((
                        tuple(cover([g]) for g in rule.Backtrack),
                        tuple(cover([g]) for g in (first, *rule.Input)),
                        tuple(cover([g]) for g in rule.LookAhead),
                        tuple((r.SequenceIndex,
                               _lookup(gsub, r.LookupListIndex, n))
                              for r in rule.SubstLookupRecord)))
        else:
            raise AssertionError(f"lookup {index}: type {kind} not read")
    # compilers split a lookup into subtables each their own way: single
    # and ligature rules compare as a set, context rules in order
    return kind, tuple(sorted(rules) if kind in (1, 4) else rules)


def feature_rules(tt: TTFont, tag: str,
                  names: dict[str, str] | None = None) -> list[tuple]:
    """The lookups of ``tag``, in order, as `_lookup` reads them, glyph
    names through ``names``."""

    names = names or {}
    gsub = tt["GSUB"].table
    indices = sorted({i for r in gsub.FeatureList.FeatureRecord
                      if r.FeatureTag == tag
                      for i in r.Feature.LookupListIndex})
    return [_lookup(gsub, i, lambda g: names.get(g, g)) for i in indices]


def ss03_source() -> str:
    return (FEATURES / "ss03-arrows.fea").read_text(encoding="utf-8")


def ss03_from_source(style: str) -> list[tuple]:
    """What feaLib compiles `ss03-arrows.fea` to, in production names:
    the rules `ss03` must hold."""

    lib = plistlib.loads((ROOT / "sources" / MASTER[style] / "lib.plist")
                         .read_bytes())
    numeral = re.search(r"^@Numeral = .*?;$", (
        FEATURES / f"Swinter-{STYLES[style]}.fea").read_text(), re.M)[0]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder([".notdef", *lib["public.glyphOrder"]])
    addOpenTypeFeaturesFromString(fb.font, (
        f"languagesystem DFLT dflt;\n{numeral}\n"
        f"feature ss03 {{\n{ss03_source()}\n}} ss03;\n"))
    return feature_rules(fb.font, "ss03", lib["public.postscriptNames"])


def calt_problems(tt: TTFont) -> list[str]:
    """Where `calt` is not the one rule: a colon between two figures
    rises."""

    want = [(6, ((
        (FIGURE_GLYPHS,), (frozenset({"colon"}),), (FIGURE_GLYPHS,),
        ((0, (1, (("colon", "colon.case"),))),)),))]
    got = feature_rules(tt, "calt")
    return [] if got == want else [f"calt is {got}"]


def ss03_problems(tt: TTFont, style: str) -> list[str]:
    """Where `ss03` is not what `ss03-arrows.fea` compiles to."""

    got, want = feature_rules(tt, "ss03"), ss03_from_source(style)
    problems = [f"ss03 lookup {i}: {g!r:.300} != {w!r:.300}"
                for i, (g, w) in enumerate(zip(got, want, strict=False))
                if g != w]
    if len(got) != len(want):
        problems.append(f"ss03 has {len(got)} lookups, the source "
                        f"{len(want)}")
    return problems


# ---------------------------------------------------------------------------
# The pins


def test_ss03_arrows_fea_holds_inters_arrow_statements():
    lines = [line.split("#")[0].strip()
             for line in ss03_source().splitlines()
             if re.match(r"\s*(sub|ignore sub) ", line)]

    assert len(lines) == ARROW_STATEMENTS
    assert hashlib.sha256("\n".join(lines).encode()).hexdigest() \
        == ARROW_SHA256


@pytest.mark.parametrize("style", STYLES)
def test_ss03_is_its_source_compiled(style, request):
    tt = TTFont(request.getfixturevalue(style))
    assert ss03_problems(tt, style) == []


@pytest.mark.parametrize("style", STYLES)
def test_calt_is_the_colon_rule_only(style, request):
    tt = TTFont(request.getfixturevalue(style))
    cmap = tt.getBestCmap()

    assert calt_problems(tt) == []
    assert {cp: cmap[cp] for cp in FIGURES} == FIGURES


@pytest.mark.parametrize("style", STYLES)
def test_calt_raises_a_colon_between_figures_only(style, request):
    """Every character before and every character after the colon
    (2,452 x 2,452 per style): `calt` changes exactly figure, colon,
    figure. About 15 s per style."""

    path = request.getfixturevalue(style)
    chars = sorted(TTFont(path).getBestCmap())
    changed = calt_changes(path, ((x, COLON, y) for x in chars
                                  for y in chars))

    assert changed == {(x, COLON, y) for x in FIGURES for y in FIGURES}


# ---------------------------------------------------------------------------
# What text shows


def test_the_colon_between_figures_rises(shape):
    assert shape("12:30") == ["one", "two", "colon.case", "three", "zero"]
    assert shape("12:30", tnum=1) == [
        "one.tf", "two.tf", "colon.case.tf", "three.tf", "zero.tf"]
    assert shape("12:30", calt=0)[2] == "colon"


@pytest.mark.parametrize("text", [
    "FAQ: no", "FAQ: Yes", "HTTP://", "C:\\", "1: a", "a:1", "1:", ":1",
    "A:1", "1:A", "1 : 2",
])
def test_no_other_colon_rises(shape, text):
    assert "colon.case" not in shape(text)


@pytest.mark.parametrize("text", [
    "(HH)", "[HH]", "{HH}", "H-H", "H\u2013H", "3+4", "3\u00d74", "3=4",
    "H:H", ":-)", "*H", "H*", "@H", "H•H", "A -B", "(Ukraine)", "3-4",
])
def test_default_text_raises_nothing_else(shape, text):
    """D-15's cut: the signs beside capitals and figures stay down."""

    assert shape(text) == shape(text, calt=0)
    assert not [g for g in shape(text) if g.endswith(".case")]


ARROWS = {
    "->": "arrowright", "<-": "arrowleft", "<->": "arrowboth",
    "-->": "uni27F6", "<--": "uni27F5", "<-->": "uni27F7",
    "--->": "rightLongArrow2", "<---": "leftLongArrow2",
    "=>": "arrowdblright", "==>": "uni27F9", "<==": "uni27F8",
    "<=>": "arrowdblboth", "<==>": "uni27FA", "\u2013>": "uni27F6",
    "\u2014>": "uni27F6", "<\u2013": "uni27F5",
}
"""What `ss03` makes of each text, as Inter's `calt` made it."""


@pytest.mark.parametrize("text", ARROWS)
def test_ss03_makes_the_arrows(shape, text):
    assert shape(text, ss03=1) == [ARROWS[text]]
    assert shape(text) != [ARROWS[text]]
    assert shape(text, ss03=1, case=1) == [f"{ARROWS[text]}.case"]
    assert shape(f"H{text}H", ss03=1, case=1)[1] == f"{ARROWS[text]}.case"


def test_ss03_keeps_less_than_and_less_or_equal(shape):
    """`<-3` is "less than minus three", `<=` "less than or equal to":
    no arrows."""

    assert shape("<-3", ss03=1) == ["less", "hyphen", "three"]
    assert shape("<=", ss03=1) == ["less", "equal"]


@pytest.mark.parametrize("style", STYLES)
def test_case_reaches_every_case_glyph(style, request):
    """`case` is the way to the raised signs now: by text, every
    `.case` glyph its rules write."""

    path = request.getfixturevalue(style)
    tt = TTFont(path)
    gsub = tt["GSUB"].table
    written = {out for rec in gsub.FeatureList.FeatureRecord
               if rec.FeatureTag == "case"
               for li in rec.Feature.LookupListIndex
               for st in gsub.LookupList.Lookup[li].SubTable
               for out in st.mapping.values()}
    shape = _shaper(path)
    text = " ".join(chr(cp) for cp in sorted(tt.getBestCmap()))

    trimmed = {n for n in AWAY[STYLES[style]] if n.endswith(".case")}
    assert len(written) == 53 - len(trimmed)
    assert written <= set(shape(text, case=1))


# ---------------------------------------------------------------------------
# Planted faults: the review's, each in a copy of the compiled Roman


def _calt_rule(tt: TTFont):
    (index,) = [i for r in tt["GSUB"].table.FeatureList.FeatureRecord
                if r.FeatureTag == "calt" for i in r.Feature.LookupListIndex]
    lookup = tt["GSUB"].table.LookupList.Lookup[index]
    return lookup, lookup.SubTable[0]


def lose_the_right_arrow(tt: TTFont) -> None:
    """`ss03` forgets `->`."""

    gsub = tt["GSUB"].table
    for r in gsub.FeatureList.FeatureRecord:
        if r.FeatureTag != "ss03":
            continue
        for i in r.Feature.LookupListIndex:
            lookup = gsub.LookupList.Lookup[i]
            for st in lookup.SubTable if lookup.LookupType == 4 else ():
                st.ligatures["hyphen"] = [
                    lig for lig in st.ligatures.get("hyphen", [])
                    if lig.Component != ["greater"]]


def drop_tabular_figures(tt: TTFont) -> None:
    """The colon rule forgets the `.tf` figures."""

    _, st = _calt_rule(tt)
    for c in (*st.BacktrackCoverage, *st.LookAheadCoverage):
        c.glyphs = [g for g in c.glyphs if not g.endswith(".tf")]


def raise_before_b(tt: TTFont) -> None:
    """`1:b` rises too."""

    _, st = _calt_rule(tt)
    for c in st.LookAheadCoverage:
        c.glyphs = sorted({*c.glyphs, "b"}, key=tt.getGlyphID)


def raise_around_capitals(tt: TTFont) -> None:
    """`A:B` rises too, as Inter's `calt` had it."""

    _, st = _calt_rule(tt)
    for c in (*st.BacktrackCoverage, *st.LookAheadCoverage):
        c.glyphs = sorted({*c.glyphs, *"ABCDEFGHIJKLMNOPQRSTUVWXYZ"},
                          key=tt.getGlyphID)


def raise_hyphen_before_figure(tt: TTFont) -> None:
    """A rule of the cut left over: the hyphen before a figure rises
    (`3-4`, `a-1`)."""

    import copy

    lookup, st = _calt_rule(tt)
    gsub = tt["GSUB"].table
    nested = gsub.LookupList.Lookup[st.SubstLookupRecord[0].LookupListIndex]
    nested.SubTable[0].mapping["hyphen"] = "hyphen.case"
    extra = copy.deepcopy(st)
    extra.BacktrackGlyphCount, extra.BacktrackCoverage = 0, []
    extra.InputCoverage[0].glyphs = ["hyphen"]
    lookup.SubTable.append(extra)
    lookup.SubTableCount = len(lookup.SubTable)


PLANTS = {
    lose_the_right_arrow: ("->", {"ss03": 1}),
    drop_tabular_figures: ("\ue071:\ue072", {}),
    raise_before_b: ("1:b", {}),
    raise_around_capitals: ("A:B", {}),
    raise_hyphen_before_figure: ("a-1", {}),
}
"""Each plant and a text that it changes. The `.tf` figures meet
`calt` as their private-use characters only: `tnum` comes after it."""


@pytest.mark.parametrize("plant", PLANTS, ids=lambda f: f.__name__)
def test_a_planted_fault_fails_a_check(plant, roman, tmp_path):
    tt = TTFont(roman)
    plant(tt)
    path = tmp_path / "planted.ttf"
    tt.save(path)
    planted = TTFont(path)
    text, features = PLANTS[plant]

    assert calt_problems(planted) + ss03_problems(planted, "roman")
    need_text(text)  # the text that shows it, if a trim left it
    assert _shaper(path)(text, **features) != _shaper(roman)(
        text, **features)
