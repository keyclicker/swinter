"""Run every check of ``swinter diff`` and collect the report."""

from __future__ import annotations

import bisect
import gc
import time
from collections.abc import Iterable, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from swinter.trim import Declared

from . import tables
from .back import BackReference
from .corpus import KINDS, SIDES, Corpus, build_corpus
from .font import Font
from .glyphmap import GlyphMap, build_glyph_map
from .gpos import check_gpos
from .layout import Layout
from .locations import compare_locations, unsupported
from .outlines import (
    SHAPE_GRID_UNITS,
    compare_outlines,
    ink_difference,
    outline_stats,
    shape_mismatch,
    svg_path,
)
from .promotions import (
    Promotion,
    holding,
    pair_back,
    redrawn_composites,
    stand_ins,
    switched_back,
)
from .rebuilt import Rebuilt
from .removals import Removals, is_italic, layout_features
from .report import CheckStats, Difference, Report
from .retag import Retag, retagged
from .shaping import ShapingComparison, shape_run
from .spacing import Binding, Rule


@dataclass(frozen=True)
class Tolerances:
    """How far two fonts may differ and still match, in font units.

    Attributes:
        coordinate: Largest outline point difference.
        position: Same, for advances, kerning and offsets.
        shape: For two static fonts: the thickest outline mismatch that
            is still the same shape, measured on a raster
            (`shape_mismatch`); 0 compares them by points only. The
            bounding box fields of `head` and `hhea`, which follow from
            the outlines, may differ by as much.
    """

    coordinate: float = 0.0
    position: float = 0.0
    shape: float = 0.0


EXACT = Tolerances()
"""The default, and the one a PR's list of visual changes uses: any
difference counts, a moved point, a dropped contour, a unit of kerning.
Two builds of one commit differ in nothing."""

OTHER_COMPILER = Tolerances(coordinate=1.0, position=1.0, shape=4.0)
"""For a reference built by another compiler: Inter's own build.

Two compilers draw the same static glyph with other points: Inter's
build removed overlaps on cubic curves and then converted them to
quadratics within 0.001 em (2 units at 2,048 units per em, `ufo2ft`'s
default); this one converts first (`fontc`) and removes overlaps on
the quadratics; both round points to integers (up to 0.7 units each).
Measured on the 36 static fonts: 68,963 glyphs of other structure, at
most 2 pixels of `SHAPE_GRID_UNITS` thick, at most 3 units at 1 unit
per pixel. 4 units is 0.002 em: a fifth of a pixel at 100 px per em.
The variable fonts round their instances apart: points differ by up
to 0.99 units in 387 glyphs of Roman and 266 of Italic. Exact, the 36
statics give 96,760 open differences, 77,859 outlines and 18,673 mark
offsets among them; with these tolerances, none.

Safe there because the design is the same on both sides; this mode
checks that our build of it does not go wrong: a missing contour, a
filled counter, overlaps merged into another shape, which is tens of
units or more. A static font cut at another location shows in the
advances: Inter Regular cut at `wght` 402 instead of 400 moves 16
advances, at 410 1,606. Never for a PR's own list: a change of the
design by a unit or two would pass.
"""


@contextmanager
def _timed(report: Report, name: str):
    start = time.perf_counter()
    yield
    report.timings[name] = report.timings.get(name, 0.0) + (
        time.perf_counter() - start
    )


@contextmanager
def _collector_paused():
    """Pause Python's cycle collector while the diff runs.

    The diff builds millions of small objects (recipes, examples, runs)
    that all live until it ends. The collector rescans them each time
    they grow by a quarter: 2.8 of 12.4 s on a Swinter variable font,
    for no garbage (measured on `master`, 2026-12-02). What cycles the
    diff leaves are collected once it is enabled again.
    """

    was = gc.isenabled()
    gc.disable()
    try:
        yield
    finally:
        if was:
            gc.enable()


