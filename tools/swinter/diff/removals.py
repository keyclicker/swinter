"""What the font dropped, and which differences follow from the drop.

A change that removes glyphs, code points or features changes every
test that touched them: a feature test of a dropped feature, a kerning
pair with a dropped private-use character, a mark on a dropped
alternate. Thousands of records, each true, and among them must stand
out what a removal does not explain: a glyph that stays and moved, a
default text that shapes otherwise, a kept switch that stopped.

The rule: a difference follows from the removals only by an exact
derivation; where there is none, it stays open.

- A removed glyph is *intended* only if nothing that stays reached it in
  the reference: text outside the private-use areas, through every
  feature both fonts have but `aalt`, and components (`kept_reach`).
  One that something kept reached is *lost*: it stays open.
- The *expected font* is the reference with exactly the removals
  applied (`expected_font`): without the intended glyphs, the removed
  features and the removed private-use code points, and with the
  `aalt` entries they took out (`alternates.Shortened`). A shaping,
  kerning or mark test follows from the removals when the font sets
  it, glyphs and positions, as the expected font does, at every
  location where it differs from the reference.
- Tables the removals change by themselves (feature lists and names, a
  dead lookup, the average advance) are derived in
  `Removals.explain_tables`.

What is open, but whose mechanism the tool can derive without a
removal, gets a *cause* (`shaping.ShapingComparison`): the record stays
open and says why.

With a promotion (`promotions`), the expected font keeps the promoted
features and is shaped with them on; a reference glyph the promotion
replaces everywhere (the old `a`) is *replaced*: intended, and kept in
the expected font, which still passes through it. A test the font sets
as expected follows from the promotion where the promotion touched its
glyphs (``promoted``).
"""

from __future__ import annotations

import bisect
import io
import unicodedata
from collections.abc import Iterable
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

from fontTools import subset
from fontTools.misc.xmlWriter import XMLWriter
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables

from .alternates import AGGREGATE, EXTENSION, SINGLE, Shortened
from .corpus import Run
from .font import Font
from .glyphmap import GlyphMap
from .report import Difference, Report

if TYPE_CHECKING:
    from .promotions import Promotion
    from .shaping import RunResult

PARAM_NAME_FIELDS = ("UINameID", "FeatUILabelNameID",
                     "FeatUITooltipTextNameID", "SampleTextNameID",
                     "FirstParamUILabelNameID")
"""FeatureParams fields that hold a name id."""


def is_private_use(cp: int) -> bool:
    """True for a code point of a private-use area."""

    return unicodedata.category(chr(cp)) == "Co"


def layout_features(font: Font) -> set[str]:
    """Every `GSUB` and `GPOS` feature tag of the font."""

    tags = set()
    for table in ("GSUB", "GPOS"):
        if table in font.tt:
            records = font.tt[table].table.FeatureList.FeatureRecord
            tags |= {rec.FeatureTag for rec in records}
    return tags


def kept_reach(ref: Font, kept: set[str],
               through: dict[int, int] | None = None) -> set[int]:
    """Reference glyphs that what stays reaches.

    The closure of fontTools' subsetter: every code point outside the
    private-use areas, through the ``kept`` features (all lookup types,
    contexts included) and components. It may reach more than text can,
    never less: a glyph it misses is one nothing kept can show. Under a
    promotion, a code point starts from the glyph the promotion shows
    for it (``through``): the components of the old `ą` reach nothing.
    """

    tt = TTFont(io.BytesIO(ref.data))
    options = subset.Options()
    options.layout_features = sorted(kept)
    options.layout_scripts = ["*"]
    options.glyph_names = True
    options.notdef_outline = True
    subsetter = subset.Subsetter(options)
    plain = [cp for cp in ref.cmap if not is_private_use(cp)]
    if through:
        subsetter.populate(glyphs=sorted({
            ref.glyph_order[through.get(ref.cmap[cp], ref.cmap[cp])]
            for cp in plain}))
    else:
        subsetter.populate(unicodes=plain)
    subsetter.subset(tt)
    return {ref.gid_of[name] for name in tt.getGlyphOrder()}


