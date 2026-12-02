"""The font that shows a missing glyph as a missing glyph.

A browser asked for a character the font lacks draws it in the next
font of the list, at worst one of the system: a reference would seem
to have letters it has not. The page ends every font list with this
font instead. It maps all of Unicode's first two planes to one glyph,
a crossed box, so what a font lacks looks like nothing else on the
page.
"""

from __future__ import annotations

import unicodedata
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

FAMILY = "Swinter Missing"

UPEM = 1000
BOX = (50, 0, 550, 700)
"""The crossed box: as high as a capital, a little narrower."""

STROKE = 40
PLANES = 2
"""Planes of Unicode mapped: the Basic Multilingual one and the next."""

INVISIBLE = ("Zs", "Zl", "Zp", "Cc", "Cf")
"""Categories that show nothing in any font: spaces and controls. They
get an empty glyph, not the box."""


def write_missing_font(path: Path) -> None:
    """Write the font to ``path``, a TTF of three glyphs."""

    order = [".notdef", "missing", "blank"]
    fb = FontBuilder(UPEM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({})
    fb.setupGlyf({".notdef": _crossed_box(), "missing": _crossed_box(),
                  "blank": TTGlyphPen(None).glyph()})
    width = BOX[0] + BOX[2]
    fb.setupHorizontalMetrics({".notdef": (width, BOX[0]),
                               "missing": (width, BOX[0]),
                               "blank": (UPEM // 4, 0)})
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": FAMILY, "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800,
                usWinDescent=200)
    fb.setupPost()

    # Format 13 maps ranges to one glyph: "last resort" fonts use it.
    table = CmapSubtable.newSubtable(13)
    table.platformID, table.platEncID, table.language = 3, 10, 0
    table.cmap = {
        cp: "blank" if unicodedata.category(chr(cp)) in INVISIBLE
        else "missing"
        for cp in range(PLANES * 0x10000)
    }
    fb.font["cmap"].tables = [table]
    fb.save(path)


def _crossed_box():
    """Draw a frame with one diagonal, outer contours clockwise."""

    x0, y0, x1, y1 = BOX
    s = STROKE
    pen = TTGlyphPen(None)
    for contour in (
        [(x0, y0), (x0, y1), (x1, y1), (x1, y0)],
        [(x0 + s, y0 + s), (x1 - s, y0 + s), (x1 - s, y1 - s),
         (x0 + s, y1 - s)],
        [(x0 + s, y0 + s), (x0 + s, y0 + 2 * s), (x1 - 2 * s, y1 - s),
         (x1 - s, y1 - s), (x1 - s, y1 - 2 * s), (x0 + 2 * s, y0 + s)],
    ):
        pen.moveTo(contour[0])
        for point in contour[1:]:
            pen.lineTo(point)
        pen.closePath()
    return pen.glyph()
