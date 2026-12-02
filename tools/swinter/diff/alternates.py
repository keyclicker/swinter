"""Alternate lists of `aalt`, and what removals take out of them.

`aalt` collects, per glyph, the alternates of the features it names,
and its value picks one: `aalt=2` is the second. When a glyph or a
feature is removed, its entries leave those lists: `Shortened` names
them (`Shortened.left`), so that the reference with exactly those
removals (`swinter.diff.removals.expected_font`) can be shaped.

It also says whether the font's lists, per glyph, are the reference's
less those entries (`Shortened.disagree`), and, simulating HarfBuzz
on single and alternate substitutions (lookups in order, a single
substitution at any number, an alternate one by number, none past the
end), which glyphs with the same list give other results by number
(`Shortened.chained`, `Shortened.past_end`).

A change may rebuild `aalt` from other features (SW-113): `relisted`
writes the lists a font's own features give, joined in a given order,
into one alternate substitution, the way the build writes them
(`swinter.aalt`).
"""

from __future__ import annotations

import io
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field

from fontTools.ttLib import TTFont

from swinter import aalt

from .font import Font

# GSUB lookup types: single, alternate, extension.
SINGLE, ALTERNATE, EXTENSION = 1, 3, 7

AGGREGATE = frozenset({"aalt"})
"""Features made of other features' alternates. The OpenType spec
builds `aalt` from the features it names, so an entry it holds leaves
with the feature that offered it. Any other feature's entries are its
own: one leaves only with its glyph."""

Entry = tuple[int, list[int]]
"""Lookup type and output glyph ids: one for single, several for
alternate."""

Lookups = list[tuple[int, dict[int, Entry]]]
"""``(lookup index, glyph id -> entry)``, in lookup order."""


def _subtables(lookup) -> Iterable[tuple[int, object]]:
    for st in lookup.SubTable:
        if lookup.LookupType == EXTENSION:
            yield st.ExtensionLookupType, st.ExtSubTable
        else:
            yield lookup.LookupType, st


def _lookup_map(lookup, gid_of: dict[str, int]) -> dict[int, Entry] | None:
    """The entries of a single or alternate lookup; None for any other."""

    out: dict[int, Entry] = {}
    for kind, st in _subtables(lookup):
        if kind == SINGLE:
            pairs = ((g, (SINGLE, [x])) for g, x in st.mapping.items())
        elif kind == ALTERNATE:
            pairs = ((g, (ALTERNATE, list(xs)))
                     for g, xs in st.alternates.items())
        else:
            return None
        for g, (k, xs) in pairs:
            out.setdefault(gid_of[g], (k, [gid_of[x] for x in xs]))
    return out


def substitution_features(tt: TTFont) -> dict[str, Lookups]:
    """Every `GSUB` feature whose lookups are single or alternate only."""

    if "GSUB" not in tt:
        return {}
    gsub = tt["GSUB"].table
    gid_of = {name: i for i, name in enumerate(tt.getGlyphOrder())}
    indices: dict[str, set[int]] = {}
    for rec in gsub.FeatureList.FeatureRecord:
        indices.setdefault(rec.FeatureTag, set()).update(
            rec.Feature.LookupListIndex)

    out: dict[str, Lookups] = {}
    for tag, lis in indices.items():
        maps = [(li, _lookup_map(gsub.LookupList.Lookup[li], gid_of))
                for li in sorted(lis)]
        if all(m is not None for _, m in maps):
            out[tag] = maps
    return out


CONTEXTUAL = (5, 6)
"""GSUB contextual and chained contextual: they reach other lookups."""


def feature_outputs(tt: TTFont, tag: str) -> dict[str, list[str]]:
    """What a feature's single and alternate substitutions offer, per
    glyph name, in lookup order, without repeats or the glyph itself.

    Follows contextual lookups into the ones they apply, as `aalt`'s
    compiler does (`ordn` offers `ordfeminine` that way). For `aalt`,
    the entries of `aalt` itself; for the features `aalt` names, joined
    in their order, what those entries must be.
    """

    gsub = tt["GSUB"].table
    out: dict[str, list[str]] = {}

    def walk(li: int) -> None:
        for kind, st in _subtables(gsub.LookupList.Lookup[li]):
            if kind == SINGLE:
                pairs = ((g, [x]) for g, x in st.mapping.items())
            elif kind == ALTERNATE:
                pairs = st.alternates.items()
            else:
                if kind in CONTEXTUAL:
                    for nested in _nested(st):
                        walk(nested)
                continue
            for g, xs in pairs:
                have = out.setdefault(g, [])
                have += [x for x in xs if x != g and x not in have]

    for li in sorted({i for rec in gsub.FeatureList.FeatureRecord
                      if rec.FeatureTag == tag
                      for i in rec.Feature.LookupListIndex}):
        walk(li)
    return {g: xs for g, xs in out.items() if xs}


