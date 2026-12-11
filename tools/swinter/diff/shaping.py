"""Shape the corpus in both fonts and compare what comes out.

Per output glyph the comparison looks at: which glyph it is (through
the glyph map, since names may differ), its cluster, its kerning
(advance minus the glyph's own advance), and its offsets. Advances of
the glyphs themselves are the outline check's job, so a wider glyph is
reported once, not in every string that contains it.

Positions are compared relative to the unit start, from kerning and
offsets only. What the unit adds to the advance after its last glyph
("trailing") moves the text that follows: a base kerned across its
marks with the next base, or a single positioning (`cpsp`) that widens
a glyph. It is compared for every unit except in kerning chains, where
it is the next pair's own test. HarfBuzz zeroes the advance of marks;
for those only the zeroing itself is compared.
"""

from __future__ import annotations

import bisect
import itertools
from collections.abc import Sequence
from dataclasses import dataclass, field

from .alternates import AGGREGATE
from .corpus import Run
from .font import Font, Shaped
from .rebuilt import Rebuilt
from .removals import Removals
from .report import Difference
from .spacing import Binding

CHECK_OF_KIND = {
    "chars": "shaping",
    "feature": "shaping",
    "kerning": "kerning",
    "marks": "marks",
}


@dataclass
class RunResult:
    """One run shaped in one font, with kerning split from advances."""

    gids: list[int]
    clusters: list[int]
    zeroed: list[bool]
    kerns: list[int]
    dx: list[int]
    dy: list[int]


def shape_run(font: Font, run: Run, advances: Sequence[int]) -> RunResult:
    """Shape ``run`` at the font's current location.

    Args:
        font: The font, already at the location.
        run: What to shape.
        advances: Nominal advance per glyph id at that location.
    """

    s: Shaped = font.shape(run.codepoints, run.hb_features, run.script,
                           run.bcp47)
    return RunResult(
        gids=s.gids,
        clusters=s.clusters,
        zeroed=[a == 0 for a in s.advances],
        kerns=[a - advances[g] if a else 0
               for a, g in zip(s.advances, s.gids, strict=True)],
        dx=s.dx,
        dy=s.dy,
    )


def _text(cps) -> str:
    return "".join(chr(cp) for cp in cps)


def unit_key(run: Run, unit: int) -> str:
    """Return the stable difference id of one unit.

    ``shaping:aalt=2:A``, ``kerning:AV:ss01=1``; an isolated unit names
    the features of each span: ``kerning:,7:spans=numr=1+ss07=1|numr=1``.
    """

    lo, hi = run.unit_spans[unit]
    parts = [CHECK_OF_KIND[run.kind]]
    if run.kind == "feature":
        parts.append(f"{run.feature}={_state(run.state)}")
    parts.append(_text(run.codepoints[lo:hi]))
    extra = sorted((t, v) for t, v in run.features.items()
                   if t != run.feature)
    if extra:
        parts.append(_features_key(extra))
    if run.spans is not None:
        parts.append("spans=" + "|".join(
            _features_key(f) for f in run.spans_of(unit)))
    if run.language != "dflt":
        parts.append(f"lang={run.language}")
    return ":".join(parts)


def _features_key(features) -> str:
    return "+".join(f"{t}={v}" for t, v in features)


def _state(value: int) -> str:
    """A feature test's value as ids and messages say it: ``on``,
    ``off``, or an alternate's number."""

    return {0: "off", 1: "on"}.get(value, str(value))


