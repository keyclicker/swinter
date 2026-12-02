"""Features of the reference that the font made its default.

A change can make a switch's alternates the default glyphs (SW-18: the
tailed `l`, the spurred `G`): the font then sets by default what the
reference set with the switch on, and the switch goes, or stays as a way
back to the reference's default (the straight `l`). Every text with one
of those letters differs from the reference, each difference true, and
among them must stand out what the promotion does not explain.

The rule, as for removals (`removals`): a difference follows from the
promotion only when the font sets the unit exactly as the expected font
does, the reference with the promoted features on. A promoted tag the
font still has is a switch back: a test that turns it on is shaped in
the expected font with it off (`Promotion.features`).

Glyphs pair through the promotion (`Promotion.through`): the font's `a`
is the reference's `a.2`, the drawing it took, not the `a` it replaced.
What the reference shows by default and what it shows with the promoted
features on is read off the shaped corpus, glyph by glyph, so a glyph
that only a later feature reaches (`one.tf.2` under `cv15`) pairs too.
So do *twins*, which the corpus cannot show: where another feature has
`sub X by X.f;` and `sub Y by Y.f;` for a promoted `sub X by Y;`, X.f is
Y.f (`ldot.ss07`, the square dot on the tailed `ŀ`, is `ldot.ss02.ss07`).
An *orphan*, an alternate `X.tag` of a promoted tag that no rule names
(`uni0226.ss07`, the square-dotted `Ȧ`, Inter's switch never reached
it), is X's twin by its name, as `scripts/promote_alternates.py`
pairs it.
The reference with the switch on never set Y.f, so a pair through a twin
is no evidence that a code point is unchanged: the `cmap` check records
each such code point (U+E247 now shows the tailed `ŀ`), and a text set
so differs from the expected font. It follows from the promotion only
as the cause ``promoted_twin``: set exactly as the expected font with
the twin lookups too (`removals.Removals.twinned`), never as removals.

A font may switch the whole promotion back under a tag of its own
(SW-19: `ss03` brings back the round punctuation that `ss07` and `ss08`
squared): *back* tags. A test that turns one on is set as the
reference with every promoted feature off (`Promotion.features`), so
the glyphs it reaches pair with the reference's defaults (`ss03`'s
`period.round` with `period`). `aalt` then offers the other family:
the reference offered the square form of its round default, the font
the round form of its square one. `Promotion.back_run` shapes the
reference as the font's lists say, the promotion switched back.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

import numpy as np
from fontTools import agl

from .alternates import AGGREGATE, SINGLE, Lookups, substitution_features

if TYPE_CHECKING:
    from .corpus import Run
    from .font import Font
    from .glyphmap import GlyphMap
    from .shaping import RunResult


@dataclass(frozen=True, eq=False)
class Promotion:
    """Reference features the font sets by default.

    Attributes:
        tags: The promoted features the reference has.
        inverted: Of them, those the font still has: they switch back.
        glyphs: Per tag, the reference glyph ids its single and alternate
            substitutions read or write.
        rules: Per promoted tag, its single substitutions X to Y, one
            output each: where no text shows them (a glyph only `ccmp`
            reaches), the rule pairs them.
        twins: Per promoted tag, reference glyph X.f to its twin Y.f,
            and X to its orphan X.tag (see the module): they go and
            come with the tag.
        back: Tags of the font only that switch every promoted feature
            back (see the module).
    """

    tags: frozenset[str]
    inverted: frozenset[str] = frozenset()
    glyphs: dict[str, frozenset[int]] = field(default_factory=dict)
    twins: dict[str, dict[int, int]] = field(default_factory=dict)
    back: frozenset[str] = frozenset()
    rules: dict[str, dict[int, int]] = field(default_factory=dict)

    @classmethod
    def of(cls, tags: Iterable[str], font_tags: set[str],
           ref: Font, back: Iterable[str] = ()) -> Promotion | None:
        """The promotion of ``tags`` from ``ref`` to a font with
        ``font_tags``, switched back by its ``back`` tags; None if the
        reference has none of ``tags``."""

        lookups = substitution_features(ref.tt)
        found = frozenset(tags) & set(lookups)
        if not found:
            return None
        glyphs = {tag: frozenset(g for _, entries in lookups[tag]
                                 for x, (_, outs) in entries.items()
                                 for g in (x, *outs))
                  for tag in found}
        twins = _twins(lookups, found)
        for tag, pairs in _orphans(ref, lookups, found).items():
            twins[tag] = {**pairs, **twins.get(tag, {})}
        return cls(found, found & font_tags, glyphs, twins,
                   frozenset(back) & font_tags - set(lookups),
                   {tag: _rules(lookups[tag]) for tag in found})

    def features(self, features: dict[str, int]) -> dict[str, int]:
        """The features to shape the reference with, for a test that sets
        ``features`` in the font: each promoted one on, an inverted one
        off where the test turns it on; all off where it turns on a back
        tag."""

        out = dict(features)
        back = any(features.get(t) for t in self.back)
        for tag in self.tags:
            out[tag] = 0 if back or (tag in self.inverted
                                     and features.get(tag)) else 1
        return out

    def back_run(self, run: Run) -> Run:
        """``run`` as the reference is shaped with the promotion switched
        back: every promoted feature off, on the buffer and every span."""

        off = dict.fromkeys(self.tags, 0)
        spans = None if run.spans is None else [
            tuple(sorted({**dict(own), **off}.items())) for own in run.spans]
        return replace(run, features={**run.features, **off}, spans=spans,
                       off=run.off | self.tags)

    def run(self, run: Run) -> Run:
        """``run`` as the reference is shaped for it. An isolated run
        (`corpus.Run.spans`) gets the promoted features on each span, as
        `features` says for that span's own, and turns none of them off
        elsewhere."""

        if run.spans is None:
            return replace(run, features=self.features(run.features))
        spans = [tuple(sorted(self.features(dict(own)).items()))
                 for own in run.spans]
        return replace(run, spans=spans, off=run.off - self.tags)

    def through(self, runs: Sequence[Run], plain: Sequence[RunResult],
                promoted: Sequence[RunResult]) -> dict[int, int]:
        """Reference glyph to the glyph the promotion shows in its place.

        Votes over every aligned output of the corpus, the reference shaped
        as the test asks (``plain``) and as `run` asks (``promoted``); a
        run that sets an `AGGREGATE` feature does not vote (its numbers
        walk lists the promotion reorders). Each glyph goes to its most
        voted partner; only those that move are returned.
        """

        votes: dict[int, Counter[int]] = {}
        for run, a, b in zip(runs, plain, promoted, strict=True):
            if _sets(run, AGGREGATE):
                continue
            if a.clusters != b.clusters:
                continue
            for x, y in zip(a.gids, b.gids, strict=True):
                votes.setdefault(x, Counter())[y] += 1
        out = {x: y for pairs in (*self.rules.values(),
                                  *self.twins.values())
               for x, y in pairs.items()}
        for x, counter in votes.items():
            (y, _), *_ = sorted(counter.items(), key=lambda kv: (-kv[1],
                                                                  kv[0]))
            if y != x:
                out[x] = y
        return out

    def tags_of(self, gids: Iterable[int]) -> list[str]:
        """The promoted tags whose lookups name one of the reference's
        ``gids``, input or output."""

        gids = set(gids)
        return [tag for tag in sorted(self.tags) if gids & self.glyphs[tag]]


def _sets(run: Run, tags: frozenset[str]) -> bool:
    """True if ``run`` turns one of ``tags`` on anywhere."""

    return any(run.features.get(t) for t in tags) or any(
        v and t in tags for own in run.spans or () for t, v in own)


def _singles(lookups: Lookups) -> dict[int, set[int]]:
    """The single substitutions of one feature: each input's outputs."""

    out: dict[int, set[int]] = {}
    for _, entries in lookups:
        for x, (kind, outs) in entries.items():
            if kind == SINGLE:
                out.setdefault(x, set()).update(outs)
    return out