def _nested(subtable) -> list[int]:
    """Lookup indices a contextual subtable applies, in any format."""

    records = list(getattr(subtable, "SubstLookupRecord", None) or [])
    for attr in ("SubRuleSet", "SubClassSet", "ChainSubRuleSet",
                 "ChainSubClassSet"):
        for rule_set in getattr(subtable, attr, None) or []:
            if rule_set is None:
                continue
            for rule in (getattr(rule_set, "SubRule", None)
                         or getattr(rule_set, "SubClassRule", None)
                         or getattr(rule_set, "ChainSubRule", None)
                         or getattr(rule_set, "ChainSubClassRule", None)
                         or []):
                records += rule.SubstLookupRecord
    return [r.LookupListIndex for r in records]


def joined_lists(tt: TTFont, tags: Sequence[str]) -> aalt.Lists:
    """Per glyph name, what the features ``tags`` offer it, joined in
    that order, without repeats or the glyph itself (`feature_outputs`):
    the lists of an `aalt` that names them. A tag the font lacks offers
    nothing."""

    present = {rec.FeatureTag for rec in tt["GSUB"].table.FeatureList
               .FeatureRecord} if "GSUB" in tt else set()
    out: aalt.Lists = {}
    for tag in tags:
        if tag not in present:
            continue
        for g, xs in feature_outputs(tt, tag).items():
            have = out.setdefault(g, [])
            have += [x for x in xs if x != g and x not in have]
    return out


def relisted(font: Font, tags: Sequence[str]) -> Font:
    """``font`` with its `aalt` rewritten as one alternate substitution
    of `joined_lists` of ``tags``, a font in memory.

    Raises:
        ValueError: The font has no `aalt` (`swinter.aalt.write_lists`).
    """

    tt = TTFont(io.BytesIO(font.data))
    aalt.write_lists(tt, joined_lists(tt, tags))
    out = io.BytesIO()
    tt.save(out)
    return Font(font.path.with_name(f"{font.path.stem}-relisted.ttf"),
                out.getvalue())


def _offered_by(tt: TTFont) -> dict[tuple[int, int], set[str]]:
    """``(glyph, output) -> tags`` of the features that offer that
    output for that glyph, through nested contextual lookups too."""

    gid_of = {name: i for i, name in enumerate(tt.getGlyphOrder())}
    tags = {rec.FeatureTag for rec in tt["GSUB"].table.FeatureList
            .FeatureRecord}
    out: dict[tuple[int, int], set[str]] = {}
    for tag in sorted(tags):
        for g, xs in feature_outputs(tt, tag).items():
            for x in xs:
                out.setdefault((gid_of[g], gid_of[x]), set()).add(tag)
    return out


def simulate(lookups: Lookups, gid: int, value: int,
             seen: list[tuple[int, int]] | None = None) -> int:
    """The glyph that ``lookups`` turn ``gid`` into at ``value``.

    Args:
        seen: If given, collects ``(lookup index, glyph)`` of every
            entry the glyph met on its way.
    """

    for li, entries in lookups:
        entry = entries.get(gid)
        if entry is None:
            continue
        if seen is not None:
            seen.append((li, gid))
        kind, outs = entry
        if kind == SINGLE:
            gid = outs[0]
        elif 1 <= value <= len(outs):
            gid = outs[value - 1]
    return gid


