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
The reference with the switch on never set Y.f, so a pair through a twin
is no evidence that a code point is unchanged: the `cmap` check records
each such code point (U+E247 now shows the tailed `ŀ`), and a text set
so differs from the expected font. It follows from the promotion only
as the cause ``promoted_twin``: set exactly as the expected font with
the twin lookups too (`removals.Removals.twinned`), never as removals.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field, replace
from typing import TYPE_CHECKING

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
        twins: Per promoted tag, reference glyph X.f to its twin Y.f
            (see the module): they go and come with the tag.
    """

    tags: frozenset[str]
    inverted: frozenset[str] = frozenset()
    glyphs: dict[str, frozenset[int]] = field(default_factory=dict)
    twins: dict[str, dict[int, int]] = field(default_factory=dict)

    @classmethod
    def of(cls, tags: Iterable[str], font_tags: set[str],
           ref: Font) -> Promotion | None:
        """The promotion of ``tags`` from ``ref`` to a font with
        ``font_tags``; None if the reference has none of them."""

        lookups = substitution_features(ref.tt)
        found = frozenset(tags) & set(lookups)
        if not found:
            return None
        glyphs = {tag: frozenset(g for _, entries in lookups[tag]
                                 for x, (_, outs) in entries.items()
                                 for g in (x, *outs))
                  for tag in found}
        return cls(found, found & font_tags, glyphs,
                   _twins(lookups, found))

    def features(self, features: dict[str, int]) -> dict[str, int]:
        """The features to shape the reference with, for a test that sets
        ``features`` in the font: each promoted one on, an inverted one
        off where the test turns it on."""

        out = dict(features)
        for tag in self.tags:
            out[tag] = 0 if tag in self.inverted and features.get(tag) \
                else 1
        return out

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
        out = {x: y for twins in self.twins.values()
               for x, y in twins.items()}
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


def _twins(lookups: dict[str, Lookups], promoted: frozenset[str]
           ) -> dict[str, dict[int, int]]:
    """Twins of the promoted single substitutions, per promoted tag, to a
    fixed point."""

    def singles(tag: str) -> dict[int, set[int]]:
        out: dict[int, set[int]] = {}
        for _, entries in lookups[tag]:
            for x, (kind, outs) in entries.items():
                if kind == SINGLE:
                    out.setdefault(x, set()).update(outs)
        return out

    pairs = {x: (next(iter(ys)), tag) for tag in sorted(promoted)
             for x, ys in singles(tag).items() if len(ys) == 1}
    others = [singles(tag) for tag in sorted(lookups)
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


def redrawn_composites(font: Font, ref: Font, gmap: GlyphMap,
                       through: dict[int, int],
                       locations: Iterable[dict[str, float]]
                       ) -> frozenset[int]:
    """Font glyphs built from a promoted glyph, which the font redrew.

    A glyph built from a font glyph that pairs with a promoted one (an
    alternate the promotion shows: ``through``'s values), whose outline
    or advance differs from its partner's at one of ``locations``: `½`
    on the alternate `1`, refitted. Built from: a `glyf` component, or,
    where the build decomposed it (a component beside a contour, `₲`),
    its outline at the fonts' current location (the default: whole
    units) holds the promoted glyph's
    contours, moved as a whole, where its partner's holds those of the
    glyph the promotion replaced, and the rest is the same. The rest of
    its kind (`á` on the tailed `a`) took its alternate's drawing whole.
    Leaves both fonts at the last location.
    """

    locations = list(locations)
    f2r = gmap.f2r
    promoted = set(through.values())
    glyf = font.tt.get("glyf")
    pairs = [(gmap.r2f[new], old) for old, new in through.items()
             if new in gmap.r2f]
    held = []
    for f, name in enumerate(font.glyph_order):
        if f not in f2r:
            continue
        if glyf is not None and glyf[name].isComposite():
            if promoted & {f2r.get(font.gid_of[c.glyphName])
                           for c in glyf[name].components}:
                held.append(f)
        elif font.outline(f) != ref.outline(f2r[f]) and any(
                _holds(font, f, ref, f2r[f], part, old)
                for part, old in pairs):
            held.append(f)
    out = set()
    for loc in locations:
        font.set_location(loc)
        ref.set_location(loc)
        out |= {f for f in held if f not in out and (
            font.advance(f) != ref.advance(f2r[f])
            or font.outline(f) != ref.outline(f2r[f]))}
    return frozenset(out)


def _holds(font: Font, f: int, ref: Font, r: int, part: int,
           old: int) -> bool:
    """True if ``f`` is font glyph ``part`` plus some contours, moved as a
    whole, and ``r`` is reference glyph ``old`` plus the same contours."""

    rest_f = _without(_contours(font.outline(f)),
                      _contours(font.outline(part)))
    rest_r = _without(_contours(ref.outline(r)),
                      _contours(ref.outline(old)))
    return rest_f is not None and rest_f == rest_r


def _contours(ops: list) -> list[tuple]:
    """An outline's contours, each a tuple of its operations."""

    out, cur = [], []
    for op in ops:
        cur.append(op)
        if op[0] == "Z":
            out.append(tuple(cur))
            cur = []
    return out


def _moved(contour: tuple, dx: float, dy: float) -> tuple:
    return tuple((op, tuple((x + dx, y + dy) for x, y in pts))
                 for op, pts in contour)


def _without(whole: list[tuple], part: list[tuple]) -> list[tuple] | None:
    """``whole`` less every contour of ``part``, all moved by one offset
    (sorted, so contour order does not count); None if not all there."""

    if not part or not part[0][0][1]:
        return None
    x0, y0 = part[0][0][1][0]
    for contour in whole:
        if not contour[0][1] or len(contour) != len(part[0]):
            continue
        x1, y1 = contour[0][1][0]
        moved = [_moved(c, x1 - x0, y1 - y0) for c in part]
        rest = list(whole)
        try:
            for c in moved:
                rest.remove(c)
        except ValueError:
            continue
        return sorted(rest)
    return None
