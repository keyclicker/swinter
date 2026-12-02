"""Make alternates the default glyphs, in every master of a style.

    uv run scripts/promote_alternates.py STYLE TAG... [--keep TAG]
        [--old NAME...] [--follow NAME...]

STYLE is `Roman` or `Italic`. Each context-free single substitution
`sub X by Y;` of the features TAG is a promotion: X takes Y's drawing
and Y goes. So does each twin of one: where another feature (not
`aalt`) has `sub X by X.f;` and `sub Y by Y.f;`, X.f takes Y.f's
drawing (`Ġ` with `ss07` gets the spur too), to a fixed point.

The drawing moves, the identity stays. X takes from Y, in every layer:
outline, components, width, anchors, guidelines, note, `GDEF`
category. X keeps its name, code points, production name, glyph-order
slot and glyph lib (the mark colour that tells a default from an
alternate). Y goes with its private-use code point. Components and
notes that named Y name X.

Kerning follows the drawing, side by side: X joins Y's group on each
side, or, where Y has none but X had one, the group of the glyph Y is
built on (the spurred `Ğ` kerns as the spurred `G`); Y's pairs become
X's. X's own pairs stay on a side whose group does not change and that
Y draws alike (the same side bearing in every master: `Tä` keeps the
exception that stops the dieresis from touching the bar).

`--keep TAG` keeps the old drawings of TAG's promotions, and their
twins', as alternates: X's old glyph becomes `X.1` (`ldot.ss07` becomes
`ldot.1.ss07`) with all X had but its code points, in Y's glyph-order
slot and with Y's glyph lib; a production name gets the same `.1`.
`--kept-suffix SUFFIX` appends `.SUFFIX` instead, as a switch names its
glyphs (`comma.tf` keeps its round drawing as `comma.tf.round`).

`--own-groups`: on a side Y left ungrouped, X keeps its own group
rather than that of the glyph Y is built on (SW-19: a square dot, the
same letter).

`--orphans` promotes the alternates of TAG that no rule of any feature
names, too (Inter's `ss07` named some after a glyph name the sources
do not use: `Io-cy.ss07` squares `afii10023`, `Ё`). Each is paired by
name (`fdotaccent.1.ss07`, which no feature may name: SW-152), else by
its production name less the suffix (`uni0401.ss07`), else by the
character its name means in the AGL (`twodotenleader`). The suffix is
the one every rule of TAG appends (`.ss07`).
`--old NAME` points the components of NAME, a glyph built from a kept
default, at the old drawing (`lcurl` holds `l.1`, not the tailed `l`).
`--follow NAME` makes NAME no twin: it keeps its own drawing and follows
its components (`G.squared`, whose twin `G.1.squared` sits off centre).

It writes the UFOs with ufoLib2 and prints, per master, what moved;
`public.skipExportGlyphs`, of the masters and the designspaces, loses
the alternates and skips a kept drawing of a skipped default.
The feature code is not touched: it prints the rules to rewrite
(`sub X by Y` becomes `sub X by X.1` for a kept tag; rules that name a
Y name X, or go as duplicates). It refuses, and writes nothing, when a
name it would write exists already.
"""

from __future__ import annotations

import argparse
import copy
import re
from collections import defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import ufoLib2
from fontTools import agl
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.feaLib import ast
from fontTools.feaLib.parser import Parser

from swinter.notes import NOTE_REF

SOURCES = Path("sources")
KEPT_SUFFIX = "1"
"""Inter's suffix of a first alternate (`G.1`, `I.1`)."""

CATEGORIES = "public.openTypeCategories"
NAMES = "public.postscriptNames"
ORDER = "public.glyphOrder"
SKIP = "public.skipExportGlyphs"


# ---------------------------------------------------------------------------
# Feature code


def single_substitutions(fea: Path, glyphs: set[str]
                         ) -> dict[str, list[tuple[str, str]]]:
    """Every context-free single substitution, by feature tag, in order.

    Args:
        fea: A style's feature file; `include()` counts from `sources/`.
        glyphs: The glyph names, so that `a-b` parses as one name.
    """

    doc = Parser(str(fea), glyphs, includeDir=str(fea.parent.parent)
                 ).parse()
    out: dict[str, list[tuple[str, str]]] = defaultdict(list)

    def walk(block: ast.Block, tag: str) -> None:
        for st in block.statements:
            if isinstance(st, ast.SingleSubstStatement) \
                    and not st.prefix and not st.suffix:
                ins = st.glyphs[0].glyphSet()
                outs = st.replacements[0].glyphSet()
                if len(outs) == 1:
                    outs = outs * len(ins)
                out[tag] += zip(ins, outs, strict=True)
            elif isinstance(st, ast.Block):
                walk(st, tag)

    for st in doc.statements:
        if isinstance(st, ast.FeatureBlock):
            walk(st, st.name)
    return out


