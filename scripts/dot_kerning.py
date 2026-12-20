"""SW-296, for the record: one spacing and one kerning for the square
and the round family, the second PR of the dot job.

    uv run scripts/dot_kerning.py

Run once, on the sources of `3eb5056b`; it refuses sources whose round
quotes have the square ones' advance already. Both styles, every
master. The numbers, and the open fonts each rule was measured on, are
D-61 to D-66.

    uv run scripts/dot_kerning.py --floors

Any time after, when a dot, a mark, a quote or a letter beside one
has changed: step 4 again, the tucks from their record
(`tucked-pairs.toml`) and the floors from the sources.

1. A round glyph takes its square twin's advance (`same_advances`):
   `ss04` never reflows a line.
2. One set of kerning groups and glyph pairs (`same_groups`,
   `same_pairs`).
3. The square quotes get the pairs that tuck Inter's default quotes
   (`lost_pairs`), each by the difference of the side bearings, so the
   white is the one Inter drew.
4. What tucks keeps its distance (`floor`): those pairs the one
   Inter's own pairs of the square quotes keep in that master; a
   capital, or a quote, 100 units (Display 80) from the dots of the
   small letter after it.
"""

from __future__ import annotations

import math
import re
import sys
import tomllib
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from itertools import pairwise, product
from pathlib import Path

import numpy as np
import ufoLib2
from dot_geometry import FLOORED, SOURCES, group_of, kerning
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.transform import Transform
from fontTools.pens.boundsPen import BoundsPen
from fontTools.pens.transformPen import TransformPen
from ufoLib2.objects import Contour, Glyph

from swinter import trim
from swinter.geometry import OpsPen, flatten

STYLES = ("Roman", "Italic")
TUCKED = SOURCES.parent / "tucked-pairs.toml"
"""The record of the pairs D-63 took from Inter's default quotes."""

AWAY = trim.away(SOURCES.parent)
"""Per style, the glyphs a coverage trim took (`trimmed.toml`): a
pair or floor that names one waits for it."""

AWAY_GROUPS = trim.away_groups(SOURCES.parent)
"""Per style, the kerning groups a trim emptied: a pair of one waits
for it too. A group it only took members from has its tucks taken
again, over the letters left (SW-374)."""

ROUND = ".round"


def twins(font: ufoLib2.Font) -> dict[str, str]:
    """Each glyph that has a round twin, to its twin."""

    return {name.removesuffix(ROUND): name
            for name in font.keys()  # noqa: SIM118, a font yields glyphs
            if name.endswith(ROUND) and name.removesuffix(ROUND) in font}


def ink(font: ufoLib2.Font, name: str) -> tuple[float, float] | None:
    """The left and right edge of ``name``'s ink, parts included."""

    pen = BoundsPen(font)
    font[name].draw(pen)
    return pen.bounds and (pen.bounds[0], pen.bounds[2])


# ---------------------------------------------------------------------------
# 1. One advance

SIDE_BY_SIDE = ("exclamdbl", "uni2047", "uni2048", "uni2049",
                "quotedblleft", "quotedblright")
"""Two parts side by side: the round twin sets them the square one's
step apart, so a double quote keeps the side bearings of the single
one, as in both families before, and `‼` is `!!`."""

DRAWN_PAIRS = {"quotedblreversed": "quotereversed"}
"""The same for a pair drawn as two contours, the Italic's: to the
glyph it is two of."""

LETTERS = ("ldot.1",)
"""A letter keeps its left side; its advance changes on the right."""

ROUNDING = 2
"""An advance this close to the square one is Inter's rounding, mostly
of the Italic: the ink stays where it is."""


def parts_first(font: ufoLib2.Font) -> list[Glyph]:
    """Every glyph, each after the glyphs it is built on."""

    done, order = set(), []

    def visit(glyph: Glyph) -> None:
        if glyph.name in done:
            return
        done.add(glyph.name)
        for part in glyph.components:
            visit(font[part.baseGlyph])
        order.append(glyph)

    for glyph in font:
        visit(glyph)
    return order


def left_edge(contour: Contour) -> float:
    return min(point.x for point in contour.points)


def shift(glyph: Glyph, dx: int) -> None:
    """Move all of ``glyph`` but its advance ``dx`` units right."""

    for contour in glyph.contours:
        for point in contour.points:
            point.x += dx
    for part in glyph.components:
        xx, xy, yx, yy, x, y = part.transformation
        part.transformation = (xx, xy, yx, yy, x + dx, y)
    for anchor in glyph.anchors:
        anchor.x += dx


