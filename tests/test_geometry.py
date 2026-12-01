"""Outline operations and what is measured on them."""

from __future__ import annotations

import pytest

from swinter.geometry import (
    OpsPen,
    bounds,
    compose,
    flatten,
    ink_runs,
    is_flipped,
    reverse_ops,
    signed_area,
    transform_ops,
)


def _box(x0, y0, x1, y1, clockwise=False):
    """A closed box as operations, counter-clockwise by default."""

    corners = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    if clockwise:
        corners.reverse()
    return [("M", (corners[0],)), *(("L", (p,)) for p in corners[1:]),
            ("Z", ())]


def test_pen_splits_long_curves_into_single_segments():
    pen = OpsPen()
    pen.moveTo((0, 0))
    pen.qCurveTo((0, 100), (100, 100), (100, 0))  # two implied curves
    pen.curveTo((120, -50), (180, -50), (200, 0))
    pen.closePath()

    assert [op for op, _ in pen.ops] == ["M", "Q", "Q", "C", "Z"]
    assert all(len(pts) == 2 for op, pts in pen.ops if op == "Q")


def test_bounds_include_the_bulge_of_a_curve():
    # A quarter circle of radius 100: control points reach 100 too, but
    # a flatter curve must not be measured by its control points.
    ops = [("M", ((0, 0),)), ("C", ((0, 80), (100, 80), (100, 0))),
           ("Z", ())]

    assert bounds(ops) == pytest.approx((0, 0, 100, 60))


def test_flatten_stays_within_its_tolerance():
    ops = [("M", ((0, 0),)), ("C", ((0, 80), (100, 80), (100, 0))),
           ("Z", ())]
    (line,) = flatten(ops, 0.01)

    assert max(y for _, y in line) == pytest.approx(60, abs=0.01)
    assert line[0] == (0, 0) and line[-1] == (100, 0)


def test_area_sign_tells_the_direction():
    (ccw,) = flatten(_box(0, 0, 10, 20))
    (cw,) = flatten(_box(0, 0, 10, 20, clockwise=True))

    assert signed_area(ccw) == 200
    assert signed_area(cw) == -200
    assert signed_area(flatten(reverse_ops(_box(0, 0, 10, 20)))[0]) == -200


def test_ink_runs_follow_the_nonzero_rule():
    # Two overlapping boxes drawn the same way are one piece of ink; a
    # box drawn the other way round inside is a counter.
    overlap = flatten(_box(0, 0, 100, 100) + _box(50, 0, 150, 100))
    counter = flatten(_box(0, 0, 100, 100)
                      + _box(40, 40, 60, 60, clockwise=True))

    assert ink_runs(overlap, "y", 50) == [(0, 150)]
    assert ink_runs(counter, "y", 50) == [(0, 40), (60, 100)]
    assert ink_runs(counter, "y", 20) == [(0, 100)]
    assert ink_runs(counter, "x", 50) == [(0, 40), (60, 100)]
    assert ink_runs(counter, "y", 500) == []


def test_an_edge_on_the_cut_counts_for_the_side_above():
    box = flatten(_box(0, 0, 100, 100))

    assert ink_runs(box, "y", 0) == [(0, 100)]
    assert ink_runs(box, "y", 100) == []


def test_transforms_compose_and_flip():
    move = (1, 0, 0, 1, 10, 20)
    mirror = (-1, 0, 0, 1, 0, 0)

    assert compose(move, mirror) == (-1, 0, 0, 1, 10, 20)
    assert is_flipped(mirror) and not is_flipped(move)
    assert transform_ops(_box(0, 0, 1, 1), move)[0] == ("M", ((10, 20),))
