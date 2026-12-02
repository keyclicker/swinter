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
from collections.abc import Sequence
from dataclasses import dataclass, field

from .alternates import AGGREGATE
from .corpus import Run
from .font import Font, Shaped
from .removals import Removals
from .report import Difference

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
            `aalt` is off: the same lists walked otherwise.
    """

    def __init__(self, font: Font, ref: Font, f2r: dict[int, int],
                 tolerance: float, removals: Removals | None = None
                 ) -> None:
        self.font = font
        self.ref = ref
        self.f2r = f2r
        self.tolerance = tolerance
        self.removals = removals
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
        expected = self.removals.expected
        se = self._shape(expected, run)
        setting = run.setting(lo, hi)
        same = self._same_unit(run, lo, hi, sf, se)
        if same:
            for key, values in self.removals.touched(
                    self.ref, run, lo, hi, sr).items():
                verdict.touched.setdefault(key, set()).update(values)
        else:
            verdict.explained = False
            order = self._walked_otherwise(run, lo, hi, sf, se)
            if order is None:
                verdict.order = False
            else:
                verdict.chars |= order
                verdict.features |= {t for t, v in setting.items()
                                     if v and t in AGGREGATE}

        diff.detail.pop("follows_from", None)
        diff.detail.pop("cause", None)
        if verdict.explained:
            diff.detail["follows_from"] = {
                k: sorted(v) for k, v in sorted(verdict.touched.items())}
        elif verdict.order and verdict.chars:
            diff.detail["cause"] = {
                "alternates_order": sorted(verdict.chars),
                "features": sorted(verdict.features)}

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

    def _same_unit(self, run: Run, lo: int, hi: int, sf: RunResult,
                   se: RunResult) -> bool:
        """True if the font's unit equals the expected font's."""

        return _compare_unit(_rows(sf, self._mapped(sf), lo, hi),
                             _rows(se, se.gids, lo, hi), self.tolerance,
                             trailing=run.kind != "kerning") is None

    def _mapped(self, s: RunResult) -> list[int]:
        """The font's glyphs of ``s`` in reference ids, once per result:
        a kerning chain has thousands of units."""

        hit = self._mapped_of.get(id(s))
        if hit is None or hit[0] is not s:
            hit = (s, [self.f2r.get(g, -1 - g) for g in s.gids])
            self._mapped_of[id(s)] = hit
        return hit[1]

    def _shape(self, font: Font, run: Run,
               off: frozenset[str] = frozenset()) -> RunResult:
        """``run`` shaped in ``font`` at the current location, with the
        features ``off`` turned off, once. Keyed by the corpus run, which
        lives as long as the diff: a run made here would leave its id to
        the next one."""

        key = (id(font), id(run), off)
        if key not in self._shaped:
            variant = run.turned_off(off) if off else run
            self._shaped[key] = shape_run(font, variant, _Advances(font))
        return self._shaped[key]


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
    """

    explained: bool = True
    touched: dict[str, set[str]] = field(default_factory=dict)
    order: bool = True
    chars: set[str] = field(default_factory=set)
    features: set[str] = field(default_factory=set)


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