def _rules(lookups: Lookups) -> dict[int, int]:
    """The single substitutions of one feature with one output each."""

    return {x: next(iter(ys)) for x, ys in _singles(lookups).items()
            if len(ys) == 1}


def _twins(lookups: dict[str, Lookups], promoted: frozenset[str]
           ) -> dict[str, dict[int, int]]:
    """Twins of the promoted single substitutions, per promoted tag, to a
    fixed point."""

    pairs = {x: (y, tag) for tag in sorted(promoted)
             for x, y in _rules(lookups[tag]).items()}
    others = [_singles(lookups[tag]) for tag in sorted(lookups)
              if tag not in promoted and tag not in AGGREGATE]
    found: dict[int, tuple[int, str]] = {}
    grown = True
    while grown:
        grown = False
        for rules in others:
            for x, (y, tag) in list({**pairs, **found}.items()):
                for xf in rules.get(x, ()):
                    for yf in rules.get(y, ()):
                        if xf != yf and xf not in pairs and xf not in found:
                            found[xf] = (yf, tag)
                            grown = True
    out: dict[str, dict[int, int]] = {}
    for xf, (yf, tag) in found.items():
        out.setdefault(tag, {})[xf] = yf
    return out


def _orphans(ref: Font, lookups: dict[str, Lookups],
             promoted: frozenset[str]) -> dict[str, dict[int, int]]:
    """Per promoted tag, X to its orphan `X.tag`: a glyph no
    substitution reads or writes, whose name less the suffix is a glyph,
    or else names a character (`twodotenleader.ss07`, by the Adobe
    Glyph List), that the tag does not substitute itself."""

    named = {g for ls in lookups.values() for _, entries in ls
             for x, (_, outs) in entries.items() for g in (x, *outs)}
    out: dict[str, dict[int, int]] = {}
    for tag in sorted(promoted):
        swapped = {x for _, entries in lookups[tag] for x in entries}
        suffix = f".{tag}"
        for name, y in sorted(ref.gid_of.items()):
            if not name.endswith(suffix) or y in named:
                continue
            stem = name.removesuffix(suffix)
            chars = agl.toUnicode(stem.split(".")[0])
            x = ref.gid_of.get(stem, ref.cmap.get(ord(chars))
                               if len(chars) == 1 else None)
            if y not in named \
                    and x is not None and x not in swapped:
                out.setdefault(tag, {})[x] = y
    return out


