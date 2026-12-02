"""`aalt` as one alternate substitution: each glyph its own list.

`aalt` offers, per glyph, the alternates of the features it names, and
its value picks one: `aalt=2` is the second. HarfBuzz applies a single
substitution at every value and lets one lookup's output feed the next,
so only one alternate substitution of every list gives each number the
glyph's own entry and nothing past the end of its list (SW-190).

`read_lists` reads what a compiled `aalt` lists, `write_lists` puts lists
into one lookup. The build joins `fontc`'s two lookups so
(`swinter.build.join_aalt`); `swinter diff --aalt` writes the lists a
reference's features give (`swinter.diff.alternates.relisted`).
"""

from __future__ import annotations

from fontTools import subset  # noqa: F401  (adds `subset_lookups`)
from fontTools.otlLib.builder import buildAlternateSubstSubtable
from fontTools.ttLib import TTFont

SINGLE, ALTERNATE, EXTENSION = 1, 3, 7
"""`GSUB` lookup types."""

TAG = "aalt"

Lists = dict[str, list[str]]
"""Glyph name to its alternates, in order."""


def lookups_of(tt: TTFont) -> list[int]:
    """The lookup indices of `aalt`, sorted; empty if it has none.

    Raises:
        ValueError: Its records name other lookups in different
            languages, or share one with another feature.
    """

    if "GSUB" not in tt:
        return []
    records = tt["GSUB"].table.FeatureList.FeatureRecord
    named = [sorted(r.Feature.LookupListIndex) for r in records
             if r.FeatureTag == TAG]
    if not named:
        return []
    if any(n != named[0] for n in named):
        raise ValueError("aalt names other lookups per language")
    shared = set(named[0]) & {i for r in records if r.FeatureTag != TAG
                              for i in r.Feature.LookupListIndex}
    if shared:
        raise ValueError(f"aalt shares lookups {sorted(shared)}")
    return named[0]


def read_lists(tt: TTFont) -> Lists:
    """What the compiled `aalt` lists, per glyph, its lookups joined in
    order.

    Raises:
        ValueError: A lookup of another type than single or alternate, a
            glyph in two lookups, or what `lookups_of` raises.
    """

    gsub = tt["GSUB"].table if "GSUB" in tt else None
    lists: Lists = {}
    for index in lookups_of(tt):
        for kind, st in _subtables(gsub.LookupList.Lookup[index]):
            if kind == SINGLE:
                found = {g: [x] for g, x in st.mapping.items()}
            elif kind == ALTERNATE:
                found = {g: list(xs) for g, xs in st.alternates.items()}
            else:
                raise ValueError(f"aalt lookup {index} is of type {kind}")
            for glyph, alternates in found.items():
                if glyph in lists:
                    raise ValueError(f"aalt lists {glyph} twice")
                lists[glyph] = alternates
    return lists


def write_lists(tt: TTFont, lists: Lists) -> None:
    """Make `aalt` one alternate substitution holding ``lists``, in the
    place of its first lookup; its other lookups go, and every index
    into the lookup list follows.

    Raises:
        ValueError: The font has no `aalt`, or what `lookups_of` raises.
    """

    first, *rest = lookups_of(tt) or [None]
    if first is None:
        raise ValueError("no aalt to write")
    gsub = tt["GSUB"].table
    lookup = gsub.LookupList.Lookup[first]
    lookup.LookupType = ALTERNATE
    lookup.SubTable = [buildAlternateSubstSubtable(
        {g: xs for g, xs in lists.items() if xs})]
    lookup.SubTableCount = 1
    for record in gsub.FeatureList.FeatureRecord:
        if record.FeatureTag == TAG:
            record.Feature.LookupListIndex = [first]
            record.Feature.LookupCount = 1
    if rest:
        keep = [i for i in range(len(gsub.LookupList.Lookup))
                if i not in rest]
        tt["GSUB"].subset_lookups(keep)


def _subtables(lookup):
    """``(type, subtable)`` of each subtable, extensions unwrapped."""

    for st in lookup.SubTable:
        if lookup.LookupType == EXTENSION:
            yield st.ExtensionLookupType, st.ExtSubTable
        else:
            yield lookup.LookupType, st
