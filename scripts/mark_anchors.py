"""SW-33 and SW-368, for the record: the anchors a typed mark needs.

    uv run scripts/mark_anchors.py c1d93586

`mark` and `mkmk` now act on Cyrillic and Greek too (the
`languagesystem` lines of the feature code), and a cut letter typed
as letter and mark is set from its parts (SW-368). A mark goes to the
letter's anchor; where the letter has none, it stands beside it. Each
letter below gets the anchor, in every master. REV is the revision
that still has the cut letters, `c1d93586`. Run again, it changes no
byte; composites write out their own anchors (SW-31), and those stay.

1. A Cyrillic letter without `top` (26 in the Roman, 30 in the
   Italic; the Italic `Һ` has it at the origin), by Inter's placing:
   the cap height on a capital, the x-height on a small letter, the
   cap height on one that rises over the x-height (`ф`, as `h k`);
   in the middle of the ink between the baseline and that height,
   the lean taken out, so the tail of `Ц Щ` does not count, as in
   Inter's `Ц Щ`. An Italic letter whose Roman has one takes the
   Roman's place from the left of the ink, leaning (`Ш Щ Ц Џ Һ`).
   A letter that had no anchor before becomes a base glyph in the
   GDEF classes, or no mark attaches to it.
2. A Latin letter whose mark hung elsewhere in the precomposed letter
   REV had: `cedilla` of `d D` where `ḑ Ḑ` hung their comma, `ogonek`
   of `O o` under the middle of the ogonek `Ǫ ǫ` drew (`ogonek.O`).
   A composite that wrote out the letter's old anchor takes the new
   one (`Ỡ`).
3. The ring: `ringcomb` and `ringcomb.uc` get a `top` at their ink's
   top, as `acutecomb` has, and the letters built on them take it,
   so a mark typed after `å Å ů Ů` stands over the ring (`ǻ Ǻ`).
"""

from __future__ import annotations

import sys
import tempfile
import unicodedata
from pathlib import Path

import ufoLib2
from dot_geometry import STYLES, masters, slant, weight
from dot_rules import bounds
from fontTools.misc.roundTools import otRound
from fontTools.pens.transformPen import TransformPen
from restore_glyphs import revision_sources

from swinter.geometry import OpsPen, flatten

CYRILLIC = range(0x400, 0x530)

RISEN = 200
"""A small letter whose ink rises this far over the x-height takes
the cap height, as `h k` do."""

WRONG = {("Italic", "Shhacyrillic")}
"""A `top` Inter left at the origin."""

HUNG = {"d": ("cedilla", "dcedilla", "commaaccent", "_bottom"),
        "D": ("cedilla", "Dcedilla", "commaaccent", "_bottom")}
"""A letter's anchor, at the point where REV's precomposed letter
attached its mark: anchor, letter, mark, the mark's anchor."""

CENTRED = {"O": ("ogonek", "Oogonek", "ogonek.O", "ogonekcomb"),
           "o": ("ogonek", "oogonek", "ogonek.o", "ogonekcomb")}
"""A letter's anchor, so that the typed mark stands under the middle
of the one REV's precomposed letter drew: anchor, letter, drawn mark,
typed mark."""

RINGS = ("ringcomb", "ringcomb.uc")

CATEGORIES = "public.openTypeCategories"
"""Inter's GDEF classes name only the glyphs it gave anchors: a letter
that gets its first one is a base glyph from now on."""


def place_anchor(glyph, name: str, x: float, y: float) -> bool:
    """Set ``glyph``'s anchor ``name`` to ``x, y``; True if it moved."""

    x, y = otRound(x), otRound(y)
    old = next(((a.x, a.y) for a in glyph.anchors if a.name == name), None)
    if old == (x, y):
        return False
    glyph.anchors = [a for a in glyph.anchors if a.name != name]
    glyph.appendAnchor({"name": name, "x": x, "y": y})
    return True


def anchor(glyph, name: str) -> tuple[float, float] | None:
    return next(((a.x, a.y) for a in glyph.anchors if a.name == name), None)


# ---------------------------------------------------------------------------
# 1. Cyrillic `top`


def cyrillic(font: ufoLib2.Font) -> list[str]:
    """The Cyrillic letters the fonts encode."""

    skip = set(font.lib["public.skipExportGlyphs"])
    return sorted(glyph.name for glyph in font if glyph.name not in skip
                  and any(code in CYRILLIC and unicodedata.category(
                      chr(code))[0] == "L" for code in glyph.unicodes))


def points(font: ufoLib2.Font, name: str) -> list[tuple[float, float]]:
    """``name``'s outline as points a unit apart at most, the lean
    taken out about the baseline."""

    pen = OpsPen(font)
    font[name].draw(TransformPen(pen, (1, 0, -slant(font), 1, 0, 0)))
    return [point for line in flatten(pen.ops, 1) for point in line]


def ink(font: ufoLib2.Font, name: str, high: float) -> tuple[float, float]:
    """The left and right of ``name``'s ink from the baseline to
    ``high``, the lean taken out."""

    xs = [x for x, y in points(font, name) if 0 <= y <= high]
    return min(xs), max(xs)


