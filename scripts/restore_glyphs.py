"""Bring deleted glyphs back from a git revision, in every master of a
style, with every trace they had there.

    uv run scripts/restore_glyphs.py STYLE REV NAME... [--from FILE]
        [--rename OLD=NEW...] [--since OLD=NEW...]
    uv run scripts/restore_glyphs.py --group ID

STYLE is `Roman` or `Italic`: the masters of
`sources/Swinter-STYLE.designspace`, each matched by its file name in
REV's `sources/`. Names are REV's source names; `--from` reads more,
one per line, `#` comments. `--rename OLD=NEW` restores OLD as NEW,
and every component, note, group and pair of the restored glyphs that
named OLD names NEW. `--since OLD=NEW` reads REV through a rename made
since of a glyph that stays: components, notes and pairs of the
restored glyphs that named OLD name NEW (SW-19: `G.1` is `G` since
SW-18).

The counterpart of `delete_glyphs.py`. In each master it restores the
glyphs in every layer REV had them in (outline, components, width,
anchors, guidelines, note, glyph lib), their slots in
`public.glyphOrder` and `public.skipExportGlyphs` (after the nearest
name before them that is there), their entries of
`public.postscriptNames` and `public.openTypeCategories`, their members
of the kerning groups, each in its slot of REV's group, the groups the
deletion emptied, and every kerning pair that named them or those
groups. Private-use code points stay behind (D-15): a restored glyph
takes only its standard ones. It writes the UFOs with ufoLib2, so
nothing else changes (`tests/test_sources.py`): deleted and restored,
a master is the same byte for byte.

It refuses, and writes nothing, when the restored glyphs would not
fit: a name that REV lacks or the master has, a layer or kerning
partner that is gone, a group another glyph holds still that is gone,
a component or note naming a glyph that is neither there nor restored,
a code point or production name another glyph holds, two glyphs
restored under one name. The feature code is not touched: the rules
that reach the glyphs are written by hand.

`--group ID` restores a group a coverage trim cut, as `trimmed.toml`
records it (`swinter.trim`), in both styles at once, from the
revision it was cut at: the glyphs as above, the designspaces' skip
lists, the group's code points (its private-use ones too) on the
glyphs that hold them there, the notes the cut rewrote, the feature
lines and class members cut with it, and its feature files. What
needs a glyph another group still holds waits for that group: a
kerning pair comes back with it from REV; a feature line, class
member, note or code point moves to its entry. A pair whose side
named nothing at REV either stays out. The entry leaves the record;
what is left to do by hand is printed. Groups cut at one revision and
restored in any order leave the sources as they were, byte for byte,
but the dead pairs: a pair whose side named nothing at REV (SW-360).
Text the record does not hold, written by hand, stays as it is.
A group cut at another revision comes back where its text still
stands; what found no place is printed for a hand.
"""

from __future__ import annotations

import argparse
import io
import subprocess
import sys
import tarfile
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument

from swinter import trim
from swinter.notes import NOTE_REF, note_refs

SOURCES = Path("sources")
ORDER = "public.glyphOrder"
SKIP = "public.skipExportGlyphs"
LIB_DICTS = ("public.postscriptNames", "public.openTypeCategories")


def is_private(code: int) -> bool:
    """A private-use code point: the BMP area, planes 15 and 16."""

    return 0xE000 <= code <= 0xF8FF or code >= 0xF0000


# ---------------------------------------------------------------------------
# One master