def run_diff(font_path: Path, ref_path: Path,
             tolerances: Tolerances = EXACT,
             promoted: Iterable[str] = (),
             spacing: Sequence[Rule] = (),
             back: Iterable[str] = (),
             back_ref: Path | None = None,
             retag: Retag | None = None,
             cut: Sequence[str] = (),
             aalt: Sequence[str] = (),
             trimmed: Declared | None = None) -> Report:
    """Compare ``font_path`` against ``ref_path`` by behaviour.

    Args:
        font_path: The font under test.
        ref_path: The reference font.
        tolerances: `EXACT`, `OTHER_COMPILER` or values of one's own;
            the shape tolerance is unused for variable fonts.
        promoted: Reference features whose alternates the font made its
            default glyphs (`promotions`); tags the reference lacks are
            ignored.
        spacing: With ``promoted``, the spacing it changes on purpose
            (`spacing`): the only differences that get the cause
            ``promoted_spacing``.
        back: With ``promoted``, tags of the font that switch the
            promotion back (`promotions.Promotion.back`).
        back_ref: With ``back``, a font that has what they bring back
            and the reference lacks (`back`); without it, a back glyph
            drawn otherwise than its partner stays open.
        retag: Reference feature tags the font has under another tag,
            old to new (`retag`): renamed in the reference first.
        cut: Reference features the font keeps fewer rules of
            (`rebuilt`): a unit set as the reference sets it with them
            off gets the cause ``cut``.
        aalt: The features the font's `aalt` joins, in order
            (`rebuilt`): a unit under `aalt` set as the reference's own
            features list it gets the cause ``aalt_relisted``.
        trimmed: What a coverage trim cut on purpose, code points and
            glyphs (`swinter.trim`): removals, as private-use code points
            are (`removals`). One the font still has is a difference.

    Returns:
        The report; nothing is printed or written.
    """

    with _collector_paused():
        return _run_diff(font_path, ref_path, tolerances, promoted,
                         spacing, back, back_ref, retag or {}, cut, aalt,
                         trimmed or Declared())