def same_advances(font: ufoLib2.Font) -> None:
    """Each round glyph takes its square twin's advance. Its ink stays
    as far from the middle of the advance as it was, so both side
    bearings change by the same; `SIDE_BY_SIDE` and `LETTERS` apart. A
    glyph built on one that moved keeps its own ink where it was."""

    square = {twin: name for name, twin in twins(font).items()}
    inks = {name: ink(font, name) for name in square}

    # A glyph whose ink moved as a whole, to the units it moved
    moved: dict[str, int] = {}

    # A glyph whose parts were set anew
    reset: set[str] = set()

    # A glyph of `DRAWN_PAIRS` and its square twin
    drawn: list[tuple[Glyph, Glyph]] = []

    for glyph in parts_first(font):
        name = glyph.name

        # Undo, part by part, what the parts' own moves did here
        follows = False
        for part in glyph.components:
            xx, xy, yx, yy, x, y = part.transformation
            follows |= part.baseGlyph in reset
            x -= xx * moved.get(part.baseGlyph, 0)
            part.transformation = (xx, xy, yx, yy, round(x), y)

        model = font[square[name]] if name in square else None
        if model is None or (model.width == glyph.width and not follows):
            if follows:
                reset.add(name)
            continue

        change = model.width - glyph.width
        glyph.width = model.width
        stem = square[name]

        if stem in SIDE_BY_SIDE and glyph.components:
            for part, its in zip(glyph.components, model.components,
                                 strict=True):
                part.transformation = (*part.transformation[:4],
                                       its.transformation[4],
                                       part.transformation[5])
            reset.add(name)
        elif stem in DRAWN_PAIRS and not glyph.components:
            drawn.append((glyph, model))
            reset.add(name)
        elif stem in LETTERS:
            pass
        elif follows:
            # Built on a glyph set anew: centred as far off as before
            was, now = inks[name], ink(font, name)
            off = (was[0] + was[1] - (glyph.width - change)) / 2
            shift(glyph, round(off - (now[0] + now[1] - glyph.width) / 2))
            reset.add(name)
        elif abs(change) > ROUNDING:
            dx = int(change / 2)
            shift(glyph, dx)
            moved[name] = dx

    # The first quote moves as the single one, the second follows
    for glyph, model in drawn:
        first, second = sorted(glyph.contours, key=left_edge)
        step = (model.components[1].transformation[4]
                - model.components[0].transformation[4])
        shift(glyph, moved[DRAWN_PAIRS[model.name] + ROUND])
        apart = round(step - left_edge(second) + left_edge(first))
        for point in second.points:
            point.x += apart


# ---------------------------------------------------------------------------
# 2. One kerning

KERN1, KERN2 = "public.kern1.", "public.kern2."

QUOTES = {
    KERN1 + "quotedblleft": (KERN1 + "quoteleft.ss08", "quoteleft"),
    KERN1 + "quotedblright": (KERN1 + "quoteright.ss08", "quoteright"),
    KERN2 + "quotedblleft": (KERN2 + "quoteleft.ss08", "quoteleft"),
    KERN2 + "quotedblright": (KERN2 + "quoteright.ss08", "quoteright"),
}
"""A group of the round quotes, from Inter's default quotes, to the
group of the square ones, from its old `ss08`, and the quote both are
measured by."""

NOT_TAKEN = {(KERN1 + "quotedblright", KERN2 + "iotadieresisgreek")}
"""A pair of the round quotes the square ones do not get: it ran the
quote into the dieresis of `ΐ` (SW-41)."""

PRIMES = "tripleprime"
"""What is left of the groups of the round right quotes, and their
name from here on: it kerns as Inter set it."""


def bearings(font: ufoLib2.Font, name: str) -> tuple[float, float]:
    """The side bearings of ``name`` with the lean taken out."""

    lean = math.tan(math.radians(-(font.info.italicAngle or 0)))
    pen = BoundsPen(font)
    font[name].draw(TransformPen(pen, Transform(1, 0, -lean, 1)))
    return pen.bounds[0], font[name].width - pen.bounds[2]


def square(pair: tuple[str, str]) -> tuple[str, str]:
    """A pair of Inter's default quotes by the square quotes' groups."""

    return tuple(QUOTES.get(name, (name,))[0] for name in pair)


def take(font: ufoLib2.Font, pairs: dict[tuple[str, str], int],
         sides: dict[str, float]) -> None:
    """Give the square quotes of one master the ``pairs`` of Inter's
    default quotes: each value less what the square quote's side
    bearing is smaller by than Inter's (``sides``, by kerning group),
    so the white is the one Inter drew, and never past 0."""

    wider = {group: sides[group]
             - bearings(font, quote)[group.startswith(KERN1)]
             for group, (_, quote) in QUOTES.items()}
    for pair, value in pairs.items():
        eased = value + round(sum(wider.get(name, 0) for name in pair))
        font.kerning[square(pair)] = min(eased, 0) if value else 0


