"""Which design-space locations to compare.

Per axis, the interesting values are: the axis ends and default, every
named-instance coordinate, and every place where a variation of either
font bends: the start, peak and end of every region (`gvar`, `cvar`,
and the variation stores of `HVAR`, `VVAR`, `MVAR` and `GDEF`), and
every bound of a `FeatureVariations` condition with the F2Dot14 step
just outside it, mapped back through `avar`. The locations are the
cross product of those values over the axes, from both fonts.

That grid is complete for the variations. Between its lines every
region's scalar is linear on each axis, so two fonts that agree at
every grid point agree there too (deltas, not the rounding of a
renderer). A condition is a step, not a slope: between two bounds of
either font every condition is on or off throughout, and the step next
to each bound lies in that stretch, so the grid holds one point of
each. What this module does not read, `avar` version 2 and condition
formats other than 1, `unsupported` names, and the diff reports it.

For Swinter that is `wght` 100..900 in steps of 100 times `opsz` 14 and
32: every named instance, its counterpart at the other `opsz` end, and
all six masters; its regions bend nowhere else.
"""

from __future__ import annotations

import itertools
from dataclasses import dataclass

import uharfbuzz as hb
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

    regions = font.tt["HVAR"].table.VarStore.VarRegionList.Region
    for region in regions:
        for (tag, *_), axis in zip(font.axes, region.VarRegionAxis,
                                   strict=True):
            if axis.PeakCoord != 0:
                out[tag].add(_to_user(font, tag, axis.PeakCoord))
    return out


def _bends(font: Font) -> dict[str, set[float]]:
    """Return, per axis, the user values where a variation bends.

    The start, peak and end of every variation region of the font and
    both bounds of every `FeatureVariations` condition.
    """

    tags = [tag for tag, *_ in font.axes]
    normalized: dict[str, set[float]] = {tag: set() for tag in tags}

    # Tuple variations: gvar per glyph, cvar for the control values.
    for tag in ("gvar", "cvar"):
        if tag not in font.tt:
            continue
        variations = font.tt[tag].variations
        tuples = (variations.values() if tag == "gvar"
                  else [variations])
        for glyph_tuples in tuples:
            for tv in glyph_tuples:
                for axis, coords in tv.axes.items():
                    normalized[axis].update(coords)

    # Variation stores: advances, metrics, anchors and carets.
    for tag in ("HVAR", "VVAR", "MVAR", "GDEF"):
        store = (getattr(font.tt[tag].table, "VarStore", None)
                 if tag in font.tt else None)
        if store is None:
            continue
        for region in store.VarRegionList.Region:
            for axis, ra in zip(tags, region.VarRegionAxis, strict=True):
                normalized[axis].update(
                    (ra.StartCoord, ra.PeakCoord, ra.EndCoord))

    # Feature variations: substitutions that switch on in a range.
    for tag in ("GSUB", "GPOS"):
        table = font.tt[tag].table if tag in font.tt else None
        records = getattr(getattr(table, "FeatureVariations", None),
                          "FeatureVariationRecord", None) or []
        for record in records:
            for cond in record.ConditionSet.ConditionTable:
                if cond.Format == 1:
                    normalized[tags[cond.AxisIndex]].update(_around(
                        cond.FilterRangeMinValue, cond.FilterRangeMaxValue))

    return {tag: {_to_user(font, tag, v) for v in values}
            for tag, values in normalized.items()}


def _around(*bounds: float) -> set[float]:
    """Each bound and the F2Dot14 step on either side, within -1..1."""

    step = 1 / 16384
    return {min(1.0, max(-1.0, b + d)) for b in bounds
            for d in (-step, 0.0, step)}


def unsupported(font: Font) -> list[str]:
    """What of the font's variations this module cannot sample.

    Each would leave locations unsampled where the font may change, so
    the diff reports them instead of passing.
    """

    out = []
    if "avar" in font.tt and getattr(font.tt["avar"], "majorVersion",
                                     1) >= 2:
        out.append("avar version 2: its mappings are not read")
    for tag in ("GSUB", "GPOS"):
        table = font.tt[tag].table if tag in font.tt else None
        records = getattr(getattr(table, "FeatureVariations", None),
                          "FeatureVariationRecord", None) or []
        formats = {cond.Format for record in records
                   for cond in record.ConditionSet.ConditionTable}
        for fmt in sorted(formats - {1}):
            out.append(f"{tag} FeatureVariations condition format {fmt}: "
                       "its bounds are not sampled")
    return out


def _to_user(font: Font, tag: str, value: float) -> float:
    """Map a normalized coordinate back to user space through `avar`.

    The user value is the roundest one that lands on the same F2Dot14
    step: ``wght=580`` rather than ``579.993`` for a stored 0.59998,
    when HarfBuzz takes 580 there.
    """

    avar = font.tt["avar"].segments.get(tag, {}) if "avar" in font.tt \
        else {}
    # The inverse of avar is the same map with keys and values swapped.
    inverse = {v: k for k, v in avar.items()}
    plain = piecewiseLinearMap(value, inverse) if inverse else value
    _, lo, default, hi = next(a for a in font.axes if a[0] == tag)
    user = default + plain * ((default - lo) if plain < 0 else
                              (hi - default))

    # HarfBuzz, which the comparison runs in, decides where a user value
    # lands; its rounding is not plain F2Dot14 rounding.
    step = _f2dot14(value)
    probe = hb.Font(font.hb_face)
    axis = [a[0] for a in font.axes].index(tag)
    for candidate in (round(user), round(user, 1), round(user, 2),
                      round(user, 3), user):
        probe.set_variations({tag: candidate})
        if _f2dot14(probe.get_var_coords_normalized()[axis]) == step:
            return float(candidate)
    return user


def _f2dot14(value: float) -> int:
    """The F2Dot14 step a normalized coordinate is stored as."""

    return round(value * 16384)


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
        for tag, bends in _bends(f).items():
            values.setdefault(tag, set()).update(bends)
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
