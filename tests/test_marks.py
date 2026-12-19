"""A typed mark sits on its letter (SW-33, SW-368).

`mark` and `mkmk` act on every script the fonts kern, Cyrillic and
Greek too, and each Cyrillic letter has a `top` for them: `я́ ю́ ї́`,
and the letters the trim cut typed as letter and mark (`ж` + U+0306
for `ӂ`), set as the precomposed letter did. Latin letters whose cut
precomposed form hid a missing anchor (`ḑ Ǫ ǻ`) have it.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.pens.boundsPen import BoundsPen
from fontTools.ttLib import TTFont

STYLES = ["roman", "italic"]

CUT = tuple(f"{chr(code)}{mark}" for code, mark in (
    (0x416, "\u0306"), (0x436, "\u0306"), (0x410, "\u0308"),
    (0x430, "\u0308"), (0x4D8, "\u0308"), (0x4D9, "\u0308"),
    (0x4E8, "\u0308"), (0x4E9, "\u0308"), (0x42D, "\u0308"),
    (0x44D, "\u0308"), (0x42B, "\u0308"), (0x44B, "\u0308")))
"""The 12 Cyrillic letters of `cyrnorth`, typed as letter and mark."""

BELOW = ("d\u0327", "D\u0327", "O\u0328", "o\u0328", "Ơ\u0328", "ơ\u0328")
"""`ḑ Ḑ Ǫ ǫ`, and `Ǫ` with a horn: the mark under its letter."""

STACKED = ("å\u0301", "Å\u0301")
"""`ǻ Ǻ`: the acute over the ring, not through it."""


class Set:
    """A text as one of the built fonts sets it."""

    def __init__(self, path: Path, text: str) -> None:
        tt = TTFont(path)
        glyphs = tt.getGlyphSet()
        font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
        buf = hb.Buffer()
        buf.add_str(text)
        buf.guess_segment_properties()
        hb.shape(font, buf)

        self.advance = buf.glyph_positions[0].x_advance
        last = buf.glyph_positions[-1]
        self.offset = (last.x_offset, last.y_offset)
        self.boxes, x = [], 0
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions,
                             strict=True):
            pen = BoundsPen(glyphs)
            glyphs[tt.getGlyphOrder()[info.codepoint]].draw(pen)
            x0, y0, x1, y1 = pen.bounds
            dx, dy = x + pos.x_offset, pos.y_offset
            self.boxes.append((x0 + dx, y0 + dy, x1 + dx, y1 + dy))
            x += pos.x_advance

    def attached(self) -> bool:
        """The font set the text as one glyph (`ѓ`, or by `ccmp`), or
        moved the last by an anchor: one that finds none stays where
        the pen is, after the letter."""

        return len(self.boxes) == 1 or self.offset != (0, 0)

    def over_letter(self) -> bool:
        """The last glyph's middle stands within the first's advance."""

        x0, _, x1, _ = self.boxes[-1]
        return 0 < (x0 + x1) / 2 < self.advance


def _registered(path: Path, table: str) -> dict[str, set[str]]:
    gpos = TTFont(path)[table].table
    features = gpos.FeatureList.FeatureRecord
    return {r.ScriptTag: {features[i].FeatureTag
                          for i in r.Script.DefaultLangSys.FeatureIndex}
            for r in gpos.ScriptList.ScriptRecord}


@pytest.mark.parametrize("style", STYLES)
def test_marks_act_wherever_kerning_does(style, request):
    scripts = _registered(request.getfixturevalue(style), "GPOS")

    assert {"cyrl", "grek"} <= scripts.keys()
    for script, features in scripts.items():
        assert {"kern", "mark", "mkmk"} <= features, script


@pytest.mark.parametrize("style", STYLES)
def test_a_mark_sits_on_every_cyrillic_letter(style, request):
    path = request.getfixturevalue(style)
    letters = [chr(code) for code in TTFont(path).getBestCmap()
               if 0x400 <= code < 0x530
               and unicodedata.category(chr(code))[0] == "L"]
    assert len(letters) > 150

    beside = [letter for letter in letters
              if not Set(path, letter + "\u0301").attached()]

    assert beside == []


@pytest.mark.parametrize("style", STYLES)
def test_a_cut_letter_typed_in_parts_sets_its_mark_on_it(style, request):
    path = request.getfixturevalue(style)

    beside = [text for text in (*CUT, *BELOW)
              if not Set(path, text).over_letter()]

    assert beside == []


@pytest.mark.parametrize("style", STYLES)
def test_a_mark_typed_after_a_ring_stands_over_it(style, request):
    path = request.getfixturevalue(style)
    for text in STACKED:
        ring, acute = Set(path, text).boxes
        assert acute[1] > ring[3], text
