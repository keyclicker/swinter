"""The table gate: every positioning value of `GPOS`, glyph by glyph.

The shaping tests (`corpus`) prove what text does, but only for the
texts they set: a kerning pair that no text sets (`Corpus.settle`), or
one the merged recipes of a test miss, would change unseen. So the
values themselves are compared too, between glyphs paired by the glyph
map, at every compared location:

- pair positioning (kerning): the value of every pair of glyphs both
  fonts have;
- mark attachment, to bases and to marks: the offset of every mark on
  every base or mark;
- single positioning (`cpsp`): the value of every glyph.

Per feature and script system both fonts have, and per *lookup flags*:
lookups that skip other glyphs (marks, a mark filtering set) are told
apart from those that do not, since a pair kerned across marks is
another behaviour. HarfBuzz's rules are followed: in a lookup, the
first subtable that covers a pair applies, class kerning with its
class 0 too, and stops there; pair and single values add up over the
lookups; a mark takes the offset of the last lookup that attaches it.
A pair subtable with a second value format, even of zeros, makes
HarfBuzz skip the second glyph: it starts no pair of its own, so the
key of such a pair says it skips. A value with a variation is its
default plus the rounded delta, as HarfBuzz rounds it, per field.

Removed glyphs and features are not compared: only glyphs that both
fonts have, in features and systems both have. A value of a glyph
that stays is never what a removal takes out, so a difference here is
open.

What the gate does not model fails the diff, a record per font and
thing, so a font that gains one cannot pass unseen: lookups of other
types (cursive, contextual, attachment to ligatures), lookups that
only contextual ones call, `FeatureVariations`, a required feature.
Swinter has none of them. Device tables of sizes (hinting by pixels
per em) are counted, not compared; Swinter has none either.

`GDEF` classes are compared by `tables.check_gdef`.
"""

from __future__ import annotations

import math
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from typing import Any

import numpy as np
from fontTools.varLib.models import (
    normalizeLocation,
    piecewiseLinearMap,
    supportScalar,
)

from .font import Font, Location
from .glyphmap import GlyphMap
from .layout import nested_lookups
from .locations import NamedLocation
from .report import Difference, Report

EXTENSION = 9
"""The `GPOS` extension lookup type."""

SINGLE, PAIR, MARK_BASE, MARK_LIGATURE, MARK_MARK = 1, 2, 4, 5, 6
CATEGORY = {SINGLE: "single", PAIR: "pair", MARK_BASE: "mark",
            MARK_MARK: "mark"}
"""Lookup types the gate compares, by how their values combine."""

VALUE_FIELDS = ("XPlacement", "YPlacement", "XAdvance", "YAdvance")
DEVICE_OF = {"XPlacement": "XPlaDevice", "YPlacement": "YPlaDevice",
             "XAdvance": "XAdvDevice", "YAdvance": "YAdvDevice"}
SKIPS = "skips second glyph"
"""The last field of a pair value: how many of its records skip the
second glyph."""

FIELDS = {
    "single": VALUE_FIELDS,
    "pair": (*VALUE_FIELDS, *(f"{f}2" for f in VALUE_FIELDS), SKIPS),
    "mark": ("dx", "dy"),
}
"""What a value of each category holds; ``2`` is the second glyph's."""

IGNORE_FLAGS = 0x000E
MARK_FILTERING = 0x0010
MARK_ATTACHMENT = 0xFF00
"""Lookup flags that decide which glyphs a lookup skips."""

SIDES = ("font", "reference")

VARIATION_INDEX = 0x8000
"""`DeltaFormat` of a device table that is a variation index."""

FOLD_LIMIT = 1 << 62
"""Largest key `_combine` builds before it renumbers."""


# ---------------------------------------------------------------------------
# Values and their variations


Deltas = tuple[tuple[tuple, int], ...]
"""A variation, font-independent: ``((region, delta), ...)``, each
region as ``((axis, start, peak, end), ...)``, sorted."""

Field = tuple[int, Deltas]
"""One value field: its default and its variation."""


