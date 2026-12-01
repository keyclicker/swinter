"""Shape lines of text with HarfBuzz and keep everything it says.

A `Line` is one text in one font at one location: the glyphs with
their names, clusters, advances and offsets, and the script, language
and direction HarfBuzz settled on. `compare` lines up two of them by
cluster, which is how "before" and "after" of a shaping change differ.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import uharfbuzz as hb

from swinter.axes import Location
from swinter.diff.font import Font
from swinter.geometry import OpsPen, Polyline, flatten, ink_runs

GAP_CUTS = 64
"""Heights at which `ShapedGlyph.gap` measures two neighbours."""

NO_LANGUAGE = "und"
"""BCP 47 for "undetermined": the font's default language system."""


class ShapeError(Exception):
    """Bad input to ``swinter shape``; the message says what."""


@dataclass
class ShapedGlyph:
    """One glyph of a shaped line.

    Attributes:
        index: Position in the output, visual order.
        gid: Glyph id.
        name: Glyph name.
        cluster: Index of the first character it came from.
        advance: Horizontal advance, kerning included.
        dx: Horizontal offset from the pen position.
        dy: Vertical offset.
        x: Pen position before the glyph, from the line start.
        mark: `GDEF` calls it a mark.
        notdef: The font has no glyph for the character.
        ink: Bounding box of the ink on the line, ``(xMin, yMin, xMax,
            yMax)`` from the line start and the baseline; None for an
            empty glyph.
        gap: Least horizontal distance from this glyph's ink to the
            next glyph's, over the heights both have ink at: what the
            eye reads as the space between two letters. Zero or less
            means they touch or overlap. None when they share no
            height, when one is a mark or empty, and for the last
            glyph.
    """

    index: int
    gid: int
    name: str
    cluster: int
    advance: int
    dx: int
    dy: int
    x: int
    mark: bool
    notdef: bool
    ink: tuple[float, float, float, float] | None = None
    gap: float | None = None


@dataclass
class Line:
    """One text, shaped.

    Attributes:
        label: Name of the font for titles.
        font: The font's tables and names.
        hb_font: Its own HarfBuzz font, set to `location`: a canvas
            rasterizes late, so two lines must not share one.
        location: Axis values, empty for a static font.
        text: The input.
        glyphs: The output, in visual order.
        script: ISO 15924 tag HarfBuzz used.
        language: BCP 47 tag it used.
        direction: ``ltr`` or ``rtl``.
        features: What was switched on or off, tag to value.
        differs: Per cluster, what differs from the line it was
            compared with (`compare`).
    """

    label: str
    font: Font
    hb_font: hb.Font
    location: Location
    text: str
    glyphs: list[ShapedGlyph]
    script: str
    language: str
    direction: str
    features: dict[str, int]
    differs: dict[int, list[str]] = field(default_factory=dict)

    @property
    def upem(self) -> int:
        """Return the font's units per em."""

        return self.font.hb_face.upem

    @property
    def advance(self) -> int:
        """Return the width of the line."""

        return sum(g.advance for g in self.glyphs)

    def to_json(self) -> dict:
        """Return the line as plain data."""

        return {
            "font": str(self.font.path),
            "family": self.font.tt["name"].getDebugName(1),
            "version": self.font.tt["name"].getDebugName(5),
            "location": self.location,
            "text": self.text,
            "codepoints": [f"U+{ord(c):04X}" for c in self.text],
            "script": self.script,
            "language": self.language,
            "direction": self.direction,
            "features": self.features,
            "unitsPerEm": self.upem,
            "advance": self.advance,
            "glyphs": [
                {"index": g.index, "cluster": g.cluster,
                 "char": self.text[g.cluster],
                 "codepoint": f"U+{ord(self.text[g.cluster]):04X}",
                 "glyph": g.name, "gid": g.gid, "advance": g.advance,
                 "dx": g.dx, "dy": g.dy, "x": g.x,
                 "ink": None if g.ink is None else [round(v) for v in g.ink],
                 "gapToNext": None if g.gap is None else round(g.gap, 1),
                 **({"mark": True} if g.mark else {}),
                 **({"notdef": True} if g.notdef else {})}
                for g in self.glyphs
            ],
            **({"differs": {str(c): kinds
                            for c, kinds in sorted(self.differs.items())}}
               if self.differs else {}),
        }


