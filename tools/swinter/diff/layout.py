"""Read `GSUB` and `GPOS` to decide what text to shape.

Glyph names differ between compilers, and HarfBuzz takes text, not
glyphs. So the corpus is built in two steps:

1. A *recipe* per glyph: the shortest text, plus the features to turn
   on, that makes HarfBuzz output that glyph. Code points come from
   `cmap`; other glyphs are reached through the `GSUB` lookups.
2. *Examples*: per `GSUB` feature, the inputs its lookups act on; per
   single positioning (`cpsp`), each glyph it moves; per kerning rule,
   the pair it kerns; per mark attachment, every base with every mark.
   Each is turned into text through the recipes.

Both fonts are read and the union of their examples is shaped, so a
rule that exists in only one font is still exercised in the other.

Each example remembers the lookups it exercises (`Layout.reach`), so
the diff can prove that every lookup of both fonts is reached by some
test, and fail on one that is not. A kerning or mark example also
remembers the glyphs it was made for (`Layout.targets`): the corpus
checks that its text sets them.

A feature of alternate substitutions (`aalt`) picks by number: its
examples remember how many each glyph's list holds
(`Layout.feature_numbers`), and are shaped at every number.
"""

from __future__ import annotations

import itertools
from collections import defaultdict
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from functools import cache

from .alternates import ALTERNATE, EXTENSION, feature_outputs
from .font import Font

Features = tuple[tuple[str, int], ...]
"""Sorted ``(tag, value)`` pairs; value 1 is on, 0 is off."""

LookupRef = tuple[str, int]
"""A lookup: table tag and index, ``("GPOS", 3)``."""

ExampleKey = tuple
"""Identifies one example across `Layout` and the corpus:
``("feature", tag, recipe)``, ``("kerning", (left, right, tag))`` or
``("marks", (recipes, tag))``."""

DEFAULT_LANG = "dflt"

# GPOS features HarfBuzz turns on by default for horizontal text.
GPOS_DEFAULT_ON = {"kern", "mark", "mkmk", "dist", "abvm", "blwm", "curs"}

RESPELL = 3
"""Recipes per glyph `Layout.respell` combines: the cheapest ones."""

# Bases for mark-to-mark tests, first one in the font wins. They have
# few or no precomposed forms, so HarfBuzz rarely composes the first
# mark away: dotted circle, turned v, o.
MARK_TEST_BASES = (0x25CC, 0x028C, 0x006F)


# ---------------------------------------------------------------------------
# Recipes


@dataclass(frozen=True)
class Recipe:
    """Text and settings that make HarfBuzz output a glyph.

    Attributes:
        text: Code points.
        features: Features to set, beyond HarfBuzz's defaults.
        language: OpenType language system tag, or ``dflt``.
    """

    text: tuple[int, ...]
    features: Features = ()
    language: str = DEFAULT_LANG
    _hash: int = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        # Recipes key every example: hashed millions of times per diff.
        object.__setattr__(self, "_hash", hash(
            (self.text, self.features, self.language)))

    def __hash__(self) -> int:
        return self._hash

    def cost(self) -> tuple:
        """Sort key: fewer features, then shorter text, then lower."""

        return _cost(self)

    def with_feature(self, tag: str, value: int = 1) -> Recipe:
        """Return this recipe with one more feature set."""

        merged = dict(self.features)
        merged[tag] = max(merged.get(tag, 0), value)
        return Recipe(self.text, tuple(sorted(merged.items())),
                      self.language)

    def without_feature(self, tag: str) -> Recipe:
        """Return this recipe with ``tag`` removed from its features."""

        return Recipe(
            self.text,
            tuple(f for f in self.features if f[0] != tag),
            self.language,
        )


@cache
def _cost(r: Recipe) -> tuple:
    return (r.language != DEFAULT_LANG, len(r.features), len(r.text),
            r.text, r.features)


