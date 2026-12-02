"""`scripts/delete_glyphs.py` on a small master built in memory."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import ufoLib2

from swinter.paths import repo_root

SCRIPT = repo_root(Path(__file__).parent) / "scripts" / "delete_glyphs.py"
_spec = importlib.util.spec_from_file_location("delete_glyphs", SCRIPT)
delete_glyphs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(delete_glyphs)


def _master() -> ufoLib2.Font:
    """`a`, `a.alt`, `b` and `b.alt` in two layers, with groups, kerning
    and lib entries; `b` holds `a.alt` as a component."""

    font = ufoLib2.Font()
    for name in ("a", "a.alt", "b", "b.alt"):
        font.newGlyph(name)
    font["b"].components.append(ufoLib2.objects.Component("a.alt"))
    font.newLayer("background").newGlyph("a.alt")
    font.lib["public.glyphOrder"] = ["a", "a.alt", "b", "b.alt"]
    font.lib["public.skipExportGlyphs"] = ["b.alt"]
    font.lib["public.postscriptNames"] = {"a.alt": "a.alt", "b": "b"}
    font.groups["public.kern1.alt"] = ["b.alt"]
    font.groups["public.kern1.a"] = ["a", "a.alt"]
    font.kerning[("public.kern1.alt", "a")] = -10
    font.kerning[("a", "b.alt")] = -20
    font.kerning[("a", "b")] = -30
    return font


def test_blockers_name_what_holds_a_deleted_glyph():
    font = _master()
    font["a"].note = "Redraw with /b.alt."

    assert sorted(delete_glyphs.blockers(font, {"a.alt", "b.alt", "c"})) == [
        "a's note names /b.alt",
        "no glyph c",
        "public.default/b holds a.alt",
    ]
    assert delete_glyphs.blockers(font, {"b"}) == []


def test_delete_takes_every_trace():
    font = _master()
    counts = delete_glyphs.delete(font, {"b.alt"})

    assert counts == {"glyphs": 1, "group members": 1, "groups": 1,
                      "pairs": 2}
    assert "b.alt" not in font
    assert font.lib["public.glyphOrder"] == ["a", "a.alt", "b"]
    assert font.lib["public.skipExportGlyphs"] == []
    assert "public.kern1.alt" not in font.groups
    assert dict(font.kerning) == {("a", "b"): -30}

    delete_glyphs.delete(font, {"b", "a.alt"})
    assert set(font.keys()) == {"a"}
    assert "a.alt" not in font.layers["background"]
    assert font.groups["public.kern1.a"] == ["a"]
    assert font.lib["public.postscriptNames"] == {}