def lost_pairs(fonts: list[ufoLib2.Font]) -> list[tuple[str, str]]:
    """The square quotes get each pair that tucks Inter's default
    quotes and not its square ones (`take`). Not taken: a pair that
    pushes apart in some master, and one of a glyph whose group the
    square quotes kern already, where their own value stands. Run on
    the masters of a style, before the advances change. Returns the
    new pairs. `tucked-pairs.toml` is the record of what it found."""

    def kerned(font: ufoLib2.Font, first: str, second: str) -> bool:
        return any(known in font.kerning for known in (
            (first, second), (first, group_of(font, KERN2, second)),
            (group_of(font, KERN1, first), second)))

    master = fonts[0]  # every master has the same pairs
    taken = [pair for pair in master.kerning
             if QUOTES.keys() & set(pair) and pair not in NOT_TAKEN
             and not kerned(master, *square(pair))
             and all(font.kerning[pair] <= 0 for font in fonts)
             and any(font.kerning[pair] for font in fonts)]

    for font in fonts:
        take(font, {pair: font.kerning[pair] for pair in taken},
             {group: bearings(font, quote + ROUND)[group.startswith(KERN1)]
              for group, (_, quote) in QUOTES.items()})
    return [square(pair) for pair in taken]


def record(font: ufoLib2.Font) -> tuple[dict, int]:
    """What `tucked-pairs.toml` holds for the style of ``font``, and
    the place of ``font`` in its lists."""

    style = STYLES[bool(font.info.italicAngle)]
    table = tomllib.loads(TUCKED.read_text(encoding="utf-8"))[style]
    name = Path(font.path).stem.removeprefix("Swinter-")
    return table, table["masters"].index(name)


def retaken(fonts: list[ufoLib2.Font]) -> list[tuple[str, str]]:
    """D-63 again, from the record: the square quotes take the pairs
    of `lost_pairs` by the side bearings they have now. For sources
    whose quotes got another head (D-80). Returns the pairs."""

    for font in fonts:
        table, i = record(font)
        take(font, {(pair["first"], pair["second"]): pair["inter"][i]
                    for pair in _standing(font, table["pairs"])},
             {group: sides[i] for group, sides in table["bearings"].items()})
    return [square((pair["first"], pair["second"]))
            for pair in _standing(fonts[0], table["pairs"])]


def _standing(font: ufoLib2.Font, pairs: list[dict]) -> list[dict]:
    """The pairs of the record that can be taken: none of a glyph a
    trim took or of a group it emptied, and none of a group it left
    no written letter in, with nothing to keep the level for. Those
    wait as they stand."""

    style = STYLES[bool(font.info.italicAngle)]
    away = AWAY[style] | AWAY_GROUPS[style]

    def stands(pair: dict) -> bool:
        names = square((pair["first"], pair["second"]))
        return not set(names) & away and all(
            members(font, name) for name in names)

    return [pair for pair in pairs if stands(pair)]


def same_groups(font: ufoLib2.Font) -> None:
    """Each round glyph joins the kerning groups of its square twin.
    The groups of the round left quotes go, empty; those of the right
    ones keep the triple prime and take its name."""

    for name, twin in twins(font).items():
        for side in (KERN1, KERN2):
            home, own = group_of(font, side, name), group_of(font, side, twin)
            if home == own:
                continue
            if own:
                font.groups[own].remove(twin)
            if home:
                font.groups[home].append(twin)

    renamed = {}
    for group in QUOTES:
        if font.groups[group]:
            assert font.groups[group] == [PRIMES], font.groups[group]
            renamed[group] = group[:len(KERN1)] + PRIMES

    groups = {renamed.get(group, group): members
              for group, members in font.groups.items()
              if members or group not in QUOTES}
    kerning = {tuple(renamed.get(name, name) for name in pair): value
               for pair, value in font.kerning.items()
               if all(name in renamed or name not in QUOTES for name in pair)}
    for old, new in ((font.groups, groups), (font.kerning, kerning)):
        old.clear()
        old.update(new)


def same_pairs(font: ufoLib2.Font) -> None:
    """A pair that names a glyph, not its group, holds for the glyph's
    twin too. The square family's pairs stand: one the round glyph had
    alone goes, as Inter's `T…`, closer than `T.` by 105 units."""

    square = twins(font)
    for pair in [p for p in font.kerning
                 if any(name.removesuffix(ROUND) in square
                        and name.endswith(ROUND) for name in p)]:
        del font.kerning[pair]

    for pair, value in list(font.kerning.items()):
        for both in product(*((name, square[name]) if name in square
                              else (name,) for name in pair)):
            font.kerning[both] = value


