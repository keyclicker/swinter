"""What a back tag must bring back, checked against a font that has it.

`--switch-back` pairs what the back tags reach with the reference's
defaults (`promotions`): `period.round` with the reference's `period`,
the same drawing, so every value of it must equal the reference's. A
font may also bring back drawings the reference no longer has (SW-19:
old `ss03`'s round commas, where the reference has Inter's wedges).
Those differ from their partners on purpose, and only a font that has
them can say whether they are set right: the *back reference*
(`94749118`, old `ss03`), given with ``--back-reference``.

Glyphs pair with it by drawing: a font glyph pairs with the back
reference's glyph of the same outline, advance and `GDEF` class at
every compared location, by name first (`quoteright.round` with
`quoteright.ss03`, the stem names it). A glyph whose drawing the back
reference lacks (the square `ǌ`, drawn by rule since) pairs as its
partner in the reference does, by drawing: it takes that glyph's
groups and pairs (D-44). A back glyph drawn otherwise than its partner
in the reference is *redrawn*. Its outline and advance are explained
only where the back reference has its drawing; a positioning value
with it (the `GPOS` gate, `gpos.differing_cells`) only where every
glyph of the cell pairs and the back reference has the same value.
Everything else of a back glyph is compared with the reference, as
any glyph.
"""

from __future__ import annotations

import hashlib
from collections import defaultdict
from collections.abc import Iterable

from .font import Font
from .glyphmap import GlyphMap
from .gpos import Cell, differing_cells
from .locations import NamedLocation


class BackReference:
    """The back reference, paired with the font.

    Attributes:
        font: The font under test.
        back: The back reference.
        pairs: Font glyph id to the back reference's glyph of the same
            drawing, else to that of its partner in the reference.
        redrawn: Names of the font's back glyphs drawn otherwise than
            their partners in the reference.
    """

    def __init__(self, font: Font, back: Font, ref: Font, gmap: GlyphMap,
                 switched: Iterable[int],
                 locations: list[NamedLocation], tolerance: float) -> None:
        self.font, self.back = font, back
        self._locations, self._tolerance = locations, tolerance
        seen = [_drawings(f, locations) for f in (font, back, ref)]
        drawn = _pair(font, back, seen[0], seen[1])
        partner = {**gmap.stand, **gmap.f2r}
        via = _pair(ref, back, seen[2], seen[1])
        self.pairs = {**{f: via[r] for f, r in partner.items() if r in via},
                      **drawn}
        self.redrawn = frozenset(
            font.glyph_order[f] for f in switched
            if f not in partner or seen[0][f] != seen[2][partner[f]])
        self._drawn = frozenset(font.glyph_order[f] for f in drawn)
        self._paired = frozenset(font.glyph_order[f] for f in self.pairs)
        self._off: dict[str, set[Cell]] = {}

    def holds(self, name: str) -> bool:
        """True if the back reference has the drawing of ``name``."""

        return name in self._drawn

    def explains(self, cell: Cell) -> bool:
        """True if ``cell`` holds a redrawn glyph, every glyph of it
        pairs, and the back reference has the same value there."""

        feature, *names = cell
        names = [n for n in names if n is not None]
        if not set(names) & self.redrawn \
                or not all(n in self._paired for n in names):
            return False
        if feature not in self._off:
            self._off[feature] = differing_cells(
                self.font, self.back, sorted(self.pairs.items()),
                self._locations, self._tolerance, feature)
        return cell not in self._off[feature]


def _drawings(font: Font, locations: list[NamedLocation]) -> list[str]:
    """Per glyph id, a digest of its outline, advance and `GDEF` class
    at every location."""

    gdef = font.tt["GDEF"].table if "GDEF" in font.tt else None
    classes = {} if gdef is None or gdef.GlyphClassDef is None \
        else gdef.GlyphClassDef.classDefs
    digests = [hashlib.sha256(str(classes.get(name, 0)).encode())
               for name in font.glyph_order]
    for loc in locations:
        font.set_location(loc.coords)
        for gid, digest in enumerate(digests):
            digest.update(repr((font.advance(gid),
                                font.outline(gid))).encode())
    return [d.hexdigest() for d in digests]


def _pair(font: Font, back: Font, drawn: list[str], back_drawn: list[str]
          ) -> dict[int, int]:
    """Font glyph id to the back reference's glyph of the same drawing:
    of the same name, else of the same stem (`quoteright.round`,
    `quoteright.ss03`), else the first by name."""

    by_drawing: dict[str, list[str]] = defaultdict(list)
    for name, digest in zip(back.glyph_order, back_drawn, strict=True):
        by_drawing[digest].append(name)
    out = {}
    for gid, (name, digest) in enumerate(zip(font.glyph_order, drawn,
                                             strict=True)):
        found = sorted(by_drawing.get(digest, ()))
        if not found:
            continue
        stem = name.split(".")[0]
        best = next((n for n in found if n == name), None) \
            or next((n for n in found if n.split(".")[0] == stem), found[0])
        out[gid] = back.gid_of[best]
    return out
