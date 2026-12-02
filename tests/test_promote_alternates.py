"""`scripts/promote_alternates.py` on a small master built in memory."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest
import ufoLib2
from ufoLib2.objects import Component

from swinter.paths import repo_root

SCRIPT = repo_root(Path(__file__).parent) / "scripts" / "promote_alternates.py"
_spec = importlib.util.spec_from_file_location("promote_alternates", SCRIPT)
promote_alternates = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = promote_alternates  # for its dataclasses
_spec.loader.exec_module(promote_alternates)

SUBS = {
    "cv05": [("l", "l.ss02"), ("ldot", "ldot.ss02")],
    "ss07": [("ldot", "ldot.ss07"), ("ldot.ss02", "ldot.ss02.ss07")],
    "aalt": [("l", "l.ss02")],
}
"""`cv05` tails the `l` and `ŀ`; `ss07` squares the dot of both."""


def _master() -> ufoLib2.Font:
    """The straight `l` and its tailed alternate, `ŀ` built on each, the
    square-dot forms, and `lcurl` built on the straight `l`."""

    font = ufoLib2.Font()
    for name, width, x1 in (("l", 300, 200), ("l.ss02", 450, 300),
                            ("period", 200, 150)):
        glyph = font.newGlyph(name)
        glyph.width = width
        pen = glyph.getPen()
        pen.moveTo((100, 0))
        pen.lineTo((100, 700))
        pen.lineTo((x1, 700))
        pen.lineTo((x1, 0))
        pen.closePath()
    font["l"].unicodes = [0x6C]
    font["l"].note = "Redraw with /l.ss02."
    for name, base, dot in (("ldot", "l", "period"),
                            ("ldot.ss02", "l.ss02", "period"),
                            ("ldot.ss07", "l", "period"),
                            ("ldot.ss02.ss07", "l.ss02", "period"),
                            ("lcurl", "l", None)):
        glyph = font.newGlyph(name)
        glyph.components.append(Component(base))
        if dot:
            glyph.components.append(Component(dot, (1, 0, 0, 1, 250, 300)))
        glyph.width = font[base].width + 100 * bool(dot)
    font["ldot"].unicodes = [0x140]
    font["lcurl"].unicodes = [0x234]
    font["l"].lib["public.markColor"] = "0,0,0,1"
    font["l.ss02"].lib["public.markColor"] = "1,0,0,1"
    font.lib["public.glyphOrder"] = list(font.keys())
    font.lib["public.postscriptNames"] = {"ldot": "ldot", "lcurl": "uni0234"}
    font.groups["public.kern1.l"] = ["l", "ldot"]
    font.groups["public.kern1.ltail"] = ["l.ss02"]
    font.kerning[("public.kern1.ltail", "T")] = -40
    font.kerning[("l", "T")] = -5
    return font


def test_plan_finds_the_twins_and_keeps_the_old_drawings():
    p = promote_alternates.plan(SUBS, ["cv05"], {"cv05"}, {"lcurl"})

    assert p.promote == {"l": "l.ss02", "ldot": "ldot.ss02",
                         "ldot.ss07": "ldot.ss02.ss07"}
    assert p.why["ldot.ss07"] == "twin in ss07"
    assert p.keep == {"l": "l.1", "ldot": "ldot.1",
                      "ldot.ss07": "ldot.1.ss07"}

    followed = promote_alternates.plan(SUBS, ["cv05"], set(),
                                       follow={"ldot.ss07"})
    assert "ldot.ss07" not in followed.promote
    with pytest.raises(ValueError):
        promote_alternates.plan(SUBS, ["cv05"], {"ss07"})


def test_the_drawing_moves_and_the_identity_stays():
    font = _master()
    p = promote_alternates.plan(SUBS, ["cv05"], {"cv05"}, {"lcurl"})
    assert promote_alternates.blockers(font, p) == []
    promote_alternates.promote(font, p)

    # `l` holds the tail, keeps its code point and its lib; the straight
    # drawing went to `l.1` with the alternate's lib, in its slot.
    assert font["l"].width == 450 and font["l"].unicodes == [0x6C]
    assert font["l"].lib["public.markColor"] == "0,0,0,1"
    assert font["l.1"].width == 300 and font["l.1"].unicodes == []
    assert font["l.1"].lib["public.markColor"] == "1,0,0,1"
    assert "l.ss02" not in font and "ldot.ss02.ss07" not in font
    order = font.lib["public.glyphOrder"]
    assert order[order.index("l") + 1] == "l.1"

    # Components follow the drawing; `--old` keeps `lcurl` straight.
    assert [c.baseGlyph for c in font["ldot"].components] == ["l", "period"]
    assert [c.baseGlyph for c in font["ldot.1"].components] == [
        "l.1", "period"]
    assert [c.baseGlyph for c in font["ldot.1.ss07"].components] == [
        "l.1", "period"]
    assert [c.baseGlyph for c in font["lcurl"].components] == ["l.1"]
    assert font["l.1"].note == "Redraw with /l."
    assert font.lib["public.postscriptNames"]["ldot.1"] == "ldot.1"

    # Kerning follows the drawing: `l` kerns as the tail did, its own
    # pair goes with the straight drawing; `ŀ`, ungrouped as alternate,
    # joins the group of the glyph its alternate is built on.
    assert font.groups["public.kern1.ltail"] == ["l", "ldot"]
    assert font.groups["public.kern1.l"] == ["l.1", "ldot.1"]
    assert dict(font.kerning) == {("public.kern1.ltail", "T"): -40,
                                  ("l.1", "T"): -5}


def test_a_side_drawn_alike_keeps_its_own_pairs():
    font = _master()
    font.kerning[("T", "l")] = -7  # left side: both start at x 100
    p = promote_alternates.plan(SUBS, ["cv05"], set())
    same = promote_alternates.same_sides([font], p)
    promote_alternates.promote(font, p, same)

    assert ("public.kern2.", "l") in same
    assert ("public.kern1.", "l") not in same
    assert font.kerning[("T", "l")] == -7
    assert ("l", "T") not in font.kerning
