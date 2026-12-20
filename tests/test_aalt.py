"""`aalt` as HarfBuzz applies it, every glyph at every number (SW-190).

Each glyph's list is what the features the `aalt` block names offer it,
joined in that order (`swinter.diff.alternates.joined_lists`). HarfBuzz
must give the n-th entry at `aalt=n`, nothing past the end, and never
an alternate of an alternate. A glyph is shaped alone through a font
whose `cmap` maps U+F0000 + its id to it, so glyphs without a code
point are tested too, as a glyph palette applies `aalt` to them.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from away import FLOORS
from swinter import aalt
from swinter.diff.alternates import joined_lists
from swinter.paths import repo_root
from test_switches import aalt_names

ROOT = repo_root(Path(__file__).parent)
BY_ID = 0xF0000
"""Code point of glyph 0 in the font `_by_id` makes."""

STYLES = {"roman": "Roman", "italic": "Italic"}


def _by_id(path: Path) -> hb.Font:
    """The font, its `cmap` replaced: U+F0000 + id is the glyph id."""

    font = hb.Font(hb.Face(path.read_bytes()))
    funcs = hb.FontFuncs()
    funcs.set_nominal_glyph_func(
        lambda _font, cp, _data: cp - BY_ID if cp >= BY_ID else 0)
    font.funcs = funcs
    return font


def _shape(font: hb.Font, gid: int, value: int) -> list[int]:
    buf = hb.Buffer()
    buf.add_codepoints([BY_ID + gid])
    buf.direction, buf.script = "ltr", "Zyyy"
    hb.shape(font, buf, {"aalt": value})
    return [i.codepoint for i in buf.glyph_infos]


def _lists(path: Path, style: str) -> tuple[TTFont, dict[str, list[str]]]:
    tt = TTFont(path)
    fea = ROOT / "sources" / "features" / f"Swinter-{style}.fea"
    return tt, joined_lists(tt, aalt_names(fea))


@pytest.mark.parametrize("style", STYLES)
def test_every_glyph_gets_its_own_list_at_every_number(style, request):
    path = request.getfixturevalue(style)
    tt, lists = _lists(path, STYLES[style])
    order = tt.getGlyphOrder()
    gid = {name: i for i, name in enumerate(order)}
    font = _by_id(path)

    assert len(lists) >= FLOORS["aalt lists"][STYLES[style]]
    wrong = []
    for name in order:
        own = lists.get(name, [])
        for value, want in enumerate([*own, name], start=1):
            got = _shape(font, gid[name], value)
            if got != [gid[want]]:
                wrong.append((name, value, [order[g] for g in got], want))
    assert wrong == []


@pytest.mark.parametrize("style", STYLES)
def test_the_compiled_lists_are_the_named_features(style, request):
    """One alternate substitution, each glyph the features' list."""

    tt, lists = _lists(request.getfixturevalue(style), STYLES[style])

    assert len(aalt.lookups_of(tt)) == 1
    assert aalt.read_lists(tt) == {g: xs for g, xs in lists.items() if xs}


CEDILLAS = {"ş": 1, "ţ": 2, "Ş": 1}
"""How many alternates each has of its own: `locl`'s comma, and for
`ţ` Inter's flat `t` besides (`cv07`)."""


def test_sw190s_cedillas_give_their_own_alternate_only(roman):
    """`ş ţ Ş` once reached `ș`'s alternates through it (SW-190): now
    each offers what its own features give, and nothing past them."""

    tt = TTFont(roman)
    cmap, order = tt.getBestCmap(), tt.getGlyphOrder()
    font = _by_id(roman)
    lists = aalt.read_lists(tt)
    for char, most in CEDILLAS.items():
        name = cmap[ord(char)]
        own = lists.get(name, [])
        assert len(own) <= most, char
        for value in range(1, most + 2):
            want = own[value - 1] if value <= len(own) else name
            got = _shape(font, order.index(name), value)
            assert [order[g] for g in got] == [want], (char, value)


def test_join_aalt_makes_one_alternate_substitution(tmp_path: Path):
    """`fontc` writes one-entry lists as a single substitution, apart:
    the build joins them into one alternate substitution, every list
    kept, every other lookup kept in its order."""

    from fontTools.fontBuilder import FontBuilder
    from fontTools.ttLib.tables._g_l_y_f import Glyph

    from swinter.build import join_aalt

    names = [".notdef", "a", "b", "a.1", "a.2", "b.1", "c"]
    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(names)
    fb.setupCharacterMap({0x61: "a", 0x62: "b", 0x63: "c"})
    fb.setupGlyf({n: Glyph() for n in names})
    fb.setupHorizontalMetrics({n: (500, 0) for n in names})
    fb.setupHorizontalHeader()
    fb.setupPost()
    # feaLib splits as `fontc` does: `b` single, `a` alternate
    fb.addOpenTypeFeatures("""
        feature aalt { sub b from [b.1]; sub a from [a.1 a.2]; } aalt;
        feature ccmp { sub c by b; } ccmp;
    """)
    tt = fb.font
    assert [tt["GSUB"].table.LookupList.Lookup[i].LookupType
            for i in aalt.lookups_of(tt)] == [1, 3]

    join_aalt(tt)

    lookups = tt["GSUB"].table.LookupList.Lookup
    assert [lookups[i].LookupType for i in aalt.lookups_of(tt)] == [3]
    assert aalt.read_lists(tt) == {"a": ["a.1", "a.2"], "b": ["b.1"]}
    assert len(lookups) == 2  # ccmp's lookup stays, after aalt's