def open_font(path: Path) -> Font:
    """Open a compiled font.

    Raises:
        ShapeError: No such file.
    """

    if not path.is_file():
        raise ShapeError(
            f"no font at {path}; `swinter build` makes the default one")
    return Font(path)


def check_location(font: Font, location: Location) -> Location:
    """Return ``location`` limited to the axes ``font`` has.

    Raises:
        ShapeError: A value outside an axis the font has.
    """

    out: Location = {}
    for tag, low, _, high in font.axes:
        if tag not in location:
            continue
        if not low <= location[tag] <= high:
            raise ShapeError(f"{font.path.name}: {tag}={location[tag]:g} "
                             f"is outside {low:g}..{high:g}")
        out[tag] = location[tag]
    return out


def parse_features(text: str) -> dict[str, int]:
    """Parse ``ss01,-kern,cv05=2`` as `hb-shape --features` reads it.

    Raises:
        ShapeError: A tag that is not four characters, or a value that
            is not a whole number.
    """

    out: dict[str, int] = {}
    for part in filter(None, (p.strip() for p in text.split(","))):
        tag, _, value = part.partition("=")
        number = "1"
        if tag[:1] in "+-":
            number = "0" if tag[0] == "-" else "1"
            tag = tag[1:]
        number = value or number
        if len(tag) != 4 or not number.isdigit():
            raise ShapeError(
                f"not a feature: {part!r}, write ss01, -kern or cv05=2")
        out[tag] = int(number)
    return out


def shape_line(font: Font, label: str, text: str, location: Location,
               features: dict[str, int], script: str | None,
               language: str | None, direction: str | None) -> Line:
    """Shape ``text`` and return everything HarfBuzz reports.

    Clusters are kept per character (a mark keeps its own), so each
    output glyph can be traced to the character it came from.

    Args:
        font: The font.
        label: Its name for titles.
        text: One line of text.
        location: Axis values, already checked against the font.
        features: Feature tag to value; others stay at their default.
        script: ISO 15924 tag, None to let HarfBuzz guess from the text.
        language: BCP 47 tag, None for the default language system.
        direction: ``ltr`` or ``rtl``, None to follow the script.
    """

    hb_font = hb.Font(font.hb_face)
    if location:
        hb_font.set_variations(location)

    buf = hb.Buffer()
    buf.add_str(text)
    buf.cluster_level = hb.BufferClusterLevel.MONOTONE_CHARACTERS
    if script:
        buf.script = script
    # Without a language HarfBuzz falls back to the process locale;
    # the result must not depend on the machine: pin "undetermined".
    buf.language = language or NO_LANGUAGE
    if direction:
        buf.direction = direction
    buf.guess_segment_properties()
    hb.shape(hb_font, buf, features)

    glyphs = []
    pen = 0
    infos, positions = buf.glyph_infos, buf.glyph_positions
    for index, (info, pos) in enumerate(zip(infos, positions, strict=True)):
        gid = info.codepoint
        kind = font.hb_face.get_layout_glyph_class(gid)
        glyphs.append(ShapedGlyph(
            index=index, gid=gid, name=font.glyph_order[gid],
            cluster=info.cluster, advance=pos.x_advance, dx=pos.x_offset,
            dy=pos.y_offset, x=pen,
            mark=kind == hb.OTLayoutGlyphClass.MARK, notdef=gid == 0,
        ))
        pen += pos.x_advance
    _measure_ink(hb_font, glyphs)
    return Line(
        label=label, font=font, hb_font=hb_font, location=location,
        text=text, glyphs=glyphs, script=buf.script or "",
        language=language or "", direction=buf.direction or "",
        features=features,
    )