def blockers(old: ufoLib2.Font, font: ufoLib2.Font,
             names: dict[str, str],
             since: dict[str, str] | None = None,
             waiting: frozenset[str] = frozenset()) -> list[str]:
    """What stops the restore of ``names`` (REV's name to the restored
    one) from ``old`` into ``font``, read through the renames ``since``
    REV of glyphs that stay. A kerning partner in ``waiting`` (glyphs
    another cut group holds) is no blocker: its pair waits for it."""

    out = [f"no glyph {n} at the revision" for n in sorted(names)
           if n not in old]
    if out:
        return out
    restored = set(names.values())
    there = set(font.keys())
    out += [f"{n} exists already" for n in sorted(restored & there)]
    olds: dict[str, list[str]] = {}
    for name, new in sorted(names.items()):
        olds.setdefault(new, []).append(name)
    out += [f"{new} is the new name of {' and '.join(both)}"
            for new, both in sorted(olds.items()) if len(both) > 1]

    codes = {u: g.name for g in font for u in g.unicodes}
    for name, new in sorted(names.items()):
        out += [f"{new}: U+{u:04X} is {codes[u]}'s"
                for u in old[name].unicodes
                if not is_private(u) and u in codes]
    out += _production_clashes(old, font, names)

    for layer in old.layers:
        hits = sorted(set(names) & set(layer.keys()))
        if hits and layer.name not in font.layers:
            out.append(f"no layer {layer.name} (for {hits[0]})")
            continue
        seen = {**(since or {}), **names}
        for name in hits:
            glyph = layer[name]
            out += [f"{layer.name}/{names[name]} holds {c.baseGlyph}, "
                    "which is not there" for c in glyph.components
                    if seen.get(c.baseGlyph, c.baseGlyph)
                    not in there | restored]
            out += [f"{names[name]}'s note names /{ref}, which is not "
                    "there" for ref in sorted(note_refs(glyph.note))
                    if seen.get(ref, ref) not in there | restored | waiting]

    for group, members in sorted(old.groups.items()):
        if set(members) & set(names) and group not in font.groups:
            held = [m for m in members if m not in names
                    and (since or {}).get(m, m) in there]
            if held:
                out.append(f"no group {group}, which {held[0]} is in at "
                           "the revision")
    recreated = _recreated(old, font, names)
    for pair in old.kerning:
        if set(pair) & (set(names) | recreated):
            out += [f"no kerning partner {side}" for side in pair
                    if not _dead(side, old)
                    and _absent(side, old, font, names, since, recreated)
                    and not _waits(side, old, font, waiting)]
    return out


def _recreated(old: ufoLib2.Font, font: ufoLib2.Font,
               names: dict[str, str]) -> set[str]:
    """Kerning groups of REV the master lacks and the restore fills."""

    return {group for group, members in old.groups.items()
            if group not in font.groups and set(members) & set(names)}


def _absent(side: str, old: ufoLib2.Font, font: ufoLib2.Font,
            names: dict[str, str], since: dict[str, str] | None,
            recreated: set[str]) -> bool:
    """A kerning pair's side that is neither there nor restored."""

    if side in names or side in recreated:
        return False
    if side in old.groups:
        return side not in font.groups
    return (since or {}).get(side, side) not in font


def _dead(side: str, old: ufoLib2.Font) -> bool:
    """A kerning pair's side that names nothing at REV either: such a
    pair kerned nothing then and does not come back."""

    return side not in old.groups and side not in old


def _waits(side: str, old: ufoLib2.Font, font: ufoLib2.Font,
           waiting: frozenset[str]) -> bool:
    """A side another cut group holds: a glyph of it, or a group of
    REV whose members are all gone, some with that group."""

    if side in old.groups:
        members = old.groups[side]
        return bool(set(members) & waiting) and all(
            m in waiting or m not in font for m in members)
    return side in waiting


def _production_clashes(old: ufoLib2.Font, font: ufoLib2.Font,
                        names: dict[str, str]) -> list[str]:
    """Restored production names that another glyph has: by an entry of
    `public.postscriptNames`, or as its own name, which the build uses
    where the entry is missing. A renamed glyph keeps its old entry;
    without one, its new name is its production name."""

    key = "public.postscriptNames"
    entries = font.lib.get(key, {})
    held = {g.name: g.name for g in font if g.name not in entries}
    held |= {prod: name for name, prod in entries.items()}
    out = []
    for name, new in sorted(names.items()):
        prod = old.lib.get(key, {}).get(name, new)
        if prod in held and held[prod] != new:
            out.append(f"{new}: production name {prod} is {held[prod]}'s")
        held[prod] = new
    return out


