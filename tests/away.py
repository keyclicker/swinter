"""The glyphs `trimmed.toml` holds, cut on purpose (`swinter.trim`):
a test passes over these, and only these. A glyph a test names that
is missing without its group's record still fails; one restored is
tested again."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path

import pytest

from swinter import trim
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)

RECORD = trim.load(ROOT / trim.RECORD)

AWAY = trim.away(ROOT)
"""Per style, the source glyphs the record holds."""

AWAY_GROUPS = trim.away_groups(ROOT)
"""Per style, the kerning groups the cuts emptied."""

THINNED = trim.thinned(ROOT)
"""Per style, the kerning groups the cuts took members or code points
from: a value measured over their members holds them all."""


def here(path: str | Path, names: Iterable[str]) -> list[str]:
    """``names``, glyphs or kerning groups, less those cut from the
    style of ``path``, a master or designspace."""

    style = trim.style_of(path)
    away = AWAY[style] | AWAY_GROUPS[style]
    return [n for n in names if n not in away]


def _owner(style: str, name: str) -> str:
    """The group of the record that holds ``name``, a glyph or an
    emptied kerning group (by its members before the cut)."""

    members = THINNED[style].get(name, [name])
    return next(g.id for g in RECORD for n in [name, *members]
                if n in g.glyphs.get(style, []))


def asleep(groups: Iterable[str], what: str) -> None:
    """Skip a test that has nothing to test until ``groups`` come back:
    it sleeps, tied to them."""

    pytest.skip(f"asleep until {', '.join(sorted(set(groups)))} comes "
                f"back (trimmed.toml): {what}")


def need(path: str | Path, *names: str) -> None:
    """Skip the test where the style of ``path`` lost one of ``names``
    to a trim: it tests them, and they come back with their group."""

    style = trim.style_of(path)
    gone = [n for n in names if n not in here(path, [n])]
    if gone:
        asleep((_owner(style, n) for n in gone), ", ".join(gone))


CUT = {c: g.id for g in RECORD for c in g.codepoints}
"""The code points the record holds, to their group."""


def need_text(text: str) -> None:
    """Skip the test where a trim cut a character of ``text``."""

    gone = [c for c in text if ord(c) in CUT]
    if gone:
        asleep((CUT[ord(c)] for c in gone),
               " ".join(f"U+{ord(c):04X}" for c in gone))


def kept(chars: str) -> str:
    """``chars`` less the characters the record cut."""

    return "".join(c for c in chars if ord(c) not in CUT)


CUT_FEATURES = frozenset(f for g in RECORD for f in g.features)
"""The switches the record cut with their groups."""


FLOORS = {
    "dot parts": {"Roman": 100, "Italic": 96},
    "round twins": {"Roman": 173, "Italic": 169},
    "letters beside quotes": {"Roman": 740, "Italic": 715},
    "aalt lists": {"Roman": 333, "Italic": 302},
    "reach targets": {"kerning": 38_660, "marks": 13_582},
}
"""What tests count of the glyphs that stay, as the trim left it
(SW-363, measured): the least each may see, so that one seeing less
fails. The record names the glyphs it holds, not what each held, so it
cannot say how many of these went; a group brought back raises them.
Before the trim: 229 and 223, 362 and 354, 1,551 and 1,516, more than
500, more than 30,000 each."""