class Variations:
    """A font's variation store, read as `Deltas`, evaluated at
    locations as HarfBuzz evaluates it.

    Args:
        font: The font; `GDEF` holds the store `GPOS` refers to.
    """

    def __init__(self, font: Font) -> None:
        tt = font.tt
        self.axes = {a.axisTag: (a.minValue, a.defaultValue, a.maxValue)
                     for a in tt["fvar"].axes} if "fvar" in tt else {}
        self.avar = tt["avar"].segments if "avar" in tt else {}
        gdef = tt["GDEF"].table if "GDEF" in tt else None
        self.store = getattr(gdef, "VarStore", None)
        self.tags = [a.axisTag for a in tt["fvar"].axes] \
            if "fvar" in tt else []
        self._regions: list[tuple] = []
        if self.store is not None:
            for region in self.store.VarRegionList.Region:
                self._regions.append(tuple(
                    (tag, a.StartCoord, a.PeakCoord, a.EndCoord)
                    for tag, a in zip(self.tags, region.VarRegionAxis,
                                      strict=True)
                    if a.PeakCoord != 0))
        self._deltas: dict[int, Deltas] = {}
        self.sized: set[int] = set()

    def deltas(self, device) -> Deltas:
        """The variation a device table names; empty for none.

        A device table of sizes (hinting, by pixels per em) is not a
        variation: HarfBuzz applies it at those sizes only, and the
        gate does not compare it, but counts it (`sized`).
        """

        if device is None:
            return ()
        if device.DeltaFormat != VARIATION_INDEX:
            self.sized.add(id(device))
            return ()
        if self.store is None:
            return ()
        index = (device.StartSize << 16) | device.EndSize
        found = self._deltas.get(index)
        if found is None:
            data = self.store.VarData[device.StartSize]
            row = data.Item[device.EndSize]
            found = tuple(sorted(
                (self._regions[r], d)
                for r, d in zip(data.VarRegionIndex, row, strict=True) if d))
            self._deltas[index] = found
        return found

    def normalized(self, coords: Location) -> dict[str, float]:
        """User coordinates normalized, `avar` applied."""

        loc = normalizeLocation(
            {t: coords.get(t, d) for t, (_, d, _) in self.axes.items()},
            self.axes)
        return {t: _avar(v, self.avar.get(t)) for t, v in loc.items()}


def _avar(value: float, segments: dict[float, float] | None) -> float:
    return piecewiseLinearMap(value, segments) if segments else value


def _round(value: float) -> int:
    """Round as HarfBuzz rounds a delta: half away from zero."""

    return int(math.copysign(math.floor(abs(value) + 0.5), value))


def _field_at(f: Field, loc: dict[str, float]) -> int:
    default, deltas = f
    if not deltas:
        return default
    return default + _round(sum(
        d * supportScalar(loc, {t: (s, p, e) for t, s, p, e in region})
        for region, d in deltas))


# ---------------------------------------------------------------------------
# Records


@dataclass
class Records:
    """Every value record of both fonts, numbered once.

    A record is a value as a font states it, font-independent: equal
    records give equal values at every location. Two fonts are then
    compared by record numbers first, and by value only where the
    numbers differ.
    """

    keys: list[tuple] = field(default_factory=list)
    ids: dict[tuple, int] = field(default_factory=dict)

    def id(self, key: tuple | None) -> int:
        """The number of a record; -1 for one that changes nothing."""

        if key is None:
            return -1
        found = self.ids.get(key)
        if found is None:
            found = self.ids[key] = len(self.keys)
            self.keys.append(key)
        return found

    def value(self, ids: Iterable[int], category: str,
              loc: dict[str, float]) -> tuple[int, ...] | None:
        """The value of records combined as ``category`` combines them,
        at a normalized location; None for a mark attached by none."""

        ids = [i for i in ids if i >= 0]
        if category == "mark":
            if not ids:
                return None
            base, mark = self.keys[ids[-1]]
            return tuple(_field_at(b, loc) - _field_at(m, loc)
                         for b, m in zip(base, mark, strict=True))
        total = [0] * len(FIELDS[category])
        for i in ids:
            for k, f in enumerate(self.keys[i]):
                total[k] += _field_at(f, loc)
        return tuple(total)


