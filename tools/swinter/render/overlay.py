"""A second outline under the glyph: a reference font, or "before".

Both become an `Overlay`: an outline in the glyph's own units, with the
numbers that can be compared. A reference font is scaled to the
sources' units per em (or so that cap heights or x-heights agree) and
found by character, since its glyph names mean nothing here.

A reference font's points are never reported: reference fonts are for
looking and measuring, and their outlines must not be copied.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from swinter.axes import Location
from swinter.diff.font import Font
from swinter.geometry import Box, Ops, OpsPen, bounds, flatten, transform_ops

from .measure import (
    MEASURE_TOLERANCE,
    box_json,
    contour_boxes,
    cut_json,
    measure,
    num,
    stems,
)
from .measure import build_shape as build_source_shape
from .sources import GlyphSource, Metrics, SourceError

FITS = ("upm", "caps", "xheight")
"""How a reference font is scaled: same em, same cap height, same
x-height."""


@dataclass
class Overlay:
    """An outline to draw under a glyph and compare it with.

    Attributes:
        kind: ``reference`` or ``before``.
        label: What it is, for titles and the legend.
        ops: The outline in the glyph's units and position.
        advance: Its advance in the glyph's units.
        box: Its bounding box.
        data: Its numbers, the same keys as `measure` gives where they
            apply.
    """

    kind: str
    label: str
    ops: Ops
    advance: float
    box: Box | None
    data: dict


class Reference:
    """A compiled font to compare glyphs with.

    Args:
        path: A TTF or OTF.
        location: Axis values for a variable reference.
        fit: One of `FITS`.
        align: ``origin`` keeps both glyph origins together, ``left``
            puts the left edges of the ink together, ``center`` the
            centres of the advance widths.
    """

    def __init__(self, path: Path, location: Location, fit: str,
                 align: str) -> None:
        if not path.is_file():
            raise SourceError(f"no reference font at {path}")
        self.font = Font(path)
        self.font.set_location(location)
        self.fit = fit
        self.align = align
        self.name = path.stem

    def _height_of(self, char: str) -> float:
        """Top of a flat-topped letter: the font's cap or x-height."""

        gid = self.font.cmap.get(ord(char))
        if gid is None:
            raise SourceError(f"{self.name} has no {char!r} to scale by")
        return bounds(self._ops(gid))[3]

    def _ops(self, gid: int) -> Ops:
        pen = OpsPen()
        self.font.hb_font.draw_glyph_with_pen(gid, pen)
        return pen.ops

    def scale(self, metrics: Metrics) -> float:
        """Return the factor from reference units to source units."""

        if self.fit == "caps":
            return metrics.lines["capHeight"] / self._height_of("H")
        if self.fit == "xheight":
            return metrics.lines["xHeight"] / self._height_of("x")
        return metrics.upm / self.font.hb_face.upem

    def overlay(self, codepoint: int, metrics: Metrics, advance: float,
                box: Box | None, cuts: list[tuple[str, float]]
                ) -> Overlay | None:
        """Return the reference's glyph for a character, None if it has
        none.

        Args:
            codepoint: The character.
            metrics: The source's metrics, to scale to.
            advance: The source glyph's advance, for ``center``.
            box: The source glyph's bounding box, for ``left``.
            cuts: Cuts to measure, in source units.
        """

        gid = self.font.cmap.get(codepoint)
        if gid is None:
            return None
        k = self.scale(metrics)
        ops = transform_ops(self._ops(gid), (k, 0, 0, k, 0, 0))
        ref_advance = self.font.advance(gid) * k
        ref_box = bounds(ops)

        shift = 0.0
        if self.align == "center":
            shift = (advance - ref_advance) / 2
        elif self.align == "left" and box and ref_box:
            shift = box[0] - ref_box[0]
        if shift:
            ops = transform_ops(ops, (1, 0, 0, 1, shift, 0))
            ref_box = bounds(ops)

        flat = flatten(ops, MEASURE_TOLERANCE)
        data = {
            "font": self.name,
            "glyph": self.font.glyph_order[gid],
            "scale": round(k, 5),
            "fit": self.fit,
            "align": self.align,
            "shift": num(shift),
            "advance": num(ref_advance),
            "lsb": None if ref_box is None else num(ref_box[0] - shift),
            "rsb": None if ref_box is None else num(
                ref_advance - (ref_box[2] - shift)),
            "bbox": box_json(ref_box),
            "contours": contour_boxes(ops),
            "stems": stems(flat, ref_box),
            "cuts": [cut_json(flat, axis, at) for axis, at in cuts],
        }
        return Overlay("reference", self.name, ops, ref_advance, ref_box,
                       data)


def before_overlay(source: GlyphSource, name: str, label: str,
                   cuts: list[tuple[str, float]]) -> Overlay | None:
    """Return a glyph as another version of the sources has it.

    Args:
        source: The same master or location in the other sources.
        name: Glyph name.
        label: What the other version is: a revision or a folder.
        cuts: Cuts to measure.

    Returns:
        None when that version has no such glyph.
    """

    if not source.has(name):
        return None
    shape = build_source_shape(source, name)
    data = measure(source, shape, cuts)
    return Overlay("before", label, shape.ops, data["advance"], shape.box,
                   data)
