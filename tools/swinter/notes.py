"""Glyph notes: the glyphs a note names.

A note names a glyph as `/name` at a line start or after a space or
`(`. URLs, `HTML/XML`, `x=120/y=86` and bare names (`acute`) are no
names; a sentence may end on one ("Match /dblgravecmb.").
"""

from __future__ import annotations

import re

NOTE_REF = re.compile(r"(?<![^\s(])/([A-Za-z_][\w.\-]*)")
"""`/name` in a note; the name may carry a sentence's full stop."""


def note_refs(note: str | None) -> set[str]:
    """The glyph names ``note`` names, without a trailing full stop."""

    return {ref.rstrip(".") for ref in NOTE_REF.findall(note or "")}
