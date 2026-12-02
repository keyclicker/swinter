"""Give every glyph a switch reaches through its parts a twin of its own.

    uv run scripts/complete_twins.py STYLE TAG... [--turned X=BASE...]
        [--free NAME...] [--like X=MODEL...] [--check]

STYLE is `Roman` or `Italic`. TAG's rules `sub X by X.f;` (with their
twins and orphans, `promote_alternates.plan`) swap glyphs that others
are built from: `ss07` squares `dieresiscomb`, so it squares `Ё`, built
on it, too, if `Ё` had a rule. Inter's `ss07` and `ss08` miss 62 such
glyphs in the Roman, 60 in the Italic (`‼ ĳ Ț`, roman numerals,
circled `!`; SW-19), old `ss03` seven. This script draws each a twin
`X.f` by rule, in every master, as Inter's own twins were drawn:

- Parts follow: each component that has a twin is swapped for it;
  contours stay.
- Marks stay attached: a mark sits at the anchor of what precedes it
  (Glyphs' automatic alignment), so where the base's anchor or the
  mark's own `_anchor` moved, the mark moves by as much. A mark stacked
  on it follows in turn.
- Parts side by side move by the change of the advances before them,
  and the advance takes the sum (`‼`: two narrower `!`); a part inside
  the advance of the first one (`!` in a circle) keeps its ink centred
  where it was, across.
- Anchors written out (SW-31) follow the component they come from.
- `--free NAME`: NAME's marks hang on no anchor (`Ŀ`, a top dot set
  at mid height): each keeps its ink centred where it was.
- `--like X=MODEL`: X, a stack of marks, moves each part as the same
  part of MODEL moved in MODEL's twin, scale included (`dotmacron.lc`
  as `dieresismacroncomb.lc`: in Black the square dieresis is squashed
  to 0.8 and raised, so is the dot). Only where the twins of the two
  parts are drawn at the same height: else it stops.
- `--turned X=BASE`: X is drawn as BASE turned by 180°, as `¿` is `?`
  turned: its twin is BASE's twin turned, placed as X fits BASE turned
  today; its advance changes by as much as BASE's (`¡`: 462 to 428 in
  Display, as `!` 450 to 416).

Each twin takes X's kerning groups and pairs, glyph lib, `GDEF`
category and a production name with the suffix, and its slot after X.
It writes no
feature code: `promote_alternates.py --orphans` pairs a twin with X by
name. `--check` writes nothing: it draws Inter's existing twins by the
rule and prints where they differ.
"""

from __future__ import annotations

import argparse
import copy
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.misc.roundTools import otRound
from fontTools.misc.transform import Transform
from promote_alternates import (
    CATEGORIES,
    NAMES,
    ORDER,
    SIDES,
    orphans,
    plan,
    single_substitutions,
    suffix_of,
)
from ufoLib2.objects import Anchor, Component, Glyph

SOURCES = Path("sources")

Point = tuple[float, float]


def anchors(glyph: Glyph) -> dict[str, Point]:
    """A glyph's anchors by name."""

    return {a.name: (a.x, a.y) for a in glyph.anchors}


def twin_map(font: ufoLib2.Font, subs: dict[str, list[tuple[str, str]]],
             tags: list[str]) -> dict[str, str]:
    """Every glyph TAG swaps, to its twin: rules, their twins in other
    features, orphans."""

    found, _ = orphans(font, subs, tags)
    extra = {x: (y, tags[0]) for x, y in found.items()}
    return plan(subs, tags, set(), extra=extra).promote


def carriers(font: ufoLib2.Font, twins: dict[str, str]) -> list[str]:
    """Glyphs built on a swapped glyph, with no twin: components first."""

    alternates = set(twins.values())
    depth: dict[str, int] = {}

    def reaches(name: str) -> bool:
        return any(c.baseGlyph in twins or reaches(c.baseGlyph)
                   for c in font[name].components)

    def level(name: str) -> int:
        if name not in depth:
            depth[name] = 1 + max((level(c.baseGlyph)
                                   for c in font[name].components),
                                  default=0)
        return depth[name]

    out = [g.name for g in font if g.name not in twins
           and g.name not in alternates and reaches(g.name)]
    return sorted(out, key=lambda n: (level(n), n))


def _apply(t: Transform, p: Point) -> Point:
    return t.transformPoint(p)