# ---------------------------------------------------------------------------
# 3. Floors, at every weight

WEIGHTS = range(100, 1000, 100)
"""Where a floor is kept: at each of these on `wght`, at the optical
sizes of the masters. Kerning runs straight from master to master, a
distance does not, so a floor kept at the masters alone sags between
them."""

FLOOR = {14: 100, 32: 80}
"""D-55's, by optical size: the least distance, in any direction,
from a capital to the dots after it and from a quote to the letter
beside it. Half way between the sizes, `opsz` 23, it is half way too,
90: kept there as well, since a distance does not run straight
between the sizes any more than between the weights (SW-324)."""

CAPITALS = {"F": ("udieresis",), "T": ("udieresis",),
            "Y": ("adieresis", "odieresis", "edieresis", "i"),
            "G": ("adieresis", "odieresis", "edieresis", "edotaccent"),
            "V": ("odieresis", "edieresis"),
            "W": ("adieresis", "odieresis", "edieresis"),
            "U-cy": ("iocyrillic", "icyrillic"), "Ge-cy": ("iocyrillic",),
            "Te-cy": ("iocyrillic",)}
"""A capital to the dotted small letters a language sets after it,
where its pair, made for the plain letter, pulls the two under the
floor: `Yö Tü Völker Göteborg Тё`. Eased to the floor, never past 0."""

KEPT = {(KERN1 + "T", "udieresis"), (KERN1 + "Y", "adieresis")}
"""The pairs of `CAPITALS` Inter kerned by themselves, `Tü Yä` looser
than `Tu Ya` (D-38): eased from where they stand. Any other floor
starts from what the groups give, so a rerun finds its value anew."""

NAMED = {(KERN1 + "quotedblbase", letter)
         for letter in ("Che-cy", "Psi", "afii10044", "tecyrillic")}
"""Inter's own pairs of a low quote and a letter by name, `„Ч „Ψ „Ъ
„т`: they stand as `KEPT` does, tighter or looser than their groups.
So do the pairs of `tucked-pairs.toml` that name a letter (`”д`)."""

OWN = (("A", "quoteright"), ("quoteright", "A"), ("quoteleft", "A"),
       ("o", "quoteright"), ("quoteright", "o"), ("quoteleft", "o"),
       ("quoteright", "s"))
"""Pairs Inter kerned for its square quotes, master by master. The
least distance they leave at a weight is the level the pairs of
`lost_pairs` are eased to there: those are one value at every weight,
drawn for Inter's wedges, and run a letter into the quote from Bold."""

SLIGHT = 20
"""A tuck under this many units is none: 0.14 px at 14 px."""

SLACK = tomllib.loads(TUCKED.read_text(encoding="utf-8"))["slack"]
"""What a tuck may lack of its level and still keep it, the record's:
`tests/test_dots.py` clears a tuck by the same. A floor has no
slack."""

FACES = {KERN1 + "quoteleft.ss08": ("quoteleft", "quotereversed"),
         KERN1 + "quoteright.ss08": ("quoteright",),
         KERN2 + "quoteleft.ss08": ("quoteleft",),
         KERN2 + "quoteright.ss08": ("quoteright",)}
"""A group of quotes to one glyph for each shape its kerned side has:
a double quote ends as its single one."""

STRAIGHT = ("quotesingle", "quotedbl")
"""The typewriter quotes, most typed of all apostrophes. They share a
group with the Greek raised dot, so a floor names them one by one;
both end as the single one."""

BEFORE = (((KERN1 + "quoteleft.ss08",), FACES[KERN1 + "quoteleft.ss08"]),
          ((KERN1 + "quoteright.ss08",), FACES[KERN1 + "quoteright.ss08"]),
          ((KERN1 + "quotedblbase",), ("quotesinglbase",)),
          (STRAIGHT, STRAIGHT[:1]))
AFTER = (((KERN2 + "quoteleft.ss08",), FACES[KERN2 + "quoteleft.ss08"]),
         ((KERN2 + "quoteright.ss08",), FACES[KERN2 + "quoteright.ss08"]),
         (STRAIGHT, STRAIGHT[:1]))
"""What stands before, or after, a letter (D-67, D-76): the names its
pairs with the letter go by, and one glyph for each shape of that
side. An apostrophe before a vowel (French `île`, Italian `è`, the
`ї` of `зʼїзд`), an opening quote, high or low, a closing one of
either kind (`café`, `„má“`). Not a letter before a low quote, which
no language sets."""

WRITTEN = (range(0x20, 0x180), range(0x218, 0x21C), range(0x384, 0x3CF),
           range(0x400, 0x460), range(0x490, 0x492), range(0x2010, 0x2070),
           range(0x20A0, 0x20C0))
