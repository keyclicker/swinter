"""The floors of SW-296 and SW-395, at every weight (D-55, D-64,
D-66, D-67, D-76, D-121).

A pair may not bring two inks closer than 100 units in text, 80 in
Display, in any direction:

- a capital and the dots of the small letter after it: `Yö Tü Тё`
  eased to that, never past 0; the narrow dots of `ї ϊ` under an arm,
  past 0 where it must;
- a quote, high, low or straight, and the letter or figure beside
  it, whole glyphs, every one the fonts encode: the apostrophe of
  French `île`, a closing quote after `í`, a low quote before `j`,
  an opening one after `к`, a straight one before `Ư`.

The tail of `Q` keeps 40 units in both sizes from the neighbours its
kerning group pulled into it. Inter's `Q` under `cv08` keeps the group's
pairs.

Kerning runs straight from master to master and a distance does not,
so a floor kept at the masters sags between them. Checked on the
sources, at each 100 of `wght`, at the optical sizes of the masters
and half way between them (`opsz` 23, floor 90), as the variable font
interpolates them: both styles, both families.
"""

from __future__ import annotations

import math
import re
import unicodedata
from functools import cache
from itertools import pairwise
from pathlib import Path

import numpy as np
import pytest
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.pens.transformPen import TransformPen

from away import FLOORS, need
from swinter.geometry import OpsPen, flatten
from swinter.paths import repo_root

SOURCES = repo_root(Path(__file__).parent) / "sources"
ROUND = ".round"

WEIGHTS = range(100, 1000, 100)
FLOOR = {14: 100, 32: 80}
"""Optical size to the floor, in units."""

MIDDLE = 23
"""Half way between the optical sizes: half of each master's, and a
floor half way."""

CAPITALS = {"F": ("udieresis",), "T": ("udieresis",),
            "Tcommaaccent": ("udieresis",),
            "Y": ("adieresis", "odieresis", "edieresis", "i"),
            "G": ("adieresis", "odieresis", "edieresis", "edotaccent"),
            "V": ("odieresis", "edieresis"),
            "W": ("adieresis", "odieresis", "edieresis"),
            "U-cy": ("iocyrillic", "icyrillic"), "Ge-cy": ("iocyrillic",),
            "Te-cy": ("iocyrillic",)}
"""D-64: a capital to the dotted small letters a language sets after
it. Eased to the floor, never past 0: a pair that does not tuck may
leave less. `Ţ` had a pair of its own that passed the floor by
(SW-324)."""

OVERHUNG = ("onefraction",)
"""`⅟`, whose bar is made to pass its advance, over a denominator."""

NUMBERED = re.compile(r"\.\d+$")
"""The number of a form a switch gives a letter: `a.1`, `t.2`."""

ARMS = (("U-cy", "yi-cy"), ("Upsilon", "iotadieresis"),
        ("Epsilon", "iotadieresis"))
"""D-55: a capital whose arm reaches over the narrow dots after it."""

BEFORE = ("quoteleft", "quotereversed", "quoteright", "quotesinglbase",
          "quotedblbase", "quotesingle", "quotedbl")
AFTER = ("quoteleft", "quoteright", "quotesingle", "quotedbl")
"""D-67, D-76: what stands before, and after, a letter; a double quote
ends as its single one. No language sets a letter before a low quote."""

def _letter(codes: list[int]) -> bool:
    """A letter or a figure by one of its code points, a modifier
    letter (the apostrophe U+02BC) or a mark of punctuation by none."""

    kinds = [unicodedata.category(chr(code)) for code in codes]
    return any(kind[0] in "LN" for kind in kinds) \
        and not any(kind == "Lm" or kind[0] == "P" for kind in kinds)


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
    """A style at one place: a master, or ``shares`` of two masters
    along the weight, or of four where the optical size lies between
    theirs too."""

    def __init__(self, masters: tuple[Master, ...],
                 shares: tuple[float, ...]) -> None:
        self.masters, self.shares = masters, shares
        self._inks: dict[tuple[str, bool], tuple[np.ndarray, tuple]] = {}

    def between(self, values) -> float:
        return sum(share * value for share, value
                   in zip(self.shares, values, strict=True))

    def kerning(self, left: str, right: str) -> float:
        return self.between([m.kerning(left, right) for m in self.masters])

    def ink(self, name: str, marks: bool) -> tuple[np.ndarray, tuple]:
        """The outline as segments, a row `x0, y0, x1, y1` each, and
        its box."""

        if (name, marks) not in self._inks:
            ops = [m.ops(name, marks) for m in self.masters]
            if len(ops) > 1:
                ops = [[(steps[0][0], tuple(
                    (self.between([p[0] for p in points]),
                     self.between([p[1] for p in points]))
                    for points in zip(*(args for _, args in steps),
                                      strict=True)))
                    for steps in zip(*ops, strict=True)]]
            rows = [np.hstack([points, np.roll(points, -1, axis=0)])
                    for points in map(np.array, flatten(ops[0], 0.5))]
            edges = np.vstack(rows) if rows else np.empty((0, 4))
            box = (edges[:, [0, 2]].min(), edges[:, [1, 3]].min(),
                   edges[:, [0, 2]].max(), edges[:, [1, 3]].max()) \
                if rows else None
            self._inks[name, marks] = edges, box
        return self._inks[name, marks]

    def room(self, left: str, right: str, least: float,
             marked: int | None = None, kerning: float | None = None
             ) -> float:
        """The least distance from ``left`` to ``right`` set after it,
        with the kerning of this weight, or with ``kerning``; only the
        marks of the glyph ``marked`` count. ``least`` where the boxes
        are that far apart."""

        (one, a), (other, b) = (self.ink(left, marked == 0),
                                self.ink(right, marked == 1))
        if a is None or b is None:
            return math.inf
        dx = self.between([m.font[left].width for m in self.masters]) \
            + (self.kerning(left, right) if kerning is None else kerning)
        if max(b[0] + dx - a[2], a[0] - b[2] - dx, b[1] - a[3],
               a[1] - b[3]) >= least:
            return least
        other = other + np.array([dx, 0, dx, 0])
        if math.isfinite(least):
            # Nothing further from the other's box can be that near
            one = _near(one, (b[0] + dx, b[1], b[2] + dx, b[3]), least)
            other = _near(other, a, least)
            if not len(one) or not len(other):
                return least
        if _cross(one, other):
            return 0.0
        return min(_to_segments(one[:, :2], other),
                   _to_segments(other[:, :2], one))


