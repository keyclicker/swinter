"""SW-363, for the record: the counts the trim states, recomputed.

    uv run scripts/trim_counts.py BEFORE [AFTER]

BEFORE and AFTER are `build/fonts` folders (`swinter build --static`
first): the build of the revision the groups were cut at, and this
one (default `build/fonts`). It prints, per style:

- characters and glyphs of the variable fonts, before and after, and
  what went: code points as the record lists them, less those no font
  of the style mapped (`unmapped`), make what the fonts lost;
- glyphs of the sources drawn (a contour of their own) and exported;
- WOFF2 sizes;
- per group: characters, the private-use ones apart, and Roman and
  Italic glyphs, as `trimmed.toml` holds them; a part two groups share
  counts in each, so the glyphs sum to more than went.
"""

from __future__ import annotations

import sys
import unicodedata
from pathlib import Path

import ufoLib2
from fontTools.ttLib import TTFont

from swinter import trim

FONTS = {"Roman": "SwinterVariable", "Italic": "SwinterVariable-Italic"}
MASTER = {"Roman": "Swinter-Regular.ufo", "Italic": "Swinter-Italic.ufo"}


def private(code: int) -> bool:
    return unicodedata.category(chr(code)) == "Co"


def drawn(master: Path) -> int:
    """Exported glyphs of a master with a contour of their own."""

    font = ufoLib2.Font.open(master)
    skipped = set(font.lib.get(trim.SKIP_LIB, []))
    return sum(1 for g in font if g.contours and g.name not in skipped)


def main() -> None:
    before = Path(sys.argv[1])
    after = Path(sys.argv[2]) if len(sys.argv) > 2 else Path("build/fonts")
    groups = trim.load(Path(trim.RECORD))
    listed = {c for g in groups for c in g.codepoints}

    for style, name in FONTS.items():
        old = TTFont(before / "var" / f"{name}.ttf")
        new = TTFont(after / "var" / f"{name}.ttf")
        cmap_old, cmap_new = old.getBestCmap(), new.getBestCmap()
        unmapped = {c for g in groups for c in g.unmapped.get(style, [])}
        went = set(cmap_old) - set(cmap_new)

        print(f"{style}:")
        print(f"  characters {len(cmap_old):,} to {len(cmap_new):,}, "
              f"{len(went):,} went ({sum(map(private, went))} private "
              f"use); the record lists {len(listed):,}, "
              f"{len(unmapped)} of them never mapped here")
        assert went == listed - unmapped, "the record and the fonts differ"
        print(f"  glyphs {len(old.getGlyphOrder()):,} to "
              f"{len(new.getGlyphOrder()):,}")
        print(f"  drawn source glyphs, exported: "
              f"{drawn(Path('sources') / MASTER[style]):,}")
        sizes = [(p / "var" / f"{name}.woff2").stat().st_size
                 for p in (before, after)]
        print(f"  WOFF2 {sizes[0]:,} to {sizes[1]:,} bytes")

    print("\nper group: characters (private use), Roman, Italic glyphs")
    for g in groups:
        pua = sum(map(private, g.codepoints))
        print(f"  {g.id:<10} {len(g.codepoints):>4} ({pua:>3}) "
              f"{len(g.glyphs['Roman']):>4} {len(g.glyphs['Italic']):>4}")
    print(f"  {'all':<10} {len(listed):>4} "
          f"({sum(map(private, listed)):>3}) "
          f"{len({n for g in groups for n in g.glyphs['Roman']}):>4} "
          f"{len({n for g in groups for n in g.glyphs['Italic']}):>4}"
          "  (each glyph once)")


if __name__ == "__main__":
    main()