def restore(old: ufoLib2.Font, font: ufoLib2.Font,
            names: dict[str, str],
            since: dict[str, str] | None = None) -> dict[str, int]:
    """Restore ``names`` from ``old`` into ``font``, read through the
    renames ``since`` REV; return what came back, by kind. A pair whose
    other side is still away waits (``pairs waiting``)."""

    seen = {**(since or {}), **names}

    counts = {"glyphs": 0, "groups": 0, "group members": 0, "pairs": 0,
              "pairs waiting": 0, "dead pairs left out": 0}

    for layer in old.layers:
        for name in sorted(set(names) & set(layer.keys())):
            glyph = _renamed(layer[name], seen)
            glyph.unicodes = [u for u in glyph.unicodes
                              if not is_private(u)]
            font.layers[layer.name].insertGlyph(glyph, glyph.name,
                                                copy=False)
            counts["glyphs"] += layer is old.layers.defaultLayer

    _lib(old, font, names)

    recreated = _recreated(old, font, names)
    for group in sorted(recreated):
        font.groups[group] = []
    counts["groups"] = len(recreated)
    for group, members in old.groups.items():
        now = list(font.groups.get(group, []))
        for member in members:
            if member in names:
                now.insert(_slot(members, member, now, names), names[member])
                counts["group members"] += 1
        if group in font.groups:
            font.groups[group] = now

    for (left, right), value in old.kerning.items():
        if not {left, right} & (set(names) | recreated):
            continue
        pair = (seen.get(left, left), seen.get(right, right))
        if _dead(left, old) or _dead(right, old):
            counts["dead pairs left out"] += 1
        elif all(side in font.groups or side in font for side in pair):
            font.kerning[pair] = value
            counts["pairs"] += 1
        else:
            counts["pairs waiting"] += 1
    return counts


def private_left(old: ufoLib2.Font, font: ufoLib2.Font,
                 names: dict[str, str]) -> int:
    """The private-use code points the restored ``names`` had at REV
    and do not hold now: left out (D-15), or waiting for their group."""

    return sum(1 for n, new in names.items() if n in old
               for u in old[n].unicodes
               if is_private(u) and u not in font[new].unicodes)


def _renamed(glyph, names: dict[str, str]):
    """A copy of ``glyph`` under its new name, its components and note
    naming the new names."""

    out = glyph.copy(names[glyph.name])
    for comp in out.components:
        comp.baseGlyph = names.get(comp.baseGlyph, comp.baseGlyph)
    if out.note:
        out.note = NOTE_REF.sub(lambda m: "/" + _renamed_ref(m[1], names),
                                out.note)
    return out


def _renamed_ref(ref: str, names: dict[str, str]) -> str:
    """``ref`` of a note, its trailing full stop kept."""

    bare = ref.rstrip(".")
    return names.get(bare, bare) + ref[len(bare):]


def _lib(old: ufoLib2.Font, font: ufoLib2.Font,
         names: dict[str, str]) -> None:
    """Glyph order, skipped glyphs, production names and categories."""

    for key in (ORDER, SKIP):
        before = old.lib.get(key, [])
        back = [name for name in before if name in names]
        if not back or (key == ORDER and ORDER not in font.lib):
            continue
        now = list(font.lib.get(key, []))
        for name in back:
            now.insert(_slot(before, name, now, names), names[name])
        font.lib[key] = now

    for key in LIB_DICTS:
        entries = {names[n]: v for n, v in old.lib.get(key, {}).items()
                   if n in names}
        if entries:
            font.lib[key] = dict(sorted({**font.lib.get(key, {}),
                                         **entries}.items()))


def _slot(old_order: list[str], name: str, order: list[str],
          names: dict[str, str]) -> int:
    """Where ``name`` goes in ``order``: after the nearest name before it
    in ``old_order`` that ``order`` has (restored ones too)."""

    for before in reversed(old_order[:old_order.index(name)]):
        before = names.get(before, before)
        if before in order:
            return order.index(before) + 1
    return 0


# ---------------------------------------------------------------------------
# A trimmed group
#
# A line or class member of feature code, or a note, may name glyphs of
# several groups: the record files it under each, and it comes back
# once, with the last of them. What the restored group alone held and
# cannot come back yet moves to the entry of a group that holds what it
# lacks.


