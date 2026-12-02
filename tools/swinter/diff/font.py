"""One font under comparison: fontTools tables plus a HarfBuzz font.

fontTools reads the tables; HarfBuzz shapes, draws and measures, so the
comparison sees what a renderer sees.
"""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path
from typing import Any

import uharfbuzz as hb
from fontTools.ttLib import TTFont

Location = dict[str, float]
"""A design-space location in user coordinates, ``{"wght": 700}``."""


@dataclass
class Shaped:
    """A shaping result as parallel lists, one entry per output glyph.

    Attributes:
        gids: Glyph ids in the font's own glyph order.
        clusters: Index of the first code point each glyph came from.
        advances: Horizontal advances, kerning included.
        dx: Horizontal offsets (mark attachment, single positioning).
        dy: Vertical offsets.
    """

    gids: list[int]
    clusters: list[int]
    advances: list[int]
    dx: list[int]
    dy: list[int]


class OutlinePen:
    """Collects a glyph outline as a list of drawing operations.

    Each operation is ``(op, points)``: ``M``/``L``/``Q``/``C`` with
    their points, ``Z`` for a closed contour.
    """

    def __init__(self) -> None:
        self.ops: list[tuple[str, tuple[tuple[float, float], ...]]] = []

    def moveTo(self, p):
        self.ops.append(("M", (p,)))

    def lineTo(self, p):
        self.ops.append(("L", (p,)))

    def qCurveTo(self, *ps):
        self.ops.append(("Q", ps))

    def curveTo(self, *ps):
        self.ops.append(("C", ps))

    def closePath(self):
        self.ops.append(("Z", ()))

    def endPath(self):
        self.ops.append(("Z", ()))


class Font:
    """A compiled font opened for comparison.

    Args:
        path: The TTF to open; with ``data``, only its name.
        data: The font's bytes, for a font made in memory.
    """

    def __init__(self, path: Path, data: bytes | None = None) -> None:
        self.path = path
        self.data = path.read_bytes() if data is None else data
        self.tt = TTFont(io.BytesIO(self.data), lazy=True)
        self.hb_face = hb.Face(self.data)
        self.hb_font = hb.Font(self.hb_face)
        self.glyph_order: list[str] = self.tt.getGlyphOrder()
        self.gid_of: dict[str, int] = {
            name: i for i, name in enumerate(self.glyph_order)
        }
        self._location: Location = {}

    # -- Identity ------------------------------------------------------------

    def describe(self) -> dict[str, Any]:
        """Return path, hash and names for the report header."""

        name = self.tt["name"]
        return {
            "path": str(self.path),
            "sha256": hashlib.sha256(self.data).hexdigest(),
            "family": name.getDebugName(1),
            "version": name.getDebugName(5),
            "glyphs": len(self.glyph_order),
        }

    # -- Character map -------------------------------------------------------

    @cached_property
    def cmap(self) -> dict[int, int]:
        """Code point to glyph id, from the best Unicode subtable."""

        best = self.tt.getBestCmap() or {}
        return {cp: self.gid_of[g] for cp, g in best.items()}

    @cached_property
    def codepoints_of(self) -> dict[int, list[int]]:
        """Glyph id to the code points that map to it, sorted."""

        out: dict[int, list[int]] = {}
        for cp, gid in sorted(self.cmap.items()):
            out.setdefault(gid, []).append(cp)
        return out

    # -- Variations ----------------------------------------------------------

    @cached_property
    def axes(self) -> list[tuple[str, float, float, float]]:
        """``(tag, min, default, max)`` for each fvar axis."""

        if "fvar" not in self.tt:
            return []
        return [
            (a.axisTag, a.minValue, a.defaultValue, a.maxValue)
            for a in self.tt["fvar"].axes
        ]

    def set_location(self, location: Location) -> None:
        """Move the HarfBuzz font to ``location`` (user coordinates)."""

        if location != self._location:
            self.hb_font.set_variations(location)
            self._location = dict(location)

    # -- Drawing and metrics -------------------------------------------------

    def outline(self, gid: int) -> list:
        """Return the outline of ``gid`` at the current location."""

        pen = OutlinePen()
        self.hb_font.draw_glyph_with_pen(gid, pen)
        return pen.ops

    def advance(self, gid: int) -> int:
        """Return the nominal advance of ``gid`` at the current location."""

        return self.hb_font.get_glyph_h_advance(gid)

    def metric(self, tag: hb.OTMetricsTag) -> int | None:
        """Return one OpenType metric at the current location."""

        return self.hb_font.get_metric_position(tag)

    # -- Shaping -------------------------------------------------------------

    def shape(
        self,
        codepoints: list[int],
        features: dict[str, int | list[tuple[int, int, int]]],
        script: str | None = None,
        language: str | None = None,
    ) -> Shaped:
        """Shape code points with HarfBuzz at the current location.

        Clusters are kept per character, so a mark keeps its own cluster
        and differences can be traced to the character that caused them.
        A feature's value applies to the whole text, or is given per
        cluster range as ``(start, end, value)`` triples.
        """

        buf = hb.Buffer()
        buf.add_codepoints(codepoints)
        buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
        if script:
            buf.script = script
        if language:
            buf.language = language
        buf.guess_segment_properties()
        hb.shape(self.hb_font, buf, features)
        infos, positions = buf.glyph_infos, buf.glyph_positions
        return Shaped(
            gids=[i.codepoint for i in infos],
            clusters=[i.cluster for i in infos],
            advances=[p.x_advance for p in positions],
            dx=[p.x_offset for p in positions],
            dy=[p.y_offset for p in positions],
        )

    def script_of(self, codepoint: int) -> str | None:
        """Return HarfBuzz's script for one code point, None if common."""

        buf = hb.Buffer()
        buf.add_codepoints([codepoint])
        buf.guess_segment_properties()
        script = buf.script
        return script if script not in (None, "", "Zyyy", "Zinh") else None