class ShapingComparison:
    """Compares shaping results and collects differences per unit.

    Args:
        font: The font under test.
        ref: The reference font.
        f2r: Glyph map, font glyph id to reference glyph id.
        tolerance: Largest position difference that still counts as
            equal, in font units.
        removals: What the font dropped. A record follows from it
            (``follows_from``, naming what the unit touches) when the
            font sets the unit as the expected font does
            (`removals.Removals.expected`) at every location it
            differs at. Otherwise it may get a ``cause``: under `aalt`,
            with the lists as expected, the unit set as expected once
            `aalt` is off: the same lists walked otherwise. Under a
            promotion, the expected glyphs set otherwise: by a glyph
            built from a promoted one that the font redrew
            (``promoted_composite``, where the gate finds no other value
            changed), or by spacing a rule states (``promoted_spacing``,
            the rules: `spacing`). Where the font combines a new default
            with another switch as the reference never did (a twin, set
            as `removals.Removals.twinned` sets it): ``promoted_twin``,
            the characters, first, then ``promoted_composite`` or
            ``promoted_spacing`` where those moved its positions.
        redrawn: Font glyph ids built from a promoted glyph whose outline
            or advance differs from the reference's
            (`promotions.redrawn_composites`).
        spacing: The promotion's spacing rules, checked by the gate: a
            unit whose glyphs are the expected ones gets
            ``promoted_spacing`` only where the gate's differing cells
            in it, kerned pairs and single positioning, are all ones the
            rules explain (`spacing.Binding.explain_unit`).
        switched: Font glyph ids only a back tag reaches
            (`promotions.switched_back`): a unit set with the expected
            glyphs that holds one gets ``switched_back``, the names,
            where the gate's differing cells in it are all explained
            (`spacing.Binding.clear`).
        flip: Reference glyph to the other family's (`period` and
            `period.ss07`, both ways). Under `aalt` with a back tag, a
            unit whose glyphs are those of the expected font shaped with
            the promotion switched back (`promotions.Promotion.back_run`),
            each flipped, gets ``switched_back_aalt``: the lists offer
            the other family, as the reference's did.
        rebuilt: Features the font cut rules from and `aalt` relisted
            (`rebuilt`): a unit set as its font sets it gets ``cut``,
            ``aalt_relisted``, or both.
    """

    def __init__(self, font: Font, ref: Font, f2r: dict[int, int],
                 tolerance: float, removals: Removals | None = None,
                 redrawn: frozenset[int] = frozenset(),
                 spacing: Binding | None = None,
                 switched: frozenset[int] = frozenset(),
                 flip: dict[int, int] | None = None,
                 rebuilt: Rebuilt | None = None) -> None:
        self.font = font
        self.ref = ref
        self.f2r = f2r
        self.tolerance = tolerance
        self.removals = removals
        self.redrawn = redrawn
        self._redrawn_names = frozenset(font.glyph_order[g] for g in redrawn)
        self.spacing = spacing
        self.switched = switched
        self.flip = flip or {}
        self.rebuilt = rebuilt
        promotion = removals.promotion if removals else None
        self._twin_glyphs = frozenset(
            y for pairs in (promotion.twins if promotion else {}).values()
            for y in pairs.values())
        gdef = font.tt["GDEF"].table if "GDEF" in font.tt else None
        classes = gdef.GlyphClassDef.classDefs \
            if gdef is not None and gdef.GlyphClassDef else {}
        self._marks = frozenset(n for n, c in classes.items() if c == 3)
        self.diffs: dict[str, Difference] = {}
        self._verdicts: dict[str, _Verdict] = {}
        self._shaped: dict[tuple, RunResult] = {}
        self._mapped_of: dict[int, tuple[RunResult, list[int]]] = {}
        self._location: str | None = None

    def compare(self, run: Run, location_id: str, sf: RunResult,
                sr: RunResult) -> None:
        """Compare one run at one location, recording differences.

        The fonts, the expected one too, are at that location already.
        """

        if location_id != self._location:
            self._shaped.clear()
            self._mapped_of.clear()
            self._location = location_id
        f2r = self.f2r
        mapped = [f2r.get(g, -1 - g) for g in sf.gids]
        suspects = _suspect_clusters(sf, sr, mapped, self.tolerance)
        if not suspects:
            return

        units = sorted({u for c in suspects
                        for u in run.units_of_segment[run.segment_of(c)]})
        for u in units:
            lo, hi = run.unit_spans[u]
            verdict = _compare_unit(_rows(sf, mapped, lo, hi),
                                    _rows(sr, sr.gids, lo, hi),
                                    self.tolerance,
                                    trailing=run.kind != "kerning")
            if verdict is not None:
                self._record(run, u, location_id, *verdict, sf, sr)

    def _record(self, run, unit, location_id, kind, delta, sf, sr):
        lo, hi = run.unit_spans[unit]
        text = tuple(run.codepoints[lo:hi])
        key = unit_key(run, unit)
        diff = self.diffs.get(key)
        if diff is None:
            label = _text(text)
            if run.kind == "feature":
                label += f" with {run.feature} {_state(run.state)}"
            elif run.spans is not None:
                label += " isolated, " + " | ".join(
                    " ".join(f"{t}={v}" for t, v in span) or "-"
                    for span in run.spans_of(unit))
            diff = Difference(
                check=CHECK_OF_KIND[run.kind],
                id=key,
                message=f"{label!r}: " + {
                    "glyphs": "glyphs differ",
                    "positions": f"positions differ by up to {delta}",
                    "trailing": f"advance after it (kerning, single "
                                f"positioning) differs by {delta}",
                }[kind],
                detail={
                    "test": run.kind,
                    "text": _text(text),
                    "codepoints": [f"U+{cp:04X}" for cp in text],
                    "feature": run.feature,
                    "state": run.state,
                    "features": run.features,
                    "script": run.script,
                    "language": run.language,
                    "kind": kind,
                    "max_delta": delta,
                    **({} if run.spans is None else {"spans": [
                        dict(f) for f in run.spans_of(unit)]}),
                },
            )
            self.diffs[key] = diff
        elif any(loc["location"] == location_id for loc in diff.locations):
            return  # the same text tested twice, e.g. in a kerning chain
        else:
            if kind == "glyphs":
                diff.detail["kind"] = "glyphs"
            diff.detail["max_delta"] = max(diff.detail["max_delta"], delta)
        if self.removals is not None and self.removals.expected is not None:
            self._attribute(diff, run, lo, hi, sf, sr)
        diff.locations.append({
            "location": location_id,
            "kind": kind,
            "max_delta": delta,
            "columns": ["glyph", "cluster", "zeroed", "kern", "dx", "dy"],
            "font": _report_rows(self.font, sf, lo, hi),
            "reference": _report_rows(self.ref, sr, lo, hi),
        })

    def _attribute(self, diff: Difference, run: Run, lo: int, hi: int,
                   sf: RunResult, sr: RunResult) -> None:
        """Weigh one location of a record against the expected font, and
        set its ``follows_from`` or ``cause`` from all locations so far.
        """

        verdict = self._verdicts.setdefault(diff.id, _Verdict())
        se = self._shape(self.removals.expected, run)
        setting = run.setting(lo, hi)
        same = self._same_unit(run, lo, hi, sf, se)
        if same:
            for key, values in self.removals.touched(
                    self.ref, run, lo, hi, sr, se).items():
                verdict.touched.setdefault(key, set()).update(values)
        else:
            verdict.explained = False
            verdict.glyphs_same &= self._same_unit(run, lo, hi, sf, se,
                                                   glyphs_only=True)
            a = bisect.bisect_left(sf.clusters, lo)
            b = bisect.bisect_left(sf.clusters, hi)
            twinned = self.removals.twinned
            if twinned is None:
                verdict.twin = False
            else:
                st = self._shape(twinned, run)
                verdict.twin &= self._same_unit(run, lo, hi, sf, st,
                                                glyphs_only=True)
                verdict.twin_exact &= self._same_unit(run, lo, hi, sf, st)
                verdict.twins |= {chr(run.codepoints[c]) for g, c in zip(
                    sf.gids[a:b], sf.clusters[a:b], strict=True)
                    if self.f2r.get(g) in self._twin_glyphs}
            verdict.redrawn |= {self.font.glyph_order[g]
                                for g in sf.gids[a:b] if g in self.redrawn}
            # the advance after the unit counts too, but in kerning runs
            end = b + (run.kind != "kerning")
            cells = self._cells(sf.gids[a:end], setting)
            rules = None if self.spacing is None \
                else self.spacing.explain_unit(cells)
            verdict.spaced &= rules is not None
            verdict.rules |= rules or set()
            verdict.clear &= self.spacing is not None \
                and self.spacing.clear(cells, self._redrawn_names)
            order = self._walked_otherwise(run, lo, hi, sf, se)
            if order is None:
                verdict.order = False
            else:
                verdict.chars |= order
                verdict.features |= {t for t, v in setting.items()
                                     if v and t in AGGREGATE}
            flipped = self._flipped(run, lo, hi, sf)
            if flipped is None:
                verdict.flipped = False
            else:
                verdict.flip_chars |= flipped
            verdict.switched |= {self.font.glyph_order[g]
                                 for g in sf.gids[a:b] if g in self.switched}
            self._weigh_rebuilt(verdict, run, lo, hi, sf, setting)

        diff.detail.pop("follows_from", None)
        diff.detail.pop("cause", None)
        touched = {k: sorted(v) for k, v in sorted(verdict.touched.items())}
        excused = touched.keys() & EXCUSES
        if "glyphs" in touched:
            # A removed character beside the unit does not excuse what
            # the unit set through a removed glyph of its own
            excused -= {"neighbours"}
        if verdict.explained and not excused:
            # Kept characters only, no removed switch: what the reference
            # set went with removed glyphs, and the reader sees it
            diff.detail["cause"] = {"cut_glyphs": touched.get("glyphs") or [
                "set through a removed glyph"]}
        elif verdict.explained:
            diff.detail["follows_from"] = touched
        elif verdict.rebuilt and (verdict.relisted or verdict.cut):
            diff.detail["cause"] = {
                **({"aalt_relisted": list(self.rebuilt.aalt)}
                   if verdict.relisted else {}),
                **({"cut": sorted(self.rebuilt.cut)}
                   if verdict.cut else {})}
        elif verdict.order and verdict.chars:
            diff.detail["cause"] = {
                "alternates_order": sorted(verdict.chars),
                "features": sorted(verdict.features)}
        elif verdict.flipped and verdict.flip_chars:
            diff.detail["cause"] = {
                "switched_back_aalt": sorted(verdict.flip_chars)}
        elif verdict.glyphs_same and verdict.switched and verdict.clear:
            diff.detail["cause"] = {"switched_back": sorted(
                verdict.switched)}
        elif verdict.glyphs_same and verdict.redrawn and verdict.clear:
            diff.detail["cause"] = {"promoted_composite": sorted(
                verdict.redrawn)}
        elif verdict.glyphs_same and verdict.spaced and verdict.rules:
            diff.detail["cause"] = {"promoted_spacing": sorted(
                verdict.rules)}
        elif verdict.twin and verdict.twins:
            # set as the twins set it; positions as they would be, or
            # moved by a refitted glyph or a stated rule
            cause = {"promoted_twin": sorted(verdict.twins)}
            if verdict.twin_exact:
                diff.detail["cause"] = cause
            elif verdict.redrawn and verdict.clear:
                diff.detail["cause"] = {**cause, "promoted_composite":
                                        sorted(verdict.redrawn)}
            elif verdict.spaced and verdict.rules:
                diff.detail["cause"] = {**cause, "promoted_spacing":
                                        sorted(verdict.rules)}

    def _weigh_rebuilt(self, verdict: _Verdict, run: Run, lo: int, hi: int,
                       sf: RunResult, setting: dict[str, int]) -> None:
        """Weigh one location of a unit the expected font sets otherwise
        against the rebuilt font (`rebuilt`): see its module."""

        rebuilt = self.rebuilt
        if rebuilt is None or not verdict.rebuilt:
            return
        on = {t for t, v in setting.items() if v}
        if on - rebuilt.ref_tags or not self._same_unit(
                run, lo, hi, sf, self._shape(rebuilt.font, run,
                                             rebuilt.cut)):
            verdict.rebuilt = False
            return
        if on & AGGREGATE and rebuilt.aalt:
            verdict.relisted = True
        if rebuilt.cut and not (on & AGGREGATE and rebuilt.aalt
                                and self._same_unit(
                                    run, lo, hi, sf,
                                    self._shape(rebuilt.font, run))):
            # the cut features changed the unit in the reference
            verdict.cut = True

    def _cells(self, gids: list[int], setting: dict[str, int]
               ) -> list[tuple[str, str, str | None]]:
        """The `GPOS` cells a unit set as ``gids`` uses, by glyph name
        (`gpos.Cell`): its pairs of glyphs, marks skipped; its glyphs
        under each set feature; each mark on its base and on the mark
        before it."""

        names = [self.font.glyph_order[g] for g in gids]
        bases = [n for n in names if n not in self._marks]
        cells: list = [("kern", a, b) for a, b in itertools.pairwise(bases)]
        cells += [(tag, n, None) for tag, v in setting.items() if v
                  for n in names]
        base = None
        for prev, n in itertools.pairwise([None, *names]):
            if n not in self._marks:
                base = n
            elif base is not None:
                cells.append(("mark", base, n))
                if prev in self._marks:
                    cells.append(("mkmk", prev, n))
        return cells

    def _walked_otherwise(self, run: Run, lo: int, hi: int,
                          sf: RunResult, se: RunResult) -> set[str] | None:
        """The characters whose glyphs differ from the expected font's,
        if the difference is the `AGGREGATE` lists' order only: a set
        feature whose lists, glyph by glyph, are the expected ones; with
        that feature off the unit is set as expected; with it on, only
        glyphs differ, every position is the expected one. Else None."""

        active = frozenset(t for t, v in run.setting(lo, hi).items()
                           if v) & AGGREGATE
        if not active or active & self.removals.disagree.keys():
            return None
        if not self._same_unit(run, lo, hi,
                               self._shape(self.font, run, active),
                               self._shape(self.removals.expected, run,
                                           active)):
            return None

        (f_rows, f_trail) = _rows(sf, self._mapped(sf), lo, hi)
        (e_rows, e_trail) = _rows(se, se.gids, lo, hi)
        unglyphed = [[(None, *row[1:]) for row in rows]
                     for rows in (f_rows, e_rows)]
        if _compare_unit((unglyphed[0], f_trail), (unglyphed[1], e_trail),
                         self.tolerance,
                         trailing=run.kind != "kerning") is not None:
            return None
        return {chr(run.codepoints[lo + a[1]])
                for a, b in zip(f_rows, e_rows, strict=True)
                if a[0] != b[0]}

    def _flipped(self, run: Run, lo: int, hi: int,
                 sf: RunResult) -> set[str] | None:
        """The characters whose glyphs changed family, if the unit, set
        under `aalt`, has the glyphs of the expected font shaped with the
        promotion switched back, each flipped (``flip``); else None. A
        glyph the font's `aalt` substituted where the reference's did
        not is not flipped: it had no alternate in the reference
        (`uni04DC.ss07`, an orphan), and the font's lists offer its old
        drawing, the reference's own. Nor is a glyph a back tag sets,
        in an isolated run."""

        promotion = self.removals.promotion
        if promotion is None or not promotion.back or not self.flip:
            return None
        active = frozenset(t for t, v in run.setting(lo, hi).items()
                           if v) & AGGREGATE
        if not active:
            return None
        sb = self._shape(self.removals.expected, run, back=True)
        a, b = (bisect.bisect_left(sf.clusters, c) for c in (lo, hi))
        c, d = (bisect.bisect_left(sb.clusters, x) for x in (lo, hi))
        if sf.clusters[a:b] != sb.clusters[c:d]:
            return None
        kept = self._orphaned(run, lo, hi, active, sf.clusters[a:b])
        # a glyph a back tag sets is the reference's default as it is
        kept = [k or bool(promotion.back & {
                    t for t, v in run.setting(cl, cl + 1).items() if v})
                for k, cl in zip(kept, sb.clusters[c:d], strict=True)]
        want = [g if k else self.flip.get(g, g)
                for g, k in zip(sb.gids[c:d], kept, strict=True)]
        if self._mapped(sf)[a:b] != want:
            return None
        return {chr(run.codepoints[cl]) for g, w, cl in zip(
            sb.gids[c:d], want, sb.clusters[c:d], strict=True) if w != g}

    def _orphaned(self, run: Run, lo: int, hi: int,
                  active: frozenset[str], clusters: list[int]
                  ) -> list[bool]:
        """Per glyph of a unit set as ``clusters``: the font's ``active``
        `AGGREGATE` features substituted it, the reference's, with the
        promotion switched back, did not. All False where a shaping
        without them sets the unit otherwise (`ŀ` composed)."""

        shaped = [(self._shape(f, run, back=back),
                   self._shape(f, run, active, back=back))
                  for f, back in ((self.font, False),
                                  (self.removals.expected, True))]
        changed = []
        for on, off in shaped:
            a, b = (bisect.bisect_left(on.clusters, c) for c in (lo, hi))
            c, d = (bisect.bisect_left(off.clusters, c) for c in (lo, hi))
            if on.clusters[a:b] != clusters or off.clusters[c:d] != clusters:
                return [False] * len(clusters)
            changed.append([x != y for x, y in zip(on.gids[a:b],
                                                    off.gids[c:d],
                                                    strict=True)])
        return [f and not r for f, r in zip(*changed, strict=True)]

    def _same_unit(self, run: Run, lo: int, hi: int, sf: RunResult,
                   se: RunResult, glyphs_only: bool = False) -> bool:
        """True if the font's unit equals the expected font's; with
        ``glyphs_only``, if its glyphs do, wherever they sit."""

        found = _compare_unit(_rows(sf, self._mapped(sf), lo, hi),
                              _rows(se, se.gids, lo, hi), self.tolerance,
                              trailing=run.kind != "kerning")
        return found is None or (glyphs_only and found[0] != "glyphs")

    def _mapped(self, s: RunResult) -> list[int]:
        """The font's glyphs of ``s`` in reference ids, once per result:
        a kerning chain has thousands of units."""

        hit = self._mapped_of.get(id(s))
        if hit is None or hit[0] is not s:
            hit = (s, [self.f2r.get(g, -1 - g) for g in s.gids])
            self._mapped_of[id(s)] = hit
        return hit[1]

    def _shape(self, font: Font, run: Run,
               off: frozenset[str] = frozenset(),
               back: bool = False) -> RunResult:
        """``run`` shaped in ``font`` at the current location, with the
        features ``off`` turned off, once; in the expected font as it is
        shaped for the test (`removals.Removals.expected_run`), or, with
        ``back``, with the promotion switched back. Keyed by the corpus
        run, which lives as long as the diff: a run made here would leave
        its id to the next one."""

        key = (id(font), id(run), off, back)
        if key not in self._shaped:
            variant = run.turned_off(off) if off else run
            if back:
                variant = self.removals.promotion.back_run(variant)
            elif font is self.removals.expected \
                    or font is self.removals.twinned \
                    or (self.rebuilt is not None
                        and font is self.rebuilt.font):
                variant = self.removals.expected_run(variant)
            self._shaped[key] = shape_run(font, variant, _Advances(font))
        return self._shaped[key]