def restore_group(gid: str, root: Path = Path()) -> list[str]:
    """Restore the trimmed group ``gid`` (`swinter.trim`) under ``root``;
    return what is left to do by hand. Nothing is written unless all of
    it fits.

    Raises:
        SystemExit: The group is not in the record, or would not fit.
    """

    record = root / trim.RECORD
    groups = trim.load(record)
    group = next((g for g in groups if g.id == gid), None)
    if group is None:
        raise SystemExit(f"no group {gid} in {record}: "
                         f"{', '.join(g.id for g in groups) or 'none'}")
    others = [g for g in groups if g is not group]
    sources = root / SOURCES

    with tempfile.TemporaryDirectory() as tmp:
        then = revision_sources(group.cut_at, Path(tmp), root)
        plan = {style: _style_plan(group, others, style, sources, then)
                for style in trim.STYLES}
        problems = [p for s in plan.values() for p in s["problems"]]
        if problems:
            raise SystemExit("nothing written:\n  " + "\n  ".join(problems))

        # Work everything out in memory first. A glyph another group still
        # skips is out of the fonts: no feature line may name it yet.
        unskip = {s: _unskip(group, others, s, p["masters"])
                  for s, p in plan.items()}
        held = {s: {n for g in others for n in g.skipped.get(s, [])}
                for s in trim.STYLES}
        back = Back(group, [g for g in groups if g.cut_at == group.cut_at],
                    {n: g for g in reversed(others) for s in trim.STYLES
                     for n in [*g.glyphs.get(s, []), *g.skipped.get(s, [])]},
                    {s: set(p["masters"][0].keys()) - held[s]
                     | set(p["names"]) for s, p in plan.items()},
                    {n for s, p in plan.items()
                     for n in [*p["names"], *unskip[s]]})
        texts = _features(back, root, then.parent)
        for style, p in plan.items():
            for path in [sources / f"Swinter-{style}{s}.designspace"
                         for s in ("", "-Static")]:
                texts[path] = trim.cut_skip_list(_skip_list(
                    path, then / path.name, set(p["names"])), unskip[style])
            p["counts"] = [restore(old, font, p["names"])
                           for old, font in zip(p["olds"], p["masters"],
                                                strict=True)]
            _away_notes(back, style, p["masters"], p["names"])
            for other in others:  # a part two groups shared is back
                other.glyphs[style] = [n for n in other.glyphs.get(style, [])
                                       if n not in p["names"]]
            _notes(back, p["olds"], p["masters"], style)
            back.hand += _drawn(p["olds"][0], p["names"], style,
                                group.cut_at, root)

        _codepoints(back, plan)

        # Then write it.
        for style, p in plan.items():
            for old, font, counts in zip(p["olds"], p["masters"],
                                         p["counts"], strict=True):
                counts["private-use code points left out"] = private_left(
                    old, font, p["names"])
                font.save(overwrite=True)
                print(f"{style} {Path(font.path).name}: " + ", ".join(
                    f"{n} {kind}" for kind, n in counts.items()))
        for path, text in texts.items():
            path.write_text(text, encoding="utf-8")
    trim.dump(others, record)

    waiting: dict[str, list[str]] = {}
    for wid, item in back.waits:
        if item not in waiting.setdefault(wid, []):
            waiting[wid].append(item)
    for wid, items in sorted(waiting.items()):
        print(f"\nwaits for {wid}, comes back with it:")
        for item in items:
            print(f"  - {item}")
    hand = sorted(set(back.hand), key=back.hand.index)
    if group.features:
        hand.append(f"put back the rows of {', '.join(group.features)} in "
                    "sources/features/README.md")
    hand += [
        "run uv run scripts/dot_kerning.py --floors: the floors of the "
        "restored glyphs, as the rules are now",
        "build; rewrite the snapshots and read their diff: pytest "
        "--write-switches --write-refits --write-twins; a bound that "
        "counts the trimmed set may move (tests/test_mutations.py)",
        "swinter lint and accepted-lint.toml; swinter diff against the "
        "base, without --trimmed: what came back is font-only, open; "
        "the proof page: a visual PR",
    ]
    return hand