def _run_diff(font_path: Path, ref_path: Path,
              tolerances: Tolerances,
              promoted: Iterable[str],
              spacing: Sequence[Rule],
              back: Iterable[str] = (),
              back_ref: Path | None = None,
              retag: Retag | None = None,
              cut: Sequence[str] = (),
              aalt: Sequence[str] = (),
              trimmed: Declared | None = None) -> Report:
    trimmed = trimmed or Declared()
    report = Report(font={}, reference={},
                    tolerances=_tolerance_record(tolerances))
    start = time.perf_counter()

    with _timed(report, "load"):
        font, ref = Font(font_path), Font(ref_path)
        report.font, report.reference = font.describe(), ref.describe()
        if retag:
            ref = retagged(ref, retag)
            report.reference["retag"] = dict(sorted(retag.items()))

    # Static fonts with a shape tolerance match by shape, on a raster;
    # all other outlines by points.
    static = not font.axes and not ref.axes
    shapes = tolerances.shape if static and tolerances.shape else None
    if static:
        report.tolerances["shape_units"] = tolerances.shape
    if shapes is not None:
        report.tolerances["shape_grid_units"] = SHAPE_GRID_UNITS

    with _timed(report, "tables"):
        tables.check_names(font, ref, report)
        tables.check_fvar(font, ref, report)
        tables.check_avar(font, ref, report)
        tables.check_stat(font, ref, report)
        tables.check_metric_tables(font, ref, report, bbox_tolerance=shapes)
        tables.check_mvar_tags(font, ref, report)
        tables.check_layout_features(font, ref, report)
        tables.check_table_set(font, ref, report)

    # -- Corpus, settled at the default location -----------------------------
    with _timed(report, "corpus"):
        layouts = [Layout(font), Layout(ref)]
        corpus = build_corpus(font, ref, layouts)
        default = {tag: d for tag, _, d, _ in ref.axes}
        font.set_location(default)
        ref.set_location(default)
        fonts, advances = (font, ref), (_advances(font), _advances(ref))
        shaped = corpus.settle(lambda side, run: shape_run(
            fonts[side], run, advances[side]))
        _check_lookup_coverage(layouts, corpus, report)
        locations = compare_locations(font, ref)
        for side, f in (("font", font), ("reference", ref)):
            for what in unsupported(f):
                report.add(Difference(
                    check="locations", id=f"locations:{side}:{what}",
                    message=f"{side}: {what}; the diff may miss changes "
                            "between the sampled locations",
                    detail={"side": side, "unsupported": what},
                ))
        report.locations = [loc.to_json() for loc in locations]

    # -- Glyph map, from shaping at the default location ---------------------
    with _timed(report, "glyph map"):
        promotion = Promotion.of(promoted, layout_features(font), ref,
                                 back) if promoted else None
        evidence, through = shaped, None
        if promotion is not None:
            lifted = [shape_run(ref, promotion.run(run), advances[1])
                      for run in corpus.runs]
            through = promotion.through(corpus.runs,
                                        [r for _, r in shaped], lifted)
            evidence = [(f, r) for (f, _), r in zip(shaped, lifted,
                                                     strict=True)]
            del lifted
        gmap = build_glyph_map(font, ref, _aligned(corpus.runs, evidence),
                               through)
        del evidence
        if promotion is not None:
            pair_back(font, gmap, promotion, through or {})
            gmap.stand = stand_ins(font, gmap, promotion, through or {})
        removals = Removals.find(font, ref, gmap, promotion, through,
                                 trimmed)
        rebuilt = Rebuilt.of(removals.expected, ref, cut, aalt)
        report.removed = removals.to_json(ref)
        _check_glyph_set(font, ref, gmap, removals, report, through or {})
        _check_cmap(font, ref, gmap, report, through or {}, promotion,
                    trimmed.codepoints)
        _check_trimmed(font, ref, trimmed, report)
        tables.check_gdef(font, ref, gmap, report)
        tables.check_glyf(font, ref, gmap, report)
        tables.check_hinting(font, ref, gmap, report)

    # Glyphs a promotion redrew by rule, and those only its back tags reach
    redrawn = frozenset() if through is None else redrawn_composites(
        font, ref, gmap, through, [loc.coords for loc in locations])
    # a stand-in is the reference's drawing, unless built on one of them
    switched = switched_back(font, promotion) - redrawn
    switched -= gmap.stand.keys() - holding(font, gmap.stand, switched)
    with _timed(report, "back reference"):
        brought = None if back_ref is None or not switched else \
            BackReference(font, Font(back_ref), ref, gmap, switched,
                          locations, tolerances.position)

    # -- The table gate: every positioning value, by glyph -------------------
    with _timed(report, "GPOS"):
        cells = check_gpos(font, ref, gmap, locations, tolerances.position,
                           report)
        binding = Binding(font, ref, gmap, spacing, locations,
                          tolerances.position, cells, brought) \
            if promotion is not None else None
        if binding is not None:
            binding.bind(report)
        del cells

    # -- Per location: outlines, metrics, shaping ----------------------------
    outline_diffs: dict[str, Difference] = {}
    metric_diffs: dict[str, Difference] = {}
    outline_stats_ = {"equal": 0, "within_tolerance": 0, "reordered": 0,
                      "max_delta_within_tolerance": 0.0}
    if shapes is not None:
        outline_stats_.update(same_shape=0, max_shape_mismatch_units=0.0)
    _bind_redrawn(font, redrawn, report)
    shaping = ShapingComparison(
        font, ref, {**gmap.stand, **gmap.f2r}, tolerances.position,
        removals, redrawn, binding, switched, _flip(through or {}),
        rebuilt)
    n_metrics = 0

    for loc in locations:
        font.set_location(loc.coords)
        ref.set_location(loc.coords)
        removals.expected.set_location(loc.coords)
        if removals.twinned is not None:
            removals.twinned.set_location(loc.coords)
        if rebuilt is not None:
            rebuilt.font.set_location(loc.coords)
        adv_f, adv_r = _advances(font), _advances(ref)

        with _timed(report, "outlines"):
            _compare_glyphs(font, ref, gmap, loc.id, adv_f, adv_r,
                            tolerances.coordinate, tolerances.position,
                            shapes, outline_diffs, outline_stats_)

        with _timed(report, "metrics"):
            n_metrics += tables.compare_metrics_at(font, ref, loc.id,
                                                   metric_diffs)

        with _timed(report, "shaping"):
            if loc.coords == default:
                pairs = shaped
            else:
                pairs = [(shape_run(font, run, adv_f),
                          shape_run(ref, run, adv_r))
                         for run in corpus.runs]
            for run, (sf, sr) in zip(corpus.runs, pairs, strict=True):
                shaping.compare(run, loc.id, sf, sr)

    for diff in (*outline_diffs.values(), *metric_diffs.values()):
        name = diff.detail.get("glyph", {}).get("font")
        if name is None:
            continue
        if font.gid_of[name] in redrawn:
            diff.detail["cause"] = {"promoted_composite": [name]}
        elif _brought_back(brought, [name]):
            diff.detail["cause"] = {"switched_back": [name]}
    for diff in (*outline_diffs.values(), *metric_diffs.values(),
                 *shaping.diffs.values()):
        report.add(diff)
    _bind_switched_glyf(font, ref, gmap, brought, report)
    removals.explain_tables(font, ref, report, redrawn | switched)

    # -- Coverage ------------------------------------------------------------
    n_loc = len(locations)
    n_glyphs = len(gmap.compared())
    report.cover("outlines", n_glyphs * n_loc, "glyph x location",
                 glyphs=n_glyphs, locations=n_loc, **outline_stats_)
    report.cover("metrics", n_metrics, "metric x location")
    runs = corpus.runs
    for kind, check in (("chars", "shaping"), ("feature", "shaping"),
                        ("kerning", "kerning"), ("marks", "marks")):
        units = sum(len(r.units) for r in runs if r.kind == kind)
        report.cover(check, units * n_loc, "unit x location")
    report.coverage["shaping"].extra.update(
        characters=corpus.counts["chars"],
        features=corpus.counts["features"],
        feature_examples=corpus.counts["feature_examples"],
        feature_tests=corpus.counts["feature_tests"],
        runs=len(runs),
    )
    laid = {kind: len({(t.run, t.unit) for t in corpus.tests
                       if t.key[0] == kind}) for kind in KINDS}
    reach = {kind: {side: corpus.reach[kind][side].to_json()
                    for side in SIDES} for kind in KINDS}
    report.coverage["kerning"].extra.update(
        pairs=laid["kerning"],
        adjacent_pairs=sum(len(r.units) for r in runs
                           if r.kind == "kerning"),
        cross_script_pairs_skipped=corpus.counts[
            "kerning_cross_script_skipped"],
        reach=reach["kerning"],
    )
    report.coverage["marks"].extra.update(
        sequences=laid["marks"], reach=reach["marks"])
    report.coverage["not_compared"] = CheckStats(
        compared=0, unit="", extra={"items": tables.NOT_COMPARED}
    )
    report.timings["total"] = time.perf_counter() - start
    return report


