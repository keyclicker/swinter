"""Turn a source glyph into an outline and into numbers.

`build_shape` resolves components into outlines; `measure` returns what
an agent reasons with instead of reading pixels: every point with its
type and the metric line it sits on, the bounding box, side bearings,
anchors, where given cuts meet ink, and the dominant stroke widths.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from fontTools.pens.pointPen import PointToSegmentPen

from swinter.geometry import (
    Affine,
    Box,
    Ops,
    OpsPen,
    bounds,
    compose,
    flatten,
    ink_runs,
    is_flipped,
    reverse_ops,
    signed_area,
    split_contours,
    transform_ops,
    union,
)

from .sources import Component, GlyphSource, Metrics, Point, SourceError

MEASURE_TOLERANCE = 0.01
"""Flattening tolerance for measurements, in font units."""

STEM_CUTS = 48
"""Cuts per direction that `stems` samples."""

MAX_DEPTH = 8
"""Deepest component nesting followed before calling it a cycle."""


@dataclass
class Part:
    """A component, resolved into an outline in the glyph's space."""

    component: Component
    ops: Ops
    box: Box | None


@dataclass
class Shape:
    """A glyph as outlines: its own contours and its components.

    Attributes:
        name: Glyph name.
        own: The glyph's own contours.
        parts: Its components, nested ones resolved.
        missing: Component bases the source does not have.
    """

    name: str
    own: Ops
    parts: list[Part]
    missing: list[str]

    @property
    def ops(self) -> Ops:
        """Return everything the glyph inks, as one outline."""

        return [*self.own, *(op for part in self.parts for op in part.ops)]

    @property
    def box(self) -> Box | None:
        """Return the bounding box of the ink."""

        return union([bounds(self.own), *(p.box for p in self.parts)])


def contour_ops(points: list[Point]) -> Ops:
    """Return the segments of one UFO contour."""

    pen = OpsPen()
    point_pen = PointToSegmentPen(pen)
    point_pen.beginPath()
    for p in points:
        point_pen.addPoint((p.x, p.y), p.type, p.smooth)
    point_pen.endPath()
    return pen.ops


def build_shape(source: GlyphSource, name: str) -> Shape:
    """Return the outline of a glyph, components resolved.

    A mirrored component is drawn the other way round, as the build's
    `decomposeTransformedComponents` filter does, so it fills instead
    of cutting a hole.

    Raises:
        KeyError: The source has no such glyph.
        SourceError: Components nest deeper than `MAX_DEPTH`.
    """

    glyph = source.glyph(name)
    missing: list[str] = []

    def resolve(base: str, transform: Affine, depth: int) -> Ops:
        if depth > MAX_DEPTH:
            raise SourceError(f"{name}: components nest too deep at {base}")
        if not source.has(base):
            missing.append(base)
            return []
        inner = source.glyph(base)
        ops = [op for c in inner.contours for op in contour_ops(c)]
        if is_flipped(transform):
            ops = reverse_ops(ops)
        ops = transform_ops(ops, transform)
        for c in inner.components:
            ops += resolve(c.base, compose(transform, c.transform), depth + 1)
        return ops

    own = [op for c in glyph.contours for op in contour_ops(c)]
    parts = []
    for component in glyph.components:
        ops = resolve(component.base, component.transform, 1)
        parts.append(Part(component, ops, bounds(ops)))
    return Shape(name, own, parts, missing)


# ---------------------------------------------------------------------------
# Numbers


def num(value: float) -> float | int:
    """Round for reports: integers stay integers, the rest keep 0.01."""

    rounded = round(value, 2)
    return int(rounded) if rounded == int(rounded) else rounded


def box_json(box: Box | None) -> list | None:
    """Return a bounding box as ``[xMin, yMin, xMax, yMax]``."""

    return None if box is None else [num(v) for v in box]