def redrawn_composites(font: Font, ref: Font, gmap: GlyphMap,
                       through: dict[int, int],
                       locations: Iterable[dict[str, float]]
                       ) -> frozenset[int]:
    """Font glyphs built from a promoted glyph, which the font redrew.

    A glyph built from a font glyph that pairs with a promoted one (an
    alternate the promotion shows: ``through``'s values), or with one
    redrawn so itself, whose outline or advance differs from its
    partner's at one of ``locations``: `½` on the alternate `1`,
    refitted; `ǡ` on `dotmacron.lc`, itself on the square dot. Built
    from: a `glyf` component, or, where the build decomposed it (a
    component beside a contour, `₲`; a scaled or turned one,
    `period.numr`, `¿`), its outline at the fonts' current location
    (the default: whole units) holds the part's contours, mapped as a
    whole as its partner holds those of the part's partner, and the
    rest is the same. The rest of its kind (`á` on the tailed `a`) took
    its alternate's drawing whole. Leaves both fonts at the last
    location.
    """

    locations = list(locations)
    f2r = gmap.f2r
    glyf = font.tt.get("glyf")
    pairs = [(gmap.r2f[new], old) for old, new in through.items()
             if new in gmap.r2f]
    parts = {f2r.get(f) for f, _ in pairs}
    out: set[int] = set()
    while True:
        held = [f for f, name in enumerate(font.glyph_order)
                if f in f2r and f not in out
                and _built_from(font, ref, f2r, f, glyf, name, parts,
                                pairs)]
        found = set()
        for loc in locations:
            font.set_location(loc)
            ref.set_location(loc)
            found |= {f for f in held if f not in found and (
                font.advance(f) != ref.advance(f2r[f])
                or font.outline(f) != ref.outline(f2r[f]))}
        if not found:
            return frozenset(out)
        out |= found
        pairs += [(f, f2r[f]) for f in found]
        parts |= {f2r[f] for f in found}


