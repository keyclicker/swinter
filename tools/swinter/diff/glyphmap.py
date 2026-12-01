"""Pair the glyphs of two fonts whose glyph names may differ.

Evidence, strongest first:

1. `cmap`: both fonts map a code point to it.
2. Shaping: both fonts output it at the same place for the same text,
   counted over the whole corpus at the default location.
3. Name: same glyph name, for glyphs no text reaches.

Pairs are taken greedily by evidence, so a glyph pairs with at most one
other. What is left over is reported by the glyph set check.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field

from .font import Font

CMAP_WEIGHT = 1_000_000


@dataclass
class GlyphMap:
    """Font glyph id <-> reference glyph id, and how each pair was found."""

    f2r: dict[int, int] = field(default_factory=dict)
    r2f: dict[int, int] = field(default_factory=dict)
    source: dict[int, str] = field(default_factory=dict)

    def pair(self, f: int, r: int, source: str) -> None:
        """Record one pair."""

        self.f2r[f] = r
        self.r2f[r] = f
        self.source[f] = source


def build_glyph_map(
    font: Font,
    ref: Font,
    aligned: Iterable[tuple[list[int], list[int]]],
) -> GlyphMap:
    """Pair glyphs from cmap, aligned shaping output and names.

    Args:
        font: The font under test.
        ref: The reference.
        aligned: ``(font gids, reference gids)`` per shaped unit whose
            two outputs have the same length and clusters.
    """

    votes: Counter[tuple[int, int]] = Counter()
    sources: dict[tuple[int, int], str] = {}

    for cp, f in font.cmap.items():
        r = ref.cmap.get(cp)
        if r is not None:
            votes[(f, r)] += CMAP_WEIGHT
            sources[(f, r)] = "cmap"

    for fs, rs in aligned:
        for f, r in zip(fs, rs, strict=True):
            votes[(f, r)] += 1
            sources.setdefault((f, r), "shaping")

    gmap = GlyphMap()
    gmap.pair(0, 0, "notdef")
    for (f, r), _ in sorted(votes.items(), key=lambda kv: (-kv[1], kv[0])):
        if f in gmap.f2r or r in gmap.r2f:
            continue
        gmap.pair(f, r, sources[(f, r)])

    for f, name in enumerate(font.glyph_order):
        if f in gmap.f2r:
            continue
        r = ref.gid_of.get(name)
        if r is not None and r not in gmap.r2f:
            gmap.pair(f, r, "name")
    return gmap