def lonely_report(present: Path, missing: Path, side: str,
                  tolerances: Tolerances = EXACT) -> Report:
    """Report a font that one of two folders lacks: a whole font
    added or dropped.

    Args:
        present: The font that exists.
        missing: Where its partner would be.
        side: ``font`` when only the font under test has it (added),
            ``reference`` when only the reference does (dropped).
        tolerances: Those of the folder's other reports.
    """

    report = Report(font={}, reference={},
                    tolerances=_tolerance_record(tolerances))
    here = Font(present).describe()
    gone = {"path": str(missing), "sha256": None}
    report.font, report.reference = ((here, gone) if side == "font"
                                     else (gone, here))
    change = "added" if side == "font" else "dropped"
    report.add(Difference(
        check="font", id=f"font:only-in-{side}",
        message=f"{present.name} only in the {side}: the whole font "
                f"{change}",
        detail={"side": side, "font": present.name},
    ))
    return report


def _tolerance_record(tolerances: Tolerances) -> dict[str, float]:
    """The tolerances as a report records them; the shape one is added
    for static fonts."""

    return {"coordinate_units": tolerances.coordinate,
            "position_units": tolerances.position}


# ---------------------------------------------------------------------------
# Helpers


def _advances(font: Font) -> list[int]:
    return [font.advance(g) for g in range(len(font.glyph_order))]