EXCUSES = frozenset({"promoted", "features", "codepoints", "trimmed",
                     "neighbours", "alternates"})
"""What lets a unit set as the expected font sets it follow from the
removals (`removals.Removals.touched`): a removed character in it or
beside it, a removed switch set in it, an `aalt` entry that left. A
unit of kept characters only that the removals change is a change a
reader sees: open, with the cause ``cut_glyphs``; so is one that set a
removed glyph of its own, whatever stands beside it."""


@dataclass
class _Verdict:
    """What the locations of one record said so far.

    Attributes:
        explained: The font set the unit as expected at each.
        touched: What the unit touches of the removals, by kind.
        order: Where not as expected, the `AGGREGATE` lists' order
            explained it each time (`_walked_otherwise`).
        chars: The characters that order changed.
        features: The `AGGREGATE` features that were set.
        glyphs_same: Where not as expected, the glyphs were each time;
            only where they sit differs.
        redrawn: Names of the font's redrawn composites in the unit
            (`ShapingComparison.redrawn`), where not as expected.
        spaced: Where not as expected, spacing rules explained the
            gate's differing cells in the unit each time, and there were
            some (`spacing.Binding.explain_unit`).
        rules: Those rules.
        clear: Where not as expected, the gate found no value in the
            unit differing that no rule explains: a redrawn glyph's
            unit is ``promoted_composite`` only then.
        twin: Where not as expected, the font set the glyphs the
            expected font with the twins sets (`removals.Removals.twinned`)
            each time; ``twin_exact``: positions too.
        twins: The characters set as a twin.
        flipped: Where not as expected, the glyphs were those of the
            promotion switched back, flipped, each time
            (`ShapingComparison._flipped`); ``flip_chars``: whose.
        switched: Names of the glyphs only a back tag reaches in the
            unit, where not as expected.
        rebuilt: Where not as expected, the rebuilt font set the unit as
            the font each time, and it turned on no feature the
            reference lacks (`ShapingComparison._weigh_rebuilt`).
        relisted: `aalt` was set where so.
        cut: The cut features changed the unit in the reference
            somewhere: the rebuilt font with them on sets it otherwise,
            or the unit sets no relisted `aalt`.
    """

    explained: bool = True
    touched: dict[str, set[str]] = field(default_factory=dict)
    order: bool = True
    chars: set[str] = field(default_factory=set)
    features: set[str] = field(default_factory=set)
    glyphs_same: bool = True
    redrawn: set[str] = field(default_factory=set)
    spaced: bool = True
    rules: set[str] = field(default_factory=set)
    clear: bool = True
    twin: bool = True
    twin_exact: bool = True
    twins: set[str] = field(default_factory=set)
    flipped: bool = True
    flip_chars: set[str] = field(default_factory=set)
    switched: set[str] = field(default_factory=set)
    rebuilt: bool = True
    relisted: bool = False
    cut: bool = False


