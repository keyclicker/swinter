"""Draw shaped lines: the text as the font sets it, glyph by glyph.

Each line is a strip: the glyphs on their baseline with the x-height
and cap height, a tick where every glyph's advance starts, and the
glyph names below. Marks are purple, missing glyphs red. A pair of
lines to compare gets a third strip with both on one origin, blue over
orange, and a red bar under every cluster that differs.
"""

from __future__ import annotations

import math

import uharfbuzz as hb

from swinter.canvas import Canvas, Placer, text_width

from .shaper import Line

PAGE = "#eef0f3"
PAPER = "#ffffff"
INK = "#20242c"
MUTED = "#6b7280"
FAINT = "#c9ced6"
MARK = "#7c3aed"
NOTDEF = "#e11d48"
DIFFERS = "#e11d48"
FIRST = "#1f5fd0"
SECOND = "#e8590c"

MARGIN = 10
PAD = 18
HEADER = 44
"""Height of a strip's two title lines."""

NAMES = 50
"""Height of the strip of glyph names under a line: three levels."""

SMALLEST_EM = 110
"""Pixels per em below which locations are stacked, not side by side."""

ASCENT = 0.80
DESCENT = 0.24
"""The least room above and below the baseline, in ems."""


def _extent(lines: list[Line]) -> tuple[float, float]:
    """Return the room the lines need above and below, in ems."""

    up, down = ASCENT, DESCENT
    for line in lines:
        for g in line.glyphs:
            box = line.hb_font.get_glyph_extents(g.gid)
            if box is None:
                continue
            top = (box.y_bearing + g.dy) / line.upem
            bottom = (box.y_bearing + box.height + g.dy) / line.upem
            up, down = max(up, top + 0.04), max(down, -bottom + 0.04)
    return up, down