@dataclass
class Back:
    """What one group's restore works with.

    Attributes:
        group: The group restored.
        kin: The groups of the record cut at its revision, itself too:
            their line numbers count in the same text.
        holders: Glyph name to the other group that holds it.
        after: Per style, the glyphs there once the restore stands.
        restored: The glyphs it brings back, in either style.
        hand: What is left for a hand.
        waits: Each item handed over: the group's id, the item.
    """

    group: trim.Group
    kin: list[trim.Group]
    holders: dict[str, trim.Group]
    after: dict[str, set[str]]
    restored: set[str]
    hand: list[str] = field(default_factory=list)
    waits: list[tuple[str, str]] = field(default_factory=list)

    def due(self, group: trim.Group, names: set[str]) -> bool:
        """Whether an item of ``group`` naming ``names``, all there, comes
        back now: the restored group's always, another's when it names a
        glyph that comes back."""

        return group is self.group or bool(names & self.restored)

    def target(self, missing: list[str]) -> trim.Group | None:
        """The kin group that holds the first glyph of ``missing``."""

        kin = {id(g) for g in self.kin}
        held = [self.holders[n] for n in missing if n in self.holders]
        return next((g for g in held if id(g) in kin), None)


def _style_plan(group: trim.Group, others: list[trim.Group], style: str,
                sources: Path, then: Path) -> dict:
    """The masters of one style, REV's, the names to restore, and what
    blocks them."""

    doc = DesignSpaceDocument.fromfile(
        sources / f"Swinter-{style}.designspace")
    masters = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    olds = [ufoLib2.Font.open(then / Path(f.path).name, lazy=False)
            for f in masters]
    here = set(masters[0].keys())
    names = {n: n for n in group.glyphs.get(style, []) if n not in here}
    waiting = frozenset(n for g in others for n in g.glyphs.get(style, [])
                        if n not in here) - set(names)
    present = [n for n in group.glyphs.get(style, []) if n in here]
    problems = [f"{style}: {group.id} lists {len(present)} glyphs the "
                f"sources have ({present[0]}, ...): it was never cut, or "
                "they came back otherwise"] if present else []
    problems += [f"{style} {Path(f.path).name}: {p}"
                 for old, f in zip(olds, masters, strict=True)
                 for p in blockers(old, f, names, waiting=waiting)]
    return {"masters": masters, "olds": olds, "names": names,
            "problems": problems}


def _codepoints(back: Back, plan: dict[str, dict]) -> None:
    """Map the code points of the kin again that are due: each to the
    glyph REV mapped it to, in each style, once that glyph is there,
    in REV's order of the glyph's code points. Hand over the group's
    own that wait for a glyph still away."""

    for group in back.kin:
        keep = []
        for code in group.codepoints:
            holders = {s: n for s, p in plan.items()
                       for g in p["olds"][0] if code in g.unicodes
                       for n in [g.name]}
            missing = sorted({n for s, n in holders.items()
                              if n not in back.after[s]})
            if missing or not back.due(group, set(holders.values())):
                if group is back.group and missing:
                    _hand_over(back, missing, code=code)
                elif group is not back.group:
                    keep.append(code)
                continue
            for style, name in holders.items():
                for old, font in zip(plan[style]["olds"],
                                     plan[style]["masters"], strict=True):
                    _map(old, font, name, code, back.hand)
        group.codepoints = keep


def _map(old: ufoLib2.Font, font: ufoLib2.Font, name: str, code: int,
         hand: list[str]) -> None:
    """Map ``code`` to ``name`` again, in REV's order of its code
    points, unless another glyph holds it."""

    held = next((g.name for g in font if code in g.unicodes), None)
    if held == name:
        return
    if held is not None:
        hand.append(f"U+{code:04X} is {held}'s now, {name}'s at REV")
        return
    glyph = font[name]
    mine = set(glyph.unicodes) | {code}
    glyph.unicodes = [u for u in old[name].unicodes if u in mine] + [
        u for u in glyph.unicodes if u not in old[name].unicodes]


