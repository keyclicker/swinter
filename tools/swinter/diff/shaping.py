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
from dataclasses import dataclass

from .corpus import Run
from .font import Font, Shaped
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


def shape_run(font: Font, run: Run, advances: list[int]) -> RunResult:
    """Shape ``run`` at the font's current location.

    Args:
        font: The font, already at the location.
        run: What to shape.
        advances: Nominal advance per glyph id at that location.
    """

    s: Shaped = font.shape(run.codepoints, run.features, run.script,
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


def unit_key(run: Run, text: tuple[int, ...]) -> str:
    """Return the stable difference id of one unit."""

    parts = [CHECK_OF_KIND[run.kind]]
    if run.kind == "feature":
        parts.append(f"{run.feature}={'on' if run.state else 'off'}")
    parts.append(_text(text))
    extra = sorted((t, v) for t, v in run.features.items()
                   if t != run.feature)
    if extra:
        parts.append("+".join(f"{t}={v}" for t, v in extra))
    if run.language != "dflt":
        parts.append(f"lang={run.language}")
    return ":".join(parts)


class ShapingComparison:
    """Compares shaping results and collects differences per unit.

    Args:
        font: The font under test.
        ref: The reference font.
        f2r: Glyph map, font glyph id to reference glyph id.
        tolerance: Largest position difference that still counts as
            equal, in font units.
    """

    def __init__(self, font: Font, ref: Font, f2r: dict[int, int],
                 tolerance: float) -> None:
        self.font = font
        self.ref = ref
        self.f2r = f2r
        self.tolerance = tolerance
        self.diffs: dict[str, Difference] = {}

    def compare(self, run: Run, location_id: str, sf: RunResult,
                sr: RunResult) -> None:
        """Compare one run at one location, recording differences."""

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
                self._record(run, lo, hi, location_id, *verdict, sf, sr)

    def _record(self, run, lo, hi, location_id, kind, delta, sf, sr):
        text = tuple(run.codepoints[lo:hi])
        key = unit_key(run, text)
        diff = self.diffs.get(key)
        if diff is None:
            label = _text(text)
            if run.kind == "feature":
                label += f" with {run.feature} {'on' if run.state else 'off'}"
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
                },
            )
            self.diffs[key] = diff
        elif any(loc["location"] == location_id for loc in diff.locations):
            return  # the same text tested twice, e.g. in a kerning chain
        else:
            if kind == "glyphs":
                diff.detail["kind"] = "glyphs"
            diff.detail["max_delta"] = max(diff.detail["max_delta"], delta)
        diff.locations.append({
            "location": location_id,
            "kind": kind,
            "max_delta": delta,
            "columns": ["glyph", "cluster", "zeroed", "kern", "dx", "dy"],
            "font": _report_rows(self.font, sf, lo, hi),
            "reference": _report_rows(self.ref, sr, lo, hi),
        })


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
