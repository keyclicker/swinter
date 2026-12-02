"""SW-296, for the record: one spacing and one kerning for the square
and the round family, the second PR of the dot job.

    uv run scripts/dot_kerning.py

Run once, on the sources of `3eb5056b`; it refuses sources whose round
quotes have the square ones' advance already. Both styles, every
master. The numbers, and the open fonts each rule was measured on, are
D-61 to D-66.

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
import sys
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

from swinter.geometry import OpsPen, flatten

STYLES = ("Roman", "Italic")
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


def lost_pairs(fonts: list[ufoLib2.Font]) -> list[tuple[str, str]]:
    """The square quotes get each pair that tucks Inter's default
    quotes and not its square ones: the value less what the square
    quote's side bearing is smaller by, so the white is the one Inter
    drew, and never past 0. Not taken: a pair that pushes apart in
    some master, and one of a glyph whose group the square quotes
    kern already, where their own value stands. Run on the masters of
    a style, before the advances change. Returns the new pairs."""

    def square(pair: tuple[str, str]) -> tuple[str, str]:
        return tuple(QUOTES.get(name, (name,))[0] for name in pair)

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
        wider = {}
        for group, (_, quote) in QUOTES.items():
            side = group.startswith(KERN1)
            wider[group] = (bearings(font, quote + ROUND)[side]
                            - bearings(font, quote)[side])
        for pair in taken:
            value = font.kerning[pair]
            eased = value + round(sum(wider.get(name, 0) for name in pair))
            font.kerning[square(pair)] = min(eased, 0) if value else 0
    return [square(pair) for pair in taken]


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
from a capital or a quote to the mark or dot of the letter beside it."""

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

OWN = (("A", "quoteright"), ("quoteright", "A"), ("quoteleft", "A"),
       ("o", "quoteright"), ("quoteright", "o"), ("quoteleft", "o"),
       ("quoteright", "s"))
"""Pairs Inter kerned for its square quotes, master by master. The
least distance they leave at a weight is the level the pairs of
`lost_pairs` are eased to there: those are one value at every weight,
drawn for Inter's wedges, and run a letter into the quote from Bold."""

SLIGHT = 20
"""A tuck under this many units is none: 0.14 px at 14 px."""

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
          (STRAIGHT, STRAIGHT[:1]))
AFTER = (((KERN2 + "quoteleft.ss08",), FACES[KERN2 + "quoteleft.ss08"]),
         ((KERN2 + "quoteright.ss08",), FACES[KERN2 + "quoteright.ss08"]),
         (STRAIGHT, STRAIGHT[:1]))
"""What stands before, or after, a letter with a mark (D-67): the
names its pairs with the letter go by, and one glyph for each shape
of that side. An apostrophe before a vowel (French `île`, Italian
`è`, the `ї` of `зʼїзд`), an opening quote, a closing one of either
kind (`café`, `„má“`)."""

WRITTEN = (range(0x20, 0x180), range(0x218, 0x21C), range(0x384, 0x3CF),
           range(0x400, 0x460), range(0x490, 0x492), range(0x2010, 0x2070),
           range(0x20A0, 0x20C0))
"""The characters a floor or a level is kept for where the rule names
no glyph: Latin to Extended-A and the Romanian commas below, Greek
with tonos, the Cyrillic of the Slavic languages, punctuation and
currency. A group's rare members (`ơ` of Vietnamese, `ɨ`, `ҏ`,
polytonic Greek) would take the tuck from `o“` and `t“`, and no
language sets them before a low-high closing quote."""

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
    """The glyphs of a style at one weight: a master's, or what stands
    between two masters, ``share`` of the way to the heavier one.
    Outlines are flattened once."""

    def __init__(self, ends: tuple[int, ...], fonts: tuple[ufoLib2.Font, ...],
                 share: float, floor: int) -> None:
        self.ends, self.fonts, self.share, self.floor = ends, fonts, share, \
            floor
        self._edges: dict[tuple[str, bool], Edges] = {}
        self._level: list[float] = []

    def blend(self, values: Sequence[float]) -> float:
        """``values``, one for each master of the line, at this weight."""

        first, *rest = (values[end] for end in self.ends)
        return first + self.share * (rest[0] - first) if rest else first

    def _between(self, values: Sequence[float]) -> float:
        first, *rest = values
        return first + self.share * (rest[0] - first) if rest else first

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
            if len(drawn) == 2:
                ops = [(op, tuple((self._between((ax, bx)),
                                   self._between((ay, by)))
                                  for (ax, ay), (bx, by)
                                  in zip(light, heavy, strict=True)))
                       for (op, light), (_, heavy) in zip(*drawn, strict=True)]
            rows = [np.hstack([points, np.roll(points, -1, axis=0)])
                    for points in map(np.array, flatten(ops, 0.5))]
            self._edges[name, marks] = np.vstack(rows) if rows \
                else np.empty((0, 4))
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
        other = other + [width + kerning, 0] * 2
        apart = max(axis.min() - past.max()
                    for a, b in ((one, other), (other, one))
                    for axis, past in ((b[:, [0, 2]], a[:, [0, 2]]),
                                       (b[:, [1, 3]], a[:, [1, 3]])))
        if apart >= pair.least:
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
            if len(inks.ends) == 2:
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


