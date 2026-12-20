"""SW-381, for the record: the Pinyin parts no character reaches.

    uv run scripts/skip_parts.py

Pinyin came back with every glyph its entry of the record held (D-112).
Ten of them nothing reaches: the capital marks of `Ǖ Ǘ Ǚ Ǜ`
(`dieresisacutecomb.uc` and the three like it), their round twins, and
`acute_compact`, `grave_compact`. Kept glyphs hold them as parts; as
glyphs of their own only private-use code points set them, and those
are away with `pua`. By D-102 such a part stays in the sources and
leaves the fonts:

- they join the skip lists of the masters and the designspaces: the
  build draws them into the glyphs that hold them, as before;
- the feature code that names them goes
  (`swinter.trim.cut_features`): the `ccmp` rules that read a capital
  mark, the `ss04` rules to the round twins, their class members;
- the record holds them as `skipped` and the code as edits, at its
  lines in `cut_at`, under `pua`. A mark that a rule of another group
  reads is under that group too (`HOLDERS`): the first of them to
  return brings it back.

Run again, it changes no byte.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument

from swinter import trim

SOURCES = Path("sources")

MARKS = tuple(f"dieresis{mark}comb.uc"
              for mark in ("acute", "caron", "grave", "macron"))
"""The capital forms of the Pinyin marks."""

ROUND = ".round"

PARTS = (*MARKS, *(mark + ROUND for mark in MARKS),
         "acute_compact", "grave_compact")
"""What leaves the fonts."""

HOLDERS = {
    "pua": PARTS,
    "translit": ("dieresisacutecomb.uc", "dieresisacutecomb.uc" + ROUND),
    "latrare": ("dieresismacroncomb.uc", "dieresismacroncomb.uc" + ROUND),
}
"""The groups whose return needs a part in the fonts again: `pua` has
the code points of all; `translit` reads one mark in `ccmp` (`í̈`),
`latrare` another (`ǟ ȫ`)."""


def then(rev: str, rel: str) -> str:
    """A file as it was at ``rev``."""

    return subprocess.run(["git", "show", f"{rev}:{rel}"], check=True,
                          capture_output=True, encoding="utf-8").stdout


def skip(groups: dict[str, trim.Group]) -> None:
    """Name the parts in the skip lists of the masters and the
    designspaces, and in the record with their production names."""

    for style in trim.STYLES:
        doc = DesignSpaceDocument.fromfile(
            SOURCES / f"Swinter-{style}.designspace")
        for source in doc.sources:
            font = ufoLib2.Font.open(source.path)
            listed = font.lib[trim.SKIP_LIB]
            new = [name for name in PARTS if name not in listed]
            if new:
                listed += new
                font.save()

        for suffix in ("", "-Static"):
            path = SOURCES / f"Swinter-{style}{suffix}.designspace"
            text = path.read_text(encoding="utf-8")
            listed = set(trim.skip_lines(text).values())
            path.write_text(trim.add_skip_list(text, [
                name for name in PARTS if name not in listed]),
                encoding="utf-8")

        production = font.lib.get("public.postscriptNames", {})
        for gid, names in HOLDERS.items():
            group = groups[gid]
            group.skipped[style] += [name for name in names
                                     if name not in group.skipped[style]]
            group.production[style].update({
                name: production[name] for name in names
                if production.get(name, name) != name})


def record(group: trim.Group, edit: trim.Edit, order: list[str]) -> None:
    """Add an edit to a group's, in the record's order: by file, whole
    lines before class members, by line. The names of a class line
    join those the group took from that line already, in the line's
    ``order``."""

    same = [e for e in group.edits
            if (e.file, e.line, e.text) == (edit.file, edit.line, edit.text)]
    if not same:
        group.edits.append(edit)
        group.edits.sort(key=lambda e: (e.file, e.text is None, e.line))
    elif edit.names:
        (known,) = same
        known.names = sorted({*known.names, *edit.names}, key=order.index)


def cut(groups: dict[str, trim.Group]) -> None:
    """Take the parts out of the feature code, and write each line and
    class member into the record, at its line in `cut_at`."""

    (rev,) = {group.cut_at for group in groups.values()}
    for rel in sorted(trim.feature_styles(SOURCES)):
        path = Path(rel)
        now = trim.cut_features(path.read_text(encoding="utf-8"),
                                set(PARTS), where=rel)
        assert not now.problems, now.problems
        if not (now.lines or now.names):
            continue

        # The same code at the cut, for its line numbers there
        old_text = then(rev, rel)
        old = trim.cut_features(old_text, set(PARTS), where=rel)
        old_lines = old_text.split("\n")
        at_line = {line: no for no, (line, _) in old.lines.items()}
        at_names = {tuple(names): no for no, names in old.names.items()}

        for line, why in now.lines.values():
            for gid, mine in HOLDERS.items():
                if why & set(mine):
                    record(groups[gid],
                           trim.Edit(rel, at_line[line], text=line), [])
        for names in now.names.values():
            no = at_names[tuple(names)]
            for gid, mine in HOLDERS.items():
                taken = [name for name in names if name in mine]
                if taken:
                    record(groups[gid], trim.Edit(rel, no, names=taken),
                           trim.tokens(old_lines[no - 1]))
        path.write_text(now.text, encoding="utf-8")


def main() -> None:
    path = Path(trim.RECORD)
    groups = trim.load(path)
    held = {group.id: group for group in groups if group.id in HOLDERS}

    skip(held)
    cut(held)
    trim.dump(groups, path)


if __name__ == "__main__":
    main()