def draw_lines(rows: list[list[Line]], columns: int, em: int, width: int
               ) -> Canvas:
    """Draw the shaped lines, one strip each.

    Args:
        rows: Lines to draw; a row of two is a pair to compare and
            gets an overlay strip.
        columns: Rows side by side: the locations of one text, so
            weights read across and texts down. Falls back to one
            column when that would make the text smaller than
            `SMALLEST_EM`.
        em: Pixels per em, reduced when the longest line would not fit.
        width: Largest width of the PNG in pixels.
    """

    lines = [line for row in rows for line in row]
    longest = max((line.advance / line.upem for line in lines), default=1.0)

    def fitting(cols: int) -> int:
        inner = (width - MARGIN) / cols - MARGIN - 2 * PAD
        return min(em, math.floor(inner / max(longest, 0.01)))

    if columns > 1 and fitting(columns) < min(em, SMALLEST_EM):
        columns = 1
    em = fitting(columns)
    up, down = _extent(lines)
    strip = math.ceil((up + down) * em)
    header_room = max(
        (text_width(_header(line), 13) for line in lines), default=0)
    cell_w = math.ceil(max(longest * em, header_room + 16 - 2 * PAD,
                           260)) + 2 * PAD

    # A pair takes three strips: the line, its partner, the overlay.
    per_row = max(len(row) + (len(row) == 2) for row in rows)
    block = HEADER + strip + NAMES
    count = math.ceil(len(rows) / columns)
    canvas = Canvas(MARGIN + columns * (cell_w + MARGIN),
                    MARGIN + count * per_row * (block + MARGIN), PAGE)

    for index, row in enumerate(rows):
        left = MARGIN + (index % columns) * (cell_w + MARGIN)
        top = MARGIN + (index // columns) * per_row * (block + MARGIN)
        box = (left, left + cell_w)
        for line in row:
            _draw_strip(canvas, box, top, strip, up, em, [line],
                        _header(line))
            top += block + MARGIN
        if len(row) == 2:
            a, b = row
            title = f"overlay   blue: {a.label}   orange: {b.label}"
            _draw_strip(canvas, box, top, strip, up, em, [a, b], title)
    return canvas


def _header(line: Line) -> str:
    """Return a strip's title: font, location, script, features."""

    where = " ".join(f"{t}={v:g}" for t, v in line.location.items())
    features = ",".join(
        f"{t}={v}" for t, v in line.features.items()) or "default"
    return "   ".join(filter(None, [
        line.label, where,
        f"{line.script} {line.language or '-'} {line.direction}",
        f"features {features}",
    ]))


def _fit(text: str, width: float) -> str:
    """Cut ``text`` at a space so it fits ``width`` at 12 pixels."""

    if text_width(text, 12) <= width:
        return text
    while " " in text and text_width(text + " ...", 12) > width:
        text = text.rsplit(" ", 1)[0]
    return text + " ..."


def _draw_strip(canvas: Canvas, box: tuple[int, int], top: int, strip: int,
                up: float, em: int, lines: list[Line], title: str) -> None:
    """Draw one strip: a line, or two lines over each other.

    ``box`` is the strip's left and right edge, ``top`` its top.
    """

    left, right = box
    bottom = top + HEADER + strip + NAMES
    canvas.layer(PAPER).rect((left, top, right, bottom))
    canvas.layer(INK).rect((left, top, right, top + 1.5))
    canvas.text((left + 8, top + 6), title, 13, INK, halo=None)
    codes = " ".join(f"U+{ord(c):04X}" for c in lines[0].text)
    canvas.text((left + 8, top + 24), _fit(codes, right - left - 16), 12,
                MUTED, halo=None)

    x0 = left + PAD
    baseline = top + HEADER + up * em
    clip = (left, top + HEADER, right, top + HEADER + strip)
    overlay = len(lines) == 2
    first = lines[0]

    # Baseline, x-height and cap height of the first font.
    rules = canvas.layer(FAINT, clip=clip)
    rules.line((left, baseline), (right, baseline), 1)
    for tag in (hb.OTMetricsTag.X_HEIGHT, hb.OTMetricsTag.CAP_HEIGHT):
        height = first.hb_font.get_metric_position(tag)
        if height:
            y = baseline - height / first.upem * em
            rules.line((left, y), (right, y), 1, (4, 4))

    ticks = canvas.layer(MUTED, 0.8)
    touches = canvas.layer(DIFFERS)
    placer = Placer((left, top + HEADER + strip, right, bottom))
    for number, line in enumerate(lines):
        per_unit = em / line.upem
        base = canvas.layer(
            (FIRST, SECOND)[number] if overlay else INK,
            0.6 if overlay else 1.0, clip=clip)
        marks = base if overlay else canvas.layer(MARK, clip=clip)
        missing = base if overlay else canvas.layer(NOTDEF, clip=clip)
        for g in line.glyphs:
            layer = missing if g.notdef else marks if g.mark else base
            origin = (x0 + (g.x + g.dx) * per_unit,
                      baseline - g.dy * per_unit)
            layer.glyph(line.hb_font, g.gid, per_unit, origin)
            if overlay:
                continue

            # Where the advance starts, and what the glyph is.
            x = x0 + g.x * per_unit
            ticks.line((x, baseline - 5), (x, baseline + 7), 1)
            color = NOTDEF if g.notdef else MARK if g.mark else INK
            centre = (x0 + (g.x + g.advance / 2) * per_unit,
                      top + HEADER + strip + 3)
            placed = placer.place(centre, g.name, 12, 1, (0, 1))
            if placed:
                canvas.text(placed[0], g.name, 12, color, placed[1], None)
            if g.gap is not None and g.gap <= 0:
                # Ink meets ink: point at the place from below.
                touch = x0 + (g.x + g.advance) * per_unit
                touches.arrow((touch, baseline + 9), (0, -1), 11, 12)
        if not overlay:
            end = x0 + line.advance * per_unit
            ticks.line((end, baseline - 5), (end, baseline + 7), 1)

    # A bar under each cluster that differs from its partner.
    bars = canvas.layer(DIFFERS, clip=clip)
    per_unit = em / first.upem
    for cluster in first.differs:
        mine = [g for g in first.glyphs if g.cluster == cluster]
        if not mine:
            continue
        a = min(g.x for g in mine)
        b = max(g.x + g.advance for g in mine)
        y = top + HEADER + strip - 5
        bars.rect((x0 + a * per_unit + 2, y, x0 + b * per_unit - 2, y + 4))