def _notes(back: Back, olds: list[ufoLib2.Font],
           masters: list[ufoLib2.Font], style: str) -> None:
    """Give back REV's notes the cut rewrote, where the glyph and all
    its note names are in the sources (a skipped part too) and no one
    touched them since; hand over the group's own that wait for a
    glyph still away."""

    there = set(masters[0].keys())
    for group in back.kin:
        keep = []
        for note in group.notes:
            if note.style != style:
                keep.append(note)
                continue
            then = olds[0][note.glyph].note
            refs = note_refs(then)
            missing = sorted(({note.glyph} | refs) - there)
            if missing or not back.due(group, refs):
                if group is back.group:
                    _hand_over(back, missing, note=note)
                else:
                    keep.append(note)
                continue

            for old, font in zip(olds, masters, strict=True):
                glyph = font[note.glyph]
                if glyph.note == note.text:
                    glyph.note = old[note.glyph].note
                elif glyph.note != old[note.glyph].note:
                    back.hand.append(
                        f"{style} /{note.glyph}: its note changed since the "
                        f"cut; REV's note was: {then!r}")
        group.notes = keep


def _unskip(group: trim.Group, others: list[trim.Group], style: str,
            masters: list[ufoLib2.Font]) -> set[str]:
    """Take the glyphs the group skipped off the masters' skip lists:
    it brings back what reaches them. Others that skipped them too let
    go of them. Return them, for the designspaces."""

    names = set(group.skipped.get(style, []))
    for font in masters:
        listed = font.lib.get(SKIP, [])
        listed[:] = [n for n in listed if n not in names]
    for other in others:
        other.skipped[style] = [n for n in other.skipped.get(style, [])
                                if n not in names]
    return names


def _away_notes(back: Back, style: str, masters: list[ufoLib2.Font],
                names: dict[str, str]) -> None:
    """Write out, as the cut does, the `/name` of a glyph still cut in
    the notes of the restored glyphs, and file each note with the group
    that holds the glyph: its return puts the note back."""

    held = {n: g for g in back.kin if g is not back.group
            for n in g.glyphs.get(style, [])}
    for name in names.values():
        note = masters[0][name].note
        text = trim.cut_note(note or "", {n: g.id for n, g in held.items()})
        if not note or text == note:
            continue
        for font in masters:
            font[name].note = text
        waiting = trim.Note(style, name, text)
        for ref in sorted(note_refs(note) & held.keys()):
            if waiting not in held[ref].notes:
                held[ref].notes.append(waiting)
            back.waits.append((held[ref].id, f"the note of {style} "
                                                f"/{name}"))


def _skip_list(path: Path, then: Path, names: set[str]) -> str:
    """A designspace's text with REV's skip-list lines of the restored
    glyphs back."""

    text = path.read_text(encoding="utf-8")
    old = then.read_text(encoding="utf-8")
    skipped = trim.skip_lines(old)
    lines = {no: line for no, line in enumerate(old.split("\n"), 1)
             if skipped.get(no) in names}
    return trim.restore_lines(old, text, lines, {})[0] if lines else text


def _drawn(old: ufoLib2.Font, names: dict[str, str], style: str,
           rev: str, root: Path) -> list[str]:
    """The restored glyphs with outlines of their own, drawn as at REV,
    where the sources changed since."""

    drawn = sorted(n for n in names if old[n].contours)
    since = subprocess.run(["git", "-C", str(root), "log", "--oneline",
                            f"{rev}..HEAD", "--", str(SOURCES)],
                           capture_output=True, text=True,
                           check=True).stdout
    if not drawn or not since:
        return []
    return [f"{style}: {len(drawn)} drawn glyphs are as they were at "
            f"{rev[:8]}; check them against the rules made since "
            f"(git log {rev[:8]}..HEAD -- sources): {' '.join(drawn)}"]


