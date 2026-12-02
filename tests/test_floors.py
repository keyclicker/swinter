"""The floors of SW-296, at every weight (D-55, D-64, D-66, D-67).

A pair may not bring two inks closer than 100 units in text, 80 in
Display, in any direction:

- a capital and the dots of the small letter after it: `Yö Tü Тё`
  eased to that, never past 0; the narrow dots of `ї ϊ` under an arm,
  past 0 where it must;
- a quote, or the typewriter apostrophe, and the mark of the letter
  beside it, before or after: the apostrophe of French `île`, a
  closing quote after `í`.

Kerning runs straight from master to master and a distance does not,
so a floor kept at the masters sags between them. Checked on the
sources, at each 100 of `wght` and the optical sizes of the masters,
as the variable font interpolates them: both styles, both families.
"""

from __future__ import annotations

import math
import unicodedata
from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.transformPen import TransformPen

from swinter.geometry import OpsPen, flatten
from swinter.paths import repo_root

SOURCES = repo_root(Path(__file__).parent) / "sources"
ROUND = ".round"

WEIGHTS = range(100, 1000, 100)
FLOOR = {14: 100, 32: 80}
"""Optical size to the floor, in units."""

CAPITALS = {"F": ("udieresis",), "T": ("udieresis",),
            "Y": ("adieresis", "odieresis", "edieresis", "i"),
            "G": ("adieresis", "odieresis", "edieresis", "edotaccent"),
            "V": ("odieresis", "edieresis"),
            "W": ("adieresis", "odieresis", "edieresis"),
            "U-cy": ("iocyrillic", "icyrillic"), "Ge-cy": ("iocyrillic",),
            "Te-cy": ("iocyrillic",)}
"""D-64: a capital to the dotted small letters a language sets after
it. Eased to the floor, never past 0: a pair that does not tuck may
leave less."""

ARMS = (("U-cy", "yi-cy"), ("Upsilon", "iotadieresis"),
        ("Epsilon", "iotadieresis"))
"""D-55: a capital whose arm reaches over the narrow dots after it."""

BEFORE = ("quoteleft", "quotereversed", "quoteright", "quotesingle",
          "quotedbl")
AFTER = ("quoteleft", "quoteright", "quotesingle", "quotedbl")
"""D-67: what stands before, and after, a letter with a mark; a double
quote ends as its single one."""

LETTERS = (range(0x41, 0x180), range(0x218, 0x21C), range(0x384, 0x3CF),
           range(0x400, 0x460), range(0x490, 0x492))
"""Latin to Extended-A and the Romanian commas below, Greek with
tonos, the Cyrillic of the Slavic languages."""


def _marked(code: int) -> bool:
    """True for a letter with a mark above it, and for `i j`."""

    char = chr(code)
    return unicodedata.category(char)[0] == "L" and (
        char in "ij" or any(unicodedata.combining(mark) == 230 for mark
                            in unicodedata.normalize("NFD", char)[1:]))


def _draw_marks(font: ufoLib2.Font, name: str, pen) -> None:
    """What a letter carries: its parts but the first; of a glyph that
    is one part, the marks of that part; of a drawn one, all."""

    glyph = font[name]
    if glyph.contours or not glyph.components:
        glyph.draw(pen)
    elif len(glyph.components) == 1:
        part = glyph.components[0]
        _draw_marks(font, part.baseGlyph,
                    TransformPen(pen, part.transformation))
    else:
        for part in glyph.components[1:]:
            part.draw(pen)


class Master:
    """A master and its kerning, glyph by glyph."""

    def __init__(self, path: str) -> None:
        self.font = ufoLib2.Font.open(path)
        self.sides = [{name: group
                       for group, members in self.font.groups.items()
                       if group.startswith(side) for name in members}
                      for side in ("public.kern1.", "public.kern2.")]

    def kerning(self, left: str, right: str) -> int:
        """The pair of the glyphs first, then of a glyph and a group,
        then of the groups."""

        first, second = self.sides[0].get(left), self.sides[1].get(right)
        for pair in ((left, right), (left, second), (first, right),
                     (first, second)):
            if pair in self.font.kerning:
                return self.font.kerning[pair]
        return 0

    def ops(self, name: str, marks: bool):
        pen = OpsPen(self.font)
        if marks:
            _draw_marks(self.font, name, pen)
        else:
            self.font[name].draw(pen)
        return pen.ops


