"""Turn the layout examples of both fonts into shaping runs.

A *run* is one HarfBuzz buffer: many test units laid end to end, shaped
with one feature setting, script and language. One long buffer is much
faster than thousands of tiny ones, and per-character clusters let each
output glyph be traced back to its unit.

A kerning or mark test is made for glyphs (`Layout.targets`), but HarfBuzz
takes text: the recipes of its glyphs, laid side by side with their
features merged, may set other glyphs. So the corpus checks, once shaped
(`Corpus.settle`), that each test sets the glyphs it was made for, in the
font whose tables it came from. A test that does not is laid out again
*isolated*: each recipe's features on its own span of text, every other
substitution feature off there (`Run.spans`). What that does not set
either is *not reachable by text*, counted with its reason, and tests
nothing: the table gate (`gpos`) compares those values.
"""

from __future__ import annotations

import bisect
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field, replace
from functools import cache, cached_property
from typing import Any, Protocol

import uharfbuzz as hb

from .font import Font
from .layout import (
    DEFAULT_LANG,
    ExampleKey,
    Features,
    Layout,
    LookupRef,
    Recipe,
)

SEPARATOR = (0x20,)
"""Text put between feature units, so one test does not feed the next."""

KEPT_ON = frozenset({"rvrn"})
"""Substitution features an isolated span keeps: `rvrn` follows the
location, no reader switches it."""

MAX_RANGES = 2000
"""Feature ranges of an isolated run, all tags together. HarfBuzz fails a
buffer of more than 4,095 (uharfbuzz 0.57: `MemoryError`), and fewer
where the font decomposes the text: a font without `ǟ ȧ ậ`, set as
`a` and marks, failed a run of 3,460 `aalt` ranges (SW-362). Measured
on such a font against its base (the trim of #43, Roman): 4,000
fails, 3,000, 2,500 and 2,000 pass in the same time (53-55 s), so
2,000 leaves room for a font that decomposes more. Each tag a span
names may take a range per segment, so a run takes at most this many
segments per tag, and the next ones start a run of their own."""

REACH_EXAMPLES = 5
"""Examples per reason of the tests not reachable by text."""

HbFeatures = dict[str, int | list[tuple[int, int, int]]]
"""Features as HarfBuzz takes them: a value for the whole buffer, or
``(start, end, value)`` per cluster range."""