def suffix_of(rules: list[tuple[str, str]]) -> str | None:
    """The suffix every rule ``X -> X.suffix`` of a feature appends
    (`.ss07`), or None if its rules share none."""

    found = {y[len(x):] for x, y in rules if y.startswith(x + ".")}
    if len(found) != 1 or any(not y.startswith(x + ".") for x, y in rules):
        return None
    return found.pop()


def orphans(font: ufoLib2.Font, subs: dict[str, list[tuple[str, str]]],
            tags: list[str]) -> tuple[dict[str, str], list[str]]:
    """Alternates of ``tags`` that no rule names, paired with their
    default (see the module); and those that pair with nothing.

    Returns:
        Default X to orphan Y, and the orphans left unpaired.
    """

    named = {g for rules in subs.values() for pair in rules for g in pair}
    swapped = {x for tag in tags for x, _ in subs.get(tag, [])}
    prod = font.lib.get(NAMES, {})
    by_prod = {v: k for k, v in prod.items()}
    cmap = {u: g.name for g in font for u in g.unicodes}
    out: dict[str, str] = {}
    lost = []
    for tag in tags:
        suffix = suffix_of(subs.get(tag, []))
        if suffix is None:
            continue
        for y in sorted(g.name for g in font
                        if g.name.endswith(suffix) and g.name not in named):
            base = y[:-len(suffix)]
            x = base if base in font else None
            if x is None and prod.get(y, "").endswith(suffix):
                stem = prod[y][:-len(suffix)]
                x = by_prod.get(stem, stem if stem in font else None)
            if x is None:
                chars = agl.toUnicode(base.split(".")[0])
                x = cmap.get(ord(chars)) if len(chars) == 1 else None
            if x is None or x in out or x in swapped:
                lost.append(y)
            else:
                out[x] = y
    return out, lost


@dataclass
class Plan:
    """What moves, for one style.

    Attributes:
        promote: Default X to the alternate Y whose drawing it takes.
        why: Per X, the feature whose rule made it a promotion, or
            ``twin in <tag>``.
        keep: Default X to the name its old drawing keeps, ``X.1``.
        old: Glyphs whose components keep naming the old drawings.
        follow: Glyphs that are no twin, though they look like one.
        suffix: Appended to a kept drawing's name; None: `kept_name`.
        own_groups: On a side where Y has no kerning group, X keeps its
            own, not the group of the glyph Y is built on.
    """

    promote: dict[str, str] = field(default_factory=dict)
    why: dict[str, str] = field(default_factory=dict)
    keep: dict[str, str] = field(default_factory=dict)
    old: set[str] = field(default_factory=set)
    follow: set[str] = field(default_factory=set)
    suffix: str | None = None
    own_groups: bool = False

    def kept(self, name: str) -> str:
        """Where the old drawing of ``name``, or its production name,
        goes."""

        return f"{name}.{self.suffix}" if self.suffix else kept_name(name)

    @property
    def renamed(self) -> dict[str, str]:
        """Alternate Y to the default X that now holds its drawing."""

        return {y: x for x, y in self.promote.items()}


def kept_name(name: str) -> str:
    """Where an old default drawing goes: `l.1`, `ldot.1.ss07`."""

    base, dot, rest = name.partition(".")
    return f"{base}.{KEPT_SUFFIX}" + (f".{rest}" if dot else "")


def plan(subs: dict[str, list[tuple[str, str]]], tags: list[str],
         keep: set[str], old: set[str] = frozenset(),
         follow: set[str] = frozenset(),
         extra: dict[str, tuple[str, str]] | None = None,
         suffix: str | None = None) -> Plan:
    """Promotions of ``tags`` and their twins, but ``follow``; old
    drawings of ``keep``, under ``suffix`` if given.

    Args:
        extra: More promotions, X to its alternate and the tag it
            belongs to (`orphans`).

    Raises:
        ValueError: A glyph would take two drawings, or a kept tag is
            not among ``tags``.
    """

    if keep - set(tags):
        raise ValueError(f"--keep {sorted(keep - set(tags))} not promoted")
    out = Plan(old=set(old), follow=set(follow), suffix=suffix)
    kept_x: set[str] = set()
    for tag in tags:
        for x, y in subs.get(tag, []):
            _add(out, x, y, tag)
            if tag in keep:
                kept_x.add(x)
    for x, (y, tag) in sorted((extra or {}).items()):
        _add(out, x, y, f"orphan of {tag}")
        if tag in keep:
            kept_x.add(x)

    others = {tag: _by_input(rules) for tag, rules in subs.items()
              if tag not in tags and tag != "aalt"}
    grown = True
    while grown:
        grown = False
        for tag, rules in others.items():
            for x, y in list(out.promote.items()):
                for xf in rules.get(x, ()):
                    for yf in rules.get(y, ()):
                        if xf != yf and xf not in out.promote \
                                and xf not in follow:
                            _add(out, xf, yf, f"twin in {tag}")
                            if x in kept_x:
                                kept_x.add(xf)
                            grown = True
    out.keep = {x: out.kept(x) for x in sorted(kept_x)}
    return out