def _aligned(runs, shaped):
    """Yield glyph id lists of units whose two outputs line up."""

    for run, (sf, sr) in zip(runs, shaped, strict=True):
        if sf.clusters == sr.clusters:
            yield sf.gids, sr.gids
            continue
        for lo, hi in run.unit_spans:
            a, b = _cluster_range(sf.clusters, lo, hi)
            c, d = _cluster_range(sr.clusters, lo, hi)
            if sf.clusters[a:b] == sr.clusters[c:d]:
                yield sf.gids[a:b], sr.gids[c:d]


def _cluster_range(clusters: list[int], lo: int, hi: int):
    return (bisect.bisect_left(clusters, lo),
            bisect.bisect_left(clusters, hi))


def _check_lookup_coverage(layouts: list[Layout], corpus: Corpus,
                           report: Report) -> None:
    """Report every lookup of either font that no shaped test reaches.

    A lookup type the corpus cannot build tests for (cursive or
    contextual positioning, today) fails here, loudly, instead of
    passing unseen.
    """

    totals = {}
    for side, layout, reached in zip(("font", "reference"), layouts,
                                     corpus.reached, strict=True):
        lookups = layout.lookups
        for (table, li), info in sorted(lookups.items()):
            if (table, li) in reached:
                continue
            feats = ", ".join(info["features"]) or "no feature"
            why = ("used by no feature or rule, dead" if info["dead"]
                   else "reached by no test")
            report.add(Difference(
                check="coverage", id=f"coverage:{side}:{table}:{li}",
                message=f"{side} {table} lookup {li} (type {info['type']}, "
                        f"{feats}): {why}",
                detail={"side": side, "table": table, "lookup": li,
                        **info},
            ))
        totals[side] = {"lookups": len(lookups),
                        "reached": len(reached & lookups.keys())}
    report.cover("lookups", sum(t["lookups"] for t in totals.values()),
                 "lookups of both fonts", **totals)


def _flip(through: dict[int, int]) -> dict[int, int]:
    """Reference glyph to the other family's: each glyph the promotion
    replaced to the one it shows, and back (`period` to `period.ss07`,
    `period.ss07` to `period`)."""

    return {**{v: k for k, v in through.items()}, **through}


def _bind_redrawn(font: Font, redrawn: frozenset[int],
                  report: Report) -> None:
    """Give the gate's mark records of a redrawn composite (anchors
    moved with its parts, `promotions.redrawn_composites`) the cause
    ``promoted_composite``; its kerning needs a spacing rule."""

    names = {font.glyph_order[g] for g in redrawn}
    for diff in report.differences:
        if diff.check != "GPOS" or diff.detail.get("kind") != "mark":
            continue
        glyph = diff.detail["glyph"]["font"]
        if glyph in names and "cause" not in diff.detail:
            diff.detail["cause"] = {"promoted_composite": [glyph]}


def _brought_back(brought: BackReference | None,
                  names: list[str]) -> bool:
    """True if every one of ``names`` is a back glyph drawn otherwise
    than its partner, as the back reference draws it."""

    return brought is not None and all(
        n in brought.redrawn and brought.holds(n) for n in names)


def _bind_switched_glyf(font: Font, ref: Font, gmap: GlyphMap,
                        brought: BackReference | None,
                        report: Report) -> None:
    """Give a `glyf` record whose glyphs are all brought back as the
    back reference draws them (`_brought_back`) the cause
    ``switched_back``: their partners are the other family's."""

    for diff in report.differences:
        if diff.check != "glyf" or "cause" in diff.detail:
            continue
        one = diff.detail.get("glyph")
        names = [one["font"]] if one else [
            font.glyph_order[gmap.r2f[ref.gid_of[n]]]
            for n in diff.detail.get("glyphs", [])]
        if names and _brought_back(brought, names):
            diff.detail["cause"] = {"switched_back": sorted(names)}


