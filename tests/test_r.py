"""The leg of R across optical sizes (SW-22)."""

from __future__ import annotations

import math

import pytest

from swinter.diff.font import Font
from swinter.geometry import flatten, ink_runs


def _turn(font: Font, weight: int, size: int) -> list[float]:
    """Outward travel per 80 units of descent, starting at the foot."""

    font.set_location({"wght": weight, "opsz": size})
    lines = flatten(font.outline(font.cmap[ord("R")]))
    slant = math.tan(math.radians(-font.tt["post"].italicAngle))

    def edge(y: int) -> float:
        return ink_runs(lines, "y", y)[-1][1] - y * slant

    return [edge(y) - edge(y + 80) for y in range(0, 320, 80)]


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_the_leg_turns_more_in_display(style, request):
    """Glide turns gradually. Bend starts closer to vertical and
    turns further. Halfway between the two, the outer edge still curves."""

    font = Font(request.getfixturevalue(style))
    for weight in range(100, 901, 100):
        text, mid, display = [_turn(font, weight, size)
                              for size in (14, 23, 32)]
        for foot, lower, upper, shoulder in (text, mid, display):
            assert foot > lower > upper > shoulder > 0

        assert text[-1] > mid[-1] > display[-1]
        assert text[0] < mid[0] < display[0]
        for a, b, c in zip(text, mid, display, strict=True):
            assert b == pytest.approx((a + c) / 2, abs=1)
