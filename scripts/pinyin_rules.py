"""SW-378, for the record: Pinyin back by the rules of today.

    uv run scripts/restore_glyphs.py --group pinyin
    uv run scripts/pinyin_rules.py c1d93586
    uv run scripts/dot_kerning.py --floors

`restore_glyphs.py` gives the Pinyin tone letters `Ǔ ǔ Ǖ ǖ Ǘ ǘ Ǚ ǚ Ǜ
ǜ` back as they were cut at REV. What they are built on follows the
parts by itself: the dieresis, square and round, and the marks over
it. One thing does not (SW-341): the round dieresis is a circle now
(D-89, D-90), taller in Thin, Black and Display Black, and the mark
set over it inside a Pinyin mark (`dieresisacutecomb.lc.round` and
the like) would stand closer to it. It keeps the distance it had at
REV: it rises with the dot, along the lean in the Italic. Run again,
it changes no byte.
"""

from __future__ import annotations

import subprocess
import sys
import tarfile
import tempfile
from io import BytesIO
from pathlib import Path

import ufoLib2
from dot_geometry import slant
from dot_rules import bounds
from fontTools.misc.roundTools import otRound

SOURCES = Path(__file__).resolve().parent.parent / "sources"

ROUND_DOTS = ("dieresiscomb.round",)
"""The round dots a Pinyin mark is built on."""

MARKS = tuple(f"dieresis{mark}comb.lc.round"
              for mark in ("acute", "caron", "grave", "macron"))
"""The round Pinyin marks with a mark over the dot; the capital forms
(`.uc`) are these, raised."""


def then(rev: str, into: Path) -> Path:
    """The sources at ``rev``, unpacked into ``into``."""

    tar = subprocess.run(["git", "-C", str(SOURCES.parent), "archive", rev,
                          "sources"], capture_output=True, check=True).stdout
    with tarfile.open(fileobj=BytesIO(tar)) as archive:
        archive.extractall(into, filter="data")
    return into / "sources"


def rise(font: ufoLib2.Font, old: ufoLib2.Font, name: str) -> float:
    """How much higher the top of the round dot ``name`` stands now."""

    return bounds(font, font[name])[3] - bounds(old, old[name])[3]


def lift(font: ufoLib2.Font, old: ufoLib2.Font) -> int:
    """One master: each mark of `MARKS` gets the parts over its round
    dot where they stood at REV, raised by the dot's rise. Returns how
    many parts moved."""

    lean, moved = slant(font), 0
    for name in MARKS:
        dots = [part for part in old[name].components
                if part.baseGlyph in ROUND_DOTS]
        (dot,) = dots
        up = rise(font, old, dot.baseGlyph)
        for part, was in zip(font[name].components, old[name].components,
                             strict=True):
            if part.baseGlyph in ROUND_DOTS:
                continue

            # From REV's place, so a second run lands on the same one
            xx, xy, yx, yy, dx, dy = was.transformation
            now = (xx, xy, yx, yy, dx + otRound(up * lean), dy + otRound(up))
            if tuple(part.transformation) != now:
                part.transformation = now
                moved += 1
    return moved


def main() -> None:
    if len(sys.argv) != 2:
        sys.exit("usage: pinyin_rules.py REV")
    with tempfile.TemporaryDirectory() as tmp:
        old_sources = then(sys.argv[1], Path(tmp))
        for path in sorted(SOURCES.glob("*.ufo")):
            font = ufoLib2.Font.open(path)
            moved = lift(font, ufoLib2.Font.open(old_sources / path.name))
            if moved:
                font.save()
            print(f"{path.name:30} {moved} parts raised")


if __name__ == "__main__":
    main()