def expected_font(ref: Font, intended: Iterable[int],
                  codepoints: Iterable[int], features: Iterable[str],
                  left: dict[str, set[tuple[str, str]]],
                  twins: dict[str, dict[int, int]] | None = None) -> Font:
    """The reference with exactly the removals applied.

    fontTools' subsetter, without closure and with the glyph ids kept,
    drops the ``intended`` glyphs and every rule that names them, the
    ``codepoints`` from `cmap`, and every feature but ``features``;
    then the ``left`` entries of the `AGGREGATE` features go. Each
    promoted tag's ``twins`` (`promotions.Promotion.twins`) become a
    single substitution of that tag, after every other lookup.

    Raises:
        ValueError: An `AGGREGATE` feature shares a lookup with another
            feature: taking entries out would change that one too.
    """

    tt = TTFont(io.BytesIO(ref.data))
    options = subset.Options()
    options.layout_features = sorted(features)
    options.layout_scripts = ["*"]
    options.layout_closure = False
    options.retain_gids = True
    options.glyph_names = True
    options.notdef_outline = True
    options.name_IDs = ["*"]
    options.name_languages = ["*"]
    options.hinting = True
    options.legacy_kern = True
    gone, unmapped = set(intended), set(codepoints)
    subsetter = subset.Subsetter(options)
    subsetter.populate(
        glyphs=[n for i, n in enumerate(ref.glyph_order) if i not in gone],
        unicodes=[cp for cp in ref.cmap if cp not in unmapped])
    subsetter.subset(tt)
    # The subsetter keeps a kept glyph's code points, removed or not.
    for table in tt["cmap"].tables:
        if table.isUnicode() and table.format != 14:
            table.cmap = {cp: g for cp, g in table.cmap.items()
                          if cp not in unmapped}
    _take_out(tt, left)
    _add_twins(tt, ref, twins or {})

    out = io.BytesIO()
    tt.save(out)
    return Font(ref.path.with_name(f"{ref.path.stem}-expected.ttf"),
                out.getvalue())


def _add_twins(tt: TTFont, ref: Font,
               twins: dict[str, dict[int, int]]) -> None:
    """Append one lookup per tag that turns X.f into its twin Y.f."""

    if "GSUB" not in tt:
        return
    gsub = tt["GSUB"].table
    lookups = gsub.LookupList.Lookup
    for tag, pairs in sorted(twins.items()):
        sub = otTables.SingleSubst()
        sub.mapping = {ref.glyph_order[x]: ref.glyph_order[y]
                       for x, y in pairs.items()}
        lookup = otTables.Lookup()
        lookup.LookupType, lookup.LookupFlag = SINGLE, 0
        lookup.SubTable, lookup.SubTableCount = [sub], 1
        lookups.append(lookup)
        gsub.LookupList.LookupCount = len(lookups)
        for rec in gsub.FeatureList.FeatureRecord:
            if rec.FeatureTag == tag:
                rec.Feature.LookupListIndex.append(len(lookups) - 1)
                rec.Feature.LookupCount += 1


def _take_out(tt: TTFont, left: dict[str, set[tuple[str, str]]]) -> None:
    """Delete ``left`` entries from the lookups of their features."""

    if "GSUB" not in tt:
        return
    gsub = tt["GSUB"].table
    used: dict[int, set[str]] = {}
    for rec in gsub.FeatureList.FeatureRecord:
        for li in rec.Feature.LookupListIndex:
            used.setdefault(li, set()).add(rec.FeatureTag)
    for li, tags in sorted(used.items()):
        pairs = set().union(*(left.get(tag, set()) for tag in tags))
        if not pairs:
            continue
        if len(tags) > 1:
            raise ValueError(f"GSUB lookup {li} serves {sorted(tags)}")
        lookup = gsub.LookupList.Lookup[li]
        for st in lookup.SubTable:
            kind = lookup.LookupType
            if kind == EXTENSION:
                kind, st = st.ExtensionLookupType, st.ExtSubTable
            if kind == SINGLE:
                st.mapping = {g: x for g, x in st.mapping.items()
                              if (g, x) not in pairs}
            else:
                alts = {g: [x for x in xs if (g, x) not in pairs]
                        for g, xs in st.alternates.items()}
                st.alternates = {g: xs for g, xs in alts.items() if xs}