def height(font: ufoLib2.Font, name: str) -> int:
    """The height of a mark over ``name``: by its case and its ink."""

    glyph = font[name]
    char = chr(next(code for code in glyph.unicodes if code in CYRILLIC))
    if char.isupper():
        return font.info.capHeight
    top = max(y for _, y in points(font, name))
    return font.info.capHeight if top > font.info.xHeight + RISEN \
        else font.info.xHeight


def cyrillic_top(font: ufoLib2.Font, name: str,
                 roman: ufoLib2.Font | None) -> tuple[float, float]:
    """Where ``name``'s `top` goes; ``roman`` is REV's Roman master of
    the same weight, for an Italic one: Inter's anchors only."""

    y = height(font, name)
    left, right = ink(font, name, y)
    model = roman and anchor(roman[name], "top")
    if model:
        upright = left + model[0] - ink(roman, name, y)[0]
    else:
        upright = (left + right) / 2
    return upright + slant(font) * y, y


def tops(font: ufoLib2.Font, roman: ufoLib2.Font | None) -> int:
    """Step 1 in one master. Returns how many anchors it set."""

    moved = 0
    style = STYLES[bool(font.info.italicAngle)]
    categories = font.lib.setdefault(CATEGORIES, {})
    for name in cyrillic(font):
        if anchor(font[name], "top") and (style, name) not in WRONG \
                and name in categories:
            continue
        moved += place_anchor(font[name], "top",
                              *cyrillic_top(font, name, roman))

        # A mark attaches to a base glyph only
        if name not in categories:
            categories[name] = "base"
            moved += 1
    return moved


# ---------------------------------------------------------------------------
# 2. Latin letters, by REV's precomposed ones


def hung(font: ufoLib2.Font, old: ufoLib2.Font) -> int:
    """Step 2 in one master. Returns how many anchors it set."""

    moved = 0
    for letter, (name, composed, mark, its) in HUNG.items():
        (part,) = [p for p in old[composed].components
                   if p.baseGlyph == mark]
        x, y = anchor(old[mark], its)
        dx, dy = part.transformation[4:]
        moved += place_anchor(font[letter], name, x + dx, y + dy)
        moved += carried(font, old, letter, name)

    for letter, (name, composed, drawn, typed) in CENTRED.items():
        (part,) = [p for p in old[composed].components
                   if p.baseGlyph == drawn]
        x0, _, x1, _ = bounds(old, old[drawn])
        t0, _, t1, _ = bounds(font, font[typed])
        x, y = anchor(font[typed], "_" + name)
        middle = part.transformation[4] + (x0 + x1) / 2
        moved += place_anchor(font[letter], name,
                              middle - (t0 + t1) / 2 + x, y)
        moved += carried(font, old, letter, name)
    return moved


def carried(font: ufoLib2.Font, old: ufoLib2.Font, letter: str,
            name: str) -> int:
    """The composites built on ``letter``, by their first part or that
    part's, that wrote out its anchor ``name`` as REV had it (`Ơ Ỡ`
    their `ogonek`) take the new one, by the same offset (SW-31).
    Returns how many moved."""

    def offset(glyph) -> tuple[float, float] | None:
        """How far ``glyph`` sets ``letter``, through first parts."""

        dx = dy = 0
        while glyph.components:
            part = glyph.components[0]
            dx += part.transformation[4]
            dy += part.transformation[5]
            if part.baseGlyph == letter:
                return dx, dy
            glyph = font[part.baseGlyph]
        return None

    was, now = anchor(old[letter], name), anchor(font[letter], name)
    moved = 0
    for glyph in font:
        at = was and offset(glyph)
        if at and anchor(glyph, name) == (was[0] + at[0], was[1] + at[1]):
            moved += place_anchor(glyph, name, now[0] + at[0],
                                  now[1] + at[1])
    return moved


# ---------------------------------------------------------------------------
# 3. The ring


def rings(font: ufoLib2.Font) -> int:
    """Step 3 in one master. Returns how many anchors it set."""

    moved = 0
    for name in RINGS:
        glyph = font[name]
        x, y = anchor(glyph, "_top")
        top = bounds(font, glyph)[3]
        moved += place_anchor(glyph, "top", x + slant(font) * (top - y), top)

    for glyph in font:
        parts = [p for p in glyph.components if p.baseGlyph in RINGS]
        if len(parts) != 1 or not anchor(glyph, "top"):
            continue
        (part,) = parts
        x, y = anchor(font[part.baseGlyph], "top")
        dx, dy = part.transformation[4:]
        moved += place_anchor(glyph, "top", x + dx, y + dy)
    return moved


# ---------------------------------------------------------------------------
def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: mark_anchors.py REV")
    with tempfile.TemporaryDirectory() as tmp:
        old_sources = revision_sources(sys.argv[1], Path(tmp))
        romans = {weight(font): ufoLib2.Font.open(
            old_sources / Path(font.path).name) for font in masters("Roman")}
        for style in STYLES:
            for font in masters(style):
                roman = romans[weight(font)] if style == "Italic" else None
                old = ufoLib2.Font.open(old_sources / Path(font.path).name)
                counts = (tops(font, roman), hung(font, old), rings(font))
                if any(counts):
                    font.save()
                print(f"{Path(font.path).name:30} Cyrillic {counts[0]}, "
                      f"Latin {counts[1]}, ring {counts[2]}")


if __name__ == "__main__":
    main()