def concat(parts: Iterable[Recipe]) -> Recipe:
    """Join recipes into one: texts appended, features merged."""

    text: list[int] = []
    features: dict[str, int] = {}
    language = DEFAULT_LANG
    for part in parts:
        text.extend(part.text)
        for tag, value in part.features:
            features[tag] = max(features.get(tag, 0), value)
        if part.language != DEFAULT_LANG:
            language = part.language
    return Recipe(tuple(text), tuple(sorted(features.items())), language)


# ---------------------------------------------------------------------------
# Lookup access


def _subtables(lookup, ext_type: int) -> Iterator[tuple[int, object]]:
    """Yield ``(type, subtable)``, unwrapping extension subtables."""

    for st in lookup.SubTable:
        if lookup.LookupType == ext_type:
            yield st.ExtensionLookupType, st.ExtSubTable
        else:
            yield lookup.LookupType, st


def _feature_lookups(table) -> dict[str, dict[int, set[str]]]:
    """Feature tag -> lookup index -> OpenType language tags using it."""

    out: dict[str, dict[int, set[str]]] = defaultdict(
        lambda: defaultdict(set)
    )
    if table is None or table.ScriptList is None:
        return out
    records = table.FeatureList.FeatureRecord
    for script in table.ScriptList.ScriptRecord:
        systems = [(DEFAULT_LANG, script.Script.DefaultLangSys)]
        systems += [
            (ls.LangSysTag.strip(), ls.LangSys)
            for ls in script.Script.LangSysRecord
        ]
        for lang, langsys in systems:
            if langsys is None:
                continue
            for fi in langsys.FeatureIndex:
                rec = records[fi]
                for li in rec.Feature.LookupListIndex:
                    out[rec.FeatureTag][li].add(lang)
    return out


def _class_members(class_defs: dict[str, int], universe: Iterable[str],
                   cls: int) -> list[str]:
    """Return the glyphs of class ``cls``; class 0 is everything else."""

    if cls == 0:
        return [g for g in universe if g not in class_defs]
    return [g for g, c in class_defs.items() if c == cls]


def _context_rules(lt: int, st, universe: list[str]
                   ) -> Iterator[tuple[list[list[str]], list[tuple[int, int]]]]:
    """Yield the rules of a (chain) context subtable.

    Each rule is ``(positions, nested)``: candidate glyphs per position
    in text order, and ``(position, lookup index)`` for each nested
    lookup. Backtrack sequences are stored closest-first, so they are
    reversed here.
    """

    chain = lt == 6
    fmt = st.Format

    def records(rule):
        recs = getattr(rule, "SubstLookupRecord", None)
        if recs is None:
            recs = getattr(rule, "PosLookupRecord", [])
        return [(r.SequenceIndex, r.LookupListIndex) for r in recs]

    if fmt == 3:
        if chain:
            back = [c.glyphs for c in reversed(st.BacktrackCoverage)]
            inp = [c.glyphs for c in st.InputCoverage]
            ahead = [c.glyphs for c in st.LookAheadCoverage]
        else:
            back, inp, ahead = [], [c.glyphs for c in st.Coverage], []
        yield back + inp + ahead, [(len(back) + i, li)
                                   for i, li in records(st)]
        return

    if fmt == 1:
        sets = (getattr(st, "ChainSubRuleSet", None)
                or getattr(st, "SubRuleSet", None)
                or getattr(st, "ChainPosRuleSet", None)
                or getattr(st, "PosRuleSet", None) or [])
        for first, ruleset in zip(st.Coverage.glyphs, sets, strict=False):
            if ruleset is None:
                continue
            rules = (getattr(ruleset, "ChainSubRule", None)
                     or getattr(ruleset, "SubRule", None)
                     or getattr(ruleset, "ChainPosRule", None)
                     or getattr(ruleset, "PosRule", None) or [])
            for rule in rules:
                back = [[g] for g in reversed(getattr(rule, "Backtrack", []))]
                inp = [[first]] + [[g] for g in rule.Input]
                ahead = [[g] for g in getattr(rule, "LookAhead", [])]
                yield back + inp + ahead, [(len(back) + i, li)
                                           for i, li in records(rule)]
        return

    if fmt == 2:
        if chain:
            bdef = st.BacktrackClassDef.classDefs
            idef = st.InputClassDef.classDefs
            adef = st.LookAheadClassDef.classDefs
            sets = (getattr(st, "ChainSubClassSet", None)
                    or getattr(st, "ChainPosClassSet", None) or [])
        else:
            bdef = adef = {}
            idef = st.ClassDef.classDefs
            sets = (getattr(st, "SubClassSet", None)
                    or getattr(st, "PosClassSet", None) or [])
        coverage = set(st.Coverage.glyphs)
        for first_cls, ruleset in enumerate(sets):
            if ruleset is None:
                continue
            rules = (getattr(ruleset, "ChainSubClassRule", None)
                     or getattr(ruleset, "SubClassRule", None)
                     or getattr(ruleset, "ChainPosClassRule", None)
                     or getattr(ruleset, "PosClassRule", None) or [])
            first = [g for g in _class_members(idef, universe, first_cls)
                     if g in coverage]
            for rule in rules:
                back = [_class_members(bdef, universe, c)
                        for c in reversed(getattr(rule, "Backtrack", []))]
                inp = [first] + [_class_members(idef, universe, c)
                                 for c in rule.Input]
                ahead = [_class_members(adef, universe, c)
                         for c in getattr(rule, "LookAhead", [])]
                yield back + inp + ahead, [(len(back) + i, li)
                                           for i, li in records(rule)]