@dataclass(frozen=True, eq=False)
class Removals:
    """What the reference has and the font does not.

    Attributes:
        glyphs: Reference glyph ids that pair with no glyph of the font.
        intended: Of them, those nothing that stays reached; the others
            are lost.
        codepoints: Code points only the reference maps; only the
            private-use ones count as removals, the others are lost.
        features: Feature tags only the reference has.
        feature_names: The reference's names of those features
            (`ssNN` names, `cvNN` labels).
        gmap: The glyph map the removals were read off.
        shortened: The `AGGREGATE` features, with the entries the
            removals took out.
        expected: The reference with exactly the removals applied, in
            the reference's glyph ids (`expected_font`).
        twinned: The expected font with the promotion's twins too
            (`promotions.Promotion.twins`): what the font sets where it
            combines a new default with another switch on purpose, as
            the reference never did; None without twins.
        disagree: Per `AGGREGATE` tag, reference glyphs whose list in
            the font is not the expected one.
        promotion: The reference features the font made its default, if
            any; the expected font is shaped with them (`expected_run`).
        replaced: Of `intended`, the reference glyphs the promotion shows
            another glyph for, wherever they show.
        switched_names: The names the FeatureParams of a promoted tag
            the font switches back with, or of a back tag
            (`promotions.Promotion.back`), give in either font, to the
            tag: the switch now says what it brings back.
    """

    glyphs: frozenset[int]
    intended: frozenset[int]
    codepoints: frozenset[int]
    features: frozenset[str]
    feature_names: frozenset[str] = frozenset()
    gmap: GlyphMap | None = None
    shortened: Shortened | None = None
    expected: Font | None = None
    twinned: Font | None = None
    disagree: dict[str, set[int]] = field(default_factory=dict)
    promotion: Promotion | None = None
    replaced: frozenset[int] = frozenset()
    switched_names: dict[str, str] = field(default_factory=dict)

    @classmethod
    def find(cls, font: Font, ref: Font, gmap: GlyphMap,
             promotion: Promotion | None = None,
             through: dict[int, int] | None = None) -> Removals:
        """Read the removals off two fonts and their glyph map.

        Args:
            promotion: Reference features the font made its default.
            through: Reference glyph to the one the promotion shows in
                its place (`promotions.Promotion.through`).
        """

        glyphs = frozenset(r for r in range(len(ref.glyph_order))
                           if r not in gmap.r2f)
        features = frozenset(layout_features(ref) - layout_features(font))
        promoted = promotion.tags if promotion else frozenset()
        replaced = frozenset(glyphs & (through or {}).keys())
        # `aalt` holds the removed features' outputs too: what it alone
        # reached went with them.
        kept = layout_features(ref) & layout_features(font) - AGGREGATE
        dropped = glyphs - kept_reach(ref, kept, through) - replaced
        codepoints = frozenset(ref.cmap.keys() - font.cmap.keys())
        private = {cp for cp in codepoints if is_private_use(cp)}
        shortened = Shortened.build(font.tt, ref.tt, set(dropped),
                                    set(features - promoted))
        shortened.classify(gmap.f2r, gmap.r2f)
        kept_features = layout_features(ref) - (features - promoted)
        return cls(
            glyphs=glyphs,
            intended=dropped | replaced,
            codepoints=codepoints,
            features=features,
            feature_names=frozenset(_param_names(ref, features)),
            gmap=gmap,
            shortened=shortened,
            expected=expected_font(ref, dropped, private, kept_features,
                                   shortened.left),
            twinned=expected_font(ref, dropped, private, kept_features,
                                  shortened.left, promotion.twins)
            if promotion and promotion.twins else None,
            disagree=shortened.disagree(gmap.f2r),
            promotion=promotion,
            replaced=replaced,
            switched_names={
                name: tag for tag in sorted(promotion.inverted
                                            | promotion.back)
                for f in (font, ref) for name in _param_names(f, {tag})}
            if promotion else {},
        )

    def expected_run(self, run: Run) -> Run:
        """``run`` as the expected font is shaped for it: with the
        promoted features (`promotions.Promotion.run`)."""

        return self.promotion.run(run) if self.promotion else run

    @property
    def lost(self) -> frozenset[int]:
        """Removed glyphs that something kept reached."""

        return self.glyphs - self.intended

    @property
    def private_codepoints(self) -> frozenset[int]:
        """Removed code points of the private-use areas: removals."""

        return frozenset(cp for cp in self.codepoints if is_private_use(cp))

    def touched(self, ref: Font, run: Run, lo: int, hi: int,
                ref_out: RunResult, expected_out: RunResult | None = None
                ) -> dict[str, list[str]]:
        """Name the removals a unit touches, for a unit the expected font
        sets as the font does; never empty.

        ``promoted``: promoted features whose glyphs the reference or the
        expected font put out (``expected_out``); ``features``: removed
        and set in the test; ``codepoints``: removed private-use ones in
        the unit's text; ``neighbours``: those right before or after it;
        ``glyphs``: removed glyphs the reference put out, but replaced
        ones; ``alternates``: `aalt` entries that left and that the
        reference put out; else ``removals``.
        """

        found: dict[str, list[str]] = {}
        if self.promotion is not None and expected_out is not None:
            shown = set(_slice(ref_out, lo, hi)) | set(
                _slice(expected_out, lo, hi))
            promoted = self.promotion.tags_of(shown)
            if promoted:
                found["promoted"] = promoted
        setting = run.setting(lo, hi)
        features = sorted(t for t, v in setting.items()
                          if v and t in self.features)
        if features:
            found["features"] = features
        codepoints = _labels(run.codepoints[lo:hi], self.private_codepoints)
        if codepoints:
            found["codepoints"] = codepoints
        first, last = run.segment_of(lo), run.segment_of(hi - 1)
        around = [cp for i in (first - 1, last + 1)
                  if 0 <= i < len(run.segments) for cp in run.segments[i]]
        neighbours = _labels(around, self.private_codepoints)
        if neighbours:
            found["neighbours"] = neighbours

        names = [ref.glyph_order[g] for g in _slice(ref_out, lo, hi)]
        glyphs = sorted({ref.glyph_order[g] for g in _slice(ref_out, lo, hi)
                         if g in self.intended - self.replaced})
        if glyphs:
            found["glyphs"] = glyphs
        if self.shortened is not None:
            active = {t for t, v in setting.items() if v} & AGGREGATE
            alternates = sorted(
                f"{tag} {g}: {x} ({self.shortened.why[(g, x)]}) left its "
                "list"
                for tag in active
                for g, x in self.shortened.left.get(tag, set())
                if x in names)
            if alternates:
                found["alternates"] = alternates
        return found or {"removals": ["the reference less its removals "
                                      "sets it so"]}

    def explain_tables(self, font: Font, ref: Font, report: Report,
                       own: frozenset[int] = frozenset()) -> None:
        """Say what follows from the removals in table records.

        Feature lists and FeatureParams of removed features, their names
        in `name`, a reference lookup that only removed features used,
        or that nothing used and the font does not have, and
        `xAvgCharWidth`, which is the average advance of the glyphs
        that stay, stand-ins included; a glyph a promotion refitted or
        switched back (``own``, font glyph ids,
        `promotions.redrawn_composites`, `promotions.switched_back`)
        counts at its own advance, which its advance records report.
        """

        dead = {(d.detail["table"], _lookup_xml(font.tt, d.detail["table"],
                                                d.detail["lookup"]))
                for d in report.differences
                if d.check == "coverage" and d.detail.get("side") == "font"
                and d.detail.get("dead")}
        for diff in report.differences:
            found = self._table_cause(diff, font, ref, dead, own)
            if found:
                diff.detail["follows_from"] = found

    def _table_cause(self, diff: Difference, font: Font, ref: Font,
                     dead: set[tuple[str, str]],
                     own: frozenset[int]) -> dict[str, list[str]]:
        """What a table record follows from; empty if no removal.

        Args:
            dead: ``(table, XML)`` of the font's dead lookups.
            own: Font glyphs counted at their own advance.
        """

        detail = diff.detail
        switched = self.switched_names
        if diff.check == "features" and detail.get("key", "").endswith(
                " params") and detail["key"].split()[1] in switched.values():
            return {"promoted": [detail["key"].split()[1]]}
        if diff.check == "name" and detail.get("text") in switched:
            return {"promoted": [switched[detail["text"]]]}
        if diff.check == "features":
            return self._feature_cause(detail)
        if diff.check == "name" and detail.get("side") == "reference" \
                and detail.get("text") in self.feature_names:
            return {"feature_names": [detail["text"]]}
        if diff.check == "coverage" and detail.get("side") == "reference":
            table, li = detail["table"], detail["lookup"]
            used = set(detail.get("features", []))
            if used and used <= self.features:
                return {"lookups": [f"{table} {li} ({' '.join(sorted(used))}"
                                    ", removed)"]}
            if detail.get("dead") and (table, _lookup_xml(
                    ref.tt, table, li)) not in dead:
                return {"lookups": [f"{table} {li} (dead, not in the "
                                    "font)"]}
        if diff.id == "OS/2:xAvgCharWidth" and self.gmap is not None:
            pairs = self.gmap.compared()
            if _average_advance(font, ref, pairs, own) == detail.get("font"):
                mine = (f", {len(own)} of them at their own advance"
                        if own else "")
                return {"average": [f"advance of the {len(pairs)} "
                                    f"glyphs that stay{mine}"]}
        return {}

    def _feature_cause(self, detail: dict[str, Any]) -> dict[str, list[str]]:
        """A feature list, FeatureParams or their "no name" fields that
        differ by removed features only."""

        if "fields" in detail:  # ``features:<table> params null name ids``
            tags = {key.split()[1] for key in detail["fields"]}
            gone = all(v.get("font") is None
                       for v in detail["fields"].values())
        elif isinstance(detail.get("reference"), list):  # a feature list
            tags = set(detail["reference"]) ^ set(detail.get("font") or [])
            gone = bool(tags)
            back = tags & (self.promotion.back if self.promotion else set())
            if back and tags - back and tags - back <= self.features:
                return {"features": sorted(tags - back),
                        "switched_back": sorted(back)}
        else:  # ``features:<table> <tag> params``
            tags = set(detail.get("key", "").split()[1:2])
            gone = detail.get("font") is None
        return {"features": sorted(tags)} \
            if gone and tags and tags <= self.features else {}

    def to_json(self, ref: Font) -> dict[str, Any]:
        """Counts for the report's summary; ``promoted`` and
        ``glyphs_replaced`` only with a promotion."""

        out: dict[str, Any] = {
            "glyphs": len(self.glyphs),
            "glyphs_lost": len(self.lost),
            "codepoints": len(self.codepoints),
            "private_use_codepoints": len(self.private_codepoints),
            "features": sorted(self.features),
            "alternates": {
                tag: {"chained": _names(ref, s.chained.get(tag, ())),
                      "past_end": _names(ref, s.past_end.get(tag, ()))}
                for s in [self.shortened] if s is not None
                for tag in sorted(set(s.chained) | set(s.past_end))
            },
        }
        if self.promotion is not None:
            out["glyphs_replaced"] = len(self.replaced)
            out["promoted"] = {
                "features": sorted(self.promotion.tags),
                "switched_back": sorted(self.promotion.inverted)}
        return out