def _features(back: Back, root: Path, then_root: Path) -> dict[Path, str]:
    """The group's feature files as at REV, and the feature lines and
    class members of its kin put back that are due (`Back.due`) and name
    only glyphs there once the restore stands; by path."""

    texts = {root / rel: (then_root / rel).read_text(encoding="utf-8")
             for rel in back.group.files}
    styles = trim.feature_styles(root / SOURCES)
    files = {e.file for g in back.kin for e in g.edits}

    for rel in sorted(files - set(back.group.files)):
        read_by = styles.get(rel, set(trim.STYLES))
        there = set.intersection(*(back.after[s] for s in read_by))
        known = set(back.holders) | set().union(*back.after.values())
        cut = {e.line for g in back.kin for e in g.edits
               if e.file == rel and e.text is not None}
        lines: dict[int, str] = {}
        names: dict[int, list[str]] = {}

        for group in back.kin:
            keep = []
            for edit in group.edits:
                if edit.file != rel:
                    keep.append(edit)
                elif edit.text is None:
                    keep += _members(back, group, edit, there, names)
                else:
                    tokens = set(trim.tokens(edit.text))
                    missing = sorted(t for t in tokens
                                     if t in known and t not in there)
                    if not missing and back.due(group, tokens):
                        lines[edit.line] = edit.text
                        continue
                    if group is back.group:
                        _hand_over(back, missing, edit=edit)
                    else:
                        keep.append(edit)
            group.edits = keep

        # Lines the record still holds are no anchor for the alignment.
        text, left = trim.restore_lines(
            (then_root / rel).read_text(encoding="utf-8"),
            (root / rel).read_text(encoding="utf-8"), lines, names,
            cut - set(lines))
        texts[root / rel] = text
        back.hand += [f"{rel}: {item} found no place" for item in left]
    return texts


def _members(back: Back, group: trim.Group, edit: trim.Edit,
             there: set[str], names: dict[int, list[str]]
             ) -> list[trim.Edit]:
    """Take the class members of ``edit`` that are due into ``names``;
    return what stays of it in ``group``'s entry."""

    rest = []
    for name in edit.names:
        if name in there and back.due(group, {name}):
            taken = names.setdefault(edit.line, [])
            if name not in taken:
                taken.append(name)
        else:
            rest.append(name)
    if group is back.group:
        for name in rest:
            _hand_over(back, [name], edit=trim.Edit(edit.file, edit.line,
                                                    names=[name]))
        return []
    return [trim.Edit(edit.file, edit.line, names=rest)] if rest else []


def _hand_over(back: Back, missing: list[str], *,
               edit: trim.Edit | None = None,
               note: trim.Note | None = None,
               code: int | None = None) -> None:
    """Move the restored group's ``edit``, ``note`` or ``code`` that
    cannot come back yet to the kin group holding the first glyph of
    ``missing``, unless a kin group files it already; else leave it for
    a hand."""

    item = _item(edit, note, code)
    for group in back.kin:
        if group is not back.group and _files(group, edit, note, code):
            back.waits.append((group.id, item))
            return

    target = back.target(missing)
    if target is None:
        if code is not None:
            where, what = f"U+{code:04X}", "its code point"
        elif note is not None:
            where, what = f"{note.style} /{note.glyph}", "its note"
        else:
            where = f"{edit.file}:{edit.line}"
            what = edit.text.strip() if edit.text else " ".join(edit.names)
        back.hand.append(f"{where}: no group of the record brings back "
                         f"{', '.join(missing)}; put back by hand: {what}")
        return
    if code is not None:
        target.codepoints = sorted({*target.codepoints, code})
    elif note is not None:
        target.notes.append(note)
    elif edit.text is not None:
        target.edits.append(edit)
    else:
        mine = next((e for e in target.edits if e.file == edit.file
                     and e.line == edit.line and e.text is None), None)
        if mine is None:
            target.edits.append(edit)
        else:
            mine.names += [n for n in edit.names if n not in mine.names]
    back.waits.append((target.id, item))


def _item(edit: trim.Edit | None, note: trim.Note | None,
          code: int | None) -> str:
    """What waits, in a few words: where it goes and what it names."""

    if code is not None:
        return f"U+{code:04X}"
    if note is not None:
        return f"the note of {note.style} /{note.glyph}"
    what = edit.text.strip() if edit.text else " ".join(edit.names)
    return f"{edit.file}:{edit.line} {what}"


