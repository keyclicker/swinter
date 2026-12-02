"""Spacing a promotion changes on purpose, stated glyph by glyph.

A promotion (`promotions`) pairs each new default with the alternate it
took: `a` with `a.2`. Where the change also decides the new letter's
spacing otherwise than the alternate had it (the accented spurred G
kerned as `G`, where Inter's alternates had no kerning at all), the
`GPOS` gate (`gpos`) and the shaping tests differ, and that difference
must be the stated one, not any.

A rule names glyphs, a side and a feature, and a *model*: what each of
the glyphs must equal on that side.

- ``as = "G"``: the font's glyph `G`, as the reference shows it (its
  partner in the glyph map): the accented spurred G kern as `G`.
- ``own = true``: the reference's glyph of the same name, the default
  the promotion replaced: `ä` keeps its pairs with `T`.

Sides: ``right``, the glyph first in a pair (and for single
positioning); ``left``, second; ``both``. A rule is checked by a model
pass of the gate (`gpos.differing_cells`), one per side and feature:
each ruled glyph is compared with its model instead of its partner. A
differing cell is explained only where a rule covers its glyph on that
side and the model pass finds it equal; a record only where every cell
is. Anything else stays open.

    [[rule]]
    name = "accented spurred G kern as G"
    glyphs = ["Gcircumflex", "Gbreve"]
    side = "both"
    as = "G"
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from pathlib import Path

from .back import BackReference
from .font import Font
from .glyphmap import GlyphMap
from .gpos import Cell, differing_cells
from .locations import NamedLocation
from .report import Report

SIDES = ("right", "left")
MARK_FEATURES = ("mark", "mkmk")


class SpacingError(ValueError):
    """A rules file that cannot be read."""


@dataclass(frozen=True)
class Rule:
    """One stated spacing change.

    Attributes:
        name: Names the change in the record's cause.
        glyphs: Glyph names, production names of the built fonts.
        side: ``right``, ``left`` or ``both``.
        feature: The `GPOS` feature, ``kern`` by default.
        model: The font glyph whose values the glyphs take (``as``);
            None for their own old values (``own``).
    """

    name: str
    glyphs: tuple[str, ...]
    side: str
    feature: str = "kern"
    model: str | None = None

    def covers(self, side: str) -> bool:
        return self.side in (side, "both")


def load_rules(path: Path) -> list[Rule]:
    """Read the ``[[rule]]`` tables of ``path``.

    Raises:
        SpacingError: A table lacks a field, names a side that is none,
            or has both or neither of ``as`` and ``own``.
    """

    try:
        tables = tomllib.loads(path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError) as e:
        raise SpacingError(f"{path}: {e}") from e
    rules = []
    for k, t in enumerate(tables.get("rule", []), 1):
        where = f"{path}: rule {k}"
        if not t.get("name") or not t.get("glyphs"):
            raise SpacingError(f"{where}: needs a name and glyphs")
        if t.get("side") not in ("right", "left", "both"):
            raise SpacingError(f"{where}: side is right, left or both")
        if ("as" in t) == bool(t.get("own")):
            raise SpacingError(f"{where}: give either as or own = true")
        rules.append(Rule(t["name"], tuple(t["glyphs"]), t["side"],
                          t.get("feature", "kern"), t.get("as")))
    return rules


class Binding:
    """The rules, checked against one font and reference.

    Attributes:
        rules: The rules.
        differing: Every cell the gate found differing, by the font's
            glyph names.
        back: What the back tags bring back that the reference lacks,
            checked against the back reference (`back`); None without
            one.
    """

    def __init__(self, font: Font, ref: Font, gmap: GlyphMap,
                 rules: Sequence[Rule], locations: list[NamedLocation],
                 tolerance: float, cells: dict[str, set[Cell]],
                 back: BackReference | None = None) -> None:
        self.rules = list(rules)
        self.differing = {c for found in cells.values() for c in found}
        self.back = back
        self._cells = cells
        self._ruled: dict[tuple[str, str, str], str] = {}
        self._off: dict[tuple[str, str], set[Cell]] = {}
        partners = {**gmap.stand, **gmap.f2r}
        for side in SIDES:
            for feature in sorted({r.feature for r in self.rules}):
                pairs = dict(partners)
                for rule in self.rules:
                    if rule.feature != feature or not rule.covers(side):
                        continue
                    for name in rule.glyphs:
                        f = font.gid_of.get(name)
                        model = self._model(font, ref, gmap, rule, name)
                        if f is None or model is None:
                            continue
                        pairs[f] = model
                        self._ruled[(feature, name, side)] = rule.name
                if pairs != partners:
                    self._off[(side, feature)] = differing_cells(
                        font, ref, sorted(pairs.items()), locations,
                        tolerance, feature)

    @staticmethod
    def _model(font: Font, ref: Font, gmap: GlyphMap, rule: Rule,
               name: str) -> int | None:
        if rule.model is None:
            return ref.gid_of.get(name)
        f = font.gid_of.get(rule.model)
        return None if f is None else gmap.f2r.get(f)

    def explains(self, cell: Cell) -> str | None:
        """The rule that explains a differing cell, or None."""

        feature, first, second = cell
        for side, glyph in (("right", first), ("left", second)):
            name = self._ruled.get((feature, glyph, side))
            if name is not None and cell not in self._off.get(
                    (side, feature), ()):
                return name
        return None

    def brought_back(self, cell: Cell) -> list[str]:
        """The redrawn back glyphs of ``cell``, if the back reference
        explains it (`back.BackReference.explains`); else none."""

        if self.back is None or not self.back.explains(cell):
            return []
        return sorted(n for n in cell[1:] if n in self.back.redrawn)

    def causes(self, cells: Iterable[Cell]) -> dict[str, list[str]] | None:
        """What explains the gate's differing cells among ``cells``:
        ``promoted_spacing`` with the rules, ``switched_back`` with the
        redrawn back glyphs; None if a cell is explained by neither."""

        rules: set[str] = set()
        back: set[str] = set()
        for cell in cells:
            if cell not in self.differing:
                continue
            name = self.explains(cell)
            glyphs = [] if name else self.brought_back(cell)
            if not name and not glyphs:
                return None
            rules |= {name} - {None}
            back |= set(glyphs)
        cause = {"promoted_spacing": sorted(rules)} if rules else {}
        if back:
            cause["switched_back"] = sorted(back)
        return cause

    def explain_unit(self, cells: Iterable[Cell]) -> set[str] | None:
        """The rules that explain the gate's differing cells among
        ``cells``, a shaped unit's; None if there is none, or one no
        rule explains: the unit then differs for another reason."""

        found = [c for c in cells if c in self.differing]
        names = {self.explains(c) for c in found}
        return None if not found or None in names else names

    def clear(self, cells: Iterable[Cell],
              redrawn: frozenset[str] = frozenset()) -> bool:
        """True if every one of ``cells`` the gate found differing is
        explained: by a rule, by the back reference, or as a mark on a
        ``redrawn`` composite, whose anchors moved with its parts. None
        differing is clear."""

        return all(self.explains(c) or self.brought_back(c)
                   or (c[0] in MARK_FEATURES and c[1] in redrawn)
                   for c in cells if c in self.differing)

    def bind(self, report: Report) -> None:
        """Give each gate record whose cells are all explained its
        causes (`causes`). A cell of a glyph only the back tags reach
        that the reference draws alike (`period.round`, its `period`)
        is compared as any: only a rule explains it."""

        for diff in report.differences:
            cells = self._cells.get(diff.id)
            if diff.check != "GPOS" or not cells:
                continue
            cause = self.causes(cells)
            if cause:
                diff.detail["cause"] = cause
