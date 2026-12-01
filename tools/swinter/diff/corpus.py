"""Turn the layout examples of both fonts into shaping runs.

A *run* is one HarfBuzz buffer: many test units laid end to end, shaped
with one feature setting, script and language. One long buffer is much
faster than thousands of tiny ones, and per-character clusters let each
output glyph be traced back to its unit.
"""

from __future__ import annotations

import bisect
from collections import defaultdict
from dataclasses import dataclass, field
from functools import cache, cached_property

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


@dataclass
class Run:
    """One shaping buffer and the test units in it.

    Attributes:
        kind: ``chars``, ``feature``, ``kerning`` or ``marks``.
        feature: The feature under test (``feature`` runs).
        state: 1 if that feature is on, 0 if off.
        features: All features set for the buffer.
        script: ISO 15924 script, None to let HarfBuzz guess.
        language: OpenType language tag, ``dflt`` for the default.
        segments: Pieces of text; a unit spans whole segments.
        units: ``(first segment, end segment)`` per test unit.
    """

    kind: str
    feature: str | None
    state: int | None
    features: dict[str, int]
    script: str | None
    language: str
    segments: list[tuple[int, ...]] = field(default_factory=list)
    units: list[tuple[int, int]] = field(default_factory=list)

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


@dataclass
class Corpus:
    """All runs, with the counts the report quotes.

    Attributes:
        runs: The shaping buffers.
        counts: Sizes the report quotes.
        reached: Per layout (font, reference), the lookups that some
            shaped example exercises.
    """

    runs: list[Run]
    counts: dict[str, int]
    reached: list[set[LookupRef]]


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


def build_corpus(font: Font, ref: Font, layouts: list[Layout]) -> Corpus:
    """Build the shaping runs from the layouts of both fonts."""

    scripts = _ScriptOf(ref)
    runs: list[Run] = []
    counts: dict[str, int] = {}
    reached: list[set[LookupRef]] = [set() for _ in layouts]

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

    # -- Each GSUB feature on and off ----------------------------------------
    examples: dict[str, set[Recipe]] = defaultdict(set)
    for layout in layouts:
        for tag, exs in layout.feature_examples.items():
            examples[tag] |= exs
    n_examples = 0
    for tag, exs in sorted(examples.items()):
        by_setting: dict[tuple, list[tuple[int, ...]]] = defaultdict(list)
        for ex in sorted(exs, key=Recipe.cost):
            shaped(("feature", tag, ex))
            script = scripts.text(ex.text)
            if script is False:
                script = None
            by_setting[(ex.features, script, ex.language)].append(ex.text)
            n_examples += 1
        for (base, script, lang), texts in sorted(
            by_setting.items(), key=lambda kv: repr(kv[0])
        ):
            for state in (1, 0):
                feats = dict(base)
                feats[tag] = state
                runs.append(_separated_run("feature", tag, state, feats,
                                           script, lang, texts))
    counts["feature_examples"] = n_examples
    counts["features"] = len(examples)

    # -- Kerning pairs, chained ----------------------------------------------
    pairs: set[tuple[Recipe, Recipe, str]] = set()
    for layout in layouts:
        pairs |= layout.pairs
    chains: dict[tuple, dict[tuple, list[tuple]]] = defaultdict(
        lambda: defaultdict(list)
    )
    skipped = 0
    for pair in sorted(pairs, key=repr):
        left, right, _tag = pair
        script = scripts.text(left.text + right.text)
        if script is False:
            skipped += 1
            continue
        shaped(("kerning", pair))
        setting = (_merge(left.features, right.features), script,
                   _lang(left, right))
        chains[setting][left.text].append(right.text)
    n_pairs = 0
    for (feats, script, lang), by_left in sorted(
        chains.items(), key=lambda kv: repr(kv[0])
    ):
        run = Run("kerning", None, None, dict(feats), script, lang)
        for left, rights in sorted(by_left.items()):
            for right in sorted(set(rights)):
                run.segments += [left, right]
                n_pairs += 1
        run.units = [(k, k + 2) for k in range(len(run.segments) - 1)]
        runs.append(run)
    counts["kerning_pairs"] = n_pairs
    counts["kerning_cross_script_skipped"] = skipped

    # -- Mark attachment -----------------------------------------------------
    tests: set[tuple[tuple[Recipe, ...], str]] = set()
    for layout in layouts:
        tests |= layout.mark_tests
    by_setting2: dict[tuple, list[tuple[tuple[int, ...], ...]]] = \
        defaultdict(list)
    for test in sorted(tests, key=repr):
        shaped(("marks", test))
        seq = test[0]
        text = tuple(cp for r in seq for cp in r.text)
        script = scripts.text(text)
        if script is False:
            script = None
        feats: Features = ()
        for r in seq:
            feats = _merge(feats, r.features)
        by_setting2[(feats, script, _lang(*seq))].append(
            tuple(r.text for r in seq)
        )
    n_marks = 0
    for (feats, script, lang), seqs in sorted(
        by_setting2.items(), key=lambda kv: repr(kv[0])
    ):
        run = Run("marks", None, None, dict(feats), script, lang)
        for seq in sorted(set(seqs)):
            first = len(run.segments)
            run.segments += list(seq)
            run.units.append((first, len(run.segments)))
            n_marks += 1
        runs.append(run)
    counts["mark_sequences"] = n_marks

    return Corpus(runs, counts, reached)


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