def _value_key(record, variations: Variations) -> tuple | None:
    """A ValueRecord as a record key; None if it moves nothing."""

    if record is None:
        return None
    key = tuple((getattr(record, name, 0) or 0,
                 variations.deltas(getattr(record, DEVICE_OF[name], None)))
                for name in VALUE_FIELDS)
    return key if any(d or v for d, v in key) else None


def _pair_key(v1, v2, skips: bool, variations: Variations
              ) -> tuple | None:
    """A pair record as a record key; None if it changes nothing.

    Args:
        skips: The subtable has a second value format: HarfBuzz then
            skips the second glyph, whatever the values.
    """

    zero = ((0, ()),) * len(VALUE_FIELDS)
    a = _value_key(v1, variations) or zero
    b = _value_key(v2, variations) or zero
    if a == b == zero and not skips:
        return None
    return (*a, *b, (int(skips), ()))


def _anchor(anchor, variations: Variations) -> tuple[Field, Field] | None:
    if anchor is None:
        return None
    return ((anchor.XCoordinate,
             variations.deltas(getattr(anchor, "XDeviceTable", None))),
            (anchor.YCoordinate,
             variations.deltas(getattr(anchor, "YDeviceTable", None))))


# ---------------------------------------------------------------------------
# One font's lookups as matrices of record numbers


@dataclass
class Side:
    """One font, its glyphs placed at the indices both fonts share.

    Attributes:
        font: The font.
        index: Glyph name to its shared indices; glyphs the other font
            lacks are not in it. One per name, but in a model pass
            (`differing_cells`), where several glyphs of the font are
            compared with one glyph of the other.
        names: Shared index to this font's glyph name.
        variations: Its variation store.
    """

    font: Font
    index: dict[str, tuple[int, ...]]
    names: list[str]
    variations: Variations

    @property
    def lookups(self):
        return self.font.tt["GPOS"].table.LookupList.Lookup


def _subtables(lookup) -> Iterator[tuple[int, Any]]:
    for st in lookup.SubTable:
        if lookup.LookupType == EXTENSION:
            yield st.ExtensionLookupType, st.ExtSubTable
        else:
            yield lookup.LookupType, st


def _lookup_type(lookup) -> int:
    return next((t for t, _ in _subtables(lookup)), lookup.LookupType)


