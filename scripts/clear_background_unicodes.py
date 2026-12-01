"""Clear the code points Fontra writes into non-default layers.

    uv run scripts/clear_background_unicodes.py [UFO...]

Fontra 2026.10.2 rewrites every layer of a glyph it saves, and gives
the glyph's `public.background` glif the `<unicode>` of the default
layer. The sources have none there (SW-64). This puts them back in the
repo's form: every glyph outside the default layer loses its code
points; nothing else changes, as a ufoLib2 round trip is byte-identical
(`tests/test_sources.py`). A UFO with nothing to clear is not written.

Stop Fontra first: it keeps its own copy of the glyphs and would not
see the rewrite. Without arguments, it runs on `sources/*.ufo` of the
current folder.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ufoLib2


def clear(path: Path) -> int:
    """Clear the code points of non-default layers in one UFO.

    Returns:
        How many glyphs lost theirs; 0 means the UFO was not written.
    """

    font = ufoLib2.Font.open(path)
    cleared = 0
    for layer in font.layers:
        if layer is font.layers.defaultLayer:
            continue
        for glyph in layer:
            if glyph.unicodes:
                glyph.unicodes = []
                cleared += 1

    if cleared:
        font.save(path, overwrite=True)
    return cleared


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("ufos", type=Path, nargs="*",
                        help="UFOs to clean (default: sources/*.ufo)")
    args = parser.parse_args()

    ufos = args.ufos or sorted(Path("sources").glob("*.ufo"))
    if not ufos:
        raise SystemExit("no UFO given and none in sources/")
    for ufo in ufos:
        print(f"{ufo}: {clear(ufo)} glyphs cleared")


if __name__ == "__main__":
    main()