"""The characters a level is kept for, and a capital's floor: of a
kerning group, the members most text is set in. Latin to Extended-A
and the Romanian commas below, Greek with tonos, the Cyrillic of the
Slavic languages, punctuation and currency. A group's rare members
(`ơ` of Vietnamese, `ɨ`, `ҏ`, polytonic Greek) would take the tuck
from `o“` and `t“`, and no language sets them before a low-high
closing quote. A quote's floor is kept for every letter
(`letters_of`)."""

REACH = 600
"""How far past what the groups give a quote's floor may push: the
grave of the Greek capital `Ὺ` stands 434 units before its letter's
origin at Black."""

OVERHUNG = ("onefraction",)
"""`⅟`: its bar is drawn 400 units past its advance, over the
denominator set after it. No quote is; it keeps no floor."""

Edges = np.ndarray
"""The segments of an outline, a row `x0, y0, x1, y1` each."""


@dataclass(frozen=True)
class Spaced:
    """Two glyphs side by side.

    Attributes:
        left: The first glyph.
        right: The second.
        least: The distance to keep between them.
        marked: 0 or 1 where only the marks of the left or the right
            one count; None for all of both.
    """

    left: str
    right: str
    least: float
    marked: int | None = None


def draw_marks(font: ufoLib2.Font, glyph: Glyph, pen) -> None:
    """Draw what a letter carries: its parts but the first. Of a glyph
    that is one part, the marks of that part; of a drawn one, all."""

    if glyph.contours or not glyph.components:
        glyph.draw(pen)
    elif len(glyph.components) == 1:
        part = glyph.components[0]
        draw_marks(font, font[part.baseGlyph],
                   TransformPen(pen, part.transformation))
    else:
        for part in glyph.components[1:]:
            part.draw(pen)


class Inks:
    """The glyphs of a style at one place: a master's, or what stands
    between masters, ``shares`` of each: two along the weight, four
    where the optical size lies between the masters' too. Outlines are
    flattened once."""

    def __init__(self, ends: tuple[int, ...], fonts: tuple[ufoLib2.Font, ...],
                 shares: tuple[float, ...], floor: float) -> None:
        self.ends, self.fonts, self.shares, self.floor = ends, fonts, \
            shares, floor
        self._edges: dict[tuple[str, bool], Edges] = {}
        self._boxes: dict[tuple[str, bool], tuple | None] = {}
        self._level: list[float] = []

    def blend(self, values: Sequence[float]) -> float:
        """``values``, one for each master of the style, at this place."""

        return self._between([values[end] for end in self.ends])

    def _between(self, values: Sequence[float]) -> float:
        return sum(share * value for share, value
                   in zip(self.shares, values, strict=True))

    def kerning(self, left: str, right: str) -> float:
        return self._between([kerning(font, left, right)
                              for font in self.fonts])

    def edges(self, name: str, marks: bool = False) -> Edges:
        if (name, marks) not in self._edges:
            drawn = []
            for font in self.fonts:
                pen = OpsPen(font)
                if marks:
                    draw_marks(font, font[name], pen)
                else:
                    font[name].draw(pen)
                drawn.append(pen.ops)

            ops = drawn[0]
            if len(drawn) > 1:
                ops = [(steps[0][0], tuple(
                    (self._between([p[0] for p in points]),
                     self._between([p[1] for p in points]))
                    for points in zip(*(args for _, args in steps),
                                      strict=True)))
                    for steps in zip(*drawn, strict=True)]
            rows = [np.hstack([points, np.roll(points, -1, axis=0)])
                    for points in map(np.array, flatten(ops, 0.5))]
            edges = np.vstack(rows) if rows else np.empty((0, 4))
            self._edges[name, marks] = edges
            self._boxes[name, marks] = (
                edges[:, [0, 2]].min(), edges[:, [1, 3]].min(),
                edges[:, [0, 2]].max(), edges[:, [1, 3]].max()) \
                if rows else None
        return self._edges[name, marks]

    def distance(self, pair: Spaced, kerning: float) -> float:
        """The least distance, any direction, between the two glyphs
        of ``pair`` set with ``kerning``; 0 where they cross. No less
        than ``pair.least`` where the boxes alone are that far apart."""

        one = self.edges(pair.left, pair.marked == 0)
        other = self.edges(pair.right, pair.marked == 1)
        if not len(one) or not len(other):
            return math.inf
        width = self._between([font[pair.left].width for font in self.fonts])
        a = self._boxes[pair.left, pair.marked == 0]
        b = self._boxes[pair.right, pair.marked == 1]
        dx = width + kerning
        if max(b[0] + dx - a[2], a[0] - b[2] - dx, b[1] - a[3],
               a[1] - b[3]) >= pair.least:
            return pair.least
        other = other + [dx, 0] * 2
        if math.isfinite(pair.least):
            # Nothing further from the other's box can be that near
            one = _near(one, (b[0] + dx, b[1], b[2] + dx, b[3]), pair.least)
            other = _near(other, a, pair.least)
            if not len(one) or not len(other):
                return pair.least
        if _cross(one, other):
            return 0.0
        return min(_to_segments(one[:, :2], other),
                   _to_segments(other[:, :2], one))

    def level(self, family: int) -> float:
        """The least distance the pairs of `OWN` leave here, in the
        square family (0) or the round one (1)."""

        if not self._level:
            font = self.fonts[0]
            for each in zip(*(families(font, *pair) for pair in OWN),
                            strict=True):
                self._level.append(min(
                    self.distance(Spaced(*pair, math.inf),
                                  self.kerning(*pair)) for pair in each))
        return self._level[family]