def _files(group: trim.Group, edit: trim.Edit | None,
           note: trim.Note | None, code: int | None) -> bool:
    """Whether ``group``'s entry files ``edit``, ``note`` or ``code``
    already."""

    if code is not None:
        return code in group.codepoints
    if note is not None:
        return note in group.notes
    if edit.text is not None:
        return any(e.file == edit.file and e.line == edit.line
                   and e.text is not None for e in group.edits)
    return any(e.file == edit.file and e.line == edit.line
               and set(edit.names) <= set(e.names) for e in group.edits)


# ---------------------------------------------------------------------------
# Command line


def revision_sources(rev: str, into: Path, root: Path = Path()) -> Path:
    """Write REV's `sources/` into ``into``; return its path there.

    Raises:
        SystemExit: The clone lacks REV (a shallow one, or a revision
            rewritten since): the restore reads the glyphs from it.
    """

    done = subprocess.run(["git", "-C", str(root), "archive", rev,
                           str(SOURCES)], capture_output=True)
    if done.returncode != 0:
        raise SystemExit(
            f"revision {rev} is not in this clone; the restore reads the "
            "glyphs, kerning and feature code from it. Fetch the full "
            "history (git fetch --unshallow), or, if the revision was "
            "rewritten, set `cut_at` in trimmed.toml to the commit whose "
            "sources are the same. Nothing written.")
    tar = done.stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        archive.extractall(into, filter="data")
    return into / SOURCES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("style", nargs="?", choices=["Roman", "Italic"])
    parser.add_argument("rev", nargs="?",
                        help="the git revision that has them")
    parser.add_argument("names", nargs="*", help="source glyph names")
    parser.add_argument("--from", dest="file", type=Path,
                        help="a file of names, one per line")
    parser.add_argument("--rename", nargs="+", default=[],
                        metavar="OLD=NEW", help="restore OLD as NEW")
    parser.add_argument("--since", nargs="+", default=[],
                        metavar="OLD=NEW",
                        help="OLD, a glyph that stays, is NEW since REV")
    parser.add_argument("--group", metavar="ID",
                        help=f"restore a group {trim.RECORD} records, "
                        "both styles, all it cut")
    args = parser.parse_args()

    if args.group:
        if args.style or args.names or args.file or args.rename \
                or args.since:
            raise SystemExit("--group takes no other argument")
        hand = restore_group(args.group)
        print(f"\n{args.group} is back; left to do by hand:")
        for item in hand:
            print(f"  - {item}")
        return
    if not (args.style and args.rev):
        parser.error("STYLE and REV, or --group")

    wanted = set(args.names)
    if args.file:
        lines = args.file.read_text().splitlines()
        wanted |= {line.split("#")[0].strip() for line in lines} - {""}
    pairs = [r.split("=", 1) for r in args.rename]
    renames = dict(pairs)
    if len(renames) < len(pairs):
        raise SystemExit("--rename names one glyph twice")
    if not wanted:
        raise SystemExit("no glyph names given")
    if set(renames) - wanted:
        raise SystemExit(f"--rename names {sorted(set(renames) - wanted)}, "
                         "which is not restored")
    names = {n: renames.get(n, n) for n in sorted(wanted)}
    since = dict(r.split("=", 1) for r in args.since)
    if set(since) & wanted:
        raise SystemExit("--since names a restored glyph: use --rename")

    doc = DesignSpaceDocument.fromfile(
        SOURCES / f"Swinter-{args.style}.designspace")
    masters = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    with tempfile.TemporaryDirectory() as tmp:
        then = revision_sources(args.rev, Path(tmp))
        olds = [ufoLib2.Font.open(then / Path(f.path).name, lazy=False)
                for f in masters]

    problems = [f"{Path(f.path).name}: {p}"
                for old, f in zip(olds, masters, strict=True)
                for p in blockers(old, f, names, since)]
    if problems:
        raise SystemExit("nothing written:\n  " + "\n  ".join(problems))

    for old, font in zip(olds, masters, strict=True):
        counts = restore(old, font, names, since)
        counts["private-use code points left out"] = private_left(
            old, font, names)
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: " + ", ".join(
            f"{n} {kind}" for kind, n in counts.items()))


if __name__ == "__main__":
    sys.exit(main())