# Context lookup types, GSUB and GPOS, as `_context_rules` numbers them.
CONTEXT_TYPES = {"GSUB": {5: 5, 6: 6}, "GPOS": {7: 5, 8: 6}}


def nested_lookups(tag: str, lookups, ext_type: int) -> set[int]:
    """Indices of the lookups that some context rule calls."""

    out = set()
    for lookup in lookups:
        for lt, st in _subtables(lookup, ext_type):
            ctx = CONTEXT_TYPES[tag].get(lt)
            if ctx is None:
                continue
            for _, records in _context_rules(ctx, st, []):
                out.update(inner for _, inner in records)
    return out


# ---------------------------------------------------------------------------
# Font layout analysis


class Layout:
    """Recipes and test examples for one font.

    Args:
        font: The font to analyse.

    Attributes:
        feature_examples: Per `GSUB` feature, and single positioning
            (`cpsp`), the texts it acts on.
        feature_numbers: Per feature of alternate substitutions, how
            many numbers to shape each example at: the longest list of
            its glyph, plus one past the end, where a single
            substitution still applies. Examples not listed take 1.
        pairs: Kerning examples: left and right recipe, feature tag.
        mark_tests: Mark examples: base and mark recipes, feature tag.
        reach: The lookups each example exercises.
        targets: The glyph ids each kerning and mark example was made
            for, in text order; more than one tuple where glyphs share a
            recipe.
        options: Every recipe derived for a glyph, the cheapest kept in
            `recipes`: `respell` tries the others.
    """

    MAX_ROUNDS = 5

    def __init__(self, font: Font) -> None:
        self.font = font
        tt = font.tt
        self.gsub = tt["GSUB"].table if "GSUB" in tt else None
        self.gpos = tt["GPOS"].table if "GPOS" in tt else None
        self.gsub_features = _feature_lookups(self.gsub)
        self.gpos_features = _feature_lookups(self.gpos)
        self.recipes: dict[str, Recipe] = {}
        self.mark_base = next(
            (cp for cp in MARK_TEST_BASES if cp in font.cmap), None
        )

        self.feature_examples: dict[str, set[Recipe]] = defaultdict(set)
        self.feature_numbers: dict[str, dict[Recipe, int]] = defaultdict(
            dict)
        self.pairs: set[tuple[Recipe, Recipe, str]] = set()
        self.mark_tests: set[tuple[tuple[Recipe, ...], str]] = set()
        self.reach: dict[ExampleKey, set[LookupRef]] = defaultdict(set)
        self.targets: dict[ExampleKey, set[tuple[int, ...]]] = \
            defaultdict(set)
        self.options: dict[str, set[Recipe]] = defaultdict(set)
        self._settings: dict[ExampleKey, tuple[str, str]] = {}
        self._list_lengths = self._alternate_lists()

        self._seed_recipes()
        self._close_recipes()
        self._collect_gpos()

    # -- Lookups -------------------------------------------------------------

    @property
    def lookups(self) -> dict[LookupRef, dict]:
        """Every lookup of the font: type and the features that use it."""

        out: dict[LookupRef, dict] = {}
        for tag, table, by_feature, ext in (
            ("GSUB", self.gsub, self.gsub_features, 7),
            ("GPOS", self.gpos, self.gpos_features, 9),
        ):
            if table is None or table.LookupList is None:
                continue
            lookups = table.LookupList.Lookup
            nested = nested_lookups(tag, lookups, ext)
            for li, lookup in enumerate(lookups):
                types = {lt for lt, _ in _subtables(lookup, ext)}
                features = sorted(f for f, lis in by_feature.items()
                                  if li in lis)
                out[(tag, li)] = {
                    "type": min(types, default=lookup.LookupType),
                    "features": features,
                    "dead": not features and li not in nested,
                }
        return out

    def _reach(self, key: ExampleKey, table: str, li: int) -> None:
        """Record that example ``key`` exercises lookup ``li``."""

        self.reach[key].add((table, li))

    def _alternate_lists(self) -> dict[str, dict[str, int]]:
        """Per feature with an alternate substitution, the length of each
        glyph's list (`alternates.feature_outputs`)."""

        if self.gsub is None:
            return {}
        lookups = self.gsub.LookupList.Lookup
        out = {}
        for tag, by_lookup in self.gsub_features.items():
            if any(lt == ALTERNATE
                   for li in by_lookup
                   for lt, _ in _subtables(lookups[li], EXTENSION)):
                out[tag] = {g: len(xs) for g, xs in
                            feature_outputs(self.font.tt, tag).items()}
        return out

    # -- Recipes -------------------------------------------------------------

    def _offer(self, glyph: str, recipe: Recipe) -> bool:
        """Keep ``recipe`` for ``glyph`` if it is cheaper; report change."""

        self.options[glyph].add(recipe)
        old = self.recipes.get(glyph)
        if old is None or recipe.cost() < old.cost():
            self.recipes[glyph] = recipe
            return True
        return False

    def _seed_recipes(self) -> None:
        names = self.font.glyph_order
        for cp, gid in sorted(self.font.cmap.items()):
            self._offer(names[gid], Recipe((cp,)))

    def _best(self, candidates: Iterable[str]) -> str | None:
        """Return the candidate glyph with the cheapest recipe."""

        best = None
        for g in candidates:
            r = self.recipes.get(g)
            if r is not None and (best is None or
                                  r.cost() < self.recipes[best].cost()):
                best = g
        return best

    def _close_recipes(self) -> None:
        """Run the GSUB lookups until no recipe gets cheaper.

        The last round also records the feature examples, so they use
        the final, cheapest recipes.
        """

        if self.gsub is None:
            return
        for round_ in range(self.MAX_ROUNDS):
            last = round_ == self.MAX_ROUNDS - 1
            changed = self._gsub_round(record=False)
            if not changed or last:
                self._gsub_round(record=True)
                return

    def _lang_for(self, langs: set[str]) -> str:
        """Pick the language system to test a lookup under."""

        return DEFAULT_LANG if DEFAULT_LANG in langs else sorted(langs)[0]

    def _gsub_round(self, record: bool) -> bool:
        changed = False
        lookups = self.gsub.LookupList.Lookup
        for tag, by_lookup in sorted(self.gsub_features.items()):
            for li, langs in sorted(by_lookup.items()):
                lang = self._lang_for(langs)
                changed |= self._apply_lookup(
                    lookups, li, tag, lang, record, nested=False
                )
        return changed

    def _apply_lookup(self, lookups, li: int, tag: str, lang: str,
                      record: bool, nested: bool,
                      context: Recipe | None = None,
                      only: Iterable[str] | None = None,
                      example: Recipe | None = None) -> bool:
        """Derive recipes from one lookup; record examples if asked.

        ``context`` replaces the input recipe for nested lookups, which
        need the whole rule text. ``only`` limits the input glyphs.
        ``example`` is the feature example of the calling context rule:
        a nested lookup that acts on its glyph is reached by it.
        """

        changed = False
        examples = self.feature_examples[tag]
        only = set(only) if only is not None else None

        def add_example(ex: Recipe) -> None:
            examples.add(ex)
            self._reach(("feature", tag, ex), "GSUB", li)

        def reached_nested() -> None:
            if record and nested and example is not None:
                self._reach(("feature", tag, example), "GSUB", li)

        def recipe_for(g: str) -> Recipe | None:
            r = context if context is not None else self.recipes.get(g)
            if r is None:
                return None
            r = r.with_feature(tag)
            if lang != DEFAULT_LANG:
                r = Recipe(r.text, r.features, lang)
            return r

        def note_example(g: str) -> None:
            r = self.recipes.get(g)
            if record and not nested and r is not None:
                ex = self._localize(r.without_feature(tag), lang)
                add_example(ex)
                lengths = self._list_lengths.get(tag)
                if lengths and g in lengths:
                    numbers = self.feature_numbers[tag]
                    numbers[ex] = max(numbers.get(ex, 1), lengths[g] + 1)

        for lt, st in _subtables(lookups[li], ext_type=7):
            if lt in (1, 2, 3):
                mapping = (st.mapping if lt in (1, 2) else st.alternates)
                for g, out in mapping.items():
                    if only is not None and g not in only:
                        continue
                    note_example(g)
                    base = recipe_for(g)
                    if base is None:
                        continue
                    reached_nested()
                    outs = [out] if lt == 1 else list(out)
                    for i, o in enumerate(outs):
                        r = base
                        if lt == 3 and not nested:
                            r = base.with_feature(tag, i + 1)
                        changed |= self._offer(o, r)

            elif lt == 4:
                for first, ligs in st.ligatures.items():
                    if only is not None and first not in only:
                        continue
                    for lig in ligs:
                        parts = [first, *lig.Component]
                        rs = [self.recipes.get(g) for g in parts]
                        if any(r is None for r in rs):
                            continue
                        joined = concat(rs)
                        if record and not nested:
                            add_example(self._localize(
                                joined.without_feature(tag), lang))
                        reached_nested()
                        r = (context or joined).with_feature(tag)
                        if lang != DEFAULT_LANG:
                            r = Recipe(r.text, r.features, lang)
                        changed |= self._offer(lig.LigGlyph, r)

            elif lt in (5, 6):
                changed |= self._apply_context(
                    lookups, li, lt, st, tag, lang, record, nested, example
                )

            elif lt == 8:
                back = [c.glyphs for c in reversed(st.BacktrackCoverage)]
                ahead = [c.glyphs for c in st.LookAheadCoverage]
                reps = [self._best(c) for c in back] + [None] + [
                    self._best(c) for c in ahead]
                for g, o in zip(st.Coverage.glyphs, st.Substitute,
                                strict=True):
                    text = self._rule_text(reps, len(back), pick=g)
                    if text is None:
                        continue
                    if record and not nested:
                        add_example(text.without_feature(tag))
                    reached_nested()
                    changed |= self._offer(o, text.with_feature(tag))
        return changed

    def _rule_text(self, reps: list[str | None], vary: int = -1,
                   pick: str | None = None) -> Recipe | None:
        """Text for a context rule, from one glyph per position.

        ``reps`` holds the cheapest glyph per position; ``pick`` replaces
        the one at position ``vary``.
        """

        parts = []
        for i, g in enumerate(reps):
            if i == vary:
                g = pick
            r = self.recipes.get(g) if g is not None else None
            if r is None:
                return None
            parts.append(r)
        return concat(parts)

    def _apply_context(self, lookups, li: int, lt: int, st, tag: str,
                       lang: str, record: bool, nested: bool,
                       example: Recipe | None) -> bool:
        """Derive recipes and examples from a (chain) context subtable.

        Each rule's text is an example of lookup ``li``, and of every
        nested lookup that acts on it. Inside a nested context, the
        outer rule's ``example`` is the one that reaches them.
        """

        changed = False
        universe = list(self.recipes)

        def own_example(text: Recipe) -> Recipe | None:
            if not record:
                return None
            if nested:
                if example is not None:
                    self._reach(("feature", tag, example), "GSUB", li)
                return example
            ex = text.without_feature(tag)
            self.feature_examples[tag].add(ex)
            self._reach(("feature", tag, ex), "GSUB", li)
            return ex

        for positions, nested_lookups in _context_rules(lt, st, universe):
            reps = [self._best(c) for c in positions]
            if not nested_lookups:
                text = self._rule_text(reps)
                if text is not None:
                    own_example(self._localize(text, lang))
                continue

            for pos, nested_li in nested_lookups:
                if pos >= len(positions):
                    continue
                for g in positions[pos]:
                    text = self._rule_text(reps, pos, pick=g)
                    if text is None:
                        continue
                    text = self._localize(text, lang)
                    ex = own_example(text)
                    changed |= self._apply_lookup(
                        lookups, nested_li, tag, lang, record,
                        nested=True, context=text, only=[g], example=ex,
                    )
        return changed

    @staticmethod
    def _localize(recipe: Recipe, lang: str) -> Recipe:
        if lang == DEFAULT_LANG:
            return recipe
        return Recipe(recipe.text, recipe.features, lang)

    # -- GPOS examples -------------------------------------------------------

    def _gpos_feature_of(self) -> dict[int, tuple[str, str]]:
        """Lookup index -> (feature tag, language) using it."""

        out = {}
        for tag, by_lookup in sorted(self.gpos_features.items()):
            for li, langs in by_lookup.items():
                out.setdefault(li, (tag, self._lang_for(langs)))
        return out

    def _with_gpos_feature(self, r: Recipe, tag: str, lang: str) -> Recipe:
        if tag not in GPOS_DEFAULT_ON:
            r = r.with_feature(tag)
        return self._localize(r, lang)

    def _collect_gpos(self) -> None:
        """Examples for single positioning, kerning and mark attachment.

        GPOS lookups of other types (cursive, contextual) get no
        examples; the coverage check then reports them as unreached.
        """

        if self.gpos is None:
            return
        owner = self._gpos_feature_of()
        lookups = self.gpos.LookupList.Lookup
        gid_of = self.font.gid_of
        for li, (tag, lang) in sorted(owner.items()):
            for lt, st in _subtables(lookups[li], ext_type=9):
                if lt == 1:
                    for g in st.Coverage.glyphs:
                        r = self.recipes.get(g)
                        if r is None:
                            continue
                        ex = self._localize(r.without_feature(tag), lang)
                        self.feature_examples[tag].add(ex)
                        self._reach(("feature", tag, ex), "GPOS", li)
                elif lt == 2:
                    for left, right in _pair_rules(st, self._best):
                        rl = self.recipes.get(left)
                        rr = self.recipes.get(right)
                        if rl and rr:
                            pair = (
                                self._with_gpos_feature(rl, tag, lang),
                                self._with_gpos_feature(rr, tag, lang),
                                tag,
                            )
                            key = ("kerning", pair)
                            self.pairs.add(pair)
                            self._reach(key, "GPOS", li)
                            self._settings.setdefault(key, (tag, lang))
                            self.targets[key].add((gid_of[left],
                                                   gid_of[right]))
                elif lt in (4, 5, 6):
                    for seq in _mark_rules(lt, st):
                        rs = [self.recipes.get(g) for g in seq]
                        gids = tuple(gid_of[g] for g in seq)
                        if lt == 6 and self.mark_base is not None:
                            rs = [Recipe((self.mark_base,)), *rs]
                            gids = (self.font.cmap[self.mark_base], *gids)
                        if all(rs):
                            rs = [self._with_gpos_feature(r, tag, lang)
                                  for r in rs]
                            test = (tuple(rs), tag)
                            key = ("marks", test)
                            self.mark_tests.add(test)
                            self._reach(key, "GPOS", li)
                            self._settings.setdefault(key, (tag, lang))
                            self.targets[key].add(gids)


    # -- Other spellings -----------------------------------------------------

    def respell(self, key: ExampleKey, target: tuple[int, ...]
                ) -> list[ExampleKey]:
        """Other kerning or mark examples for one target of ``key``.

        A glyph's cheapest recipe may set another glyph beside its
        neighbour: `aalt` by number reaches what the packing of its
        lists allows, not always the alternate the recipe names. So
        each glyph's `RESPELL` cheapest recipes are combined; every new
        example has the target, and reaches the lookups ``key`` did.
        """

        tag, lang = self._settings[key]
        names = [self.font.glyph_order[g] for g in target]
        choices = [sorted(self.options.get(name, ()), key=Recipe.cost)
                   [:RESPELL] for name in names]
        out = []
        for combo in itertools.product(*choices):
            rs = tuple(self._with_gpos_feature(r, tag, lang) for r in combo)
            new = ("kerning", (*rs, tag)) if key[0] == "kerning" \
                else ("marks", (rs, tag))
            if new == key:
                continue
            self.targets[new].add(target)
            self.reach[new] |= self.reach[key]
            self._settings.setdefault(new, (tag, lang))
            out.append(new)
        return out