@dataclass
class Shortened:
    """The `AGGREGATE` features of both fonts, and the reference's with
    the entries the removals took out.

    Attributes:
        ref: Reference features, by tag.
        font: The font's, by tag, in its own glyph ids.
        pruned: The reference's again, without removed entries.
        left: Per tag, ``(glyph, output)`` names of the entries that
            left, for `swinter.diff.removals.expected_font`.
        why: ``(glyph, output)`` names to what took the entry out:
            "removed", or "from pnum, removed".
        chained: Per tag, reference glyphs whose own list is the pruned
            reference's, but whose result within the list differs: in
            the reference one lookup fed the next.
        past_end: Same, for glyphs that differ only past the end of
            their list: a list of one, written as a single substitution,
            applies at every number.
    """

    ref: dict[str, Lookups]
    font: dict[str, Lookups]
    pruned: dict[str, Lookups] = field(default_factory=dict)
    left: dict[str, set[tuple[str, str]]] = field(default_factory=dict)
    why: dict[tuple[str, str], str] = field(default_factory=dict)
    chained: dict[str, set[int]] = field(default_factory=dict)
    past_end: dict[str, set[int]] = field(default_factory=dict)

    @classmethod
    def build(cls, font: TTFont, ref: TTFont, removed_glyphs: set[int],
              removed_features: set[str]) -> Shortened:
        """Prune the reference's `AGGREGATE` features of what was
        removed.

        An output leaves a glyph's list when it is a removed glyph, or
        when every other feature that offered it is a removed one.

        Args:
            removed_glyphs: Reference glyphs removed on purpose: only
                those may leave a list.
            removed_features: Reference features the font lacks.
        """

        ours = substitution_features(font)
        theirs = substitution_features(ref)
        out = cls({t: theirs[t] for t in AGGREGATE if t in theirs},
                  {t: ours[t] for t in AGGREGATE if t in ours})
        offered = _offered_by(ref)
        names = ref.getGlyphOrder()
        for tag, lookups in out.ref.items():
            if tag not in out.font:
                continue
            pruned: Lookups = []
            for li, entries in lookups:
                kept: dict[int, Entry] = {}
                for g, (kind, outs) in entries.items():
                    for x in outs:
                        why = _left(x, offered.get((g, x), set()) - {tag},
                                    removed_glyphs, removed_features)
                        if why:
                            pair = (names[g], names[x])
                            out.left.setdefault(tag, set()).add(pair)
                            out.why[pair] = why
                    rest = [x for x in outs
                            if (names[g], names[x]) not in out.why]
                    if rest:
                        kept[g] = (kind, rest)
                pruned.append((li, kept))
            out.pruned[tag] = pruned
        return out

    def disagree(self, f2r: dict[int, int]) -> dict[str, set[int]]:
        """Per tag, reference glyphs whose list in the font is not the
        pruned reference's, entry by entry; a glyph only one font
        lists counts too."""

        out: dict[str, set[int]] = {}
        for tag, pruned in self.pruned.items():
            own = _per_glyph(pruned)
            mine = {f2r.get(f, -1 - f): [f2r.get(x, -1 - x) for x in xs]
                    for f, xs in _per_glyph(self.font[tag]).items()}
            bad = {g for g in own.keys() | mine.keys()
                   if own.get(g) != mine.get(g)}
            if bad:
                out[tag] = bad
        return out

    def classify(self, f2r: dict[int, int], r2f: dict[int, int]) -> None:
        """Fill `chained` and `past_end`: glyphs whose own lists are
        right, as the font's equal the pruned reference's, but whose
        result at some number is not what the pruned lists give."""

        disagree = self.disagree(f2r)
        for tag, pruned in self.pruned.items():
            longest = max((len(outs) for _, entries in pruned
                           for _, outs in entries.values()), default=1)
            for g in _per_glyph(pruned).keys() - disagree.get(tag, set()):
                f = r2f.get(g)
                if f is None:
                    continue
                length = self._length(tag, g)
                bad = [v for v in range(1, longest + 2)
                       if f2r.get(self._run(self.font[tag], v, f))
                       != self._run(pruned, v, g)]
                if any(v <= length for v in bad):
                    self.chained.setdefault(tag, set()).add(g)
                elif bad:
                    self.past_end.setdefault(tag, set()).add(g)

    def _length(self, tag: str, g: int) -> int:
        """The longest pruned list ``g`` meets on its way: the numbers
        that name something for it."""

        seen: list[tuple[int, int]] = []
        self._run(self.pruned[tag], 1, g, seen)
        entries = dict(self.pruned[tag])
        return max((len(entries[li][at][1]) for li, at in seen), default=0)

    @staticmethod
    def _run(lookups: Lookups, value: int, gid: int, seen=None) -> int:
        """Apply a feature's lookups in lookup order."""

        for li, entries in lookups:
            gid = simulate([(li, entries)], gid, value, seen)
        return gid


def _per_glyph(lookups: Lookups) -> dict[int, list[int]]:
    """A glyph's outputs over all lookups, in lookup order."""

    out: dict[int, list[int]] = {}
    for _, entries in lookups:
        for g, (_, outs) in entries.items():
            out.setdefault(g, []).extend(outs)
    return out


def _left(output: int, others: set[str], removed_glyphs: set[int],
          removed_features: set[str]) -> str:
    """Why ``output`` left an alternate list; empty if it stays.

    Args:
        others: The other features that offered it for that glyph.
    """

    if output in removed_glyphs:
        return "removed"
    if others and others <= removed_features:
        return f"from {' '.join(sorted(others))}, removed"
    return ""