def _near(edges: Edges, box: tuple, reach: float) -> Edges:
    """The segments of ``edges`` that come within ``reach`` of ``box``
    on both axes."""

    xs, ys = edges[:, [0, 2]], edges[:, [1, 3]]
    return edges[(xs.max(axis=1) >= box[0] - reach)
                 & (xs.min(axis=1) <= box[2] + reach)
                 & (ys.max(axis=1) >= box[1] - reach)
                 & (ys.min(axis=1) <= box[3] + reach)]


def _to_segments(points: np.ndarray, edges: Edges) -> float:
    """The least distance from any of ``points`` to any of ``edges``."""

    start, along = edges[:, :2], edges[:, 2:] - edges[:, :2]
    length = (along ** 2).sum(axis=1)
    off = points[:, None, :] - start[None]
    t = np.clip((off * along).sum(axis=2) / np.where(length, length, 1), 0, 1)
    return float(np.hypot(*np.moveaxis(off - t[..., None] * along, 2, 0)).min())


def _cross(one: Edges, other: Edges) -> bool:
    """True if a segment of ``one`` crosses a segment of ``other``."""

    def side(edges: Edges, points: np.ndarray) -> np.ndarray:
        along = edges[:, None, 2:] - edges[:, None, :2]
        off = points[None] - edges[:, None, :2]
        return along[..., 0] * off[..., 1] - along[..., 1] * off[..., 0]

    apart = side(one, other[:, :2]) * side(one, other[:, 2:]) < 0
    astride = side(other, one[:, :2]) * side(other, one[:, 2:]) < 0
    return bool((apart & astride.T).any())


def lift(inks: Inks, pairs: list[Spaced], value: float, room: float) -> int:
    """The least whole kerning to add to ``value``, at most ``room``,
    that sets each of ``pairs`` its distance apart."""

    def clear(pair: Spaced, kerning: float) -> bool:
        return inks.distance(pair, kerning) >= pair.least

    tight = [pair for pair in pairs if not clear(pair, value)]
    if not tight or room <= 0:
        return 0

    low, high = 0, math.ceil(room)
    while high - low > 1:
        middle = (low + high) // 2
        if all(clear(pair, value + middle) for pair in tight):
            high = middle
        else:
            low = middle
    return high


def settle(line: list[Inks], pairs: Callable[[Inks], list[Spaced]],
           values: list[int], limits: list[int]) -> list[int]:
    """Kerning for the masters of ``line``, from ``values`` up and at
    most ``limits``, that keeps ``pairs`` at every weight of the line:
    the masters first, then what a weight between two of them still
    lacks, added to both."""

    values = list(values)
    for inks in line:
        if len(inks.ends) == 1:
            (end,) = inks.ends
            values[end] += lift(inks, pairs(inks), values[end],
                                limits[end] - values[end])

    lifted = True
    while lifted:
        lifted = False
        for inks in line:
            if len(inks.ends) > 1:
                here = inks.blend(values)
                more = lift(inks, pairs(inks), here,
                            inks.blend(limits) - here)
                for end in inks.ends if more else ():
                    values[end] = min(values[end] + more, limits[end])
                lifted |= bool(more)
    return values


def families(font: ufoLib2.Font, left: str, right: str
             ) -> list[tuple[str, str]]:
    """The pair as each family sets it: the square glyphs, then the
    round twins of those that have one, if any has."""

    def twin(name: str) -> str:
        return name + ROUND if name + ROUND in font else name

    return list(dict.fromkeys([(left, right), (twin(left), twin(right))]))