def marked_letters(font: ufoLib2.Font) -> list[str]:
    """The letters of `WRITTEN` with a mark above them, `i j` with
    their dot, and the form `cv01` to `cv05` give each: what a quote
    can run into."""

    def marked(code: int) -> bool:
        char = chr(code)
        return unicodedata.category(char)[0] == "L" and (
            char in "ij" or any(unicodedata.combining(mark) == 230 for mark
                                in unicodedata.normalize("NFD", char)[1:]))

    letters = [glyph.name for glyph in font
               if any(marked(code) and any(code in block for block in WRITTEN)
                      for code in glyph.unicodes)]
    return sorted(name for letter in letters
                  for name in (letter, letter + ".1") if name in font)


def lines_of(style: str) -> tuple[list[ufoLib2.Font], list[list[Inks]]]:
    """The masters of ``style`` and, for each optical size, its masters
    by weight and the `Inks` at every weight of `WEIGHTS`."""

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
                                 (fonts[j if share else i],), 0, floor))
            else:
                line.append(Inks((i, j), (fonts[i], fonts[j]), share, floor))
        lines.append(line)
    return fonts, lines


def under(font: ufoLib2.Font, left: str, right: str,
          own: list[tuple[str, str]]) -> int:
    """What ``left`` and ``right`` kern by without the pairs ``own``,
    a floor's from an earlier run."""

    held = {pair: font.kerning.pop(pair) for pair in own
            if pair in font.kerning and pair not in KEPT}
    value = kerning(font, left, right)
    font.kerning.update(held)
    return value


def floors(fonts: list[ufoLib2.Font], lines: list[list[Inks]],
           tucked: list[tuple[str, str]]) -> None:
    """Ease what comes too close, at every weight, one value for both
    families:

    - each pair of ``tucked``, the square quotes' new ones, to the
      level of `OWN` in each family at the masters, for every glyph
      of `WRITTEN` it stands for, never past 0; one left with less
      than `SLIGHT` in every master goes;
    - a capital before a dotted small letter (`CAPITALS`) to `FLOOR`,
      never past 0, and before the narrow dots its arm reaches over
      (`FLOORED`, D-55), past 0 where it must;
    - a quote beside a letter with a mark (`BEFORE`, `AFTER`) to
      `FLOOR` from the mark, past 0 where it must.

    A floor's pair is written where a master needs it or it exists."""

    font = fonts[0]  # every master has the same glyphs, groups and pairs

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
        from what the glyphs kern by without them, at most to 0, or
        ``past`` units further."""

        start = [under(master, spaced[0].left, spaced[0].right, names)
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

    def level(first: str, second: str) -> Callable[[Inks], list[Spaced]]:
        return lambda inks: [
            Spaced(*pair, inks.level(family))
            for left in members(font, first)
            for right in members(font, second)
            for family, pair in enumerate(families(font, left, right))]

    # The quotes' new pairs: the level is the masters'
    for first, second in tucked:
        if ROUND in first + second:
            continue  # set with the pair of its square twin
        values = [master.kerning[(first, second)] for master in fonts]
        for line in lines:
            values = settle([inks for inks in line if len(inks.ends) == 1],
                            level(first, second), values, [0] * len(fonts))
        write(families(font, first, second), values)

    # A pair eased to next to nothing in every master is no pair
    for pair in tucked:
        if all(master.kerning[pair] > -SLIGHT for master in fonts):
            for master in fonts:
                del master.kerning[pair]

    # A capital and the dots after it
    capitals: dict[tuple[str, str], tuple[list[Spaced], int]] = {}
    for past, pairs in ((0, [(left, right) for left, letters
                             in CAPITALS.items() for right in letters]),
                        (400, FLOORED)):
        for left, right in pairs:
            key = (group_of(font, KERN1, left), right)
            capitals.setdefault(key, ([], past))[0].extend(both(left, right))
    if tucked:
        # The first run: what Inter kerned by itself is what `KEPT` says
        assert {key for key, (_, past) in capitals.items()
                if key in font.kerning and not past} == KEPT
    for key, (spaced, past) in capitals.items():
        ease(families(font, *key), spaced, past)

    # A quote and the mark beside it
    for letter in marked_letters(font):
        for names, faces in BEFORE:
            ease([pair for name in names
                  for pair in families(font, name, letter)],
                 [pair for face in faces for pair in both(face, letter, 1)],
                 400)
        for names, faces in AFTER:
            ease([pair for name in names
                  for pair in families(font, letter, name)],
                 [pair for face in faces for pair in both(letter, face, 0)],
                 400)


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
        tucked = [] if again else lost_pairs(fonts)
        for font in () if again else fonts:
            same_pairs(font)
            same_groups(font)
            same_advances(font)
        floors(fonts, lines, tucked)
        for font in fonts:
            font.save(overwrite=True)
            print(Path(font.path).name)


if __name__ == "__main__":
    main()