def _linear(t: Transform, v: Point) -> Point:
    return (t[0] * v[0] + t[2] * v[1], t[1] * v[0] + t[3] * v[1])


def _centre(font: ufoLib2.Font, name: str) -> Point:
    box = font[name].getBounds(font)
    return (0.0, 0.0) if box is None else ((box.xMin + box.xMax) / 2,
                                           (box.yMin + box.yMax) / 2)


def _ink(font: ufoLib2.Font, name: str, t: Transform
         ) -> tuple[float, float] | None:
    """The horizontal extent of ``name``'s ink, placed by ``t``."""

    box = font[name].getBounds(font)
    if box is None:
        return None
    xs = [t.transformPoint(p)[0] for p in ((box.xMin, box.yMin),
                                            (box.xMax, box.yMax))]
    return min(xs), max(xs)


@dataclass
class Rules:
    """How twins are drawn, besides the parts' own twins.

    Attributes:
        twins: Each glyph that has a twin, to it; grows as twins are
            drawn.
        free: Glyphs whose marks hang on no anchor (`Ŀ`: a top dot set
            at mid height): each keeps its ink centred where it was.
        like: Glyph to the model whose twin it follows part by part: a
            stack of marks (`dotmacron.lc` as `dieresismacroncomb.lc`).
    """

    twins: dict[str, str]
    free: frozenset[str] = frozenset()
    like: dict[str, str] = field(default_factory=dict)


def is_mark(font: ufoLib2.Font, name: str) -> bool:
    """True for a `GDEF` mark, or a glyph without a category built on
    one (`dotmacroncomb.uc`)."""

    cat = font.lib.get(CATEGORIES, {}).get(name)
    if cat is not None:
        return cat == "mark"
    comps = font[name].components
    return bool(comps) and is_mark(font, comps[0].baseGlyph)


def follow(font: ufoLib2.Font, name: str, rules: Rules, new: str) -> Glyph:
    """``name``'s twin by the rule (see the module), named ``new``."""

    if name in rules.like:
        return _like(font, name, rules.like[name], rules, new)
    glyph = font[name]
    out = Glyph(new)
    out.width, out.height = glyph.width, glyph.height
    for contour in glyph.contours:
        out.contours.append(copy.deepcopy(contour))

    acc_r: dict[str, Point] = {}
    acc_s: dict[str, Point] = {}
    moved: list[tuple[str, str, Transform, Transform]] = []
    shift = 0.0
    first_ink = None
    for i, comp in enumerate(glyph.components):
        base_r = comp.baseGlyph
        base_s = rules.twins.get(base_r, base_r)
        a_r, a_s = anchors(font[base_r]), anchors(font[base_s])
        t_r = Transform(*comp.transformation)
        mark = i > 0 and is_mark(font, base_r)
        attach = next((k for k in a_r if k.startswith("_")), None)
        dx = dy = 0.0
        if mark and name in rules.free:
            (rx, ry), (sx, sy) = _centre(font, base_r), _centre(font, base_s)
            dx, dy = _linear(t_r, (rx - sx, ry - sy))
        elif mark and attach in a_s:
            k = attach[1:]
            mx, my = _linear(t_r, (a_s[attach][0] - a_r[attach][0],
                                   a_s[attach][1] - a_r[attach][1]))
            bx, by = (acc_s[k][0] - acc_r[k][0], acc_s[k][1] - acc_r[k][1]) \
                if k in acc_r and k in acc_s else (0.0, 0.0)
            dx, dy = bx - mx, by - my
        elif not mark:
            grow = abs(t_r[0]) * (font[base_s].width - font[base_r].width)
            ink = _ink(font, base_r, t_r)
            if i and first_ink and ink and first_ink[0] <= ink[0] \
                    and ink[1] <= first_ink[1]:  # enclosed
                dx = _linear(t_r, (_centre(font, base_r)[0]
                                   - _centre(font, base_s)[0], 0))[0]
            else:  # a turned part's origin is its right edge
                dx = shift + (grow if t_r[0] < 0 else 0)
                shift += grow
            if i == 0:
                first_ink = ink
        t_s = Transform(t_r[0], t_r[1], t_r[2], t_r[3],
                        t_r[4] + dx, t_r[5] + dy)
        out.components.append(Component(base_s, _rounded(t_s)))
        moved.append((base_r, base_s, t_r, t_s))
        if i == 0 or mark:
            acc_r.update({k: _apply(t_r, p) for k, p in a_r.items()
                          if not k.startswith("_")})
            acc_s.update({k: _apply(t_s, p) for k, p in a_s.items()
                          if not k.startswith("_")})

    if _is_sequence(font, glyph):
        out.width = _num(glyph.width + shift)
    for a in glyph.anchors:
        pos = (a.x, a.y)
        for base_r, base_s, t_r, t_s in reversed(moved):
            a_r, a_s = anchors(font[base_r]), anchors(font[base_s])
            if a.name in a_r and a.name in a_s \
                    and _apply(t_r, a_r[a.name]) == pos:
                pos = _apply(t_s, a_s[a.name])
                break
        out.anchors.append(Anchor(_num(pos[0]), _num(pos[1]), name=a.name))
    return out