def _built_from(font: Font, ref: Font, f2r: dict[int, int], f: int,
                glyf, name: str, parts: set[int | None],
                pairs: list[tuple[int, int]]) -> bool:
    """True if font glyph ``f`` is built from one of ``pairs``' font
    glyphs, as its partner from the same pair's reference glyph: by a
    component whose partner is in ``parts``, or by contours."""

    if glyf is not None and glyf[name].isComposite():
        return bool(parts & {f2r.get(font.gid_of[c.glyphName])
                             for c in glyf[name].components})
    r = f2r[f]
    return font.outline(f) != ref.outline(r) and any(
        _holds(font, f, ref, r, part, old) for part, old in pairs)


def _holds(font: Font, f: int, ref: Font, r: int, part: int,
           old: int) -> bool:
    """True if ``f`` is font glyph ``part`` plus some contours, mapped as
    a whole, and ``r`` is reference glyph ``old`` plus the same contours,
    ``old`` mapped by the same scale or turn."""

    found = _without(_contours(ref.outline(r)), _contours(ref.outline(old)))
    if found is None:
        return False
    rest_r, linear = found
    found = _without(_contours(font.outline(f)),
                     _contours(font.outline(part)), linear)
    return found is not None and found[0] == rest_r


def _contours(ops: list) -> list[tuple]:
    """An outline's contours, each a tuple of its operations."""

    out, cur = [], []
    for op in ops:
        cur.append(op)
        if op[0] == "Z":
            out.append(tuple(cur))
            cur = []
    return out


Linear = tuple[float, float, float, float]
"""A 2x2 matrix ``(xx, xy, yx, yy)``: x' = xx x + yx y, y' = xy x + yy y,
as `glyf` component transforms are written."""


def _points(contour: tuple) -> list[tuple[float, float]]:
    return [pt for _, pts in contour for pt in pts]


def _fit(part: tuple, contour: tuple) -> Linear | None:
    """The linear map, to the thousandth, that takes ``part``'s points
    onto ``contour``'s, less an offset; None if their operations or
    points differ in kind or number."""

    if [op for op, _ in part] != [op for op, _ in contour]:
        return None
    src, dst = np.array(_points(part)), np.array(_points(contour))
    if len(src) < 3:
        return None
    a = np.c_[src, np.ones(len(src))]
    solution, *_ = np.linalg.lstsq(a, dst, rcond=None)
    (xx, xy), (yx, yy) = np.round(solution[:2], 3)
    return float(xx), float(xy), float(yx), float(yy)


def _mapped(contour: tuple, linear: Linear, dx: float, dy: float
            ) -> list[tuple[float, float]]:
    xx, xy, yx, yy = linear
    return [(xx * x + yx * y + dx, xy * x + yy * y + dy)
            for x, y in _points(contour)]


def _without(whole: list[tuple], part: list[tuple],
             linear: Linear | None = None
             ) -> tuple[list[tuple], Linear] | None:
    """``whole`` less every contour of ``part``, all mapped by one linear
    map and offset, and that map; None if not all there. The map is
    ``linear``, or else fitted to the first contour that can take
    ``part``'s first. Points match to the unit: the build rounds the
    contours of a component it decomposed. Sorted, so contour order
    does not count."""

    if not part or not part[0][0][1]:
        return None
    x0, y0 = part[0][0][1][0]
    for contour in whole:
        if not contour[0][1] or len(contour) != len(part[0]):
            continue
        fitted = linear or _fit(part[0], contour)
        if fitted is None:
            continue
        xx, xy, yx, yy = fitted
        x1, y1 = contour[0][1][0]
        dx, dy = x1 - (xx * x0 + yx * y0), y1 - (xy * x0 + yy * y0)
        rest = list(whole)
        for c in part:
            target = _mapped(c, fitted, dx, dy)
            hit = next((w for w in rest if _near(w, c, target)), None)
            if hit is None:
                break
            rest.remove(hit)
        else:
            return sorted(rest), fitted
    return None