def _glyph_info(font: Font, ref: Font, gmap: GlyphMap, f: int,
                r: int) -> dict:
    """A paired glyph as records name it: the characters are the font's,
    the reference's where the font gave its glyph none (a promoted
    default holds its characters, its partner the alternate's)."""

    cps = font.codepoints_of.get(f) or ref.codepoints_of.get(r, [])
    return {
        "font": font.glyph_order[f],
        "reference": ref.glyph_order[r],
        "codepoints": [f"U+{cp:04X}" for cp in cps],
        "chars": "".join(chr(cp) for cp in cps),
        "paired_by": gmap.source.get(
            f, "stand-in" if f in gmap.stand else None),
    }


def _compare_glyphs(font, ref, gmap, loc_id, adv_f, adv_r, coord_tol,
                    pos_tol, shape_tol, outline_diffs, stats) -> None:
    """Compare outline and advance of every paired glyph at one location.

    Outlines match by points; with ``shape_tol`` (static fonts), an
    outline of other points matches when its shape does.
    """

    for f, r in gmap.compared():
        # a stand-in is named by its own name: its partner has a record
        name = ref.glyph_order[r] if f in gmap.f2r else font.glyph_order[f]

        if abs(adv_f[f] - adv_r[r]) > pos_tol:
            key = f"advance:{name}"
            diff = outline_diffs.get(key)
            if diff is None:
                diff = outline_diffs[key] = Difference(
                    check="advance", id=key,
                    message=f"advance of {name} differs",
                    detail={"glyph": _glyph_info(font, ref, gmap, f, r)},
                )
            diff.locations.append({"location": loc_id, "font": adv_f[f],
                                   "reference": adv_r[r]})

        ops_f, ops_r = font.outline(f), ref.outline(r)
        verdict = compare_outlines(ops_f, ops_r, coord_tol)
        if verdict.equal:
            if verdict.max_delta == 0 and not verdict.reordered:
                stats["equal"] += 1
            else:
                stats["within_tolerance"] += 1
                stats["reordered"] += verdict.reordered
                stats["max_delta_within_tolerance"] = max(
                    stats["max_delta_within_tolerance"], verdict.max_delta
                )
            continue

        mismatch = None
        if shape_tol is not None:
            mismatch = shape_mismatch(font, f, ref, r)
            if mismatch <= shape_tol:
                stats["same_shape"] += 1
                stats["max_shape_mismatch_units"] = max(
                    stats["max_shape_mismatch_units"], mismatch
                )
                continue

        key = f"outline:{name}"
        diff = outline_diffs.get(key)
        if diff is None:
            info = _glyph_info(font, ref, gmap, f, r)
            diff = outline_diffs[key] = Difference(
                check="outline", id=key,
                message=f"outline of {name} {info['chars']!r} differs",
                detail={"glyph": info},
            )
        sf, sr = outline_stats(ops_f), outline_stats(ops_r)
        diff.locations.append({
            "location": loc_id,
            "structure": "same" if verdict.max_delta is not None
            and sf["points"] == sr["points"] else "differs",
            "max_point_delta": verdict.max_delta,
            **({} if mismatch is None else
               {"shape_mismatch_units": mismatch}),
            "ink_difference_units2": ink_difference(ops_f, ops_r),
            "font": {**sf, "path": svg_path(ops_f)},
            "reference": {**sr, "path": svg_path(ops_r)},
        })