def line_names(metrics: Metrics) -> dict[float, str]:
    """Return every height a point can sit on, with its name.

    The metric lines, and the far edge of each alignment zone as
    ``<line> overshoot``: Inter's zones run from a metric line to where
    round shapes end.
    """

    names = {value: name for name, value in metrics.lines.items()}
    for low, high in metrics.zones:
        for edge, other in ((low, high), (high, low)):
            if edge not in names and other in names:
                names[edge] = f"{names[other]} overshoot"
    return names


def zone_of(y: float, metrics: Metrics) -> str | None:
    """Return the name of the alignment zone ``y`` is strictly inside."""

    names = line_names(metrics)
    for low, high in metrics.zones:
        if low < y < high:
            base = names.get(low) or names.get(high) or f"{low:g}"
            return f"in {base.removesuffix(' overshoot')} zone"
    return None


def measure(source: GlyphSource, shape: Shape,
            cuts: list[tuple[str, float]]) -> dict:
    """Return the numbers of one glyph at one source.

    Args:
        source: Where the glyph comes from.
        shape: Its outline (`build_shape`).
        cuts: ``(axis, at)`` pairs to measure ink along; see
            `swinter.geometry.ink_runs`.
    """

    glyph = source.glyph(shape.name)
    metrics = source.metrics
    names = line_names(metrics)
    box = shape.box
    flat = flatten(shape.ops, MEASURE_TOLERANCE)

    contours = []
    index = 0
    for number, contour in enumerate(glyph.contours):
        ops = contour_ops(contour)
        area = signed_area(flatten(ops, MEASURE_TOLERANCE)[0])
        points = []
        for p in contour:
            point = {"i": index, "x": num(p.x), "y": num(p.y),
                     "type": p.type or "offcurve"}
            if p.smooth:
                point["smooth"] = True
            where = names.get(p.y) or zone_of(p.y, metrics)
            if where and p.type:
                point["on"] = where
            points.append(point)
            index += 1
        contours.append({
            "contour": number,
            "closed": contour[0].type != "move",
            "direction": direction(area),
            "area": num(area),
            "bbox": box_json(bounds(ops)),
            "points": points,
        })

    return {
        "glyph": glyph.name,
        "unicodes": [f"U+{cp:04X}" for cp in glyph.unicodes],
        "source": source.origin,
        "master": source.label,
        "location": {t: num(v) for t, v in source.location.items()},
        "advance": num(glyph.advance),
        "lsb": None if box is None else num(box[0]),
        "rsb": None if box is None else num(glyph.advance - box[2]),
        "bbox": box_json(box),
        "metrics": {
            "unitsPerEm": num(metrics.upm),
            **{k: num(v) for k, v in metrics.lines.items()},
            "zones": [[num(a), num(b)] for a, b in metrics.zones],
            "italicAngle": num(metrics.italic_angle),
            "declaredStems": metrics.stems,
        },
        "contours": contours,
        "components": [
            {"base": part.component.base,
             "transform": [num(v) for v in part.component.transform],
             "bbox": box_json(part.box)}
            for part in shape.parts
        ],
        "anchors": [{"name": a.name, "x": num(a.x), "y": num(a.y)}
                    for a in glyph.anchors],
        "guidelines": [
            {k: v for k, v in (("name", g.name), ("x", g.x), ("y", g.y),
                               ("angle", g.angle)) if v is not None}
            for g in (*glyph.guides, *metrics.guides)
        ],
        "stems": stems(flat, box),
        "cuts": [cut_json(flat, axis, at) for axis, at in cuts],
    }


def direction(area: float) -> str:
    """Name the way a contour of signed ``area`` runs, y up."""

    return "counter-clockwise" if area > 0 else "clockwise"


def contour_boxes(ops: Ops) -> list[dict]:
    """Return bounding box, direction and area of each contour.

    What a reference font may tell about its contours: sizes and
    places, no points.
    """

    out = []
    for contour in split_contours(ops):
        area = signed_area(flatten(contour, MEASURE_TOLERANCE)[0])
        out.append({"bbox": box_json(bounds(contour)),
                    "direction": direction(area), "area": num(area)})
    return out


