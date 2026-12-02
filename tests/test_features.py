"""The feature set of D-15 after Stage 1a (SW-150), on the compiled fonts.

Pins what the drop left: the 16 dropped tags are gone, the kept ones
are all there, and the compact `f` and `t` (old `cv12`, `cv13`) are held
in the sources but reach no font (SW-152).
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ttLib import TTFont

from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
SOURCES = ROOT / "sources"

DROPPED = {
    "cv02", "cv03", "cv04", "cv06", "cv09", "cv11", "cv12", "cv13", "cv14",
    "ss01", "ss02", "ss03", "ss04", "salt", "dlig", "pnum",
}
"""D-15's dropped switches. Their tags stay free until SW-113 reuses
`cv02`-`cv04` and `ss01`-`ss03` for other switches."""

KEPT = {
    "aalt", "calt", "case", "ccmp", "cv05", "cv07", "cv08", "cv15", "dnom",
    "frac", "locl", "numr", "ordn", "sinf", "ss05", "ss06", "ss07", "ss08",
    "subs", "sups", "tnum", "zero",
}
"""`GSUB` features of both styles (D-15). SW-18 made the alternates of
`cv01`, `cv10` and `cv16` the default and dropped them; `cv05` now
switches back to the straight `l`."""

PROMOTED = {"cv01", "cv10", "cv16"}
"""Switches whose alternates became the default (SW-18): no font has
them."""

HELD = {
    "f.1", "fdotaccent.1", "feng.1", "t.1", "tpalatalhook.1", "tcedilla.1",
    "tcaron.1", "tcommaaccent.1", "tdotaccent.1", "tdotbelow.1",
    "tlinebelow.1", "tcircumflexbelow.1", "tdieresis.1",
    "fdotaccent.1.ss07", "tcommaaccent.1.ss07", "tdieresis.1.ss07",
    "tdotaccent.1.ss07", "tdotbelow.1.ss07",
}
"""The compact `f` and `t`, kept for the maintainer to look at (SW-152):
in every master, in no font, named by no feature."""


def _gsub_tags(path: Path) -> set[str]:
    gsub = TTFont(path)["GSUB"].table
    return {rec.FeatureTag for rec in gsub.FeatureList.FeatureRecord}


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_gsub_has_the_kept_features_only(style, request):
    font = request.getfixturevalue(style)
    tags = _gsub_tags(font)

    assert not tags & (DROPPED | PROMOTED)
    assert tags == KEPT


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_held_glyphs_reach_no_font(style, request):
    font = TTFont(request.getfixturevalue(style))
    assert not HELD & set(font.getGlyphOrder())


@pytest.mark.parametrize("ufo", sorted(SOURCES.glob("*.ufo")),
                         ids=lambda p: p.stem)
def test_held_glyphs_stay_in_every_master(ufo: Path):
    font = ufoLib2.Font.open(ufo)
    assert set(font.keys()) >= HELD
    assert set(font.lib["public.skipExportGlyphs"]) >= HELD


def test_held_glyphs_are_skipped_by_every_designspace():
    for path in sorted(SOURCES.glob("*.designspace")):
        skipped = DesignSpaceDocument.fromfile(path).lib[
            "public.skipExportGlyphs"]
        assert set(skipped) >= HELD, path.name


def test_no_feature_names_a_held_glyph():
    names = re.compile(r"[A-Za-z_.][\w.\-]*")
    for path in sorted((SOURCES / "features").glob("*.fea")):
        code = "\n".join(line.split("#")[0]
                         for line in path.read_text().splitlines())
        assert not HELD & set(names.findall(code)), path.name