class _Advances(Sequence[int]):
    """Nominal advances by glyph id at the font's current location, read
    as asked: for a few glyphs, not the whole font."""

    def __init__(self, font: Font) -> None:
        self.font = font

    def __len__(self) -> int:
        return len(self.font.glyph_order)

    def __getitem__(self, gid):
        return self.font.advance(gid)


def _suspect_clusters(sf: RunResult, sr: RunResult, mapped: list[int],
                      tol: float) -> set[int]:
    """Clusters where the two results may differ.

    Cheap and over-inclusive: the units around them are compared
    properly afterwards.
    """

    if sf.clusters == sr.clusters:
        return {
            c for c, gf, gr, zf, zr, kf, kr, xf, xr, yf, yr in zip(
                sf.clusters, mapped, sr.gids, sf.zeroed, sr.zeroed,
                sf.kerns, sr.kerns, sf.dx, sr.dx, sf.dy, sr.dy,
                strict=True)
            if gf != gr or zf != zr or abs(kf - kr) > tol
            or abs(xf - xr) > tol or abs(yf - yr) > tol
        }

    # Glyph counts differ somewhere: compare cluster by cluster.
    def by_cluster(s: RunResult, ids: list[int]):
        out: dict[int, list] = {}
        for c, g, z, k, x, y in zip(s.clusters, ids, s.zeroed, s.kerns,
                                    s.dx, s.dy, strict=True):
            out.setdefault(c, []).append((g, z, k, x, y))
        return out

    a, b = by_cluster(sf, mapped), by_cluster(sr, sr.gids)
    return {c for c in a.keys() | b.keys() if a.get(c) != b.get(c)}