@dataclass
class Run:
    """One shaping buffer and the test units in it.

    Attributes:
        kind: ``chars``, ``feature``, ``kerning`` or ``marks``.
        feature: The feature under test (``feature`` runs).
        state: Its value: 0 off, 1 on, from 2 the number of an
            alternate (`aalt=2`).
        features: All features set for the whole buffer.
        script: ISO 15924 script, None to let HarfBuzz guess.
        language: OpenType language tag, ``dflt`` for the default.
        segments: Pieces of text; a unit spans whole segments.
        units: ``(first segment, end segment)`` per test unit.
        spans: For an isolated run, the features of each segment, set on
            its span of text only; None for a run of one setting.
        off: Substitution features an isolated run turns off on every
            span that does not set them.
    """

    kind: str
    feature: str | None
    state: int | None
    features: dict[str, int]
    script: str | None
    language: str
    segments: list[tuple[int, ...]] = field(default_factory=list)
    units: list[tuple[int, int]] = field(default_factory=list)
    spans: list[Features] | None = None
    off: frozenset[str] = frozenset()

    @cached_property
    def codepoints(self) -> list[int]:
        """The whole buffer text. Read after the run is complete."""

        return [cp for seg in self.segments for cp in seg]

    @cached_property
    def starts(self) -> list[int]:
        """Code point offset where each segment starts."""

        out, pos = [], 0
        for seg in self.segments:
            out.append(pos)
            pos += len(seg)
        return out

    @cached_property
    def unit_spans(self) -> list[tuple[int, int]]:
        """Code point range ``[lo, hi)`` of each unit."""

        starts = self.starts
        ends = [*starts[1:], len(self.codepoints)]
        return [(starts[a], ends[b - 1]) for a, b in self.units]

    @cached_property
    def units_of_segment(self) -> list[list[int]]:
        """Indices of the units that contain each segment."""

        out: list[list[int]] = [[] for _ in self.segments]
        for i, (a, b) in enumerate(self.units):
            for seg in range(a, b):
                out[seg].append(i)
        return out

    @property
    def bcp47(self) -> str | None:
        """The language as HarfBuzz wants it, None for the default."""

        if self.language == DEFAULT_LANG:
            return None
        return hb.ot_tag_to_language(self.language.ljust(4))

    def segment_of(self, cluster: int) -> int:
        """Return the segment holding the code point at ``cluster``."""

        return bisect.bisect_right(self.starts, cluster) - 1

    def setting(self, lo: int, hi: int) -> dict[str, int]:
        """The features set on code points ``lo..hi``: the buffer's,
        and an isolated run's spans there, each at its largest value."""

        out = dict(self.features)
        if self.spans is not None:
            for seg in range(self.segment_of(lo), self.segment_of(hi - 1) + 1):
                for tag, value in self.spans[seg]:
                    out[tag] = max(out.get(tag, 0), value)
        return out

    def turned_off(self, tags: frozenset[str]) -> Run:
        """This run with ``tags`` off, on the buffer and every span."""

        spans = None if self.spans is None else [
            tuple((t, 0 if t in tags else v) for t, v in own)
            for own in self.spans]
        return replace(self, features={**self.features,
                                       **dict.fromkeys(tags, 0)},
                       spans=spans)

    def spans_of(self, unit: int) -> list[Features]:
        """The features of each segment of ``unit``, of an isolated run."""

        first, end = self.units[unit]
        return (self.spans or [])[first:end]

    @cached_property
    def hb_features(self) -> HbFeatures:
        """The features as HarfBuzz takes them. Read after the run is
        complete.

        An isolated run gives ranges only to the tags its spans name,
        equal neighbours joined: HarfBuzz has a mask bit for each value
        of a ranged feature, about 30 in all, and silently drops the
        features that do not fit. The other substitution features are
        off for the whole buffer.
        """

        if self.spans is None:
            return dict(self.features)
        named = sorted({tag for own in self.spans for tag, _ in own})
        out: HbFeatures = dict.fromkeys(self.off - set(named), 0)
        ends = [*self.starts[1:], len(self.codepoints)]
        for tag in named:
            ranges: list[tuple[int, int, int]] = []
            for start, end, own in zip(self.starts, ends, self.spans,
                                       strict=True):
                value = dict(own).get(tag, 0)
                if ranges and ranges[-1][2] == value:
                    ranges[-1] = (ranges[-1][0], end, value)
                else:
                    ranges.append((start, end, value))
            out[tag] = ranges
        return out


class Output(Protocol):
    """What `Corpus.settle` reads of a shaped run."""

    gids: list[int]
    clusters: list[int]


Shaper = Callable[[int, Run], Output]
"""Shapes a run at the default location in one font: 0 the font under
test, 1 the reference."""


@dataclass(frozen=True)
class Test:
    """Where a kerning or mark example was laid out.

    Attributes:
        key: The example (`ExampleKey`).
        run: Index of its run in `Corpus.runs`.
        unit: Index of its unit in that run.
    """

    key: ExampleKey
    run: int
    unit: int


@dataclass
class Reach:
    """Whether the kerning or mark tests of one font set their glyphs.

    Counted per target: one glyph pair, or one sequence of base and
    marks, that the font's tables position (`Layout.targets`).

    Attributes:
        targets: Targets the tables give.
        merged: Set by the text of their recipes, features merged.
        isolated: Set only isolated, each recipe's features on its own
            span.
        respelled: Set only by other recipes of their glyphs, isolated
            (`Layout.respell`).
        unreachable: None of these; by reason, their examples.
    """

    targets: int = 0
    merged: int = 0
    isolated: int = 0
    respelled: int = 0
    unreachable: dict[str, list[dict[str, Any]]] = field(
        default_factory=dict)

    def to_json(self) -> dict[str, Any]:
        """Counts and examples for the report's coverage."""

        return {
            "targets": self.targets,
            "merged": self.merged,
            "isolated": self.isolated,
            "respelled": self.respelled,
            "unreachable": sum(len(v) for v in self.unreachable.values()),
            "unreachable_by_reason": {
                reason: {"count": len(found),
                         "examples": found[:REACH_EXAMPLES]}
                for reason, found in sorted(self.unreachable.items())
            },
        }


