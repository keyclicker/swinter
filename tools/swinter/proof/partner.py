"""Find the next character that makes a kerning difference visible.

``swinter diff`` reports that a letter with a mark kerns differently
with "the next base", but not with which one. A sample needs one: this
module shapes the text followed by each candidate in both fonts and
returns the candidate whose distance changes most.
"""

from __future__ import annotations

import string
import unicodedata
from pathlib import Path

import uharfbuzz as hb

Location = dict[str, float]

LATIN = string.ascii_lowercase + string.ascii_uppercase
NEUTRAL = string.digits + ".,:;!?-()'\"/"
"""Candidates that join any script run: digits and punctuation."""

ALPHABETS = {
    "CYRILLIC": (*range(0x0430, 0x0450), *range(0x0410, 0x0430),
                 *range(0x0450, 0x0460), *range(0x0400, 0x0410)),
    "GREEK": (*range(0x03B1, 0x03CA), *range(0x0391, 0x03AA)),
}
"""Letters by the script of the text, common ones first. A candidate of
another script would start a new script run, and browsers do not kern
across runs."""


def to_bcp47(tag: str) -> str | None:
    """Return the BCP 47 language of an OpenType language tag."""

    return hb.ot_tag_to_language(tag.ljust(4)) or None


class PartnerFinder:
    """Finds kerning partners by shaping with both fonts.

    Args:
        before: The "before" font file.
        after: The "after" font file.
        cmap: Code points both fonts map; candidates come from it.
    """

    def __init__(self, before: Path, after: Path, cmap: set[int]) -> None:
        self.fonts = [hb.Font(hb.Face(path.read_bytes()))
                      for path in (before, after)]
        self.cmap = cmap
        self._location: Location | None = None

    def __call__(self, codepoints: list[int], features: dict[str, int],
                 location: Location) -> int | None:
        """Return the best next character after ``codepoints``.

        None if no candidate changes the distance by a unit or more.
        """

        if location != self._location:
            for font in self.fonts:
                font.set_variations(location)
            self._location = dict(location)

        candidates = self._candidates(codepoints)
        if not candidates:
            return None

        # One buffer: the text before every candidate. A pair kerns by
        # the advance of its first glyph, so each text's width tells.
        unit = len(codepoints) + 1
        buffer_text = [cp for c in candidates for cp in (*codepoints, c)]
        widths = [self._widths(font, buffer_text, features, unit)
                  for font in self.fonts]

        deltas = [abs(b - a) for b, a in zip(*widths, strict=True)]
        best = max(range(len(candidates)), key=deltas.__getitem__)
        return candidates[best] if deltas[best] >= 1 else None

    def _candidates(self, codepoints: list[int]) -> list[int]:
        """Return the candidates for a text, likeliest first."""

        script = next(
            (s for cp in codepoints for s in ALPHABETS
             if unicodedata.name(chr(cp), "").startswith(s)), None,
        )
        if script:
            order = (*ALPHABETS[script], *map(ord, NEUTRAL))
        elif any(unicodedata.name(chr(cp), "").startswith("LATIN")
                 for cp in codepoints):
            order = map(ord, LATIN + NEUTRAL)
        else:
            # No script of its own, e.g. private use: a browser starts
            # a new run at the next letter, so only neutral ones count.
            order = map(ord, NEUTRAL)
        return [cp for cp in order if cp in self.cmap]

    @staticmethod
    def _widths(font: hb.Font, text: list[int], features: dict[str, int],
                unit: int) -> list[int]:
        """Return the advance of each ``unit`` code points of ``text``,
        without the last one's: the candidate's own kerning."""

        buf = hb.Buffer()
        buf.add_codepoints(text)
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        buf.guess_segment_properties()
        hb.shape(font, buf, features)

        widths = [0] * (len(text) // unit)
        for info, pos in zip(buf.glyph_infos, buf.glyph_positions,
                             strict=True):
            index, offset = divmod(info.cluster, unit)
            if offset < unit - 1:
                widths[index] += pos.x_advance
        return widths