def _add(out: Plan, x: str, y: str, why: str) -> None:
    if out.promote.get(x, y) != y:
        raise ValueError(f"{x} would take both {out.promote[x]} and {y}")
    out.promote[x] = y
    out.why.setdefault(x, why)


def _by_input(rules: list[tuple[str, str]]) -> dict[str, set[str]]:
    found: dict[str, set[str]] = defaultdict(set)
    for x, y in rules:
        found[x].add(y)
    return found


# ---------------------------------------------------------------------------
# Masters


def blockers(font: ufoLib2.Font, p: Plan) -> list[str]:
    """What stops the promotion in one master."""

    names = set(font.keys())
    out = [f"no glyph {n}" for n in sorted(
        (set(p.promote) | set(p.promote.values()) | p.old | p.follow)
        - names)]
    out += [f"{n} exists already" for n in sorted(set(p.keep.values())
                                                  & names)]
    out += [f"{n} is both a default and an alternate" for n in sorted(
        set(p.promote) & set(p.promote.values()))]
    return out


def promote(font: ufoLib2.Font, p: Plan,
            same: set[tuple[str, str]] = frozenset()) -> dict[str, int]:
    """Apply ``p`` to one loaded master; return what moved, by kind.

    Args:
        same: ``(side, X)`` where X and Y are drawn alike on that side in
            every master (`same_sides`): X's own pairs stay there.
    """

    renamed = p.renamed
    sides = kerning_sides(font, p, same)
    counts = {"promoted": len(p.promote), "kept": len(p.keep),
              "components": 0, "groups changed": 0, "groups gone": 0,
              "pairs": 0, "notes": 0}

    for layer in font.layers:
        old = {x: layer[x] for x in p.promote if x in layer}
        new = {y: layer[y] for y in renamed if y in layer}
        for x, kept in p.keep.items():
            if x in old:
                glyph = _copy(old[x], kept, [], p.keep)
                glyph.lib = copy.deepcopy(new[p.promote[x]].lib) \
                    if p.promote[x] in new else {}
                layer.insertGlyph(glyph, kept, copy=False)
        for x, y in p.promote.items():
            if x in old:
                del layer[x]
            if y in new:
                glyph = _copy(new[y], x, old[x].unicodes if x in old
                              else [], renamed)
                glyph.lib = copy.deepcopy(old[x].lib) if x in old else {}
                del layer[y]
                layer.insertGlyph(glyph, x, copy=False)
        for glyph in layer:
            names = renamed if glyph.name not in p.old \
                else {**renamed, **p.keep}
            for comp in glyph.components:
                if comp.baseGlyph in names and glyph.name not in p.keep \
                        .values():
                    comp.baseGlyph = names[comp.baseGlyph]
                    counts["components"] += 1
            note = _renamed_note(glyph.note, renamed)
            if note != glyph.note:
                glyph.note = note
                counts["notes"] += 1

    _lib(font, p)
    _kerning(font, p, sides, counts)
    return counts


def _copy(glyph, name: str, unicodes: list[int],
          components: dict[str, str]):
    """``glyph`` as ``name``, with ``unicodes`` and its components
    renamed by ``components``."""

    out = glyph.copy(name)
    out.unicodes = list(unicodes)
    for comp in out.components:
        comp.baseGlyph = components.get(comp.baseGlyph, comp.baseGlyph)
    return out


def _renamed_note(note: str | None, renamed: dict[str, str]) -> str | None:
    """``note`` with each `/Y` naming its new holder `/X`."""

    if not note:
        return note
    return NOTE_REF.sub(
        lambda m: "/" + renamed.get(m[1].rstrip("."), m[1].rstrip("."))
        + m[1][len(m[1].rstrip(".")):], note)


