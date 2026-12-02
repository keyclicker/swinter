"""Pair the glyphs of two fonts whose glyph names may differ.

Evidence, strongest first:

1. `cmap`: both fonts map a code point to it.
2. Name: the same glyph name in both. Two builds of one family name a
   glyph the same while it exists, so the name outranks shaping:
   shaping evidence changes with the very behaviour the diff reports.
   When a font drops an alternate, `aalt` falls back to the next one
   (`quotedblright.ss03` to `.ss08`), and shaping alone would pair the
   fallback with the dropped glyph and report its outline as changed.
3. Shaping: both fonts output it at the same place for the same text,
   counted over the whole corpus at the default location; it pairs
   the glyphs whose names differ, a rename.

A font that made some of the reference's switches its default
(`promotions`) is paired with the reference as the promotion shows it:
cmap and name evidence go ``through`` the promotion (the font's `a` is
the reference's `a.2`), and the shaping evidence is the reference
shaped with the promoted features.

Pairs are taken greedily, by kind of evidence and then by votes, so a
glyph pairs with at most one other. What is left over is reported by
the glyph set check: a glyph only in the reference is one the font
dropped.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from .font import Font

CMAP_WEIGHT = 1_000_000


@dataclass
class GlyphMap:
    """Font glyph id <-> reference glyph id, and how each pair was found.

    ``stand`` holds font glyphs paired one way only, with a reference
    glyph that is paired already (`promotions.stand_ins`): compared
    with it, never reported as unpaired.
    """

    f2r: dict[int, int] = field(default_factory=dict)
    r2f: dict[int, int] = field(default_factory=dict)
    source: dict[int, str] = field(default_factory=dict)
    stand: dict[int, int] = field(default_factory=dict)

    def compared(self) -> list[tuple[int, int]]:
        """Every ``(font, reference)`` pair to compare: the map's, then
        the stand-ins'."""

        return [*sorted(self.f2r.items()), *sorted(self.stand.items())]

    def pair(self, f: int, r: int, source: str) -> None:
        """Record one pair."""

        self.f2r[f] = r
        self.r2f[r] = f
        self.source[f] = source


def build_glyph_map(
    font: Font,
    ref: Font,
    aligned: Iterable[tuple[list[int], list[int]]],
    through: dict[int, int] | None = None,
) -> GlyphMap:
    """Pair glyphs from cmap, names and aligned shaping output.

    Args:
        font: The font under test.
        ref: The reference.
        aligned: ``(font gids, reference gids)`` per shaped unit whose
            two outputs have the same length and clusters.
        through: Reference glyph to the one a promotion shows in its
            place (`promotions.Promotion.through`); cmap and name
            evidence pair with that one.
    """

    through = through or {}

    votes: Counter[tuple[int, int]] = Counter()
    sources: dict[tuple[int, int], str] = {}

    for cp, f in font.cmap.items():
        r = ref.cmap.get(cp)
        if r is not None:
            r = through.get(r, r)
            votes[(f, r)] += CMAP_WEIGHT
            sources[(f, r)] = "cmap"

    for fs, rs in aligned:
        for f, r in zip(fs, rs, strict=True):
            votes[(f, r)] += 1
            sources.setdefault((f, r), "shaping")

    gmap = GlyphMap()
    gmap.pair(0, 0, "notdef")
    ranked = sorted(votes.items(), key=lambda kv: (-kv[1], kv[0]))

    for (f, r), _ in ranked:
        if sources[(f, r)] == "cmap" and _free(gmap, f, r):
            gmap.pair(f, r, "cmap")

    for f, name in enumerate(font.glyph_order):
        r = ref.gid_of.get(name)
        if r is not None:
            r = through.get(r, r)
        if r is not None and _free(gmap, f, r):
            gmap.pair(f, r, "name")

    for (f, r), _ in ranked:
        if _free(gmap, f, r):
            gmap.pair(f, r, "shaping")
    return gmap


def _free(gmap: GlyphMap, f: int, r: int) -> bool:
    """Neither glyph is paired yet."""

    return f not in gmap.f2r and r not in gmap.r2f