def _matrix(side: Side, lookup, rows: np.ndarray, cols: np.ndarray,
            records: Records) -> np.ndarray:
    """Record numbers of one lookup, -1 where it changes nothing.

    ``rows`` and ``cols`` are shared glyph indices: of first glyphs
    (glyph, base) and of second ones (next glyph, mark). The first
    subtable that covers a cell takes it.
    """

    row_of = {r: k for k, r in enumerate(rows.tolist())}
    col_of = {c: k for k, c in enumerate(cols.tolist())}
    out = np.full((len(rows), len(cols)), -1, dtype=np.int32)
    done = np.zeros(out.shape, dtype=bool)
    var = side.variations

    def rows_of(name: str) -> list[int]:
        return [row_of[i] for i in side.index.get(name, ())
                if i in row_of]

    def cols_of(name: str) -> list[int]:
        return [col_of[i] for i in side.index.get(name, ())
                if i in col_of]

    for kind, st in _subtables(lookup):
        if kind == SINGLE:
            covered = st.Coverage.glyphs
            values = [st.Value] * len(covered) if st.Format == 1 \
                else st.Value
            for name, value in zip(covered, values, strict=True):
                for i in rows_of(name):
                    if not done[i, 0]:
                        out[i, 0] = records.id(_value_key(value, var))
                        done[i, 0] = True

        elif kind == PAIR and st.Format == 1:
            for first, pairs in zip(st.Coverage.glyphs, st.PairSet,
                                    strict=True):
                for i in rows_of(first):
                    for rec in pairs.PairValueRecord:
                        for j in cols_of(rec.SecondGlyph):
                            if not done[i, j]:
                                out[i, j] = records.id(_pair_key(
                                    rec.Value1, getattr(rec, "Value2", None),
                                    bool(st.ValueFormat2), var))
                                done[i, j] = True

        elif kind == PAIR:
            cells = np.array([[records.id(_pair_key(
                c2.Value1, getattr(c2, "Value2", None),
                bool(st.ValueFormat2), var))
                for c2 in c1.Class2Record] for c1 in st.Class1Record],
                dtype=np.int32)
            class1 = st.ClassDef1.classDefs
            covered = [(i, class1.get(name, 0))
                       for name in st.Coverage.glyphs
                       for i in rows_of(name)]
            if not covered:
                continue
            class2 = st.ClassDef2.classDefs
            second = np.array([class2.get(side.names[c], 0)
                               for c in cols.tolist()], dtype=np.int64)
            index = np.array([i for i, _ in covered])
            block = cells[np.array([c for _, c in covered])][:, second]
            free = ~done[index]
            current = out[index]
            current[free] = block[free]
            out[index] = current
            done[index] = True

        elif kind in (MARK_BASE, MARK_MARK):
            if kind == MARK_BASE:
                marks, bases = st.MarkCoverage.glyphs, st.BaseCoverage.glyphs
                mark_records = st.MarkArray.MarkRecord
                base_anchors = [r.BaseAnchor for r in
                                st.BaseArray.BaseRecord]
            else:
                marks, bases = st.Mark1Coverage.glyphs, \
                    st.Mark2Coverage.glyphs
                mark_records = st.Mark1Array.MarkRecord
                base_anchors = [r.Mark2Anchor for r in
                                st.Mark2Array.Mark2Record]
            for base, anchors in zip(bases, base_anchors, strict=True):
                for i in rows_of(base):
                    for mark, rec in zip(marks, mark_records, strict=True):
                        anchor = anchors[rec.Class]
                        for j in cols_of(mark):
                            if anchor is None or done[i, j]:
                                continue
                            out[i, j] = records.id((
                                _anchor(anchor, var),
                                _anchor(rec.MarkAnchor, var)))
                            done[i, j] = True
    return out


def _combine(stacks: list[list[np.ndarray]], category: str
             ) -> list[np.ndarray]:
    """One key per cell and font from the lookups of a group: equal keys,
    equal values everywhere; 0 where no record applies.

    Pair and single values add up, so a cell's key is the set of its
    records whatever lookup holds them; a mark takes the last lookup's.
    """

    shape = stacks[0][0].shape
    if category == "mark":
        out = []
        for stack in stacks:
            key = np.full(shape, -1, dtype=np.int64)
            for m in stack:
                key = np.where(m >= 0, m, key)
            out.append(key + 1)
        return out

    depth = max(len(s) for s in stacks)
    layers = [np.sort(np.stack([*stack, *[np.full(shape, -1, np.int32)]
                                * (depth - len(stack))]), axis=0)
              .astype(np.int64) + 1 for stack in stacks]
    keys = [layer[0] for layer in layers]
    for k in range(1, depth):
        top = max(int(layer[k].max()) for layer in layers) + 1
        if (max(int(key.max()) for key in keys) + 1) * top >= FOLD_LIMIT:
            keys = _renumber(keys)
        keys = [key * top + layer[k]
                for key, layer in zip(keys, layers, strict=True)]
    return keys


def _renumber(keys: list[np.ndarray]) -> list[np.ndarray]:
    """The same keys, numbered from 0 jointly: equal stays equal."""

    joint = np.unique(np.concatenate([key.ravel() for key in keys]),
                      return_inverse=True)[1]
    return [part.reshape(key.shape) for part, key in
            zip(np.split(joint, len(keys)), keys, strict=True)]


# ---------------------------------------------------------------------------
# The gate


