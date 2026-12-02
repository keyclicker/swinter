"""Delete glyphs from every master of a style, and every trace of them.

    uv run scripts/delete_glyphs.py STYLE NAME... [--from FILE]

STYLE is `Roman` or `Italic`: the masters of
`sources/Swinter-STYLE.designspace`. Names are source names (`yi-cy`,
not `uni0457`); `--from` reads more, one per line, `#` comments.

In each master it removes the glyphs from every layer, from
`public.glyphOrder`, `public.postscriptNames`,
`public.openTypeCategories` and `public.skipExportGlyphs`, from the
kerning groups (a group left empty goes too), and every kerning pair
that names a deleted glyph or a group that went. It writes the UFOs
with ufoLib2, so nothing else changes (`tests/test_sources.py`).

It refuses, and writes nothing, when a glyph that stays would break:
one that holds a deleted glyph as a component in any layer, or whose
note names one (`/name`). The feature code is not touched: rules that
name a deleted glyph fail the build until they are edited out.
"""

from __future__ import annotations

import argparse
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument

from swinter.notes import note_refs

LIB_LISTS = ("public.glyphOrder", "public.skipExportGlyphs")
LIB_DICTS = ("public.postscriptNames", "public.openTypeCategories")


def blockers(font: ufoLib2.Font, gone: set[str]) -> list[str]:
    """What stops the deletion in one master: kept glyphs that use a
    deleted one, and names that are not glyphs."""

    out = [f"no glyph {name}" for name in sorted(gone - set(font.keys()))]
    for layer in font.layers:
        for glyph in layer:
            if glyph.name in gone:
                continue
            for comp in glyph.components:
                if comp.baseGlyph in gone:
                    out.append(f"{layer.name}/{glyph.name} holds "
                               f"{comp.baseGlyph}")
            for ref in sorted(note_refs(glyph.note) & gone):
                out.append(f"{glyph.name}'s note names /{ref}")
    return out


def delete(font: ufoLib2.Font, gone: set[str]) -> dict[str, int]:
    """Delete ``gone`` from one loaded master; return what went, by kind."""

    counts = {"glyphs": 0, "group members": 0, "groups": 0, "pairs": 0}

    for layer in font.layers:
        for name in gone & set(layer.keys()):
            del layer[name]
            counts["glyphs"] += layer is font.layers.defaultLayer

    for key in LIB_LISTS:
        if key in font.lib:
            font.lib[key] = [n for n in font.lib[key] if n not in gone]
    for key in LIB_DICTS:
        if key in font.lib:
            font.lib[key] = {k: v for k, v in font.lib[key].items()
                             if k not in gone}

    emptied = set()
    for group, members in list(font.groups.items()):
        kept = [m for m in members if m not in gone]
        counts["group members"] += len(members) - len(kept)
        if kept:
            font.groups[group] = kept
        elif members:
            del font.groups[group]
            emptied.add(group)
    counts["groups"] = len(emptied)

    dead = gone | emptied
    for pair in [p for p in font.kerning if dead & set(p)]:
        del font.kerning[pair]
        counts["pairs"] += 1
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("style", choices=["Roman", "Italic"])
    parser.add_argument("names", nargs="*", help="source glyph names")
    parser.add_argument("--from", dest="file", type=Path,
                        help="a file of names, one per line")
    args = parser.parse_args()

    gone = set(args.names)
    if args.file:
        lines = args.file.read_text().splitlines()
        gone |= {line.split("#")[0].strip() for line in lines} - {""}
    if not gone:
        raise SystemExit("no glyph names given")

    doc = DesignSpaceDocument.fromfile(
        Path("sources") / f"Swinter-{args.style}.designspace")
    for path in [Path("sources") / f"Swinter-{args.style}{s}.designspace"
                 for s in ("", "-Static")]:
        if gone & set(DesignSpaceDocument.fromfile(path).lib.get(
                "public.skipExportGlyphs", [])):
            raise SystemExit(f"{path}: skips a glyph to delete; edit its "
                             "lib first")

    masters = [ufoLib2.Font.open(s.path, lazy=False) for s in doc.sources]
    problems = [f"{Path(f.path).name}: {p}" for f in masters
                for p in blockers(f, gone)]
    if problems:
        raise SystemExit("nothing written:\n  " + "\n  ".join(problems))

    for font in masters:
        counts = delete(font, gone)
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: " + ", ".join(
            f"{n} {kind}" for kind, n in counts.items()))


if __name__ == "__main__":
    main()