def cut_json(flat, axis: str, at: float) -> dict:
    """Return where one cut meets ink, with the width of each run."""

    runs = ink_runs(flat, axis, at)
    return {
        "axis": axis,
        "at": num(at),
        "ink": [[num(a), num(b)] for a, b in runs],
        "widths": [num(b - a) for a, b in runs],
    }


def stems(flat, box: Box | None) -> dict:
    """Return the most common ink width across each direction.

    `STEM_CUTS` evenly spaced cuts cross the glyph each way. ``v`` is
    the commonest width of ink along horizontal cuts, which is the
    width of a vertical stem when the glyph has one; ``h`` the same
    along vertical cuts. ``share`` says how many of the ink runs had
    that width (within 2 units): near 1 for an ``l``, low for a glyph
    without straight strokes. A diagonal counts with the width the cut
    sees, not its true thickness.
    """

    out: dict = {"v": None, "h": None}
    if box is None:
        return out
    for key, axis, low, high in (("v", "y", box[1], box[3]),
                                 ("h", "x", box[0], box[2])):
        step = (high - low) / STEM_CUTS
        widths = [
            b - a
            for i in range(STEM_CUTS)
            for a, b in ink_runs(flat, axis, low + (i + 0.5) * step)
        ]
        if not widths:
            continue
        widths.sort()
        best: list[float] = []
        for i, w in enumerate(widths):
            group = [v for v in widths[i:] if v - w <= 2]
            if len(group) > len(best):
                best = group
        out[key] = {
            "width": num(best[len(best) // 2]),
            "share": round(len(best) / len(widths), 2),
        }
    return out


# ---------------------------------------------------------------------------
# Comparing two versions of a glyph


def compare(data: dict, other: dict, points: bool = True) -> dict:
    """Return what differs between two measured versions of a glyph.

    Both must be in the same units.

    Args:
        data: The glyph (`measure`).
        other: What to compare it with.
        points: Also compare points and anchors: one to one when the
            contours have the same structure, else only the structure
            is reported. Off for a reference font, which has neither.
    """

    out: dict = {}
    for key in ("advance", "lsb", "rsb"):
        if data[key] is not None and other[key] is not None:
            delta = num(data[key] - other[key])
            if delta:
                out[key] = delta
    if data["bbox"] and other["bbox"]:
        delta = [num(a - b)
                 for a, b in zip(data["bbox"], other["bbox"], strict=True)]
        if any(delta):
            out["bbox"] = delta

    if not points:
        return out

    mine = [p for c in data["contours"] for p in c["points"]]
    theirs = [p for c in other["contours"] for p in c["points"]]
    if [p["type"] for p in mine] == [p["type"] for p in theirs]:
        moved = [
            {"i": a["i"], "from": [b["x"], b["y"]], "to": [a["x"], a["y"]],
             "distance": num(math.hypot(a["x"] - b["x"], a["y"] - b["y"]))}
            for a, b in zip(mine, theirs, strict=True)
            if (a["x"], a["y"]) != (b["x"], b["y"])
        ]
        if moved:
            out["moved"] = moved
    else:
        out["structure"] = (
            f"{len(other['contours'])} contours, {len(theirs)} points "
            f"became {len(data['contours'])} contours, {len(mine)} points"
        )

    was = {a["name"]: (a["x"], a["y"]) for a in other["anchors"]}
    now = {a["name"]: (a["x"], a["y"]) for a in data["anchors"]}
    anchors = {
        name: {"from": was.get(name), "to": now.get(name)}
        for name in was.keys() | now.keys()
        if was.get(name) != now.get(name)
    }
    if anchors:
        out["anchors"] = dict(sorted(anchors.items()))
    return out