@dataclass
class _Group:
    """Lookups of both fonts that act alike: one feature, systems, kind
    of value and lookup flags."""

    feature: str
    category: str
    flags: int
    systems: list[str]
    lookups: tuple[list[int], list[int]]


Cell = tuple[str, str, str | None]
"""A compared value by the font's glyph names: ``(feature, first glyph,
second glyph or None)``."""


def check_gpos(font: Font, ref: Font, gmap: GlyphMap,
               locations: list[NamedLocation], tolerance: float,
               report: Report) -> dict[str, set[Cell]]:
    """Compare every positioning value of both fonts, glyph by glyph.

    Args:
        font: The font under test.
        ref: The reference.
        gmap: Pairs the glyphs; unpaired ones are not compared. A
            stand-in (`GlyphMap.stand`) is, and its records go by its
            own name.
        locations: Where to compare values that vary.
        tolerance: Largest difference per field that still matches,
            in font units.
        report: Gets one difference per feature, first glyph and lookup
            flags, and the coverage ``GPOS``.

    Returns:
        Per record id, the cells that differ, by the font's names.
    """

    if "GPOS" not in font.tt or "GPOS" not in ref.tt:
        return {}
    sides = _sides(font, ref, [(gmap.r2f[r], r) for r in sorted(gmap.r2f)]
                   + sorted(gmap.stand.items()))
    own = frozenset(font.glyph_order[f] for f in gmap.stand)
    unmodelled = {side: _unmodelled(s.font)
                  for side, s in zip(SIDES, sides, strict=True)}
    for side, things in unmodelled.items():
        for key, message in things.items():
            report.add(Difference(
                check="GPOS", id=f"GPOS:not-compared:{side}:{key}",
                message=f"{side}: {message}: not compared by the table "
                        "gate",
                detail={"side": side, "not_compared": key}))

    found: dict[str, Difference] = {}
    cells: dict[str, set[Cell]] = defaultdict(set)
    stats = {"pair": 0, "mark": 0, "single": 0}
    for group, first, second, loc, values, delta in _differing(
            sides, locations, tolerance, stats):
        diff = _add(found, sides, group, first, second, loc, values, delta,
                    own)
        cells[diff.id].add((group.feature, sides[0].names[first],
                            None if second is None
                            else sides[0].names[second]))

    for diff in found.values():
        report.add(diff)
    report.cover("GPOS", sum(stats.values()), "values, each everywhere",
                 pairs=stats["pair"], attachments=stats["mark"],
                 single=stats["single"], locations=len(locations),
                 not_compared={side: sorted(things)
                               for side, things in unmodelled.items()},
                 sized_device_tables_not_compared={
                     side: len(s.variations.sized)
                     for side, s in zip(SIDES, sides, strict=True)})
    return dict(cells)


def differing_cells(font: Font, ref: Font, pairs: list[tuple[int, int]],
                    locations: list[NamedLocation], tolerance: float,
                    feature: str) -> set[Cell]:
    """The cells of ``feature`` that differ when the font's glyphs are
    compared with the reference glyphs ``pairs`` gives them, ``(font
    gid, reference gid)``: a model pass, where several font glyphs may
    share one reference glyph (all accented G against the reference's
    plain one)."""

    if "GPOS" not in font.tt or "GPOS" not in ref.tt:
        return set()
    sides = _sides(font, ref, pairs)
    return {(group.feature, sides[0].names[first],
             None if second is None else sides[0].names[second])
            for group, first, second, *_ in _differing(
                sides, locations, tolerance, defaultdict(int),
                {feature})}


def _sides(font: Font, ref: Font, pairs: list[tuple[int, int]]
           ) -> list[Side]:
    """Both fonts' sides, a shared index per pair."""

    index: list[dict[str, list[int]]] = [defaultdict(list),
                                         defaultdict(list)]
    names: list[list[str]] = [[], []]
    for i, gids in enumerate(pairs):
        for k, (f, gid) in enumerate(zip((font, ref), gids, strict=True)):
            name = f.glyph_order[gid]
            index[k][name].append(i)
            names[k].append(name)
    return [Side(f, {n: tuple(v) for n, v in index[k].items()}, names[k],
                 Variations(f))
            for k, f in enumerate((font, ref))]


