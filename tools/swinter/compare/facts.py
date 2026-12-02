"""What the page says about a font in numbers, measured once.

The page renders text with the font files, but it does not guess: how
high the capitals are, how thick a stem is, how wide a glyph and how
much a pair is kerned are read here with HarfBuzz, as the other tools
do.

A static font is measured once. A variable font is measured on two
*grids*, each every combination of some values per axis:

- its heights and stem where an axis has a name, a bend or a master.
  Between two such values they change evenly, so the page interpolates;
- the bulk, every glyph's box and the kerning, on a coarser one: the
  named values, thinned until few enough locations are left
  (`BULK_LIMIT`, `BULK_BOXES`). The page takes those numbers from the
  nearest location and says which.
"""

from __future__ import annotations

import itertools
import math
from dataclasses import dataclass, field
from pathlib import Path

from fontTools.varLib.models import piecewiseLinearMap

from swinter.axes import Location
from swinter.diff.font import Font
from swinter.geometry import OpsPen, bounds, flatten
from swinter.proof.site import charset
from swinter.render.measure import MEASURE_TOLERANCE, num, stems
from swinter.shape.shaper import shape_line

HEIGHTS = (
    # key, the letters whose top (or bottom) is that height, which end
    ("cap", "HНΗ", 3),
    ("x", "xх", 3),
    ("asc", "dlб", 3),
    ("desc", "pрρ", 1),
)
"""The heights of a font, each read from the first of its letters the
font has: Latin, then Cyrillic, then Greek. The last number is the
index into a bounding box."""

LIGATURE = "lig"
"""What a pair measures as when the font sets it as one glyph."""

BULK_LIMIT = 64
"""Most locations the bulk is measured at. Three axes of ten named
values each would be a thousand, and every one holds all glyphs."""

BULK_BOXES = 120_000
"""Most glyph boxes measured per font, over all locations: a font of
10,000 characters gets fewer locations than one of 1,000. A box is
five numbers on the page."""

WEIGHT = "wght"
"""The axis a reader moves most: the last one to be thinned."""


@dataclass
class Grid:
    """The locations a variable font is measured at.

    Attributes:
        tags: The axes, in the font's order.
        values: Per axis, the values measured, sorted.
    """

    tags: list[str] = field(default_factory=list)
    values: list[list[float]] = field(default_factory=list)

    def locations(self) -> list[Location]:
        """Return every combination, the last axis changing fastest.

        A static font has one, the empty location.
        """

        return [dict(zip(self.tags, combo, strict=True))
                for combo in itertools.product(*self.values)]


@dataclass
class FaceFacts:
    """The measurements of one font file.

    Per-location lists follow `Grid.locations` of their grid.

    Attributes:
        grid: Where the heights were measured.
        metrics: Per location of `grid`, ``{cap, x, asc, desc, stem}``
            in font units: the heights of `HEIGHTS` and the stem of
            the capital that gave ``cap``. None for what the font has
            no letter for.
        chars: The code points the font draws, sorted: its `cmap`
            without spaces and controls.
        bulk: Where the boxes and pairs were measured.
        boxes: Per location of `bulk`, five numbers per character of
            `chars`: advance, then the ink's xMin, yMin, xMax, yMax
            (zeros for an empty glyph).
        pairs: Per location of `bulk` and pair, ``[kern, gap]``: the
            kerning between its glyphs and the least distance between
            their ink (None where they share no height); `LIGATURE`
            when the font joins them; None when it lacks a character.
    """

    grid: Grid
    metrics: list[dict[str, float | None]]
    chars: list[int]
    bulk: Grid
    boxes: list[list[int]]
    pairs: list[list]


# ---------------------------------------------------------------------------
# Measuring one font


def measure(path: Path, pairs: list[str]) -> FaceFacts:
    """Open the font at ``path`` and measure it on its grids.

    Args:
        path: A TTF or OTF.
        pairs: Texts of two or more characters to read the kerning of.
    """

    font = Font(path)
    grid = grid_of(font)
    chars = [cp for section in charset(set(font.cmap))
             for cp in section["cps"]]
    chars.sort()

    limit = min(BULK_LIMIT, max(1, BULK_BOXES // max(1, len(chars))))
    facts = FaceFacts(grid, [], chars, bulk_grid_of(font, limit), [], [])
    for location in grid.locations():
        font.set_location(location)
        facts.metrics.append(_metrics(font))
    for location in facts.bulk.locations():
        font.set_location(location)
        facts.boxes.append(_boxes(font, chars))
        facts.pairs.append([_pair(font, text, location) for text in pairs])
    return facts


def grid_of(font: Font) -> Grid:
    """Return the grid of ``font``: per axis its ends, its default, the
    values of the named instances, the bends of `avar` and the masters
    of the letters of `HEIGHTS`.

    Between two neighbours on it a height changes evenly, so the page
    may interpolate. Masters are read from `gvar` only: a `CFF2` font
    with one that has no name is measured beside it.
    """

    tt = font.tt
    if "fvar" not in tt:
        return Grid()

    grid = Grid()
    segments = tt["avar"].segments if "avar" in tt else {}
    masters = _master_knots(font)
    for axis in tt["fvar"].axes:
        low, default, high = axis.minValue, axis.defaultValue, axis.maxValue
        values = {low, default, high}
        values.update(i.coordinates[axis.axisTag]
                      for i in tt["fvar"].instances)

        # `avar` bends at normalized values, and masters stand at bent
        # ones: back to user coordinates.
        bends = segments.get(axis.axisTag, {})
        unbend = {bent: straight for straight, bent in bends.items()}
        to_user = {-1.0: low, 0.0: default, 1.0: high}
        knots = set(bends) | {
            piecewiseLinearMap(knot, unbend) if unbend else knot
            for knot in masters.get(axis.axisTag, ())
        }
        values.update(piecewiseLinearMap(knot, to_user) for knot in knots)

        # A bend a hair off a named value is that value, rounded.
        kept = sorted({round(v, 1) for v in values if low <= v <= high})
        grid.tags.append(axis.axisTag)
        grid.values.append(kept)
    return grid


def bulk_grid_of(font: Font, limit: int = BULK_LIMIT) -> Grid:
    """Return the grid for the bulk of ``font``: per axis its ends, its
    default and the values of the named instances, thinned to at most
    ``limit`` locations, see `thin`."""

    tt = font.tt
    if "fvar" not in tt:
        return Grid()

    axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue)
            for a in tt["fvar"].axes}
    named = [
        sorted({round(i.coordinates[tag], 1) for i in tt["fvar"].instances}
               | set(ends))
        for tag, ends in axes.items()
    ]
    return thin(Grid(list(axes), named), axes, limit)