def _near(edges: np.ndarray, box: tuple, reach: float) -> np.ndarray:
    """The segments that come within ``reach`` of ``box`` on both axes."""

    xs, ys = edges[:, [0, 2]], edges[:, [1, 3]]
    return edges[(xs.max(axis=1) >= box[0] - reach)
                 & (xs.min(axis=1) <= box[2] + reach)
                 & (ys.max(axis=1) >= box[1] - reach)
                 & (ys.min(axis=1) <= box[3] + reach)]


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
    """Each weight of `WEIGHTS` at one optical size of ``style``: a
    size of the masters, or `MIDDLE`."""

    if size == MIDDLE:
        return [(weight, Weight(a.masters + b.masters, tuple(
            share / 2 for share in a.shares + b.shares)))
            for (weight, a), (_, b) in zip(*(_line(style, end)
                                             for end in FLOOR), strict=True)]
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
            (heavy if share else light,), (1,)) if share in (0, 1)
            else Weight((light, heavy), (1 - share, share))))
    return line


def _floor(size: int) -> float:
    return FLOOR.get(size, sum(FLOOR.values()) / 2)


LINES = [(style, size) for style in ("Roman", "Italic")
         for size in (*FLOOR, MIDDLE)]


def _families(font: ufoLib2.Font, left: str, right: str) -> set[tuple]:
    def twin(name: str) -> str:
        return name + ROUND if name + ROUND in font else name

    return {(left, right), (twin(left), twin(right))}


@pytest.mark.parametrize(("style", "size"), LINES)
def test_the_tail_of_q_clears_the_next_glyph(style, size):
    """D-121: the whole groups, including the round twins and the
    separate pair with `Ж` in the group of `X`."""

    font = _line(style, size)[0][1].masters[0].font
    neighbours = {"underscore", "Zhe-cy"}
    for group in ("A", "X", "four.subs"):
        neighbours.update(font.groups["public.kern2." + group])
    neighbours.difference_update(font.lib["public.skipExportGlyphs"])

    for weight, at in _line(style, size):
        for right in sorted(neighbours):
            old = at.kerning("D", right)
            assert at.kerning("Q.1", right) == old, (weight, right)
            assert old <= at.kerning("Q", right) <= 0, (weight, right)
            assert at.room("Q", right, 40) >= 39, (weight, right)


@pytest.mark.parametrize(("style", "size"), LINES)
def test_a_capital_keeps_the_floor_from_the_dots_at_every_weight(style, size):
    least = _floor(size)
    for weight, at in _line(style, size):
        font = at.masters[0].font
        for left, right in ((cap, letter) for cap, letters
                            in CAPITALS.items() for letter in letters):
            for pair in _families(font, left, right):
                kerning = at.kerning(*pair)
                assert kerning <= 0, (weight, pair)
                assert kerning == 0 or at.room(*pair, least) >= least - 1, \
                    (weight, pair)



@pytest.mark.parametrize("arm", ARMS, ids="-".join)
@pytest.mark.parametrize(("style", "size"), LINES)
def test_an_arm_keeps_the_floor_from_the_dots_at_every_weight(style, size,
                                                              arm):
    """D-55: a capital whose arm reaches over the narrow dots after
    it, whole glyphs."""

    need(style, *arm)
    least = _floor(size)
    for weight, at in _line(style, size):
        for pair in _families(at.masters[0].font, *arm):
            assert at.room(*pair, least) >= least - 1, (weight, pair)


@pytest.mark.parametrize(("style", "size"), LINES)
def test_a_quote_keeps_the_floor_from_the_letter_beside_it(style, size):
    """Every letter and figure the fonts encode, modifier letters
    aside, and the forms the switches give it, beside every quote,
    each family by itself: whole glyphs, the mark of a letter with
    it."""

    least = _floor(size)
    font = _line(style, size)[0][1].masters[0].font
    held = {*font.lib["public.skipExportGlyphs"], *OVERHUNG}
    encoded = {glyph.name for glyph in font
               if glyph.name not in held and _letter(glyph.unicodes)}
    letters = sorted(glyph.name for glyph in font
                     if NUMBERED.sub("", glyph.name) in encoded)
    assert len(letters) >= FLOORS["letters beside quotes"][style]
    assert sum(1 for name in letters if any(
        _marked(code)
        for code in font[NUMBERED.sub("", name)].unicodes)) > 170

    close = []
    for weight, at in _line(style, size):
        for letter in letters:
            close += [(weight, *pair) for quote in BEFORE
                      for pair in _families(font, quote, letter)
                      if at.room(*pair, least) < least - 1]
            close += [(weight, *pair) for quote in AFTER
                      for pair in _families(font, letter, quote)
                      if at.room(*pair, least) < least - 1]

    assert close == []