def _differing(sides: list[Side], locations: list[NamedLocation],
               tolerance: float, stats: dict[str, int],
               features: set[str] | None = None) -> Iterator[tuple]:
    """Every cell that differs, at each location where it does:
    ``(group, first, second or None, location, values, delta)``; counts
    the compared cells into ``stats`` by kind. Only ``features``, if
    given."""

    places = [(loc, [s.variations.normalized(loc.coords) for s in sides])
              for loc in locations]
    same_space = all(a == b for _, (a, b) in places)
    records = Records()
    for group in _groups(sides):
        if features is not None and group.feature not in features:
            continue
        stacks, rows, cols = _stacks(sides, group, records)
        if not rows.size or not cols.size:
            continue
        keys = _combine(stacks, group.category)
        either = (keys[0] > 0) | (keys[1] > 0)
        stats[group.category] += int(either.sum())
        suspect = keys[0] != keys[1]
        if not same_space:
            suspect |= either
        for i, p in zip(*np.nonzero(suspect), strict=True):
            cells = [[int(m[i, p]) for m in stack] for stack in stacks]
            second = None if group.category == "single" else int(cols[p])
            for loc_id, values, delta in _compare_cell(
                    group, cells, records, places, tolerance):
                yield group, int(rows[i]), second, loc_id, values, delta


def _groups(sides: list[Side]) -> list[_Group]:
    """The groups to compare: per feature both fonts have, distinct
    lookups per system both have, by kind of value and lookup flags.
    Lookups of other types are left out (`_unmodelled`)."""

    systems = [_systems(s.font) for s in sides]
    combos: dict[tuple, list[str]] = defaultdict(list)
    for system in sorted(systems[0].keys() & systems[1].keys()):
        mine, theirs = systems[0][system], systems[1][system]
        for tag in sorted(mine.keys() & theirs.keys()):
            combos[(tag, tuple(mine[tag]), tuple(theirs[tag]))].append(
                "/".join(system))

    groups = []
    for (tag, lf, lr), where in combos.items():
        by_sig: dict[tuple, tuple[list[int], list[int]]] = defaultdict(
            lambda: ([], []))
        for k, (side, indices) in enumerate(zip(sides, (lf, lr),
                                                strict=True)):
            for li in sorted(set(indices)):
                lookup = side.lookups[li]
                category = CATEGORY.get(_lookup_type(lookup))
                if category is None:
                    continue
                by_sig[(category, *_signature(side, lookup))][k].append(li)
        for (category, flags, *_), lookups in sorted(
                by_sig.items(), key=lambda kv: repr(kv[0])):
            groups.append(_Group(tag, category, flags, where, lookups))
    return groups


def _unmodelled(font: Font) -> dict[str, str]:
    """What of the font's `GPOS` the gate does not compare, by key."""

    table = font.tt["GPOS"].table
    lookups = table.LookupList.Lookup
    out = {}
    if getattr(table, "FeatureVariations", None) is not None:
        out["FeatureVariations"] = "FeatureVariations"
    for script in table.ScriptList.ScriptRecord:
        langs = [("dflt", script.Script.DefaultLangSys),
                 *((ls.LangSysTag.strip(), ls.LangSys)
                   for ls in script.Script.LangSysRecord)]
        for lang, langsys in langs:
            if langsys is not None and langsys.ReqFeatureIndex != 0xFFFF:
                where = f"{script.ScriptTag.strip()}/{lang}"
                out[f"required:{where}"] = f"required feature of {where}"
    used = {li for rec in table.FeatureList.FeatureRecord
            for li in rec.Feature.LookupListIndex}
    for li in sorted(used):
        kind = _lookup_type(lookups[li])
        if kind not in CATEGORY:
            out[f"lookup:{li}"] = f"lookup {li} of type {kind}"
    for li in sorted(nested_lookups("GPOS", lookups, EXTENSION) - used):
        out[f"lookup:{li}"] = f"lookup {li}, called from a contextual one"
    return out