def _near(contour: tuple, part: tuple,
          target: list[tuple[float, float]]) -> bool:
    """True if ``contour`` has ``part``'s operations, its points
    ``target``, each within a unit."""

    points = _points(contour)
    return [op for op, _ in contour] == [op for op, _ in part] \
        and len(points) == len(target) and all(
        abs(x - u) <= 1 and abs(y - v) <= 1
        for (x, y), (u, v) in zip(points, target, strict=True))


def switched_back(font: Font, promotion: Promotion | None) -> frozenset[int]:
    """Font glyphs only the back tags reach (`Promotion.back`): what the
    switch brings back (`period.round`), and what other features make of
    it (`ldot.1.round`, `cv05` on `ldot.round`)."""

    if promotion is None or not promotion.back:
        return frozenset()
    lookups = substitution_features(font.tt)
    edges = [(tag, x, outs) for tag, ls in lookups.items()
             if tag not in AGGREGATE for _, entries in ls
             for x, (_, outs) in entries.items()]
    reached = {g for tag, _, outs in edges if tag in promotion.back
               for g in outs}
    grown = True
    while grown:
        more = {g for _, x, outs in edges if x in reached for g in outs}
        grown = bool(more - reached)
        reached |= more
    elsewhere = {g for tag, x, outs in edges
                 if tag not in promotion.back and x not in reached
                 for g in outs}
    return frozenset(reached - elsewhere - set(font.cmap.values()))


def pair_back(font: Font, gmap: GlyphMap, promotion: Promotion | None,
              through: dict[int, int]) -> None:
    """Pair, in ``gmap``, the output of a back tag's single substitution
    that is still unpaired with the reference glyph the promotion
    replaced, where that is free: `macrondieresiscomb.cn.round` with
    `macrondieresiscomb.cn`, which only `ccmp` reaches, so no text
    paired them."""

    if promotion is None or not promotion.back:
        return
    replaced = {new: old for old, new in through.items()}
    lookups = substitution_features(font.tt)
    for tag in sorted(promotion.back & lookups.keys()):
        for x, ys in sorted(_singles(lookups[tag]).items()):
            old = replaced.get(gmap.f2r.get(x, -1))
            g = next(iter(ys))
            if len(ys) == 1 and old is not None and g not in gmap.f2r \
                    and old not in gmap.r2f:
                gmap.pair(g, old, "back rule")


def stand_ins(font: Font, gmap: GlyphMap, promotion: Promotion | None,
              through: dict[int, int]) -> dict[int, int]:
    """Font glyph to the reference glyph it stands for, where the
    reference has no twin to pair it with.

    A promotion that drew new default glyphs by rule, where the
    reference had no alternate (`period.numr`, square only in the font),
    keeps the old drawing as what the back tags bring back
    (`period.numr.round`). The glyph map pairs the new default with the
    reference's glyph of the same name; the one the back tag reaches is
    left over, and stands for that same reference glyph in the other
    family: what the reference showed before the promotion. Single
    substitutions of the back tags only, from a font glyph whose partner
    the promotion neither moves nor shows."""

    if promotion is None or not promotion.back:
        return {}
    moved = through.keys() | set(through.values())
    lookups = substitution_features(font.tt)
    out: dict[int, int] = {}
    for tag in sorted(promotion.back & lookups.keys()):
        for _, entries in lookups[tag]:
            for x, (kind, outs) in entries.items():
                r = gmap.f2r.get(x)
                if kind != SINGLE or len(outs) != 1 or r is None \
                        or r in moved:
                    continue
                g = next(iter(outs))
                if g not in gmap.f2r:
                    out.setdefault(g, r)
    return out


def holding(font: Font, gids: Iterable[int], parts: set[int]
            ) -> set[int]:
    """Those of ``gids`` that hold one of ``parts`` as a `glyf`
    component, at any depth."""

    glyf = font.tt.get("glyf")
    if glyf is None:
        return set()

    def holds(name: str) -> bool:
        return glyf[name].isComposite() and any(
            font.gid_of[c.glyphName] in parts or holds(c.glyphName)
            for c in glyf[name].components)

    return {g for g in gids if holds(font.glyph_order[g])}
