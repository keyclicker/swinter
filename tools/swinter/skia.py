"""skia-pathops, with the workaround every caller needs.

skia fails on some float paths with close control points (skia bug
11958). Rounding the points to integers first works around it, as
fontTools' `removeOverlaps` does. `robust` is the one place that does
it; the result is then off by up to half a unit per point.
"""

from __future__ import annotations

from collections.abc import Callable

import pathops


def robust(operation: Callable[..., pathops.Path], *paths: pathops.Path,
           **options) -> pathops.Path:
    """Run a skia operation; if skia fails, run it on rounded paths.

    Args:
        operation: `pathops.simplify`, `pathops.op` or the like.
        paths: The paths it takes, in its order.
        options: Its keyword arguments, ``operator`` for `pathops.op`.

    Raises:
        pathops.PathOpsError: skia fails on the rounded paths too.
    """

    try:
        return operation(*paths, **options)
    except pathops.PathOpsError:
        return operation(*(rounded(p) for p in paths), **options)


def rounded(path: pathops.Path) -> pathops.Path:
    """Return ``path`` with every point on the integer grid."""

    out = pathops.Path(fillType=path.fillType)
    for verb, points in path:
        out.add(verb, *((round(x), round(y)) for x, y in points))
    return out
