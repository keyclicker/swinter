"""Which design-space locations to compare.

Per axis, the interesting values are: the axis ends and default, every
named-instance coordinate, and every master position (peaks of the
`HVAR` regions, mapped back through `avar`). The locations are the
cross product of those values over the axes, from both fonts.

For Inter that is `wght` 100..900 in steps of 100 times `opsz` 14 and
32: every named instance, its counterpart at the other `opsz` end, and
all six masters.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

from fontTools.varLib.models import piecewiseLinearMap

from .font import Font, Location


@dataclass
class NamedLocation:
    """A location with its labels.

    Attributes:
        coords: User coordinates per axis tag.
        masters: True when every coordinate is a master position.
        instances: Names of named instances at exactly this location,
            ``font:`` or ``reference:`` prefixed when only one has it.
    """

    coords: Location
    masters: bool
    instances: list[str]

    @property
    def id(self) -> str:
        """Stable key, ``opsz=14,wght=700``."""

        return ",".join(f"{t}={_fmt(v)}" for t, v in self.coords.items())

    def to_json(self) -> dict:
        """Return the location as plain JSON data."""

        return {
            "id": self.id,
            "coords": self.coords,
            "master": self.masters,
            "instances": self.instances,
        }


def _fmt(value: float) -> str:
    """Format a coordinate without a useless ``.0``."""

    return f"{value:g}"


def _master_positions(font: Font) -> dict[str, set[float]]:
    """Return user-space master positions per axis, from `HVAR`."""

    out: dict[str, set[float]] = {tag: set() for tag, *_ in font.axes}
    if "HVAR" not in font.tt:
        return out

    avar = font.tt["avar"].segments if "avar" in font.tt else {}
    regions = font.tt["HVAR"].table.VarStore.VarRegionList.Region
    for region in regions:
        for (tag, lo, default, hi), axis in zip(
            font.axes, region.VarRegionAxis, strict=True
        ):
            peak = axis.PeakCoord
            if peak == 0:
                continue

            # Undo avar: its inverse is the same map with keys and values
            # swapped.
            inverse = {v: k for k, v in avar.get(tag, {}).items()}
            peak = piecewiseLinearMap(peak, inverse) if inverse else peak
            user = default + peak * ((default - lo) if peak < 0 else
                                     (hi - default))
            out[tag].add(round(user, 3))
    return out


def _instances(font: Font) -> list[tuple[Location, str]]:
    """Return ``(coords, subfamily name)`` for each named instance."""

    if "fvar" not in font.tt:
        return []
    name = font.tt["name"]
    return [
        (dict(i.coordinates), name.getDebugName(i.subfamilyNameID) or "?")
        for i in font.tt["fvar"].instances
    ]


def compare_locations(font: Font, ref: Font) -> list[NamedLocation]:
    """Return the locations to compare the two fonts at.

    Axes are taken from the reference; a font with other axes is
    reported by the `fvar` check, not here.
    """

    if not ref.axes:
        return [NamedLocation({}, True, [])]

    values: dict[str, set[float]] = {}
    masters: dict[str, set[float]] = {}
    for f in (font, ref):
        for tag, lo, default, hi in f.axes:
            values.setdefault(tag, set()).update((lo, default, hi))
            masters.setdefault(tag, set()).update((lo, default, hi))
        for tag, positions in _master_positions(f).items():
            values.setdefault(tag, set()).update(positions)
            masters.setdefault(tag, set()).update(positions)
        for coords, _ in _instances(f):
            for tag, v in coords.items():
                values.setdefault(tag, set()).add(v)

    tags = [tag for tag, *_ in ref.axes]
    font_instances = _instances(font)
    ref_instances = _instances(ref)

    out = []
    for combo in itertools.product(*(sorted(values[t]) for t in tags)):
        coords = dict(zip(tags, combo, strict=True))
        names = []
        for coords_f, name_f in font_instances:
            if coords_f == coords:
                both = any(c == coords and n == name_f
                           for c, n in ref_instances)
                names.append(name_f if both else f"font:{name_f}")
        for coords_r, name_r in ref_instances:
            if coords_r == coords and not any(
                c == coords and n == name_r for c, n in font_instances
            ):
                names.append(f"reference:{name_r}")
        is_master = all(coords[t] in masters[t] for t in tags)
        out.append(NamedLocation(coords, is_master, names))
    return out