def _lib(font: ufoLib2.Font, p: Plan) -> None:
    """Glyph order, production names and categories. X takes Y's
    category, or keeps its own where Y has none: Inter left some
    alternates without one (`dotbelow.ss07`), and a combining mark must
    stay a mark."""

    renamed = p.renamed
    font.lib[ORDER] = [
        p.keep[renamed[n]] if n in renamed and renamed[n] in p.keep else n
        for n in font.lib[ORDER]
        if n not in renamed or renamed[n] in p.keep]

    names = font.lib.get(NAMES, {})
    for x, kept in p.keep.items():
        if x in names:
            names[kept] = p.kept(names[x])
    for y in renamed:
        names.pop(y, None)

    cats = font.lib.get(CATEGORIES, {})
    for x, kept in p.keep.items():
        if x in cats:
            cats[kept] = cats[x]
    for x, y in p.promote.items():
        if y in cats:
            cats[x] = cats.pop(y)
    for key in (NAMES, CATEGORIES):
        if key in font.lib:
            font.lib[key] = dict(sorted(font.lib[key].items()))
    if SKIP in font.lib:
        font.lib[SKIP] = skipped(font.lib[SKIP], p)


def skipped(names: list[str], p: Plan) -> list[str]:
    """A skip list without the alternates, with each kept drawing of a
    skipped default after it."""

    renamed = p.renamed
    out = []
    for n in names:
        if n in renamed:
            continue
        out.append(n)
        if n in p.keep:
            out.append(p.keep[n])
    return out


SIDES = ("public.kern1.", "public.kern2.")
"""Kerning group prefixes: a glyph's right side, then its left side."""


def same_sides(masters: list[ufoLib2.Font], p: Plan
               ) -> set[tuple[str, str]]:
    """``(side, X)`` where X and Y are drawn alike on that side: the same
    left side bearing (`kern2`, X second in a pair) or right one
    (`kern1`), in every master."""

    def bearings(font: ufoLib2.Font, name: str) -> tuple[float, float]:
        box = font[name].getBounds(font.layers.defaultLayer)
        if box is None:
            return (0.0, 0.0)
        return (font[name].width - box.xMax, box.xMin)

    out = set()
    for x, y in p.promote.items():
        for i, pre in enumerate(SIDES):
            if all(bearings(f, x)[i] == bearings(f, y)[i] for f in masters):
                out.add((pre, x))
    return out


@dataclass(frozen=True)
class Side:
    """One kerning side of a default X after the promotion.

    Attributes:
        group: The group X joins on that side, None for none.
        keeps: X's own pairs on that side stay.
    """

    group: str | None
    keeps: bool


def kerning_sides(font: ufoLib2.Font, p: Plan,
                  same: set[tuple[str, str]] = frozenset()
                  ) -> dict[tuple[str, str], Side]:
    """Each kerning side of each default X after the promotion.

    The group: Y's on that side; where Y has none but X had one (Inter
    left most composites of its alternates ungrouped), the group of the
    glyph Y is built on, its first component, after the promotion, or,
    with ``p.own_groups``, X's own (the alternate changed a mark, not the
    letter: square `ä` kerns as `ä`); a side neither kerned (tabular
    figures) stays without. X's own pairs
    stay where the group does not change and Y draws that side alike
    (``same``, `same_sides`).
    """

    member: dict[str, dict[str, str]] = {pre: {} for pre in SIDES}
    for group, members in font.groups.items():
        for pre in SIDES:
            if group.startswith(pre):
                member[pre].update(dict.fromkeys(members, group))

    def target(pre: str, name: str) -> str | None:
        while name not in member[pre]:
            comps = font[name].components if name in font else []
            if not comps:
                return None
            name = comps[0].baseGlyph
        return member[pre][name]

    out = {}
    for x, y in p.promote.items():
        for pre in SIDES:
            group = member[pre].get(y)
            if group is None and x in member[pre]:
                group = member[pre][x] if p.own_groups else target(pre, y)
            out[(pre, x)] = Side(group, (pre, x) in same
                                 and member[pre].get(x) == group)
    return out


