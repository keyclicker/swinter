"""Compare glyph outlines and advances, as HarfBuzz draws them.

Two outlines match when they have the same drawing operations and every
point lies within the coordinate tolerance. Contour order and start
points do not matter: a renderer fills the same area either way. When
the structure differs, the difference is measured as ink: both glyphs
are rasterized on one grid and the differing coverage is summed.
"""

from __future__ import annotations

from dataclasses import dataclass

import uharfbuzz as hb

from .font import Font

RASTER_UNITS_PER_PIXEL = 4
"""Grid for the ink measure: one pixel is this many font units square."""

Contour = list[tuple[str, tuple[tuple[float, float], ...]]]


@dataclass
class OutlineVerdict:
    """How two outlines compare.

    Attributes:
        equal: Within tolerance, after normalizing contour order.
        max_delta: Largest point distance on either axis, when the
            structures match; None when they do not.
        reordered: Matched only after normalizing contour order or
            start points.
    """

    equal: bool
    max_delta: float | None
    reordered: bool = False


def _contours(ops) -> list[Contour]:
    """Split drawing operations into closed contours.

    Each contour is a cycle of segments, each segment ending in its on-
    curve point; the move-to point is the end of the closing segment.
    """

    out: list[Contour] = []
    current: Contour = []
    start = None
    for op, pts in ops:
        if op == "M":
            current, start = [], pts[0]
        elif op == "Z":
            if current and current[-1][1][-1] != start:
                current.append(("L", (start,)))
            if current:
                out.append(current)
            current = []
        else:
            current.append((op, pts))
    if current:
        out.append(current)
    return out


def _canonical(contours: list[Contour]) -> list[Contour]:
    """Rotate each contour to its lowest end point, then sort them."""

    canon = []
    for c in contours:
        ends = [(round(seg[1][-1][0]), round(seg[1][-1][1])) for seg in c]
        k = min(range(len(c)), key=lambda i: ends[i])
        # Start after the segment ending at the lowest point.
        rotated = c[k + 1:] + c[:k + 1]
        canon.append(rotated)
    canon.sort(key=lambda c: [(round(x), round(y)) for _, pts in c
                              for x, y in pts])
    return canon


def _structure_delta(a: list[Contour], b: list[Contour]) -> float | None:
    """Max point distance if structures match, else None."""

    if len(a) != len(b):
        return None
    delta = 0.0
    for ca, cb in zip(a, b, strict=True):
        if len(ca) != len(cb):
            return None
        for (oa, pa), (ob, pb) in zip(ca, cb, strict=True):
            if oa != ob or len(pa) != len(pb):
                return None
            for (xa, ya), (xb, yb) in zip(pa, pb, strict=True):
                delta = max(delta, abs(xa - xb), abs(ya - yb))
    return delta


def compare_outlines(ops_f, ops_r, tolerance: float) -> OutlineVerdict:
    """Compare two outlines given as `OutlinePen` operations."""

    if ops_f == ops_r:
        return OutlineVerdict(True, 0.0)

    cf, cr = _contours(ops_f), _contours(ops_r)
    delta = _structure_delta(cf, cr)
    if delta is not None and delta <= tolerance:
        return OutlineVerdict(True, delta)

    canon = _structure_delta(_canonical(cf), _canonical(cr))
    if canon is not None and canon <= tolerance:
        return OutlineVerdict(True, canon, reordered=True)
    return OutlineVerdict(False, delta if delta is not None else canon)


def outline_stats(ops) -> dict:
    """Contours, points and bounding box, for the report."""

    contours = _contours(ops)
    pts = [p for c in contours for _, ps in c for p in ps]
    if not pts:
        return {"contours": 0, "points": 0, "bbox": None}
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return {
        "contours": len(contours),
        "points": len(pts),
        "bbox": [round(min(xs)), round(min(ys)), round(max(xs)),
                 round(max(ys))],
    }


def svg_path(ops) -> str:
    """Return the outline as SVG path data, in font units, y up."""

    parts = []
    for op, pts in ops:
        if op == "Z":
            parts.append("Z")
            continue
        # HarfBuzz emits one quadratic per call: control, then end point.
        coords = " ".join(f"{x:g} {y:g}" for x, y in pts)
        parts.append(f"{op} {coords}")
    return " ".join(parts)


def ink_difference(font: Font, gid_f: int, ref: Font, gid_r: int) -> float:
    """Area inked by exactly one of the two glyphs, in font units².

    Both glyphs are drawn at their font's current location onto one
    shared grid of `RASTER_UNITS_PER_PIXEL` units per pixel; a pixel
    counts as inked from half coverage.
    """

    images = []
    ext_f = font.hb_font.get_glyph_extents(gid_f)
    ext_r = ref.hb_font.get_glyph_extents(gid_r)
    boxes = [e for e in (ext_f, ext_r) if e and e.width and e.height]
    if not boxes:
        return 0.0
    x0 = min(e.x_bearing for e in boxes)
    y1 = max(e.y_bearing for e in boxes)
    x1 = max(e.x_bearing + e.width for e in boxes)
    y0 = min(e.y_bearing + e.height for e in boxes)
    s = RASTER_UNITS_PER_PIXEL
    width = (x1 - x0) // s + 2
    height = (y1 - y0) // s + 2
    extents = hb.RasterExtents(
        x_origin=x0 // s, y_origin=y0 // s, width=width, height=height,
        stride=width,
    )

    for f, gid in ((font, gid_f), (ref, gid_r)):
        raster = hb.RasterDraw()
        raster.scale_factor = (s, s)
        raster.extents = extents
        raster.draw_glyph(f.hb_font, gid)
        images.append(raster.render().buffer)

    # Threshold each pixel at half coverage, then count the pixels set
    # in exactly one image: XOR of the two as big integers.
    a, b = (int.from_bytes(img.translate(_HALF)) for img in images)
    return float((a ^ b).bit_count() * s * s)


# Byte map for `bytes.translate`: A8 coverage to 0 or 1.
_HALF = bytes(1 if v >= 128 else 0 for v in range(256))