def _systems(font: Font) -> dict[tuple[str, str], dict[str, list[int]]]:
    """Script and language system to feature tag to lookup indices."""

    table = font.tt["GPOS"].table
    out: dict[tuple[str, str], dict[str, list[int]]] = {}
    records = table.FeatureList.FeatureRecord
    for script in table.ScriptList.ScriptRecord:
        langs = [("dflt", script.Script.DefaultLangSys),
                 *((ls.LangSysTag.strip(), ls.LangSys)
                   for ls in script.Script.LangSysRecord)]
        for lang, langsys in langs:
            if langsys is None:
                continue
            features: dict[str, list[int]] = defaultdict(list)
            for fi in langsys.FeatureIndex:
                rec = records[fi]
                features[rec.FeatureTag] += rec.Feature.LookupListIndex
            out[(script.ScriptTag.strip(), lang)] = dict(features)
    return out


def _signature(side: Side, lookup) -> tuple:
    """What decides which glyphs a lookup skips: its flags and the
    shared indices of the glyphs it skips, as HarfBuzz reads them (the
    `GDEF` class of each glyph against the ignore flags, a mark outside
    the mark filtering set or the mark attachment class). Two fonts
    whose sets differ by name skip alike if they skip the same glyphs:
    a mark the set exempts and a glyph that is no mark are both set."""

    flags = lookup.LookupFlag
    kept = flags & (IGNORE_FLAGS | MARK_FILTERING | MARK_ATTACHMENT)
    gdef = side.font.tt["GDEF"].table if "GDEF" in side.font.tt else None
    if not kept or gdef is None or gdef.GlyphClassDef is None:
        return (kept, frozenset())
    classes = gdef.GlyphClassDef.classDefs
    ignored = {cls for bit, cls in ((0x2, 1), (0x4, 2), (0x8, 3))
               if flags & bit}
    marks = None
    if flags & MARK_FILTERING:
        cov = gdef.MarkGlyphSetsDef.Coverage[lookup.MarkFilteringSet]
        marks = set(cov.glyphs)
    elif flags & MARK_ATTACHMENT:
        cls = flags >> 8
        marks = {g for g, c in gdef.MarkAttachClassDef.classDefs.items()
                 if c == cls}
    skipped = frozenset(
        i for g, c in classes.items()
        if c in ignored or (c == 3 and marks is not None and g not in marks)
        for i in side.index.get(g, ()))
    return (kept, skipped)


def _stacks(sides: list[Side], group: _Group, records: Records
            ) -> tuple[list[list[np.ndarray]], np.ndarray, np.ndarray]:
    """Each font's matrices of the group's lookups, and the shared
    indices of their rows and columns."""

    firsts, seconds = _covered(sides, group)
    rows = np.array(sorted(firsts), dtype=np.int64)
    if group.category == "single":
        cols = np.zeros(1, dtype=np.int64)
    elif group.category == "pair":
        cols = np.arange(len(sides[0].names), dtype=np.int64)
    else:
        cols = np.array(sorted(seconds), dtype=np.int64)
    stacks = [[_matrix(side, side.lookups[li], rows, cols, records)
               for li in lookups]
              for side, lookups in zip(sides, group.lookups, strict=True)]
    for stack in stacks:
        if not stack:
            stack.append(np.full((len(rows), len(cols)), -1,
                                 dtype=np.int32))
    return stacks, rows, cols


def _covered(sides: list[Side], group: _Group) -> tuple[set[int],
                                                         set[int]]:
    """Shared indices of the first glyphs (glyph, base) and attaching
    marks that the group's lookups cover, in either font."""

    firsts, marks = set(), set()
    for side, lookups in zip(sides, group.lookups, strict=True):
        for li in lookups:
            for kind, st in _subtables(side.lookups[li]):
                if kind in (SINGLE, PAIR):
                    first, mark = st.Coverage, None
                elif kind == MARK_BASE:
                    first, mark = st.BaseCoverage, st.MarkCoverage
                else:
                    first, mark = st.Mark2Coverage, st.Mark1Coverage
                firsts |= {i for g in first.glyphs
                           for i in side.index.get(g, ())}
                if mark is not None:
                    marks |= {i for g in mark.glyphs
                              for i in side.index.get(g, ())}
    return firsts, marks


