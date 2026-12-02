"""`scripts/restore_glyphs.py` on small masters built in memory: the
master at a revision, and the master since, which lost glyphs."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import ufoLib2
from ufoLib2.objects import Anchor, Component

from swinter.paths import repo_root

SCRIPT = repo_root(Path(__file__).parent) / "scripts" / "restore_glyphs.py"
_spec = importlib.util.spec_from_file_location("restore_glyphs", SCRIPT)
restore_glyphs = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(restore_glyphs)


def _then() -> ufoLib2.Font:
    """`a`, `b`, the alternate `a.alt` with a private-use code point,
    `aacute.alt` built on it with a part `acute.alt`, all with their
    traces; `a.alt` has a background."""

    font = ufoLib2.Font()
    for name in ("a", "a.alt", "acute.alt", "aacute.alt", "b"):
        font.newGlyph(name)
    font["a"].unicodes = [0x61]
    font["a.alt"].unicodes = [0xE000]
    font["a.alt"].anchors.append(Anchor(250, 500, "top"))
    font["a.alt"].lib["public.markColor"] = "1,0,0,1"
    font["aacute.alt"].components += [Component("a.alt"),
                                      Component("acute.alt")]
    font["aacute.alt"].note = "Build from /a.alt and /acute.alt."
    font.newLayer("background").newGlyph("a.alt")
    font.lib["public.glyphOrder"] = ["a", "a.alt", "acute.alt",
                                     "aacute.alt", "b"]
    font.lib["public.postscriptNames"] = {"aacute.alt": "uni00E1.alt"}
    font.lib["public.openTypeCategories"] = {"a": "base", "a.alt": "base",
                                             "aacute.alt": "base"}
    font.groups["public.kern1.a"] = ["a", "a.alt"]
    font.groups["public.kern2.o"] = ["aacute.alt"]
    font.kerning[("b", "a.alt")] = -15
    return font


def _now() -> ufoLib2.Font:
    """``_then`` less what a deletion took: the alternates and their
    traces."""

    font = ufoLib2.Font()
    for name in ("a", "b"):
        font.newGlyph(name)
    font["a"].unicodes = [0x61]
    font.newLayer("background")
    font.lib["public.glyphOrder"] = ["a", "b"]
    font.lib["public.postscriptNames"] = {}
    font.lib["public.openTypeCategories"] = {"a": "base"}
    font.groups["public.kern1.a"] = ["a"]
    font.groups["public.kern2.o"] = []
    return font


NAMES = {"a.alt": "a.alt", "acute.alt": "acute.1", "aacute.alt": "aacute.alt"}
"""Restore all three, the part under a new name."""


def test_blockers_name_what_does_not_fit():
    then, now = _then(), _now()
    now["b"].unicodes = [0xE1]
    then["aacute.alt"].unicodes = [0xE1]
    del now.groups["public.kern2.o"]

    assert restore_glyphs.blockers(then, now, {"c": "c"}) == [
        "no glyph c at the revision"]
    assert restore_glyphs.blockers(then, now, {"aacute.alt": "aacute.alt"}
                                   ) == [
        "aacute.alt: U+00E1 is b's",
        "public.default/aacute.alt holds a.alt, which is not there",
        "public.default/aacute.alt holds acute.alt, which is not there",
        "aacute.alt's note names /a.alt, which is not there",
        "aacute.alt's note names /acute.alt, which is not there",
        "no group public.kern2.o",
    ]

    now.newGlyph("a.alt")
    assert restore_glyphs.blockers(then, now, {"a.alt": "a.alt"}) == [
        "a.alt exists already"]


def test_restore_brings_every_trace_back():
    then, now = _then(), _now()
    counts = restore_glyphs.restore(then, now, NAMES)

    assert counts == {"glyphs": 3, "code points dropped": 1,
                      "group members": 2, "pairs": 1}
    assert now["a.alt"].unicodes == []
    assert now["a.alt"].anchors == then["a.alt"].anchors
    assert now["a.alt"].lib == {"public.markColor": "1,0,0,1"}
    assert "a.alt" in now.layers["background"]
    assert [c.baseGlyph for c in now["aacute.alt"].components] == [
        "a.alt", "acute.1"]
    assert now["aacute.alt"].note == "Build from /a.alt and /acute.1."
    assert now.lib["public.glyphOrder"] == ["a", "a.alt", "acute.1",
                                            "aacute.alt", "b"]
    assert now.lib["public.postscriptNames"] == {"aacute.alt": "uni00E1.alt"}
    assert now.lib["public.openTypeCategories"] == {
        "a": "base", "a.alt": "base", "aacute.alt": "base"}
    assert now.groups["public.kern1.a"] == ["a", "a.alt"]
    assert now.groups["public.kern2.o"] == ["aacute.alt"]
    assert dict(now.kerning) == {("b", "a.alt"): -15}
    assert restore_glyphs.blockers(then, now, NAMES) == [
        "a.alt exists already", "aacute.alt exists already",
        "acute.1 exists already"]


def test_private_use_areas():
    assert restore_glyphs.is_private(0xE000)
    assert restore_glyphs.is_private(0xF8FF)
    assert restore_glyphs.is_private(0xF0000)
    assert not restore_glyphs.is_private(0x0430)
    assert not restore_glyphs.is_private(0xFB00)


def test_blockers_refuse_two_glyphs_under_one_name():
    then, now = _then(), _now()

    assert restore_glyphs.blockers(
        then, now, {"a.alt": "x", "acute.alt": "x"}) == [
        "x is the new name of a.alt and acute.alt"]


def test_blockers_refuse_a_production_name_in_use():
    then, now = _then(), _now()
    now.newGlyph("uni00E1.alt")  # its own name is its production name
    names = {"a.alt": "a.alt", "acute.alt": "acute.alt",
             "aacute.alt": "aacute.1"}

    assert restore_glyphs.blockers(then, now, names) == [
        "aacute.1: production name uni00E1.alt is uni00E1.alt's"]

    del now["uni00E1.alt"]
    now.lib["public.postscriptNames"] = {"b": "uni00E1.alt"}
    assert restore_glyphs.blockers(then, now, names) == [
        "aacute.1: production name uni00E1.alt is b's"]

    now.lib["public.postscriptNames"] = {"b": "acute.alt"}
    assert restore_glyphs.blockers(then, now, names) == [
        "acute.alt: production name acute.alt is b's"]


def test_since_reads_the_revision_through_later_renames():
    """SW-19: `G.1` is `G` since SW-18. Here `a.alt`, which stays, is
    `a.2` now and `b` is `b.1`: the restored `aacute.alt` is built on
    `a.2`, its note names it, and the pair with `b` names `b.1`."""

    then, now = _then(), _now()
    now.renameGlyph("b", "b.1")
    now.newGlyph("a.2")
    then.kerning[("b", "aacute.alt")] = -9
    names = {"acute.alt": "acute.alt", "aacute.alt": "aacute.alt"}
    since = {"a.alt": "a.2", "b": "b.1"}

    assert restore_glyphs.blockers(then, now, names) != []
    assert restore_glyphs.blockers(then, now, names, since) == []
    restore_glyphs.restore(then, now, names, since)
    assert [c.baseGlyph for c in now["aacute.alt"].components] == [
        "a.2", "acute.alt"]
    assert now["aacute.alt"].note == "Build from /a.2 and /acute.alt."
    assert now.kerning[("b.1", "aacute.alt")] == -9