class _ScriptOf:
    """Cached script lookup for code points and texts."""

    def __init__(self, font: Font) -> None:
        self.script_of = cache(font.script_of)

    def text(self, text: tuple[int, ...]) -> str | bool | None:
        """First strong script of a text; False if it mixes two."""

        found = None
        for cp in text:
            s = self.script_of(cp)
            if s is None:
                continue
            if found is None:
                found = s
            elif s != found:
                return False
        return found


Target = tuple[int, ...]
"""Glyph ids a kerning or mark test was made for, in text order, in the
font whose tables gave it."""

SIDES = ("font", "reference")
KINDS = ("kerning", "marks")


@dataclass
class Corpus:
    """All runs, with the counts the report quotes.

    Attributes:
        runs: The shaping buffers.
        counts: Sizes the report quotes.
        reached: Per layout (font, reference), the lookups that some
            shaped example exercises. Kerning and mark examples count
            once `settle` saw them set their glyphs.
        layouts: The layouts of the font and the reference.
        tests: The kerning and mark examples, where each was laid out.
        reach: Per kind (``kerning``, ``marks``) and side, how many of
            their targets the tests set; filled by `settle`.
        off: The substitution features an isolated run turns off.
        scripts: Script lookup, to lay out isolated runs.
        skipped: Kerning examples of two scripts, never laid out: no
            text run of one script sets them.
    """

    runs: list[Run]
    counts: dict[str, int]
    reached: list[set[LookupRef]]
    layouts: list[Layout] = field(default_factory=list)
    tests: list[Test] = field(default_factory=list)
    reach: dict[str, dict[str, Reach]] = field(default_factory=dict)
    off: frozenset[str] = frozenset()
    scripts: _ScriptOf | None = None
    skipped: list[ExampleKey] = field(default_factory=list)

    # -- Laying out kerning and mark tests -----------------------------------

    def lay_out(self, keys: Iterable[ExampleKey], isolated: bool
                ) -> list[Test]:
        """Lay kerning and mark examples out into new runs.

        Merged, a run holds the examples of one setting: their recipes'
        features merged, as text set with one setting. Kerning pairs
        are chained, ``AV``, ``VA``, ``AW``: every neighbour pair is a
        unit, so the joins test pairs of their own. Isolated, each
        segment keeps its recipe's features on its own span (`Run.spans`).

        Returns:
            Where each example went; a kerning example of two scripts
            goes nowhere (`skipped`).
        """

        pairs: dict[tuple, dict[tuple, list[tuple]]] = defaultdict(
            lambda: defaultdict(list))
        marks: dict[tuple, dict[tuple, list[ExampleKey]]] = defaultdict(
            lambda: defaultdict(list))
        for key in sorted(set(keys), key=repr):
            kind, example = key
            recipes = (example[0], example[1]) if kind == "kerning" \
                else example[0]
            text = tuple(cp for r in recipes for cp in r.text)
            script = self.scripts.text(text)
            if script is False:
                if kind == "kerning":
                    self.skipped.append(key)
                    continue
                script = None
            lang = _lang(*recipes)
            if isolated:
                # One run per set of tags named: few ranged features.
                named = tuple(sorted({t for r in recipes
                                      for t, _ in r.features}))
                setting = (named, script, lang)
                parts = tuple((r.text, r.features) for r in recipes)
            else:
                merged: Features = ()
                for r in recipes:
                    merged = _merge(merged, r.features)
                setting = (merged, script, lang)
                parts = tuple((r.text, ()) for r in recipes)
            if kind == "kerning":
                pairs[setting][parts[0]].append((parts[1], key))
            else:
                marks[setting][parts].append(key)

        def room(run: Run, feats: Features, need: int) -> bool:
            """True if ``need`` more segments keep ``run`` within
            `MAX_RANGES`: a merged run has no ranges."""

            if not isolated:
                return True
            return (len(run.segments) + need) * max(1, len(feats)) \
                <= MAX_RANGES

        def chain(run: Run) -> None:
            run.units = [(k, k + 2) for k in range(len(run.segments) - 1)]
            self.runs.append(run)

        tests: list[Test] = []
        for (feats, script, lang), by_left in sorted(
                pairs.items(), key=lambda kv: repr(kv[0])):
            run = self._new_run("kerning", feats, script, lang, isolated)
            for left, rights in sorted(by_left.items()):
                keys_of: dict[tuple, list[ExampleKey]] = defaultdict(list)
                for right, key in rights:
                    keys_of[right].append(key)
                for right, found in sorted(keys_of.items()):
                    if run.segments and not room(run, feats, 2):
                        chain(run)
                        run = self._new_run("kerning", feats, script, lang,
                                            isolated)
                    unit = _append(run, left)
                    _append(run, right)
                    tests += [Test(key, len(self.runs), unit)
                              for key in found]
            chain(run)
        for (feats, script, lang), by_parts in sorted(
                marks.items(), key=lambda kv: repr(kv[0])):
            run = self._new_run("marks", feats, script, lang, isolated)
            for parts, found in sorted(by_parts.items()):
                if run.segments and not room(run, feats, len(parts)):
                    self.runs.append(run)
                    run = self._new_run("marks", feats, script, lang,
                                        isolated)
                first = len(run.segments)
                for part in parts:
                    _append(run, part)
                run.units.append((first, len(run.segments)))
                tests += [Test(key, len(self.runs), len(run.units) - 1)
                          for key in found]
            self.runs.append(run)
        return tests

    def _new_run(self, kind: str, feats: Features, script: str | None,
                 lang: str, isolated: bool) -> Run:
        if isolated:
            return Run(kind, None, None, {}, script, lang, spans=[],
                       off=self.off)
        return Run(kind, None, None, dict(feats), script, lang)

    # -- Settling: does each test set its glyphs? ----------------------------

    def settle(self, shape: Shaper) -> list[tuple[Output, Output]]:
        """Shape every run at the default location in both fonts, and
        check that each kerning and mark test sets its glyphs.

        A test that does not, in the font whose tables gave it, is laid
        out again, isolated, then with its glyphs' other recipes
        (`Layout.respell`); what none of these sets is not reachable by
        text (`reach`). Substitutions vary across the design space only
        by `FeatureVariations`, which no shaping check covers yet
        (SW-74), so the default location tells.

        Args:
            shape: Shapes a run in one font, at the default location.

        Returns:
            Each run shaped in both fonts, the isolated runs included:
            they are appended to `runs`.
        """

        shaped = [(shape(0, run), shape(1, run)) for run in self.runs]
        status: dict[tuple[str, int, Target], str] = {}
        failed = self._check(self.tests, shaped, "merged", status)

        def again(keys: Iterable[ExampleKey], stage: str) -> list[Test]:
            first = len(self.runs)
            retry = self.lay_out(keys, isolated=True)
            shaped.extend((shape(0, run), shape(1, run))
                          for run in self.runs[first:])
            self.tests += retry
            return self._check(retry, shaped, stage, status)

        failed = again({t.key for t in failed}, "isolated")
        respelled = [new for test in failed
                     for side, layout in enumerate(self.layouts)
                     for target in layout.targets.get(test.key, ())
                     if (test.key[0], side, target) not in status
                     for new in layout.respell(test.key, target)]
        again(respelled, "respelled")

        self._count(status, failed, shaped)
        return shaped

    def _check(self, tests: list[Test], shaped, stage: str,
               status: dict[tuple[str, int, Target], str]) -> list[Test]:
        """Mark the targets ``tests`` set with ``stage``; return the tests
        that left one of theirs unset."""

        failed = []
        for test in tests:
            run = self.runs[test.run]
            lo, hi = run.unit_spans[test.unit]
            missed = False
            for side, layout in enumerate(self.layouts):
                targets = layout.targets.get(test.key, ())
                if not targets:
                    continue
                out = _unit_glyphs(shaped[test.run][side], lo, hi)
                hit = False
                for target in targets:
                    state = (test.key[0], side, target)
                    if _contains(out, target):
                        status.setdefault(state, stage)
                        hit = True
                    elif state not in status:
                        missed = True
                if hit:
                    self.reached[side] |= layout.reach.get(test.key, set())
            if missed:
                failed.append(test)
        return failed

    def _count(self, status: dict[tuple[str, int, Target], str],
               failed: list[Test], shaped) -> None:
        """Fill `reach`: every target of the tables, how it was set or
        why it was not."""

        for kind in KINDS:
            self.reach[kind] = {side: Reach() for side in SIDES}
        why: dict[tuple[str, int, Target], dict[str, Any]] = {}
        for test in failed:
            run = self.runs[test.run]
            lo, hi = run.unit_spans[test.unit]
            for side, layout in enumerate(self.layouts):
                out = _unit_glyphs(shaped[test.run][side], lo, hi)
                for target in layout.targets.get(test.key, ()):
                    why.setdefault((test.key[0], side, target), _example(
                        layout.font, target, run, test.unit, out))
        for key in self.skipped:
            for side, layout in enumerate(self.layouts):
                for target in layout.targets.get(key, ()):
                    why.setdefault((key[0], side, target), {
                        "reason": "two scripts",
                        "glyphs": _names(layout.font, target),
                        "text": _text(cp for r in key[1][:2]
                                      for cp in r.text)})

        for side, layout in enumerate(self.layouts):
            seen: set[tuple[str, Target]] = set()
            for key, targets in layout.targets.items():
                for target in targets:
                    if (key[0], target) in seen:
                        continue
                    seen.add((key[0], target))
                    reach = self.reach[key[0]][SIDES[side]]
                    reach.targets += 1
                    stage = status.get((key[0], side, target))
                    if stage is not None:
                        setattr(reach, stage, getattr(reach, stage) + 1)
                    else:
                        found = why[(key[0], side, target)]
                        reach.unreachable.setdefault(
                            found.pop("reason"), []).append(found)


