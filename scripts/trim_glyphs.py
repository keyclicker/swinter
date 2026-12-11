"""Cut groups of glyphs out of the sources, as `trimmed.toml` lists
them, and write all the cut took into the record.

    uv run scripts/trim_glyphs.py ID...

Each group's entry is in the record before the cut (`swinter.trim`):
its id and plain name, `cut_at` (HEAD: the sources must be clean
against it), its glyphs per style, its code points, the switches cut
with it (`features`) and the notes of glyphs that stay as they are to
read after it (`[[group.note]]`); no `[[group.edit]]` yet.

In both styles it then:

- rewrites those notes, and takes the group's code points off the
  glyphs that stay (a part that holds a character of a cut group);
- takes the glyphs out of the designspaces' skip lists and deletes them
  from every master with every trace (`delete_glyphs.py`);
- adds the glyphs it leaves as parts of kept glyphs only (`skipped`)
  to the skip lists of the masters and the designspaces;
- takes them, those it skips, and the switches out of the feature code
  (`swinter.trim.cut_features`), each file for the styles that read
  it, and deletes the feature files only a cut switch included;
- records every feature line, class member and file it took in the
  entry of each group that it served, at its line in `cut_at`; and,
  so that only a restore needs that revision, the production names
  of what it cuts and the kerning groups it thins, with their
  members.

It refuses, and writes nothing, when a glyph that stays would break
(it holds a cut glyph, its note names one; a group of the record whose
glyphs do is named once: it must be cut too), when a cut glyph holds a
code point no group cut lists, when a feature file read by both styles
names a glyph cut in one of them only, or when a rule holds a cut glyph
where the rule may serve others too (inside brackets, over several
lines): those need a hand first.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import delete_glyphs
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument

from swinter import trim
from swinter.notes import note_refs

SOURCES = Path("sources")


def git(*args: str) -> str:
    return subprocess.run(["git", *args], capture_output=True, text=True,
                          check=True).stdout.strip()


def plan(groups: list[trim.Group], record: list[trim.Group]
         ) -> tuple[dict, list[str]]:
    """Everything cutting ``groups`` of the ``record`` writes, by file,
    and what stops it."""

    problems: list[str] = []
    gone = {s: set().union(*(set(g.glyphs.get(s, [])) for g in groups))
            for s in trim.STYLES}
    tags = {t for g in groups for t in g.features}
    codes = {c for g in groups for c in g.codepoints}
    skip = {s: list(dict.fromkeys(n for g in groups
                                  for n in g.skipped.get(s, [])))
            for s in trim.STYLES}
    writes: dict = {"masters": [], "text": {}, "delete": [],
                    "edits": {g.id: [] for g in groups},
                    "files": {g.id: [] for g in groups},
                    "production": {g.id: {} for g in groups},
                    "unbuilt": {g.id: {} for g in groups},
                    "unmapped": {g.id: {} for g in groups},
                    "thinned": {g.id: {} for g in groups}}

    # Masters: notes, code points, then the deletion's own checks.
    holds: set[tuple[str, str, str, str]] = set()
    held: set[tuple[str, str, int]] = set()
    for style in trim.STYLES:
        doc = DesignSpaceDocument.fromfile(
            SOURCES / f"Swinter-{style}.designspace")
        notes = {n.glyph: n.text for g in groups for n in g.notes
                 if n.style == style}
        for src in doc.sources:
            font = ufoLib2.Font.open(src.path, lazy=False)
            missing = sorted(gone[style] - set(font.keys()))
            if missing:
                problems.append(f"{Path(src.path).name}: no glyph "
                                f"{missing[0]} (cut already?)")
                continue
            if src is doc.sources[0]:
                _keep(writes, groups, style, font)
            for name, text in notes.items():
                font[name].note = text
            for glyph in font:
                if glyph.name not in gone[style] and set(glyph.unicodes) \
                        & codes:
                    glyph.unicodes = [u for u in glyph.unicodes
                                      if u not in codes]
            problems += [f"{Path(src.path).name}: {n} is to be skipped, "
                         "but it is not there to stay"
                         for n in skip[style]
                         if n not in font or n in gone[style]]
            held |= {(style, n, c) for n in gone[style]
                     for c in set(font[n].unicodes) - codes}
            listed = font.lib.setdefault(trim.SKIP_LIB, [])
            listed += [n for n in skip[style] if n not in listed]
            holds |= {(style, *h) for h in _holds(font, gone[style])}
            writes["masters"].append((font, gone[style]))
        for suffix in ("", "-Static"):
            path = SOURCES / f"Swinter-{style}{suffix}.designspace"
            text = trim.cut_skip_list(path.read_text(encoding="utf-8"),
                                      gone[style])
            listed = set(trim.skip_lines(text).values())
            writes["text"][path] = trim.add_skip_list(
                text, [n for n in skip[style] if n not in listed])

    problems += _needs(holds, held, groups, record)

    # Feature code, each file for the styles that read it.
    styles = trim.feature_styles(SOURCES)
    owner_tag = {t: g.id for g in groups for t in g.features}

    # A skipped glyph leaves the feature code as a cut one does.
    out = {s: gone[s] | set(skip[s]) for s in trim.STYLES}
    cuts: dict[str, trim.Cut] = {}
    for rel, read_by in sorted(styles.items()):
        names = set.intersection(*(out[s] for s in read_by))
        some = set.union(*(out[s] for s in read_by)) - names
        text = Path(rel).read_text(encoding="utf-8")
        half = sorted(set(trim.TOKEN.findall(text)) & some)
        if half:
            problems.append(f"{rel}: names {half[0]}, cut in one style it "
                            "is read by only")
        cuts[rel] = trim.cut_features(text, names, tags, rel)

    # A file only cut switches include goes whole, with its switch.
    cut_files: dict[str, str] = {}
    for cut in cuts.values():
        for line, why in cut.lines.values():
            tag = next(iter(why & tags), None)
            for inc in trim.includes([line]) if tag else []:
                cut_files[str(SOURCES / inc)] = owner_tag[tag]
    kept = {str(SOURCES / inc) for cut in cuts.values()
            for inc in trim.includes(cut.text.split("\n"))}
    for rel in sorted(set(cut_files) & kept):
        problems.append(f"{rel}: a cut switch and a kept line include it")

    for rel, cut in cuts.items():
        if rel in cut_files:
            writes["delete"].append(Path(rel))
            writes["files"][cut_files[rel]].append(rel)
            continue
        problems += cut.problems
        writes["text"][Path(rel)] = cut.text
        for no, (line, why) in sorted(cut.lines.items()):
            for gid in _owners(groups, why, styles[rel], owner_tag):
                writes["edits"][gid].append(trim.Edit(rel, no, text=line))
        for no, names in sorted(cut.names.items()):
            for g in groups:
                mine = [n for n in names if any(
                    n in g.glyphs.get(s, []) + g.skipped.get(s, [])
                    for s in styles[rel])]
                if mine:
                    writes["edits"][g.id].append(
                        trim.Edit(rel, no, names=mine))
    return writes, problems


def _holds(font: ufoLib2.Font, gone: set[str]
           ) -> set[tuple[str, str, str]]:
    """What a glyph that stays takes from ``gone`` in one master, in any
    layer: ``(holder, held, how)``, ``how`` a component or a note."""

    out = set()
    for layer in font.layers:
        for glyph in layer:
            if glyph.name in gone:
                continue
            out |= {(glyph.name, c.baseGlyph, "holds")
                    for c in glyph.components if c.baseGlyph in gone}
            out |= {(glyph.name, ref, "names in its note")
                    for ref in note_refs(glyph.note) & gone}
    return out


def _needs(holds: set[tuple[str, str, str, str]],
           held: set[tuple[str, str, int]], chosen: list[trim.Group],
           record: list[trim.Group]) -> list[str]:
    """What stops the cut, each fact once for all masters and styles.

    A glyph that stays and holds a cut one (``holds``: style, holder,
    held, how), or a cut glyph that holds a code point the cut groups
    do not list (``held``: style, glyph, code point), needs the group
    of the record that lists the holder or the code point cut too;
    where no group does, it breaks.
    """

    others = [g for g in record if g not in chosen]

    def first(groups: list[trim.Group], style: str, name: str) -> str | None:
        return next((g.id for g in groups if name in [
            *g.glyphs.get(style, []), *g.skipped.get(style, [])]), None)

    needs: dict[tuple[str, str], set[str]] = {}
    broken: set[str] = set()
    for style, holder, part, how in holds:
        mine, theirs = first(chosen, style, part), first(others, style,
                                                         holder)
        fact = f"{holder} {how} {part}"
        if theirs is None:
            broken.add(f"{fact} ({mine}), and stays")
        else:
            needs.setdefault((mine, theirs), set()).add(fact)
    for style, name, code in held:
        mine = first(chosen, style, name)
        fact = f"{name} holds U+{code:04X}"
        theirs = [g.id for g in others if code in g.codepoints]
        if not theirs:
            broken.add(f"{fact} ({mine}), which no group lists")
        for gid in theirs:
            needs.setdefault((mine, gid), set()).add(f"{fact}, {gid}'s")

    out = sorted(broken)
    for (mine, theirs), why in sorted(needs.items()):
        facts = sorted(why)
        more = f"; {len(facts) - 3} more" if len(facts) > 3 else ""
        out.append(f"{mine} needs {theirs} cut with it: "
                   f"{'; '.join(facts[:3])}{more}")
    return out


def _keep(writes: dict, groups: list[trim.Group], style: str,
          font: ufoLib2.Font) -> None:
    """What the record keeps of a style's master before the cut, so
    that only the restore needs the revision: the production names of
    what each group cuts or skips, the glyphs and code points no font
    holds, the kerning groups it thins."""

    names = font.lib.get("public.postscriptNames", {})
    unbuilt = set(font.lib.get(trim.SKIP_LIB, []))
    mapped = {c for glyph in font if glyph.name not in unbuilt
              for c in glyph.unicodes}
    for g in groups:
        mine = [*g.glyphs.get(style, []), *g.skipped.get(style, [])]
        writes["production"][g.id][style] = {
            n: names[n] for n in mine if n in names and names[n] != n}
        writes["unbuilt"][g.id][style] = [
            n for n in g.glyphs.get(style, []) if n in unbuilt]
        writes["unmapped"][g.id][style] = [
            c for c in g.codepoints if c not in mapped]
        writes["thinned"][g.id][style] = trim.thinned_by(
            font, set(g.glyphs.get(style, [])), set(g.codepoints))


def _owners(groups: list[trim.Group], why: set[str], read_by: set[str],
            owner_tag: dict[str, str]) -> list[str]:
    """The groups a cut line served: whose glyphs or switch took it."""

    out = [g.id for g in groups
           if any(n in g.glyphs.get(s, []) + g.skipped.get(s, [])
                  for n in why for s in read_by)]
    out += [owner_tag[t] for t in why if t in owner_tag]
    return sorted(set(out), key=out.index)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("ids", nargs="+", help="group ids of the record")
    args = parser.parse_args()

    record = Path(trim.RECORD)
    groups = trim.load(record)
    chosen = [g for g in groups if g.id in args.ids]
    unknown = set(args.ids) - {g.id for g in chosen}
    if unknown:
        raise SystemExit(f"not in {record}: {', '.join(sorted(unknown))}")
    head = git("rev-parse", "HEAD")
    for g in chosen:
        if g.edits or g.files:
            raise SystemExit(f"{g.id}: cut already")
        if git("rev-parse", g.cut_at) != head:
            raise SystemExit(f"{g.id}: cut_at must be HEAD, {head}")
    if git("status", "--porcelain", "--", str(SOURCES)):
        raise SystemExit("sources differ from HEAD: commit or restore them")

    writes, problems = plan(chosen, groups)
    if problems:
        raise SystemExit("nothing written:\n  " + "\n  ".join(problems))

    for font, gone in writes["masters"]:
        counts = delete_glyphs.delete(font, gone)
        font.save(overwrite=True)
        print(f"{Path(font.path).name}: " + ", ".join(
            f"{n} {kind}" for kind, n in counts.items()))
    for path, text in writes["text"].items():
        path.write_text(text, encoding="utf-8")
    for path in writes["delete"]:
        path.unlink()
        print(f"deleted {path}")
    for g in chosen:
        g.edits = writes["edits"][g.id]
        g.files = writes["files"][g.id]
        g.production = writes["production"][g.id]
        g.unbuilt = writes["unbuilt"][g.id]
        g.unmapped = writes["unmapped"][g.id]
        g.thinned = writes["thinned"][g.id]
        print(f"{g.id}: {len(g.edits)} feature edits, "
              f"{len(g.files)} feature files")
    trim.dump(groups, record)


if __name__ == "__main__":
    main()