def _check_glyph_set(font: Font, ref: Font, gmap: GlyphMap,
                     removals: Removals, report: Report,
                     through: dict[int, int]) -> None:
    """Report unpaired glyphs, and renamed ones as one record.

    A glyph only in the reference says whether something the font kept
    reached it (``lost``, `Removals.lost`): if not, it went with removed
    features or private-use code points; if so, it is a loss. Renamed
    pairs follow from a promotion when each reference glyph is one the
    promotion moves or shows (``through``): `a` holds `a.2`'s drawing.
    """

    for f, name in enumerate(font.glyph_order):
        if f not in gmap.f2r and f not in gmap.stand:
            report.add(Difference(
                check="glyphset", id=f"glyphset:font-only:{name}",
                message=f"glyph {name} has no counterpart in reference",
                detail={"glyph": name, "side": "font"},
            ))
    for r, name in enumerate(ref.glyph_order):
        if r not in gmap.r2f:
            lost = r in removals.lost
            report.add(Difference(
                check="glyphset", id=f"glyphset:reference-only:{name}",
                message=f"glyph {name} has no counterpart in font"
                        + ("; reached by what stays" if lost else ""),
                detail={"glyph": name, "side": "reference", "lost": lost},
            ))

    renamed = [
        [font.glyph_order[f], ref.glyph_order[r]]
        for f, r in gmap.compared()
        if font.glyph_order[f] != ref.glyph_order[r]
    ]
    if renamed:
        moved = through.keys() | set(through.values())
        stand = {font.glyph_order[f] for f in gmap.stand}
        promoted = removals.promotion is not None and all(
            ref.gid_of[r] in moved or f in stand for f, r in renamed)
        report.add(Difference(
            check="glyphset", id="glyphset:names",
            message=f"{len(renamed)} paired glyphs have other names",
            detail={"pairs": renamed, **({"follows_from": {
                "promoted": sorted(removals.promotion.tags)}}
                if promoted else {})},
        ))
    moved = sum(1 for f, r in gmap.f2r.items() if f != r)
    by_source: dict[str, int] = {}
    for src in gmap.source.values():
        by_source[src] = by_source.get(src, 0) + 1
    report.cover("glyphset", len(font.glyph_order), "glyphs in font",
                 reference_glyphs=len(ref.glyph_order),
                 paired=len(gmap.f2r), paired_by=by_source,
                 stand_ins=len(gmap.stand),
                 other_glyph_id=moved)


def _check_trimmed(font: Font, ref: Font, trimmed: Declared,
                   report: Report) -> None:
    """Hold the fonts to a trim's record (`swinter.trim`).

    A glyph it names that the font lacks, and nothing kept reached,
    names its group, as a trimmed character does (``trimmed``). A
    character, glyph or switch it names that the font still has is a
    difference: the record says it went. So is one the reference never
    had, in a group the reference holds a part of: the record declares
    what was not there, unless it says no font of the style mapped it
    (`swinter.trim.Group.unmapped`). A group the reference holds
    nothing of was cut before it: ``removed.trimmed_before``.
    """

    if not trimmed:
        return
    italic = is_italic(ref)
    glyphs = trimmed.glyphs(italic)
    for diff in report.differences:
        detail = diff.detail
        if diff.check == "glyphset" and detail.get("side") == "reference" \
                and detail["glyph"] in glyphs and not detail.get("lost"):
            detail["trimmed"] = glyphs[detail["glyph"]]

    # Each item: its record id, words, group; whether each font has it
    features = layout_features(font), layout_features(ref)
    unmapped = trimmed.unmapped_in(italic)
    items = [(f"U+{cp:04X}", f"U+{cp:04X} {chr(cp)!r}", gid,
              cp in font.cmap, cp in ref.cmap)
             for cp, gid in trimmed.codepoints.items()
             if cp not in unmapped or cp in font.cmap]
    items += [(f"glyph:{name}", f"glyph {name}", gid,
               name in font.gid_of, name in ref.gid_of)
              for name, gid in glyphs.items()]
    items += [(f"feature:{tag}", f"feature {tag}", gid,
               tag in features[0], tag in features[1])
              for tag, gid in trimmed.features.items()]

    held = {gid for _, _, gid, _, there in items if there}
    report.removed["trimmed_before"] = sorted(
        {gid for _, _, gid, _, _ in items} - held)
    for key, what, gid, kept, there in sorted(items):
        if kept:
            report.add(Difference(
                check="trimmed", id=f"trimmed:{key}",
                message=f"{what} is trimmed ({gid}), but the font has it",
                detail={"item": key, "group": gid}))
        elif not there and gid in held:
            report.add(Difference(
                check="trimmed", id=f"trimmed:never:{key}",
                message=f"{what} is trimmed ({gid}), but the reference "
                        "never had it",
                detail={"item": key, "group": gid}))