def _like(font: ufoLib2.Font, name: str, model: str, rules: Rules,
          new: str) -> Glyph:
    """``name``'s twin: each part, anchor and the advance move as the
    same part of ``model`` moved in its twin (see the module).

    Raises:
        ValueError: ``name`` is not built as ``model``, or a part's
            twin is drawn at another height than the model part's twin,
            so the model's move would not place it alike.
    """

    glyph, m_r = font[name], font[model]
    m_s = font[rules.twins[model]]
    if len(glyph.components) != len(m_r.components) or glyph.contours:
        raise ValueError(f"{name} is not built as {model}")
    left = list(m_s.components)
    out = Glyph(new)
    out.width = _num(glyph.width + m_s.width - m_r.width)
    for comp, m_comp in zip(glyph.components, m_r.components, strict=True):
        twin = rules.twins.get(m_comp.baseGlyph, m_comp.baseGlyph)
        s_comp = next(c for c in left if c.baseGlyph == twin)
        left.remove(s_comp)
        base_s = rules.twins.get(comp.baseGlyph, comp.baseGlyph)
        if _height(font, base_s) != _height(font, twin):
            raise ValueError(f"{name}: {base_s} does not sit as {twin}")
        moved = Transform(*s_comp.transformation).transform(
            Transform(*m_comp.transformation).inverse())
        t = moved.transform(Transform(*comp.transformation))
        out.components.append(Component(base_s, _rounded(t)))
    m_ra, m_sa = anchors(m_r), anchors(m_s)
    for a in glyph.anchors:
        d = (m_sa[a.name][0] - m_ra[a.name][0],
             m_sa[a.name][1] - m_ra[a.name][1]) \
            if a.name in m_ra and a.name in m_sa else (0, 0)
        out.anchors.append(Anchor(_num(a.x + d[0]), _num(a.y + d[1]),
                                  name=a.name))
    return out


def _height(font: ufoLib2.Font, name: str) -> tuple[float, float] | None:
    """The vertical extent of ``name``'s ink."""

    box = font[name].getBounds(font)
    return None if box is None else (box.yMin, box.yMax)


def _rounded(t: Transform) -> tuple:
    return (*t[:4], _num(t[4]), _num(t[5]))


def _is_sequence(font: ufoLib2.Font, glyph: Glyph) -> bool:
    """True if the advance ends where the parts set side by side end:
    each spacing part's advance counts (`‼`, the click letter); an
    enclosure or a letter with marks keeps its own."""

    spacing = [c for c in glyph.components
               if not is_mark(font, c.baseGlyph)]
    if not spacing or glyph.contours:
        return False
    last = spacing[-1]
    end = last.transformation[4] + abs(last.transformation[0]) \
        * font[last.baseGlyph].width
    return abs(end - glyph.width) < 1 and all(
        c.transformation[4] >= 0 for c in spacing)


def _num(v: float) -> int:
    """A coordinate in whole units, as the sources hold them."""

    return otRound(v)


def turned(font: ufoLib2.Font, name: str, base: str, twin: str,
           new: str) -> Glyph:
    """``name``'s twin as ``twin`` turned, placed as ``name`` fits
    ``base`` turned; its advance changes as ``base``'s does in
    ``twin`` (see the module)."""

    glyph, b = font[name], font[base]
    box, bb = glyph.getBounds(font), b.getBounds(font)
    w_fit = box.xMin + bb.xMax
    h_fit = box.yMin + bb.yMax
    grow = font[twin].width - b.width
    out = Glyph(new)
    out.width = _num(glyph.width + grow)
    out.components.append(Component(twin, (-1, 0, 0, -1,
                                           _num(w_fit + grow), _num(h_fit))))
    for a in glyph.anchors:
        out.anchors.append(Anchor(a.x, a.y, name=a.name))
    return out


