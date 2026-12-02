"""Features the font rebuilt on purpose: a feature cut, `aalt` relisted.

A change may cut rules from a feature that stays (SW-113: `calt` keeps
only the colon between figures) and rewrite `aalt` from other features
(SW-113: one list per glyph, the switches added). Every text the old
rules touched differs, each difference true, and among them must stand
out what the change does not explain.

The rule, as for removals (`removals`): a record gets a cause only when
the font sets the unit exactly as the *rebuilt font* does, at every
location it differs at. The rebuilt font is the expected font
(`removals.Removals.expected`) with `aalt` rewritten from its own
features, joined in the order given (`alternates.relisted`), shaped with
the cut features off. So:

- ``cut``: a unit that sets no `aalt`, set as the reference sets it with
  the cut features off. Where a rule the font kept fires (`12:30`), the
  rebuilt font, without it, sets the unit otherwise: no cause.
- ``aalt_relisted``: a unit that sets `aalt`, set as the reference's own
  features list its alternates; with ``cut`` too where the cut features
  changed it in the reference.

A unit that turns on a feature the reference lacks (a new `ss03`) gets
no cause: the reference cannot say what it should do.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .alternates import relisted
from .font import Font
from .removals import layout_features


@dataclass(frozen=True, eq=False)
class Rebuilt:
    """What the font rebuilt, and the font that shows it.

    Attributes:
        cut: Features the font keeps fewer rules of: shaped off in
            ``font``.
        aalt: The features `aalt` joins, in order; empty if `aalt` was
            not relisted.
        font: The expected font, `aalt` relisted by ``aalt``.
        ref_tags: The reference's `GSUB` and `GPOS` features.
    """

    cut: frozenset[str]
    aalt: tuple[str, ...]
    font: Font
    ref_tags: frozenset[str]

    @classmethod
    def of(cls, expected: Font, ref: Font, cut: Sequence[str],
           aalt: Sequence[str]) -> Rebuilt | None:
        """The rebuild of ``expected`` (the reference less its removals);
        None if nothing was cut or relisted.

        A cut feature the reference lacks is ignored, as with
        ``--promoted``.

        Raises:
            ValueError: `aalt` relisted in a reference without one.
        """

        tags = frozenset(layout_features(ref))
        cut = frozenset(cut) & tags
        if not cut and not aalt:
            return None
        font = relisted(expected, aalt) if aalt else expected
        return cls(cut, tuple(aalt), font, tags)