def _rows(s: RunResult, ids: list[int], lo: int, hi: int
          ) -> tuple[list[tuple], int]:
    """Comparable rows for the glyphs of clusters ``lo..hi``.

    Each row: glyph, cluster within the unit, zeroed advance, and the
    glyph's position relative to the unit start *without* nominal
    advances: kerning of the glyphs before it plus its own offset. So
    a mark keeps its place when its base kerns with what follows, and a
    wider glyph shows up in the outline check, not here.

    Also returns the unit's trailing kerning: how much the text after
    the unit moves, e.g. a base kerned with the next base across a mark.
    """

    a = bisect.bisect_left(s.clusters, lo)
    b = bisect.bisect_left(s.clusters, hi)
    rows, pen = [], 0
    for i in range(a, b):
        rows.append((ids[i], s.clusters[i] - lo, s.zeroed[i],
                     pen + s.dx[i], s.dy[i]))
        pen += s.kerns[i]
    return rows, pen


def _compare_unit(f, r, tol, trailing: bool) -> tuple[str, float] | None:
    """Return ``(kind, max delta)`` if two units differ, else None.

    Kinds: ``glyphs`` (other glyphs or clusters), ``positions`` (a glyph
    moved within the unit), ``trailing`` (the text after it moves).
    """

    (rf, tf), (rr, tr) = f, r
    if len(rf) != len(rr) or any(
        a[:3] != b[:3] for a, b in zip(rf, rr, strict=False)
    ):
        return "glyphs", 0
    delta = max(
        (abs(a[k] - b[k]) for a, b in zip(rf, rr, strict=True)
         for k in (3, 4)),
        default=0,
    )
    if delta > tol:
        return "positions", delta
    if trailing and abs(tf - tr) > tol:
        return "trailing", abs(tf - tr)
    return None


def _report_rows(font: Font, s: RunResult, lo: int, hi: int) -> list[list]:
    """Glyph name, cluster, kerning, dx, dy for the report."""

    a = bisect.bisect_left(s.clusters, lo)
    b = bisect.bisect_left(s.clusters, hi)
    return [
        [font.glyph_order[s.gids[i]], s.clusters[i] - lo, s.zeroed[i],
         s.kerns[i], s.dx[i], s.dy[i]]
        for i in range(a, b)
    ]