def thin(grid: Grid, axes: dict[str, tuple[float, float, float]],
         limit: int) -> Grid:
    """Return ``grid`` with values dropped until it has at most
    ``limit`` locations.

    What goes first is what a reader misses least. Every axis but the
    weight keeps only its ends and default; then, from the axis with
    the most values on, only its default. The weight goes last: every
    second of its values between the ends and the default, again and
    again.

    Args:
        grid: The grid to thin; it is not changed.
        axes: Per axis tag, its lowest, default and highest value.
        limit: Most locations to keep.
    """

    values = [list(v) for v in grid.values]

    def fits() -> bool:
        return math.prod(len(v) for v in values) <= limit

    others = [i for i, tag in enumerate(grid.tags) if tag != WEIGHT]
    if not fits():
        for i in others:
            values[i] = sorted(set(axes[grid.tags[i]]))
    for i in sorted(others, key=lambda i: -len(values[i])):
        if not fits():
            values[i] = [axes[grid.tags[i]][1]]

    if WEIGHT in grid.tags:
        i = grid.tags.index(WEIGHT)
        kept = set(axes[WEIGHT])
        while not fits() and len(values[i]) > len(kept):
            between = [v for v in values[i] if v not in kept]
            values[i] = sorted(kept | set(between[1::2]))
    return Grid(list(grid.tags), values)


def _master_knots(font: Font) -> dict[str, set[float]]:
    """Return, per axis, the normalized values at which the outlines of
    the letters of `HEIGHTS` have a master or stop following one."""

    knots: dict[str, set[float]] = {}
    if "gvar" not in font.tt:
        return knots

    letters = "".join(letters for _, letters, _ in HEIGHTS)
    for char in letters:
        if ord(char) not in font.cmap:
            continue
        name = font.glyph_order[font.cmap[ord(char)]]
        for variation in font.tt["gvar"].variations.get(name, []):
            for tag, tent in variation.axes.items():
                knots.setdefault(tag, set()).update(tent)
    return knots


def _outline(font: Font, gid: int):
    """Return the outline of a glyph at the font's location."""

    pen = OpsPen()
    font.hb_font.draw_glyph_with_pen(gid, pen)
    return pen.ops


def _metrics(font: Font) -> dict[str, float | None]:
    """Measure the heights and the stem at the font's location."""

    out: dict[str, float | None] = {"stem": None}
    for key, letters, edge in HEIGHTS:
        gid = next((font.cmap[ord(c)] for c in letters
                    if ord(c) in font.cmap), None)
        box = None if gid is None else bounds(_outline(font, gid))
        out[key] = None if box is None else num(box[edge])

        if key == "cap" and box is not None:
            flat = flatten(_outline(font, gid), MEASURE_TOLERANCE)
            stem = stems(flat, box)["v"]
            out["stem"] = None if stem is None else stem["width"]
    return out


def _boxes(font: Font, chars: list[int]) -> list[int]:
    """Return advance and ink box of each character, flat."""

    out: list[int] = []
    for cp in chars:
        gid = font.cmap[cp]
        ink = font.hb_font.get_glyph_extents(gid)
        out += (
            font.advance(gid),
            ink.x_bearing, ink.y_bearing + ink.height,
            ink.x_bearing + ink.width, ink.y_bearing,
        )
    return out


def _pair(font: Font, text: str, location: Location):
    """Measure the kerning and the ink gap inside ``text``."""

    if any(ord(c) not in font.cmap for c in text):
        return None

    line = shape_line(font, "", text, location, {}, None, None, None)
    if len(line.glyphs) != len(text):
        return LIGATURE

    inner = line.glyphs[:-1]
    kern = sum(g.advance - line.hb_font.get_glyph_h_advance(g.gid)
               for g in inner)
    gaps = [g.gap for g in inner if g.gap is not None]
    return [kern, num(min(gaps)) if gaps else None]