def members(font: ufoLib2.Font, name: str) -> tuple[str, ...]:
    """The glyphs a kerning pair's side ``name`` stands for, as far as
    the level goes: of a group of quotes one of each shape, of another
    group the glyphs of `WRITTEN`, or the glyph itself."""

    if name in FACES:
        return FACES[name]
    if name not in font.groups:
        return (name,)
    return tuple(glyph for glyph in font.groups[name]
                 if any(code in block for code in font[glyph].unicodes
                        for block in WRITTEN))


def _letter(codes: list[int]) -> bool:
    """True for a glyph that is a letter or a figure by one of its
    code points and a modifier letter or a mark of punctuation by
    none."""

    kinds = [unicodedata.category(chr(code)) for code in codes]
    return any(kind[0] in "LN" for kind in kinds) \
        and not any(kind == "Lm" or kind[0] == "P" for kind in kinds)


NUMBERED = re.compile(r"\.\d+$")
"""The number of a form a switch gives a letter: `a.1`, `t.2`."""


def letters_of(font: ufoLib2.Font) -> list[str]:
    """Every letter and figure the fonts encode, and the forms the
    switches give each: what a quote stands beside. All of them, not
    those of `WRITTEN` alone: the straight quote, 99 units narrower a
    side at Display Regular (D-75), reached `Ư ǐ ɗ ῒ` too. Not the
    modifier letters (the caron U+02C7, and the apostrophe U+02BC, a
    quote itself): signs, and their pairs would bring `kern` to
    scripts that have none."""

    held = {*font.lib["public.skipExportGlyphs"], *OVERHUNG}
    letters = {glyph.name for glyph in font
               if glyph.name not in held and _letter(glyph.unicodes)}
    return sorted(glyph.name for glyph in font
                  if NUMBERED.sub("", glyph.name) in letters)


def lines_of(style: str) -> tuple[list[ufoLib2.Font], list[list[Inks]]]:
    """The masters of ``style`` and, for each optical size, its masters
    by weight and the `Inks` at every weight of `WEIGHTS`; then a
    line half way between the sizes (`MIDDLE`), where the variable
    font has half of each."""

    doc = DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{style}.designspace")
    weight = next(axis for axis in doc.axes if axis.tag == "wght")
    fonts = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    lines = []
    for size, floor in FLOOR.items():
        ends = sorted((s.location[weight.name], i)
                      for i, s in enumerate(doc.sources)
                      if s.location["Optical Size"] == size)
        line = []
        for at in map(weight.map_forward, WEIGHTS):
            (low, i), (high, j) = next(
                pair for pair in pairwise(ends) if pair[1][0] >= at)
            share = (at - low) / (high - low)
            if share in (0, 1):
                line.append(Inks((j if share else i,),
                                 (fonts[j if share else i],), (1,), floor))
            else:
                line.append(Inks((i, j), (fonts[i], fonts[j]),
                                 (1 - share, share), floor))
        lines.append(line)

    small, large = lines
    lines.append([
        Inks(a.ends + b.ends, a.fonts + b.fonts,
             tuple(share / 2 for share in a.shares + b.shares),
             (a.floor + b.floor) / 2)
        for a, b in zip(small, large, strict=True)])
    return fonts, lines


def under(font: ufoLib2.Font, left: str, right: str,
          own: list[tuple[str, str]], kept: set[tuple[str, str]]) -> int:
    """What ``left`` and ``right`` kern by without the pairs ``own``,
    a floor's from an earlier run. One of ``kept`` is no floor's: it
    stands, and the floor starts from it."""

    held = {pair: font.kerning.pop(pair) for pair in own
            if pair in font.kerning and tuple(
                name.removesuffix(ROUND) for name in pair) not in kept}
    value = kerning(font, left, right)
    font.kerning.update(held)
    return value


def tucks(fonts: list[ufoLib2.Font], lines: list[list[Inks]],
          tucked: list[tuple[str, str]]) -> None:
    """Ease each pair of ``tucked``, the square quotes' new ones, to
    the level of `OWN`, less `SLACK`, in each family at the masters,
    for every glyph of `WRITTEN` it stands for, never past 0, one
    value for both families. One left with less than `SLIGHT` in every
    master goes."""

    font = fonts[0]  # every master has the same glyphs, groups and pairs

    def level(first: str, second: str) -> Callable[[Inks], list[Spaced]]:
        return lambda inks: [
            Spaced(*pair, inks.level(family) - SLACK)
            for left in members(font, first)
            for right in members(font, second)
            for family, pair in enumerate(families(font, left, right))]

    for first, second in tucked:
        if ROUND in first + second:
            continue  # set with the pair of its square twin
        values = [master.kerning[(first, second)] for master in fonts]
        for line in lines:
            values = settle([inks for inks in line if len(inks.ends) == 1],
                            level(first, second), values, [0] * len(fonts))
        for master, value in zip(fonts, values, strict=True):
            for pair in families(font, first, second):
                master.kerning[pair] = value

    # A pair eased to next to nothing in every master is no pair
    for pair in tucked:
        if all(master.kerning[pair] > -SLIGHT for master in fonts):
            for master in fonts:
                del master.kerning[pair]