def _compare_cell(group: _Group, cells: list[list[int]], records: Records,
                  places, tolerance: float
                  ) -> list[tuple[str, dict[str, list], float]]:
    """Compare one cell, by its record numbers per font, at every
    location: ``(location id, values that differ, largest delta)`` where
    it differs.

    A mark attached by one font only differs, though an unattached mark
    sits where one attached at offset 0 would.
    """

    fields = FIELDS[group.category]
    out = []
    for loc, normalized in places:
        mine, theirs = (records.value(ids, group.category, norm)
                        for ids, norm in zip(cells, normalized, strict=True))
        zero = (0,) * len(fields)
        a, b = mine or zero, theirs or zero
        values = {f: [x, y] for f, x, y in zip(fields, a, b, strict=True)
                  if x != y}
        delta = max((abs(x - y) for f, (x, y) in values.items()
                     if f != SKIPS), default=0)
        if (mine is None) != (theirs is None):
            values["attached"] = [mine is not None, theirs is not None]
        elif delta <= tolerance and SKIPS not in values:
            continue
        out.append((loc.id, values, delta))
    return out


KIND_WORDS = {"pair": "kerns otherwise with",
              "mark": "carries marks otherwise:",
              "single": "is positioned otherwise"}


def _add(found: dict[str, Difference], sides: list[Side], group: _Group,
         first: int, second: int | None, location: str,
         values: dict[str, list], delta: float,
         own: frozenset[str] = frozenset()) -> Difference:
    """Add one cell at one location to its record: one per feature,
    first glyph (the base, for marks) and lookup flags; return it. The
    record goes by the reference's name of the first glyph, or by the
    font's where that is in ``own``; so does each second glyph."""

    def named(i: int) -> str:
        return sides[0].names[i] if sides[0].names[i] in own \
            else sides[1].names[i]

    name = named(first)
    key = f"GPOS:{group.feature}:{name}" + (
        f":flags={group.flags}" if group.flags else "")
    diff = found.get(key)
    if diff is None:
        font = sides[0].font
        cps = font.codepoints_of.get(font.gid_of[sides[0].names[first]], [])
        diff = found[key] = Difference(
            check="GPOS", id=key, message="",
            detail={
                "feature": group.feature,
                "kind": group.category,
                "flags": group.flags,
                "systems": group.systems,
                "glyph": {"font": sides[0].names[first],
                          "reference": sides[1].names[first],
                          "codepoints": [f"U+{cp:04X}" for cp in cps],
                          "chars": "".join(chr(cp) for cp in cps)},
                "seconds": [],
                "max_delta": 0,
            })
    detail = diff.detail
    other = None if second is None else named(second)
    if other is not None and other not in detail["seconds"]:
        detail["seconds"].append(other)
    detail["max_delta"] = max(detail["max_delta"], delta)
    detail["skips"] = detail.get("skips", False) or SKIPS in values
    entry = next((e for e in diff.locations if e["location"] == location),
                 None)
    if entry is None:
        entry = {"location": location, "cells": []}
        diff.locations.append(entry)
    entry["cells"].append([other, values])

    seconds = detail["seconds"]
    shown = " ".join(seconds[:6]) + (f" and {len(seconds) - 6} more"
                                    if len(seconds) > 6 else "")
    how = [f"by up to {detail['max_delta']:g} units"] \
        if detail["max_delta"] else []
    if detail["skips"]:
        how.append("skipping the second glyph otherwise")
    diff.message = (f"{group.feature}: {name} {KIND_WORDS[group.category]}"
                    + (f" {shown}" if seconds else "")
                    + (f", {', '.join(how)}" if how else ""))
    return diff