def build_corpus(font: Font, ref: Font, layouts: list[Layout]) -> Corpus:
    """Build the shaping runs from the layouts of both fonts.

    Kerning and mark tests count as reaching their lookups only once
    `Corpus.settle` saw them set their glyphs.
    """

    scripts = _ScriptOf(ref)
    corpus = Corpus(runs=[], counts={}, reached=[set() for _ in layouts],
                    layouts=layouts, scripts=scripts,
                    off=frozenset(_substitution_tags(font, ref) - KEPT_ON))
    runs, counts, reached = corpus.runs, corpus.counts, corpus.reached

    def shaped(key: ExampleKey) -> None:
        """Note that the example ``key`` is in the corpus."""

        for layout, found in zip(layouts, reached, strict=True):
            found |= layout.reach.get(key, set())

    # -- Every character alone, default features -----------------------------
    groups: dict[str | None, list[tuple[int, ...]]] = defaultdict(list)
    cps = sorted(set(font.cmap) | set(ref.cmap))
    for cp in cps:
        groups[scripts.script_of(cp)].append((cp,))
    for script, texts in sorted(groups.items(), key=lambda kv: str(kv[0])):
        runs.append(_separated_run("chars", None, None, {}, script,
                                   DEFAULT_LANG, texts))
    counts["chars"] = len(cps)

    # -- Each GSUB feature on and off, and at each alternate's number --------
    examples: dict[str, set[Recipe]] = defaultdict(set)
    numbers: dict[str, dict[Recipe, int]] = defaultdict(dict)
    for layout in layouts:
        for tag, exs in layout.feature_examples.items():
            examples[tag] |= exs
        for tag, by_example in layout.feature_numbers.items():
            for ex, n in by_example.items():
                numbers[tag][ex] = max(numbers[tag].get(ex, 1), n)
    n_examples = n_tests = 0
    for tag, exs in sorted(examples.items()):
        by_setting: dict[tuple, list[tuple[tuple[int, ...], int]]] = \
            defaultdict(list)
        for ex in sorted(exs, key=Recipe.cost):
            shaped(("feature", tag, ex))
            script = scripts.text(ex.text)
            if script is False:
                script = None
            by_setting[(ex.features, script, ex.language)].append(
                (ex.text, numbers[tag].get(ex, 1)))
            n_examples += 1
        for (base, script, lang), texts in sorted(
            by_setting.items(), key=lambda kv: repr(kv[0])
        ):
            top = max(n for _, n in texts)
            for state in (1, 0, *range(2, top + 1)):
                feats = dict(base)
                feats[tag] = state
                chosen = [t for t, n in texts if state <= n]
                runs.append(_separated_run("feature", tag, state, feats,
                                           script, lang, chosen))
                n_tests += len(chosen)
    counts["feature_examples"] = n_examples
    counts["feature_tests"] = n_tests
    counts["features"] = len(examples)

    # -- Kerning pairs and mark attachment -----------------------------------
    keys: set[ExampleKey] = set()
    for layout in layouts:
        keys |= {("kerning", pair) for pair in layout.pairs}
        keys |= {("marks", test) for test in layout.mark_tests}
    corpus.tests = corpus.lay_out(keys, isolated=False)
    for kind in KINDS:
        counts[kind] = len({(t.run, t.unit) for t in corpus.tests
                            if t.key[0] == kind})
    counts["kerning_cross_script_skipped"] = len(corpus.skipped)
    return corpus