def _lookup_xml(tt: TTFont, table: str, li: int) -> str:
    """A lookup as XML, to tell equal lookups of two fonts apart from
    others: glyph names, not ids."""

    out = io.BytesIO()
    writer = XMLWriter(out, newlinestr="\n")
    tt[table].table.LookupList.Lookup[li].toXML(writer, tt)
    return out.getvalue().decode()


def _labels(cps: Iterable[int], gone: frozenset[int]) -> list[str]:
    return sorted({f"U+{cp:04X}" for cp in cps if cp in gone})


def _names(font: Font, gids: Iterable[int]) -> list[str]:
    return sorted(font.glyph_order[g] for g in gids)


def _slice(out: RunResult, lo: int, hi: int) -> list[int]:
    a = bisect.bisect_left(out.clusters, lo)
    b = bisect.bisect_left(out.clusters, hi)
    return out.gids[a:b]


def _param_names(font: Font, tags: Iterable[str]) -> set[str]:
    """The names the FeatureParams of ``tags`` give in ``font``."""

    out, wanted = set(), set(tags)
    for table in ("GSUB", "GPOS"):
        if table not in font.tt:
            continue
        for rec in font.tt[table].table.FeatureList.FeatureRecord:
            params = rec.Feature.FeatureParams
            if rec.FeatureTag not in wanted or params is None:
                continue
            for field_ in PARAM_NAME_FIELDS:
                name_id = getattr(params, field_, None)
                if name_id not in (None, 0, 0xFFFF):
                    out.add(font.tt["name"].getDebugName(name_id))
    return out - {None}


def _average_advance(font: Font, ref: Font, pairs: list[tuple[int, int]],
                     own: frozenset[int]) -> int:
    """`xAvgCharWidth` over the font glyphs of ``pairs`` (font,
    reference glyph id; `GlyphMap.compared`): the mean of their
    nonzero default advances, rounded; each at its reference glyph's
    advance, a font glyph in ``own`` at its own."""

    def advance(f: int, r: int) -> int:
        if f in own:
            return font.tt["hmtx"].metrics[font.glyph_order[f]][0]
        return ref.tt["hmtx"].metrics[ref.glyph_order[r]][0]

    widths = [w for f, r in pairs if (w := advance(f, r))]
    return round(sum(widths) / len(widths)) if widths else 0