def _check_cmap(font: Font, ref: Font, gmap: GlyphMap, report: Report,
                through: dict[int, int],
                promotion: Promotion | None = None,
                trimmed: dict[int, str] | None = None) -> None:
    """Report code points mapped in one font only, or to unpaired glyphs.

    A promotion maps the reference's code point ``through`` to the glyph
    it shows (`promotions.Promotion.through`): the character now shows
    that drawing, a record of its own (private-use characters have no
    shaping test). It follows from the promotion, or, where the glyph is
    a twin (a new default combined with another switch, as the
    reference never set it), has the cause ``promoted_twin``.

    A ``trimmed`` code point the reference only maps says its group
    (`_check_trimmed` holds the record)."""

    twins = {x for pairs in (promotion.twins if promotion else {}).values()
             for x in pairs}
    trimmed = trimmed or {}

    cps = sorted(set(font.cmap) | set(ref.cmap))
    for cp in cps:
        f, r = font.cmap.get(cp), ref.cmap.get(cp)
        label = f"U+{cp:04X}"
        if f is None or r is None:
            side = "font" if r is None else "reference"
            group = trimmed.get(cp) if side == "reference" else None
            report.add(Difference(
                check="cmap", id=f"cmap:{label}",
                message=f"{label} {chr(cp)!r} mapped only in {side}"
                        + (f" (trimmed: {group})" if group else ""),
                detail={"codepoint": label, "char": chr(cp), "side": side,
                        **({"trimmed": group} if group else {})},
            ))
        elif gmap.f2r.get(f) != through.get(r, r):
            report.add(Difference(
                check="cmap", id=f"cmap:{label}",
                message=f"{label} {chr(cp)!r} maps to unpaired glyphs",
                detail={"codepoint": label, "char": chr(cp),
                        "font": font.glyph_order[f],
                        "reference": ref.glyph_order[r]},
            ))
        elif r in through and promotion is not None:
            shown = ref.glyph_order[through[r]]
            why = {"cause": {"promoted_twin": [chr(cp)]}} if r in twins \
                else {"follows_from": {
                    "promoted": promotion.tags_of({r, through[r]})}}
            report.add(Difference(
                check="cmap", id=f"cmap:{label}",
                message=f"{label} {chr(cp)!r} now shows {shown}, not "
                        f"{ref.glyph_order[r]}",
                detail={"codepoint": label, "char": chr(cp),
                        "font": font.glyph_order[f],
                        "reference": ref.glyph_order[r],
                        "shows": shown, **why},
            ))

    # Variation sequences: each maps to its own glyph or, with None, to
    # the base character's default glyph.
    def uvs(f: Font) -> dict[tuple[int, int], int | None]:
        out = {}
        for st in f.tt["cmap"].tables:
            if st.format == 14:
                for vs, entries in st.uvsDict.items():
                    for cp, g in entries:
                        out[(cp, vs)] = f.gid_of[g] if g else f.cmap.get(cp)
        return out

    uf, ur = uvs(font), uvs(ref)
    for key in sorted(set(uf) | set(ur)):
        label = f"U+{key[0]:04X}+U+{key[1]:04X}"
        detail = {"codepoint": f"U+{key[0]:04X}",
                  "selector": f"U+{key[1]:04X}"}
        if (key in uf) != (key in ur):
            report.add(Difference(
                check="cmap", id=f"cmap:{label}",
                message="variation sequence in one font only",
                detail=detail,
            ))
        elif gmap.f2r.get(uf[key]) != ur[key]:
            names = [f.glyph_order[g] if g is not None else None
                     for f, g in ((font, uf[key]), (ref, ur[key]))]
            report.add(Difference(
                check="cmap", id=f"cmap:{label}",
                message=f"variation sequence {label} maps to unpaired "
                        "glyphs",
                detail={**detail, "font": names[0],
                        "reference": names[1]},
            ))
    report.cover("cmap", len(cps), "code points",
                 variation_sequences=len(set(uf) | set(ur)))