class Weight:
    """A style at one weight: a master, or ``share`` of the way from
    one master to the next."""

    def __init__(self, masters: tuple[Master, ...], share: float) -> None:
        self.masters, self.share = masters, share
        self._inks: dict[tuple[str, bool], tuple[np.ndarray, tuple]] = {}

    def between(self, values) -> float:
        first, *rest = values
        return first + self.share * (rest[0] - first) if rest else first

    def kerning(self, left: str, right: str) -> float:
        return self.between([m.kerning(left, right) for m in self.masters])

    def ink(self, name: str, marks: bool) -> tuple[np.ndarray, tuple]:
        """The outline as segments, a row `x0, y0, x1, y1` each, and
        its box."""

        if (name, marks) not in self._inks:
            ops = [m.ops(name, marks) for m in self.masters]
            if len(ops) == 2:
                ops = [[(op, tuple((self.between((ax, bx)),
                                    self.between((ay, by)))
                                   for (ax, ay), (bx, by)
                                   in zip(light, heavy, strict=True)))
                        for (op, light), (_, heavy)
                        in zip(*ops, strict=True)]]
            rows = [np.hstack([points, np.roll(points, -1, axis=0)])
                    for points in map(np.array, flatten(ops[0], 0.5))]
            edges = np.vstack(rows) if rows else np.empty((0, 4))
            box = (edges[:, [0, 2]].min(), edges[:, [1, 3]].min(),
                   edges[:, [0, 2]].max(), edges[:, [1, 3]].max()) \
                if rows else None
            self._inks[name, marks] = edges, box
        return self._inks[name, marks]

    def room(self, left: str, right: str, least: float,
             marked: int | None = None) -> float:
        """The least distance from ``left`` to ``right`` set after it,
        with the kerning of this weight; only the marks of the glyph
        ``marked`` count. ``least`` where the boxes are that far apart."""

        (one, a), (other, b) = (self.ink(left, marked == 0),
                                self.ink(right, marked == 1))
        if a is None or b is None:
            return math.inf
        dx = self.between([m.font[left].width for m in self.masters]) \
            + self.kerning(left, right)
        if max(b[0] + dx - a[2], a[0] - b[2] - dx, b[1] - a[3],
               a[1] - b[3]) >= least:
            return least
        other = other + np.array([dx, 0, dx, 0])
        if _cross(one, other):
            return 0.0
        return min(_to_segments(one[:, :2], other),
                   _to_segments(other[:, :2], one))


def _to_segments(points: np.ndarray, edges: np.ndarray) -> float:
    start, along = edges[:, :2], edges[:, 2:] - edges[:, :2]
    length = (along ** 2).sum(axis=1)
    off = points[:, None, :] - start[None]
    t = np.clip((off * along).sum(axis=2) / np.where(length, length, 1), 0, 1)
    return float(np.hypot(*np.moveaxis(off - t[..., None] * along, 2, 0)).min())


def _cross(one: np.ndarray, other: np.ndarray) -> bool:
    def side(edges: np.ndarray, points: np.ndarray) -> np.ndarray:
        along = edges[:, None, 2:] - edges[:, None, :2]
        off = points[None] - edges[:, None, :2]
        return along[..., 0] * off[..., 1] - along[..., 1] * off[..., 0]

    apart = side(one, other[:, :2]) * side(one, other[:, 2:]) < 0
    astride = side(other, one[:, :2]) * side(other, one[:, 2:]) < 0
    return bool((apart & astride.T).any())


@cache
def _line(style: str, size: int) -> list[tuple[int, Weight]]:
    """Each weight of `WEIGHTS` at one optical size of ``style``."""

    doc = DesignSpaceDocument.fromfile(SOURCES / f"Swinter-{style}.designspace")
    axis = next(a for a in doc.axes if a.tag == "wght")
    ends = sorted((s.location[axis.name], Master(s.path)) for s in doc.sources
                  if s.location["Optical Size"] == size)
    line = []
    for weight in WEIGHTS:
        at = axis.map_forward(weight)
        (low, light), (high, heavy) = next(
            pair for pair in pairwise(ends) if pair[1][0] >= at)
        share = (at - low) / (high - low)
        line.append((weight, Weight(
            (heavy if share else light,) if share in (0, 1)
            else (light, heavy), share % 1)))
    return line


LINES = [(style, size) for style in ("Roman", "Italic") for size in FLOOR]


def _families(font: ufoLib2.Font, left: str, right: str) -> set[tuple]:
    def twin(name: str) -> str:
        return name + ROUND if name + ROUND in font else name

    return {(left, right), (twin(left), twin(right))}


@pytest.mark.parametrize(("style", "size"), LINES)
def test_a_capital_keeps_the_floor_from_the_dots_at_every_weight(style, size):
    least = FLOOR[size]
    for weight, at in _line(style, size):
        font = at.masters[0].font
        for left, right in ((cap, letter) for cap, letters
                            in CAPITALS.items() for letter in letters):
            for pair in _families(font, left, right):
                kerning = at.kerning(*pair)
                assert kerning <= 0, (weight, pair)
                assert kerning == 0 or at.room(*pair, least) >= least - 1, \
                    (weight, pair)

        for left, right in ARMS:
            for pair in _families(font, left, right):
                assert at.room(*pair, least) >= least - 1, (weight, pair)


@pytest.mark.parametrize(("style", "size"), LINES)
def test_a_quote_keeps_the_floor_from_a_mark_at_every_weight(style, size):
    """Every letter of `LETTERS` with a mark, and the form `cv01` to
    `cv05` give it, beside every quote, each family by itself."""

    least = FLOOR[size]
    font = _line(style, size)[0][1].masters[0].font
    letters = sorted(
        name for glyph in font for name in (glyph.name, glyph.name + ".1")
        if name in font and any(_marked(code) and any(
            code in block for block in LETTERS) for code in glyph.unicodes))
    assert len(letters) > 170

    close = []
    for weight, at in _line(style, size):
        for letter in letters:
            close += [(weight, *pair) for quote in BEFORE
                      for pair in _families(font, quote, letter)
                      if at.room(*pair, least, 1) < least - 1]
            close += [(weight, *pair) for quote in AFTER
                      for pair in _families(font, letter, quote)
                      if at.room(*pair, least, 0) < least - 1]

    assert close == []