def floors(fonts: list[ufoLib2.Font], lines: list[list[Inks]],
           first: bool = False) -> None:
    """Ease what comes too close, at every weight, one value for both
    families:

    - a capital before a dotted small letter (`CAPITALS`) to `FLOOR`,
      never past 0, and before the narrow dots its arm reaches over
      (`FLOORED`, D-55), past 0 where it must;
    - a quote beside a letter or a figure (`BEFORE`, `AFTER`) to
      `FLOOR` from the whole glyph, its mark included, past 0 where
      it must.

    A floor's pair is written where a master needs it or it exists.
    On the ``first`` run, what Inter kerned by itself is `KEPT`."""

    font = fonts[0]  # every master has the same glyphs, groups and pairs
    kept = KEPT | NAMED | {square((pair["first"], pair["second"]))
                           for pair in record(font)[0]["pairs"]}

    def both(left: str, right: str, marked: int | None = None
             ) -> list[Spaced]:
        return [Spaced(*pair, 0, marked)
                for pair in families(font, left, right)]

    def write(names: list[tuple[str, str]], values: list[int]) -> None:
        for master, value in zip(fonts, values, strict=True):
            for pair in names:
                master.kerning[pair] = value

    def ease(names: list[tuple[str, str]], spaced: list[Spaced],
             past: int) -> None:
        """Set the pairs ``names`` so that ``spaced`` keep the floor:
        from what the glyphs kern by without them, or from one of
        them that is kept, at most to 0, or ``past`` units further."""

        start = [under(master, spaced[0].left, spaced[0].right, names, kept)
                 for master in fonts]
        values = start
        for line in lines:
            values = settle(
                line, lambda inks: [replace(pair, least=inks.floor)
                                    for pair in spaced],
                values, [value + past if past else max(value, 0)
                         for value in start])
        if values != start or any(pair in font.kerning for pair in names):
            write(names, values)

    # A capital and the dots after it
    capitals: dict[tuple[str, str], tuple[list[Spaced], int]] = {}
    for past, pairs in ((0, [(left, right) for left, letters
                             in CAPITALS.items() for right in letters]),
                        (400, FLOORED)):
        for left, right in pairs:
            if {left, right} & AWAY[STYLES[bool(font.info.italicAngle)]]:
                continue  # comes back with its trimmed group
            group = group_of(font, KERN1, left)
            capitals.setdefault((group, right), ([], past))[0].extend(
                both(left, right))
            # A capital with a pair of its own for the letter's group
            # (`Ţ` before `u`) passes the group's floor by: its own
            for member in members(font, group):
                if (member, group_of(font, KERN2, right)) in font.kerning:
                    capitals.setdefault((member, right), ([], past))[0] \
                        .extend(both(member, right))
    if first:
        assert {key for key, (_, past) in capitals.items()
                if key in font.kerning and not past} == KEPT
    for key, (spaced, past) in capitals.items():
        ease(families(font, *key), spaced, past)

    # A quote and the letter beside it, whole glyphs
    for letter in letters_of(font):
        for names, faces in BEFORE:
            ease([pair for name in names
                  for pair in families(font, name, letter)],
                 [pair for face in faces for pair in both(face, letter)],
                 REACH)
        for names, faces in AFTER:
            ease([pair for name in names
                  for pair in families(font, letter, name)],
                 [pair for face in faces for pair in both(letter, face)],
                 REACH)


# ---------------------------------------------------------------------------
def main() -> None:
    again = sys.argv[1:] == ["--floors"]
    regular = ufoLib2.Font.open(SOURCES / "Swinter-Regular.ufo")
    done = regular["quoteright.round"].width == regular["quoteright"].width
    if done != again:
        sys.exit("the round quotes have the square advance: run it on "
                 "3eb5056b, or with --floors" if done else
                 "--floors is for sources this script has run on")

    for style in STYLES:
        fonts, lines = lines_of(style)
        tucked = retaken(fonts) if again else lost_pairs(fonts)
        for font in () if again else fonts:
            same_pairs(font)
            same_groups(font)
            same_advances(font)
        tucks(fonts, lines, tucked)
        floors(fonts, lines, first=not again)
        for font in fonts:
            font.save(overwrite=True)
            print(Path(font.path).name)


if __name__ == "__main__":
    main()