def _substitution_tags(*fonts: Font) -> set[str]:
    """Every `GSUB` feature tag of the fonts."""

    return {rec.FeatureTag for f in fonts if "GSUB" in f.tt
            for rec in f.tt["GSUB"].table.FeatureList.FeatureRecord}


def _append(run: Run, part: tuple[tuple[int, ...], Features]) -> int:
    """Append one segment, its span's features too if isolated; return
    its index."""

    text, features = part
    run.segments.append(text)
    if run.spans is not None:
        run.spans.append(features)
    return len(run.segments) - 1


def _unit_glyphs(s: Output, lo: int, hi: int) -> tuple[int, ...]:
    """The glyphs the clusters ``lo..hi`` came out as."""

    a = bisect.bisect_left(s.clusters, lo)
    b = bisect.bisect_left(s.clusters, hi)
    return tuple(s.gids[a:b])


def _contains(out: tuple[int, ...], target: Target) -> bool:
    """True if ``target`` stands in ``out`` side by side, in order."""

    n = len(target)
    if len(out) == n:
        return out == target
    return any(out[i:i + n] == target for i in range(len(out) - n + 1))


def _example(font: Font, target: Target, run: Run, unit: int,
             out: tuple[int, ...]) -> dict[str, Any]:
    """Why a target is not reachable by text, with what its isolated
    test set: its text changes in Unicode normalization (HarfBuzz
    composes it), or the text sets other glyphs."""

    lo, hi = run.unit_spans[unit]
    text = _text(run.codepoints[lo:hi])
    composed = unicodedata.normalize("NFC", text) != text
    return {
        "reason": "composed" if composed else "other glyphs",
        "glyphs": _names(font, target),
        "text": text,
        "spans": [dict(f) for f in run.spans_of(unit)],
        "set": _names(font, out),
    }


def _names(font: Font, gids: Iterable[int]) -> list[str]:
    return [font.glyph_order[g] for g in gids]


def _text(cps: Iterable[int]) -> str:
    return "".join(chr(cp) for cp in cps)


def _separated_run(kind, feature, state, features, script, language,
                   texts) -> Run:
    """Lay texts out with separators between them, one unit each."""

    run = Run(kind, feature, state, features, script, language)
    for text in texts:
        if run.segments:
            run.segments.append(SEPARATOR)
        run.units.append((len(run.segments), len(run.segments) + 1))
        run.segments.append(text)
    return run


def _merge(a: Features, b: Features) -> Features:
    merged = dict(a)
    for tag, value in b:
        merged[tag] = max(merged.get(tag, 0), value)
    return tuple(sorted(merged.items()))


def _lang(*recipes: Recipe) -> str:
    for r in recipes:
        if r.language != DEFAULT_LANG:
            return r.language
    return DEFAULT_LANG
