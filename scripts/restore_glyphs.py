"""Bring deleted glyphs back from a git revision, in every master of a
style, with every trace they had there.

    uv run scripts/restore_glyphs.py STYLE REV NAME... [--from FILE]
        [--rename OLD=NEW...] [--since OLD=NEW...]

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
`public.glyphOrder` (after the nearest name before them that is
there), their entries of `public.postscriptNames`,
`public.openTypeCategories` and `public.skipExportGlyphs`, their
members of the kerning groups and every kerning pair that named them.
Private-use code points stay behind (D-15): a restored glyph takes
only its standard ones. It writes the UFOs with ufoLib2, so nothing
else changes (`tests/test_sources.py`).

It refuses, and writes nothing, when the restored glyphs would not
fit: a name that REV lacks or the master has, a layer, group or
kerning partner that is gone, a component or note naming a glyph that
is neither there nor restored, a code point or production name
another glyph holds, two glyphs restored under one name. The
feature code is not touched: the rules that reach the glyphs are
written by hand.
"""

from __future__ import annotations

import argparse
import io
import subprocess
import tarfile
import tempfile
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument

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
             since: dict[str, str] | None = None) -> list[str]:
    """What stops the restore of ``names`` (REV's name to the restored
    one) from ``old`` into ``font``, read through the renames ``since``
    REV of glyphs that stay."""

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
                    if seen.get(ref, ref) not in there | restored]

    for group, members in sorted(old.groups.items()):
        if set(members) & set(names) and group not in font.groups:
            out.append(f"no group {group}")
    for pair in old.kerning:
        if set(pair) & set(names):
            out += [f"no kerning partner {side}" for side in pair
                    if side not in names
                    and (since or {}).get(side, side) not in there
                    and side not in font.groups]
    return out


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
    renames ``since`` REV; return what came back, by kind."""

    seen = {**(since or {}), **names}

    counts = {"glyphs": 0, "code points dropped": 0, "group members": 0,
              "pairs": 0}

    for layer in old.layers:
        for name in sorted(set(names) & set(layer.keys())):
            glyph = _renamed(layer[name], seen)
            dropped = [u for u in glyph.unicodes if is_private(u)]
            glyph.unicodes = [u for u in glyph.unicodes if u not in dropped]
            font.layers[layer.name].insertGlyph(glyph, glyph.name,
                                                copy=False)
            if layer is old.layers.defaultLayer:
                counts["glyphs"] += 1
                counts["code points dropped"] += len(dropped)

    _lib(old, font, names)

    for group, members in old.groups.items():
        back = [names[m] for m in members if m in names]
        if back:
            font.groups[group] = [*font.groups[group], *back]
            counts["group members"] += len(back)

    for (left, right), value in old.kerning.items():
        if {left, right} & set(names):
            font.kerning[(seen.get(left, left),
                          seen.get(right, right))] = value
            counts["pairs"] += 1
    return counts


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

    order = list(font.lib.get(ORDER, []))
    for name in old.lib.get(ORDER, []):
        if name in names:
            order.insert(_slot(old.lib[ORDER], name, order, names),
                         names[name])
    if ORDER in font.lib:
        font.lib[ORDER] = order

    back = [names[n] for n in old.lib.get(SKIP, []) if n in names]
    if back:
        font.lib[SKIP] = [*font.lib.get(SKIP, []), *back]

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
# Command line


def revision_sources(rev: str, into: Path) -> Path:
    """Write REV's `sources/` into ``into``; return its path there."""

    tar = subprocess.run(["git", "archive", rev, str(SOURCES)],
                         capture_output=True, check=True).stdout
    with tarfile.open(fileobj=io.BytesIO(tar)) as archive:
        archive.extractall(into, filter="data")
    return into / SOURCES


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("style", choices=["Roman", "Italic"])
    parser.add_argument("rev", help="the git revision that has them")
    parser.add_argument("names", nargs="*", help="source glyph names")
    parser.add_argument("--from", dest="file", type=Path,
                        help="a file of names, one per line")
    parser.add_argument("--rename", nargs="+", default=[],
                        metavar="OLD=NEW", help="restore OLD as NEW")
    parser.add_argument("--since", nargs="+", default=[],
                        metavar="OLD=NEW",
                        help="OLD, a glyph that stays, is NEW since REV")
    args = parser.parse_args()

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
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: " + ", ".join(
            f"{n} {kind}" for kind, n in counts.items()))


if __name__ == "__main__":
    main()