def _measure_ink(hb_font: hb.Font, glyphs: list[ShapedGlyph]) -> None:
    """Fill `ShapedGlyph.ink` and `ShapedGlyph.gap` of a line."""

    outlines: list[list[Polyline]] = []
    for g in glyphs:
        pen = OpsPen()
        hb_font.draw_glyph_with_pen(g.gid, pen)
        lines = [[(x + g.x + g.dx, y + g.dy) for x, y in line]
                 for line in flatten(pen.ops, 0.05)]
        outlines.append(lines)
        points = [p for line in lines for p in line]
        if points:
            g.ink = (min(p[0] for p in points), min(p[1] for p in points),
                     max(p[0] for p in points), max(p[1] for p in points))

    for index, g in enumerate(glyphs[:-1]):
        after = glyphs[index + 1]
        if g.ink is None or after.ink is None or g.mark or after.mark:
            continue
        low, high = max(g.ink[1], after.ink[1]), min(g.ink[3], after.ink[3])
        gaps = []
        for i in range(GAP_CUTS):
            y = low + (i + 0.5) * (high - low) / GAP_CUTS
            mine = ink_runs(outlines[index], "y", y)
            theirs = ink_runs(outlines[index + 1], "y", y)
            if mine and theirs:
                gaps.append(theirs[0][0] - mine[-1][1])
        if high > low and gaps:
            g.gap = min(gaps)


# ---------------------------------------------------------------------------
# Two fonts on one text


def compare(line: Line, other: Line) -> None:
    """Mark the clusters where two lines of the same text differ.

    Fills `Line.differs` of both, cluster to kinds: ``glyphs`` (other
    glyph names or another number of glyphs), ``advance``, ``offset``
    and ``outline``. Positions and outlines are compared in ems, so the
    fonts may have different units per em; half a unit of ``line`` is
    the tolerance.
    """

    def by_cluster(ln: Line) -> dict[int, list[ShapedGlyph]]:
        out: dict[int, list[ShapedGlyph]] = {}
        for g in ln.glyphs:
            out.setdefault(g.cluster, []).append(g)
        return out

    mine, theirs = by_cluster(line), by_cluster(other)
    k = line.upem / other.upem
    for cluster in sorted(mine.keys() | theirs.keys()):
        a, b = mine.get(cluster, []), theirs.get(cluster, [])
        kinds = []
        if [g.name for g in a] != [g.name for g in b]:
            kinds.append("glyphs")
        if len(a) == len(b):
            pairs = list(zip(a, b, strict=True))
            if any(abs(g.advance - h.advance * k) > 0.5 for g, h in pairs):
                kinds.append("advance")
            if any(abs(g.dx - h.dx * k) > 0.5 or abs(g.dy - h.dy * k) > 0.5
                   for g, h in pairs):
                kinds.append("offset")
            if any(not _same_outline(line, g.gid, other, h.gid, k)
                   for g, h in pairs):
                kinds.append("outline")
        if kinds:
            line.differs[cluster] = kinds
            other.differs[cluster] = kinds


def _same_outline(line: Line, gid: int, other: Line, other_gid: int,
                  k: float) -> bool:
    """True when two glyphs draw the same points, within half a unit."""

    pens = OpsPen(), OpsPen()
    line.hb_font.draw_glyph_with_pen(gid, pens[0])
    other.hb_font.draw_glyph_with_pen(other_gid, pens[1])
    if len(pens[0].ops) != len(pens[1].ops):
        return False
    for (op, pts), (other_op, other_pts) in zip(pens[0].ops, pens[1].ops,
                                                strict=True):
        if op != other_op or len(pts) != len(other_pts):
            return False
        for (x, y), (ox, oy) in zip(pts, other_pts, strict=True):
            if abs(x - ox * k) > 0.5 or abs(y - oy * k) > 0.5:
                return False
    return True