def add(font: ufoLib2.Font, of: str, glyph: Glyph, suffix: str) -> None:
    """Insert ``glyph``, the twin of ``of``, with ``of``'s groups, own
    kerning pairs, lib, category, production name and slot: a twin drawn
    by rule kerns as the glyph it was drawn from."""

    glyph.lib = copy.deepcopy(font[of].lib)
    font.layers.defaultLayer.insertGlyph(glyph, glyph.name, copy=False)
    order = font.lib[ORDER]
    order.insert(order.index(of) + 1 if of in order else len(order),
                 glyph.name)
    if of in font.lib.get(CATEGORIES, {}):
        font.lib[CATEGORIES][glyph.name] = font.lib[CATEGORIES][of]
        font.lib[CATEGORIES] = dict(sorted(font.lib[CATEGORIES].items()))
    if of in font.lib.get(NAMES, {}):
        font.lib[NAMES][glyph.name] = font.lib[NAMES][of] + suffix
        font.lib[NAMES] = dict(sorted(font.lib[NAMES].items()))
    for group, members in font.groups.items():
        if group.startswith(SIDES) and of in members:
            font.groups[group] = [*members, glyph.name]
    for (left, right), value in list(font.kerning.items()):
        if of in (left, right):
            font.kerning[(glyph.name if left == of else left,
                          glyph.name if right == of else right)] = value


def check(font: ufoLib2.Font, rules: Rules) -> Counter:
    """Inter's composite twins against the rule: what differs, by kind."""

    out: Counter = Counter()
    for x, y in rules.twins.items():
        gx, gy = font[x], font[y]
        if gx.contours or gy.contours or not gx.components:
            continue
        drawn = follow(font, x, rules, y)
        same_parts = [(c.baseGlyph, tuple(c.transformation))
                      for c in drawn.components] == [
            (c.baseGlyph, tuple(c.transformation)) for c in gy.components]
        out["parts " + ("same" if same_parts else "differ")] += 1
        out["anchors " + ("same" if anchors(drawn) == anchors(gy)
                          else "differ")] += 1
        out["advance " + ("same" if drawn.width == gy.width
                          else "differs")] += 1
        if not same_parts:
            out[f"  {x}"] += 1
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("style", choices=["Roman", "Italic"])
    parser.add_argument("tags", nargs="+", help="the switches to complete")
    parser.add_argument("--turned", nargs="+", default=[], metavar="X=BASE",
                        help="X is BASE turned, as ¿ is ?")
    parser.add_argument("--free", nargs="+", default=[], metavar="NAME",
                        help="glyphs whose marks hang on no anchor")
    parser.add_argument("--like", nargs="+", default=[], metavar="X=MODEL",
                        help="X's twin moves its parts as MODEL's did")
    parser.add_argument("--check", action="store_true",
                        help="draw Inter's twins by the rule; write nothing")
    args = parser.parse_args()

    doc = DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{args.style}.designspace")
    masters = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    fea = SOURCES / "features" / f"Swinter-{args.style}.fea"
    subs = single_substitutions(fea, set(masters[0].keys()))
    suffix = suffix_of(subs[args.tags[0]])
    turn = dict(t.split("=", 1) for t in args.turned)

    def rules(font: ufoLib2.Font) -> Rules:
        return Rules(twin_map(font, subs, args.tags), frozenset(args.free),
                     dict(x.split("=", 1) for x in args.like))

    if args.check:
        total: Counter = Counter()
        for font in masters:
            total += check(font, rules(font))
        for kind, n in sorted(total.items()):
            print(f"{kind}: {n}")
        return

    todo = carriers(masters[0], twin_map(masters[0], subs, args.tags))
    names = [*todo, *turn]
    taken = [f"{n}{suffix}" for n in names if f"{n}{suffix}" in masters[0]]
    if taken:
        raise SystemExit("nothing written: exist already: "
                         + " ".join(taken))
    for font in masters:
        r = rules(font)
        for name in todo:
            add(font, name, follow(font, name, r, name + suffix), suffix)
            r.twins[name] = name + suffix
        for name, base in turn.items():
            add(font, name, turned(font, name, base, r.twins[base],
                                   name + suffix), suffix)
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: {len(names)} twins")
    print("twins:", " ".join(names))


if __name__ == "__main__":
    main()