def _value_is_set(value) -> bool:
    """True if a GPOS ValueRecord moves anything, deltas included."""

    if value is None:
        return False
    return any(getattr(value, k) for k in vars(value))


def _pair_rules(st, best) -> Iterator[tuple[str, str]]:
    """Yield the glyph pairs that exercise a PairPos subtable.

    Format 1: every pair record. Format 2: for each class pair that
    moves anything, every member of the first class against the
    cheapest second, and the cheapest first against every member of the
    second class. That catches a glyph that sits in another class.
    """

    if st.Format == 1:
        for first, pairset in zip(st.Coverage.glyphs, st.PairSet,
                                  strict=True):
            for rec in pairset.PairValueRecord:
                yield first, rec.SecondGlyph
        return

    cd1 = st.ClassDef1.classDefs
    cd2 = st.ClassDef2.classDefs
    firsts: dict[int, list[str]] = defaultdict(list)
    for g in st.Coverage.glyphs:
        firsts[cd1.get(g, 0)].append(g)
    seconds: dict[int, list[str]] = defaultdict(list)
    for g, c in cd2.items():
        seconds[c].append(g)

    for c1, rec1 in enumerate(st.Class1Record):
        for c2, rec2 in enumerate(rec1.Class2Record):
            if c2 == 0 or not (_value_is_set(rec2.Value1)
                               or _value_is_set(getattr(rec2, "Value2",
                                                        None))):
                continue
            left_rep = best(firsts[c1])
            right_rep = best(seconds[c2])
            if left_rep is None or right_rep is None:
                continue
            for g in firsts[c1]:
                yield g, right_rep
            for g in seconds[c2]:
                yield left_rep, g


def _mark_rules(lt: int, st) -> Iterator[tuple[str, ...]]:
    """Yield glyph sequences that exercise a mark attachment subtable.

    Every base (ligature, or first mark for mark-to-mark) against every
    mark: an anchor that moved on one base, or a mark that joined
    another class, shows on every base it affects. Inter has about 49k
    such pairs per style.
    """

    if lt == 4:
        marks, bases = st.MarkCoverage.glyphs, st.BaseCoverage.glyphs
    elif lt == 5:
        marks, bases = st.MarkCoverage.glyphs, st.LigatureCoverage.glyphs
    else:
        marks, bases = st.Mark1Coverage.glyphs, st.Mark2Coverage.glyphs

    for base in bases:
        for mark in marks:
            yield base, mark