def _kerning(font: ufoLib2.Font, p: Plan,
             sides: dict[tuple[str, str], Side],
             counts: dict[str, int]) -> None:
    """Groups and pairs follow the drawing, side by side (`kerning_sides`).

    X takes Y's groups and pairs; its own pairs stay on a side whose
    group and drawing did not change (the accent exceptions of `ä` with
    `T`, which the tailed `ä` lacked), and go with its old drawing to
    `X.1`.
    """

    renamed = p.renamed

    def side(group: str) -> str | None:
        return next((pre for pre in SIDES if group.startswith(pre)), None)

    def moved(name: str, pre: str | None) -> list[str]:
        if name in p.promote:  # the old drawing's own
            out = [p.keep[name]] if name in p.keep else []
            if pre and sides[(pre, name)].keeps:
                out.append(name)
            return out
        return [renamed.get(name, name)]

    emptied = set()
    for group, members in list(font.groups.items()):
        pre = side(group)
        kept = [n for m in members for n in moved(m, pre)]
        kept += [x for x in p.promote
                 if pre and sides[(pre, x)].group == group]
        kept = list(dict.fromkeys(kept))
        counts["groups changed"] += kept != members
        if kept:
            font.groups[group] = kept
        else:
            del font.groups[group]
            emptied.add(group)
    counts["groups gone"] = len(emptied)

    pairs = {}
    alternates = []
    for (left, right), value in font.kerning.items():
        new = [(a, b) for a in moved(left, SIDES[0])
               for b in moved(right, SIDES[1])
               if not emptied & {a, b}]
        if left in renamed or right in renamed:
            alternates += [(key, value) for key in new]
        else:
            pairs.update(dict.fromkeys(new, value))
        counts["pairs"] += new != [(left, right)]
    pairs.update(alternates)  # the alternate's own pair wins
    font.kerning.clear()
    font.kerning.update(pairs)


def fea_report(fea_dir: Path, p: Plan) -> list[str]:
    """Feature lines that name an alternate or a kept default."""

    names = set(p.renamed) | set(p.keep)
    token = re.compile(r"[A-Za-z_.][\w.\-]*")
    out = []
    for path in sorted(fea_dir.glob("*.fea")):
        for i, line in enumerate(path.read_text().splitlines(), 1):
            code = line.split("#")[0]
            hit = sorted(set(token.findall(code)) & names)
            if hit:
                out.append(f"{path.name}:{i}: {' '.join(hit)}")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("style", choices=["Roman", "Italic"])
    parser.add_argument("tags", nargs="+", help="features to promote")
    parser.add_argument("--keep", action="append", default=[],
                        metavar="TAG", help="keep its old drawings")
    parser.add_argument("--old", nargs="+", default=[], metavar="NAME",
                        help="glyphs that stay built from the old drawings")
    parser.add_argument("--follow", nargs="+", default=[], metavar="NAME",
                        help="glyphs that are no twin: they follow their "
                        "components")
    parser.add_argument("--kept-suffix", metavar="SUFFIX",
                        help="kept drawings go to X.SUFFIX, not X.1")
    parser.add_argument("--own-groups", action="store_true",
                        help="X keeps its group where Y has none")
    parser.add_argument("--orphans", action="store_true",
                        help="promote alternates no rule names, too")
    args = parser.parse_args()

    doc = DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{args.style}.designspace")
    masters = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    fea = SOURCES / "features" / f"Swinter-{args.style}.fea"
    subs = single_substitutions(fea, set(masters[0].keys()))
    extra: dict[str, tuple[str, str]] = {}
    if args.orphans:
        for tag in args.tags:
            found, lost = orphans(masters[0], subs, [tag])
            if lost:
                raise SystemExit(f"{tag}: orphans that pair with nothing: "
                                 + " ".join(lost))
            extra |= {x: (y, tag) for x, y in found.items()}
    try:
        p = plan(subs, args.tags, set(args.keep), set(args.old),
                 set(args.follow), extra, args.kept_suffix)
        p.own_groups = args.own_groups
    except ValueError as e:
        raise SystemExit(str(e)) from e

    problems = [f"{Path(f.path).name}: {b}" for f in masters
                for b in blockers(f, p)]
    if problems:
        raise SystemExit("nothing written:\n  " + "\n  ".join(problems))

    for x, y in sorted(p.promote.items()):
        kept = f", old drawing to {p.keep[x]}" if x in p.keep else ""
        print(f"{x} takes {y} ({p.why[x]}){kept}")
    same = same_sides(masters, p)
    for font in masters:
        counts = promote(font, p, same)
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: " + ", ".join(
            f"{n} {kind}" for kind, n in counts.items()))
    for path in sorted(SOURCES.glob(f"Swinter-{args.style}*.designspace")):
        ds = DesignSpaceDocument.fromfile(path)
        if SKIP in ds.lib:
            ds.lib[SKIP] = skipped(ds.lib[SKIP], p)
            ds.write(path)
    print("feature lines to rewrite:")
    print("\n".join(f"  {line}" for line in fea_report(fea.parent, p)))


if __name__ == "__main__":
    main()
