"""Overlap removal on the grid: twists, backward contours, the real fonts.

The real-font test cuts the three static fonts where SW-44 showed each
kind of defect, and checks every simple glyph: Inter Thin (twists:
``iota``), Inter Regular (crossing vertices: ``quoteleft.ss03``), Inter
Light Italic (abutting contours: ``Ɗ``).
"""

from __future__ import annotations

from pathlib import Path

import pytest
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.ttLib.removeOverlaps import RemoveOverlapsError

from swinter.build import TARGETS
from swinter.overlaps import (
    NO_OVERLAP,
    backward_region,
    merge_overlaps,
    overlap,
)
from swinter.paths import repo_root
from swinter.static import cut_instance, read_instances

ROOT = repo_root(Path(__file__).parent)

# The tail of Inter Thin `iota` in the variable font: a straight
# segment whose quadratic conversion loops (off-curves 428 and 424).
IOTA_THIN = [
    ("move", (424, -2)), ("q", (324, -24), (198, 59), (198, 175)),
    ("line", (198, 1118)), ("line", (244, 1118)), ("line", (244, 175)),
    ("q", (244, 77), (343, 26), (422, 45)),
    ("q", (428, 47), (424, 46), (430, 47)),
    ("line", (442, 3)), ("q", (438, 2), (429, 0), (424, -2)),
]


def draw(*contours):
    """A simple glyph from contours of ("move" | "line" | "q", points)."""

    pen = TTGlyphPen(None)
    for contour in contours:
        for verb, *points in contour:
            if verb == "move":
                pen.moveTo(*points)
            elif verb == "line":
                pen.lineTo(*points)
            else:
                pen.qCurveTo(*points)
        pen.closePath()
    return pen.glyph()


def square(x0, y0, x1, y1, clockwise=True):
    """A square contour; clockwise is TrueType ink."""

    points = [(x0, y0), (x0, y1), (x1, y1), (x1, y0)]
    if not clockwise:
        points.reverse()
    return [("move", points[0])] + [("line", p) for p in points[1:]]


def test_a_twist_is_dropped_not_kept_as_a_contour():
    glyph = draw(IOTA_THIN)
    assert backward_region(_path(glyph)).area > 0

    merged = merge_overlaps("iota", glyph)

    assert merged.numberOfContours == 1
    assert overlap(_path(merged)) == NO_OVERLAP


def test_a_clean_glyph_is_kept_as_it_is():
    ring = draw(square(0, 0, 100, 100),
                square(20, 20, 80, 80, clockwise=False))

    assert merge_overlaps("o", ring) is None


def test_overlapping_contours_merge():
    merged = merge_overlaps("x", draw(square(0, 0, 60, 60),
                                      square(40, 40, 100, 100)))

    assert merged.numberOfContours == 1
    assert overlap(_path(merged)) == NO_OVERLAP


def test_a_contour_drawn_backwards_fails_instead_of_vanishing():
    with pytest.raises(RemoveOverlapsError, match="winds backwards"):
        merge_overlaps("bad", draw(square(0, 0, 100, 100, clockwise=False)))


@pytest.mark.parametrize("stem, style", [
    ("Swinter-Thin", 0), ("Swinter-Regular", 0), ("Swinter-LightItalic", 1),
])
def test_static_glyphs_have_no_overlap_and_no_twist(stem, style, request):
    variable = request.getfixturevalue(("roman", "italic")[style])
    (instance,) = [i for i in read_instances(ROOT / TARGETS[style].static)
                   if i.stem == stem]
    font = cut_instance(TTFont(variable), instance)
    glyf = font["glyf"]

    bad = []
    for name in font.getGlyphOrder():
        glyph = glyf[name]
        if glyph.numberOfContours <= 0:
            continue
        path = _path(glyph)
        if overlap(path) != NO_OVERLAP or backward_region(path).area:
            bad.append(name)

    assert bad == []


def _path(glyph):
    import pathops

    path = pathops.Path()
    glyph.draw(path.getPen(), None)
    return path
