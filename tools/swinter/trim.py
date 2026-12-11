"""Trimmed groups: what a coverage cut took out of the sources, and how
each group comes back.

The record, `trimmed.toml` at the repository root, holds one
``[[group]]`` per group of glyphs cut from the fonts:

    [[group]]
    id = "greek"                       # short id, for the command line
    name = "Greek (modern)"            # in plain words
    cut_at = "235c5bcf..."             # the commit that still has it
    features = []                      # switches cut with it, by tag
    files = []                         # feature files cut with them
    codepoints = ["U+0391", ...]       # the characters it took out

    [group.glyphs]                     # source glyph names, per style
    Roman = ["Alpha", ...]
    Italic = ["Alpha", ...]

    [group.skipped]                    # parts it left to kept glyphs
    [group.unbuilt]                    # its glyphs no font held
    [group.unmapped]                   # its code points no font mapped
    [group.production.Roman]           # source to production names
    [group.thinned.Roman]              # kerning groups it thinned

    [[group.note]]                     # a note of a glyph that stays,
    style = "Roman"                    # as the cut rewrote it
    glyph = "Ge-cy"
    text = "..."

    [[group.edit]]                     # feature code cut with it, at
    file = "sources/features/ccmp.fea" # its line in `cut_at`: a whole
    line = 41                          # line (``text``) or names of a
    text = "  sub ..."                 # glyph class (``names``)

A glyph used by glyphs of several groups (a part) is listed in each:
a cut takes it only with all of them, and the first of them restored
brings it back.
`scripts/trim_glyphs.py` makes the cut and writes the edits;
`scripts/restore_glyphs.py --group ID` brings a group back and takes
its entry out; `swinter diff --trimmed trimmed.toml` counts the code
points and glyphs as removals.

Feature code and designspaces are text kept by hand: the cut takes
lines and class members out, and the way back puts them in again where
the same text stands, aligned with `cut_at` (`restore_lines`).
"""

from __future__ import annotations

import json
import re
import tomllib
from dataclasses import dataclass, field
from difflib import SequenceMatcher
from pathlib import Path

from swinter.notes import NOTE_REF

RECORD = "trimmed.toml"
"""The record, relative to the repository root."""

STYLES = ("Roman", "Italic")

HEADER = """\
# Groups of glyphs cut from the fonts (coverage trims), one [[group]]
# each, with all that brings each back:
#
#     uv run scripts/restore_glyphs.py --group ID
#
# A new entry gives the group's glyphs, code points, switches, the
# parts it leaves to kept glyphs only (`skipped`) and the notes the cut
# writes; `scripts/trim_glyphs.py ID` cuts it and writes the rest. The
# format is in `swinter.trim`.
# `swinter diff --trimmed trimmed.toml` counts their characters as
# removals.
"""

TOKEN = re.compile(r"(?<![\w.\-@\\])[A-Za-z_][\w.\-]*(?![\w.\-])")
"""A glyph name in feature code, or a keyword: never a class (`@X`)."""

CLASS_START = re.compile(r"^\s*@[\w.\-]+\s*=\s*\[")


# ---------------------------------------------------------------------------
# The record


@dataclass
class Note:
    """A note of a glyph that stays, as the cut rewrote it."""

    style: str
    glyph: str
    text: str


@dataclass
class Edit:
    """Feature code a cut took out, at its line in ``cut_at``.

    Attributes:
        file: Path from the repository root.
        line: Line number in ``cut_at``, from 1.
        text: The whole line, when the cut took the line.
        names: Else the names it took out of the line, a class member
            list, in their order there.
    """

    file: str
    line: int
    text: str | None = None
    names: list[str] = field(default_factory=list)


@dataclass
class Group:
    """One group of glyphs cut from the fonts."""

    id: str
    name: str
    cut_at: str
    codepoints: list[int] = field(default_factory=list)
    glyphs: dict[str, list[str]] = field(default_factory=dict)
    features: list[str] = field(default_factory=list)
    files: list[str] = field(default_factory=list)
    notes: list[Note] = field(default_factory=list)
    edits: list[Edit] = field(default_factory=list)
    skipped: dict[str, list[str]] = field(default_factory=dict)
    """Per style, glyphs the cut left as parts of kept glyphs only: they
    stay in the sources, out of the fonts (the skip lists), until the
    group comes back."""
    production: dict[str, dict[str, str]] = field(default_factory=dict)
    """Per style, the production name of each glyph it cut or skipped
    that has one of its own (`public.postscriptNames`)."""
    thinned: dict[str, dict[str, list[str]]] = field(default_factory=dict)
    """Per style, each kerning group the cut took members from, or whose
    members lost code points to it, with all its members before the
    cut."""
    unbuilt: dict[str, list[str]] = field(default_factory=dict)
    """Per style, the glyphs it cut that no font held at ``cut_at``:
    parts in the skip lists. The built fonts do not show them."""
    unmapped: dict[str, list[int]] = field(default_factory=dict)
    """Per style, its code points no font of the style mapped at
    ``cut_at``: held by unbuilt glyphs only, or by the other style's."""


def load(path: Path) -> list[Group]:
    """The groups of a record; none if it does not exist."""

    if not path.is_file():
        return []
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    out = []
    for g in data.get("group", []):
        out.append(Group(
            id=g["id"], name=g["name"], cut_at=g["cut_at"],
            codepoints=[int(c[2:], 16) for c in g.get("codepoints", [])],
            glyphs={s: list(g.get("glyphs", {}).get(s, [])) for s in STYLES},
            features=list(g.get("features", [])),
            files=list(g.get("files", [])),
            notes=[Note(**n) for n in g.get("note", [])],
            edits=[Edit(**e) for e in g.get("edit", [])],
            skipped={s: list(g.get("skipped", {}).get(s, []))
                     for s in STYLES},
            production={s: dict(g.get("production", {}).get(s, {}))
                        for s in STYLES},
            thinned={s: {k: list(v) for k, v in
                         g.get("thinned", {}).get(s, {}).items()}
                     for s in STYLES},
            unbuilt={s: list(g.get("unbuilt", {}).get(s, []))
                     for s in STYLES},
            unmapped={s: [int(c[2:], 16) for c in
                          g.get("unmapped", {}).get(s, [])]
                      for s in STYLES},
        ))
    ids = [g.id for g in out]
    if len(set(ids)) < len(ids):
        raise ValueError(f"{path}: a group id twice")
    return out


def dump(groups: list[Group], path: Path) -> None:
    """Write a record: deterministic, lines of at most 80 characters
    where the names allow."""

    lines = [HEADER]
    for g in groups:
        lines += ["", "[[group]]", f"id = {_str(g.id)}",
                  f"name = {_str(g.name)}", f"cut_at = {_str(g.cut_at)}"]
        lines += _array("features", g.features)
        lines += _array("files", g.files)
        lines += _array("codepoints", [f"U+{c:04X}" for c in g.codepoints])
        lines += ["", "[group.glyphs]"]
        for style in STYLES:
            lines += _array(style, g.glyphs.get(style, []))
        unmapped = {s: [f"U+{c:04X}" for c in codes]
                    for s, codes in g.unmapped.items()}
        for key, lists in (("skipped", g.skipped), ("unbuilt", g.unbuilt),
                           ("unmapped", unmapped)):
            if any(lists.values()):
                lines += ["", f"[group.{key}]"]
                for style in STYLES:
                    lines += _array(style, lists.get(style, []))
        for style in STYLES:
            names = g.production.get(style, {})
            if names:
                lines += ["", f"[group.production.{style}]"]
                lines += [f"{_str(k)} = {_str(v)}"
                          for k, v in sorted(names.items())]
        for style in STYLES:
            kerning = g.thinned.get(style, {})
            if kerning:
                lines += ["", f"[group.thinned.{style}]"]
                for name, members in sorted(kerning.items()):
                    lines += _array(_str(name), members)
        for n in g.notes:
            lines += ["", "[[group.note]]", f"style = {_str(n.style)}",
                      f"glyph = {_str(n.glyph)}", f"text = {_str(n.text)}"]
        for e in g.edits:
            lines += ["", "[[group.edit]]", f"file = {_str(e.file)}",
                      f"line = {e.line}"]
            if e.text is not None:
                lines.append(f"text = {_str(e.text)}")
            else:
                lines += _array("names", e.names)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


@dataclass(frozen=True)
class Declared:
    """What a record says the fonts lost on purpose, for `swinter diff`.

    Attributes:
        codepoints: Trimmed code points, to their group's id.
        styles: Per style, the production names of its trimmed glyphs
            (the built fonts' names), to their group's id: a style may
            keep a part the other cut. The glyphs a group skipped are
            among them: no font holds them. Those no font held before
            the cut (`Group.unbuilt`) are not.
        features: The switches cut with a group, by tag, to its id.
        unmapped: Per style, the trimmed code points no font of it
            mapped before the cut (`Group.unmapped`).
    """

    codepoints: dict[int, str] = field(default_factory=dict)
    styles: dict[str, dict[str, str]] = field(default_factory=dict)
    features: dict[str, str] = field(default_factory=dict)
    unmapped: dict[str, set[int]] = field(default_factory=dict)

    def __bool__(self) -> bool:
        """Whether it declares anything: a trim's diff."""

        return bool(self.codepoints or self.styles or self.features)

    def glyphs(self, italic: bool) -> dict[str, str]:
        """The trimmed glyphs of the Italic, or of the Roman."""

        return self.styles.get("Italic" if italic else "Roman", {})

    def unmapped_in(self, italic: bool) -> set[int]:
        """The trimmed code points the Italic, or the Roman, never
        mapped."""

        return self.unmapped.get("Italic" if italic else "Roman", set())


MASTERS = {"Roman": "Swinter-Regular.ufo", "Italic": "Swinter-Italic.ufo"}
"""A master of each style: every master of a style has its names."""


def away(root: Path) -> dict[str, frozenset[str]]:
    """Per style, the source glyphs the record under ``root`` holds: cut
    on purpose, they come back with their group. A rule or test that
    names a glyph passes over these, and only these."""

    groups = load(root / RECORD)
    return {s: frozenset(n for g in groups for n in g.glyphs.get(s, []))
            for s in STYLES}


def thinned(root: Path) -> dict[str, dict[str, frozenset[str]]]:
    """Per style, each kerning group the record's cuts thinned, with all
    its members before the cut: a group they took members from, or one
    whose members lost code points to them."""

    out: dict[str, dict[str, frozenset[str]]] = {s: {} for s in STYLES}
    for g in load(root / RECORD):
        for style in STYLES:
            out[style].update({name: frozenset(members) for name, members
                               in g.thinned.get(style, {}).items()})
    return out


def thinned_by(font, gone: set[str], codes: set[int]
               ) -> dict[str, list[str]]:
    """The kerning groups of ``font`` that cutting ``gone`` and the code
    points ``codes`` thins, each with all its members."""

    return {name: list(members) for name, members in font.groups.items()
            if set(members) & gone or any(
                codes & set(font[m].unicodes) for m in members if m in font)}


def away_groups(root: Path) -> dict[str, frozenset[str]]:
    """Per style, the kerning groups the record's cuts emptied."""

    held = away(root)
    return {style: frozenset(name for name, members in groups.items()
                             if members <= held[style])
            for style, groups in thinned(root).items()}


def cut_note(note: str, held: dict[str, str]) -> str:
    """``note`` with each `/name` of a glyph a group holds (``held``,
    name to group id) written out as `name (trimmed: ID)`, so that it
    names no glyph that is not there."""

    def plain(m: re.Match) -> str:
        bare = m[1].rstrip(".")
        if bare not in held:
            return m[0]
        return f"{bare} (trimmed: {held[bare]}){m[1][len(bare):]}"

    return NOTE_REF.sub(plain, note)


def style_of(path: str | Path) -> str:
    """The style of a master or designspace, from its file name."""

    return "Italic" if "Italic" in Path(path).name else "Roman"


def declared(path: Path) -> Declared:
    """The code points and glyphs a record declares cut, by the
    production names of the built fonts."""

    out = Declared()
    for g in load(path):
        out.codepoints.update({c: g.id for c in g.codepoints})
        out.features.update({t: g.id for t in g.features})
        for style in STYLES:
            out.unmapped.setdefault(style, set()).update(
                g.unmapped.get(style, []))
            unbuilt = set(g.unbuilt.get(style, []))
            names = [n for n in [*g.glyphs.get(style, []),
                                 *g.skipped.get(style, [])]
                     if n not in unbuilt]
            production = g.production.get(style, {})
            if names:
                out.styles.setdefault(style, {}).update(
                    {production.get(n, n): g.id for n in names})
    return out


def _str(text: str) -> str:
    """A TOML basic string: JSON's escapes are TOML's."""

    return json.dumps(text, ensure_ascii=False)


def _array(key: str, items: list[str]) -> list[str]:
    """``key = [...]``, wrapped at 80 columns."""

    if not items:
        return [f"{key} = []"]
    out, line = [f"{key} = ["], " "
    for item in items:
        word = _str(item) + ","
        if len(line) + 1 + len(word) > 80 and line.strip():
            out.append(line)
            line = " "
        line += " " + word
    out += [line, "]"]
    return out


# ---------------------------------------------------------------------------
# Cutting feature code


@dataclass
class Cut:
    """What `cut_features` did to one file.

    Attributes:
        text: The file after the cut.
        lines: Whole lines it took, by line number (from 1), with the
            glyph names or tags that took each.
        names: Names it took out of class lists, by line number; a
            list line they leave empty goes.
        problems: Lines it would not cut: they need a hand first.
    """

    text: str
    lines: dict[int, tuple[str, set[str]]] = field(default_factory=dict)
    names: dict[int, list[str]] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)


def cut_features(text: str, gone: set[str], tags: set[str] = frozenset(),
                 where: str = "") -> Cut:
    """Take ``gone`` glyphs and ``tags`` features out of feature code.

    - A name in a glyph class (`@X = [ ... ];`, on one line or many)
      leaves the list, with the space before it; a list line left
      empty goes.
    - A rule or comment line that names a gone glyph goes whole: a rule
      cannot work without its glyph. A rule that names gone glyphs
      inside brackets only, or spans lines, is a problem: the rest of
      it may serve glyphs that stay.
    - A tag's feature block (`feature ss01 { ... } ss01;`, and the blank
      line after it) and its `feature ss01;` lines (`aalt`) go.

    ``where`` names the file in problems.
    """

    out = Cut(text="")
    lines = text.split("\n")
    result: list[str] = []
    in_class = False
    open_statement = False
    block: str | None = None
    blank_after: str | None = None
    for no, line in enumerate(lines, 1):
        stripped = line.strip()

        # A cut feature block, the blank line after it, its mentions
        if block is not None:
            out.lines[no] = (line, {block})
            if re.match(rf"^\}}\s*{block}\s*;", stripped):
                block, blank_after = None, block
            continue
        if blank_after is not None:
            tag, blank_after = blank_after, None
            if not stripped:
                out.lines[no] = (line, {tag})
                continue
        opened = re.match(r"^feature\s+(\w{4})\s*\{", stripped)
        named = re.match(r"^feature\s+(\w{4})\s*;", stripped)
        if opened and opened[1] in tags:
            block = opened[1]
            out.lines[no] = (line, {block})
            continue
        if named and named[1] in tags:
            out.lines[no] = (line, {named[1]})
            continue

        starts = bool(CLASS_START.match(line))
        listing = in_class or starts
        if starts:
            in_class = "]" not in line.split("[", 1)[1]
        elif in_class and "]" in line:
            in_class = False

        if stripped.startswith("#"):
            hits = {m[0] for m in TOKEN.finditer(line) if m[0] in gone}
            if hits:
                out.lines[no] = (line, hits)
            else:
                result.append(line)
            continue
        code = line.split("#", 1)[0]
        found = [m for m in TOKEN.finditer(code) if m[0] in gone]
        continued, open_statement = open_statement, not listing and bool(
            code.strip()) and not code.rstrip().endswith((";", "{", "}"))
        if not found:
            result.append(line)
            continue
        if listing:
            new = _without(line, found)
            if starts and not tokens(new.split("[", 1)[1]):
                out.problems.append(f"{where}:{no}: the class is left "
                                    "empty")
                result.append(line)
            else:
                # Names, not the line: each group brings back its own
                out.names[no] = [m[0] for m in found]
                if new.strip():
                    result.append(new)
            continue
        if continued or not code.rstrip().endswith(";"):
            out.problems.append(f"{where}:{no}: a statement over several "
                                f"lines names {found[0][0]}")
        elif all(_in_brackets(code, m.start()) for m in found):
            out.problems.append(f"{where}:{no}: names {found[0][0]} in "
                                "brackets only")
        else:
            out.lines[no] = (line, {m[0] for m in found})
            continue
        result.append(line)

    out.text = "\n".join(result)
    return out


def _without(line: str, hits) -> str:
    """``line`` less the tokens of ``hits`` (matches in it), each with
    the space before it, or after it at the start of the list."""

    out = line
    for m in sorted(hits, key=lambda m: m.start(), reverse=True):
        a, b = m.start(), m.end()
        if a > 0 and out[a - 1] == " " and out[:a].strip():
            a -= 1
        elif b < len(out) and out[b] == " ":
            b += 1
        out = out[:a] + out[b:]
    return out


def _in_brackets(code: str, pos: int) -> bool:
    return code[:pos].count("[") > code[:pos].count("]")


# ---------------------------------------------------------------------------
# The way back


def restore_lines(then: str, now: str, lines: dict[int, str],
                  names: dict[int, list[str]],
                  away: set[int] = frozenset()) -> tuple[str, list[str]]:
    """Put cut lines and class members of ``then`` back into ``now``.

    ``then`` is the file at the cut's revision; ``lines`` are its whole
    lines to restore, by number; ``names`` the members to put back into
    its lines, by number. Each goes where its neighbours of ``then``
    stand in ``now``: a line after the nearest line before it that
    ``now`` still has, a name after the nearest name before it on its
    line (or before the nearest after it). A member line ``now`` lost
    comes back with the members restored. Lines of ``then`` that are
    cut, ``lines`` and the ``away`` ones (cut with groups that stay
    cut), stand nowhere: no blank or brace of ``now`` is taken for them.

    Returns:
        The new text, and what found no place, for a hand.
    """

    old, cur = then.split("\n"), now.split("\n")
    where = align(old, cur, {no - 1 for no in set(lines) | set(away)})
    left: list[str] = []

    # Names into lines that are there; lines it lost come back whole.
    edited = list(cur)
    for no, wanted in sorted(names.items()):
        if not wanted:
            continue
        i = no - 1
        if i in where:
            j = where[i]
            line, missed = insert_names(old[i], edited[j], wanted)
            edited[j] = line
            left += [f"line {no}: {n}" for n in missed]
        else:
            indent = old[i][:len(old[i]) - len(old[i].lstrip())]
            lines = {**lines, no: indent + " ".join(
                t for t in tokens(old[i]) if t in wanted)}

    # Whole lines, each after the line before it that stands.
    inserts: dict[int, list[str]] = {}
    for no in sorted(lines):
        before = [where[k] for k in range(no - 2, -1, -1) if k in where]
        at = before[0] + 1 if before else 0
        inserts.setdefault(at, []).append(lines[no])
    out: list[str] = []
    for j, line in enumerate(edited):
        out += inserts.pop(j, [])
        out.append(line)
    out += inserts.pop(len(edited), [])
    return "\n".join(out), left


def align(old: list[str], cur: list[str],
          gone: set[int] = frozenset()) -> dict[int, int]:
    """Line ``i`` of ``old`` to its line of ``cur``: the same line, or
    that line less names (a class list a cut shortened, or one that
    gained names since), the class's name telling. Lines ``gone`` (by
    index) are known not to stand: they pair with nothing."""

    index = [i for i in range(len(old)) if i not in gone]
    kept = [old[i] for i in index]
    out: dict[int, int] = {}
    sm = SequenceMatcher(None, kept, cur, autojunk=False)
    for op, i1, i2, j1, j2 in sm.get_opcodes():
        if op == "equal":
            out.update({index[i1 + k]: j1 + k for k in range(i2 - i1)})
        elif op == "replace":
            j = j1
            for i in range(i1, i2):
                for jj in range(j, j2):
                    if _same_line(kept[i], cur[jj]):
                        out[index[i]] = jj
                        j = jj + 1
                        break
    return out


def _same_line(old: str, cur: str) -> bool:
    """``cur`` is ``old`` with names taken out (or, for a class's first
    line, the same class)."""

    a, b = CLASS_START.match(old), CLASS_START.match(cur)
    if a or b:
        return bool(a and b) and a[0].split("=")[0].strip() == \
            b[0].split("=")[0].strip()
    if old[:len(old) - len(old.lstrip())] != cur[:len(cur) - len(cur.lstrip())]:
        return False
    rest = iter(tokens(old))
    have = tokens(cur)
    return bool(have) and all(t in rest for t in have)


def insert_names(old: str, cur: str, wanted: list[str]
                 ) -> tuple[str, list[str]]:
    """Put ``wanted`` names of line ``old`` back into ``cur``, each
    after the nearest name before it in ``old`` that ``cur`` has, or
    before the nearest after it. Names ``cur`` has already are
    skipped; returns the line and the names that found no place."""

    order = tokens(old)
    line, missed = cur, []
    for name in [n for n in order if n in wanted]:
        spans = {m[0]: m for m in TOKEN.finditer(line)}
        if name in spans:
            continue
        k = order.index(name)
        before = next((spans[t] for t in reversed(order[:k])
                       if t in spans), None)
        after = next((spans[t] for t in order[k + 1:] if t in spans), None)
        if before is not None:
            line = line[:before.end()] + " " + name + line[before.end():]
        elif after is not None:
            line = line[:after.start()] + name + " " + line[after.start():]
        else:
            missed.append(name)
    return line, missed


def tokens(line: str) -> list[str]:
    """The names of a line of feature code, comments aside."""

    return [m[0] for m in TOKEN.finditer(line.split("#", 1)[0])]


# ---------------------------------------------------------------------------
# Designspaces: the skip list is text, kept by hand


SKIP_KEY = "<key>public.skipExportGlyphs</key>"


def skip_lines(text: str) -> dict[int, str]:
    """The glyph names of a designspace's skip list, by line number."""

    out, inside = {}, False
    for no, line in enumerate(text.split("\n"), 1):
        if SKIP_KEY in line:
            inside = True
        elif inside and "</array>" in line:
            break
        elif inside:
            m = re.match(r"^\s*<string>(.+)</string>\s*$", line)
            if m:
                out[no] = m[1]
    return out


SKIP_LIB = "public.skipExportGlyphs"
"""A master's and a designspace's list of glyphs no font holds."""


def add_skip_list(text: str, names: list[str]) -> str:
    """A designspace's text with ``names`` added at the end of its skip
    list, as its last entry is written."""

    if not names:
        return text
    lines = text.split("\n")
    last = max(skip_lines(text))
    entry = lines[last - 1]
    indent = entry[:len(entry) - len(entry.lstrip())]
    lines[last:last] = [f"{indent}<string>{n}</string>" for n in names]
    return "\n".join(lines)


def cut_skip_list(text: str, gone: set[str]) -> str:
    """A designspace's text less the ``gone`` names of its skip list."""

    drop = {no for no, name in skip_lines(text).items() if name in gone}
    return "\n".join(line for no, line in enumerate(text.split("\n"), 1)
                     if no not in drop)


# ---------------------------------------------------------------------------
# Feature files and the styles that read them


INCLUDE = re.compile(r"include\(\s*([^)\s]+)\s*\)")


def feature_styles(sources: Path) -> dict[str, set[str]]:
    """Each feature file, as a path from the repository root, to the
    styles whose feature file is it or includes it."""

    out: dict[str, set[str]] = {}
    for style in STYLES:
        main = sources / "features" / f"Swinter-{style}.fea"
        todo = [main]
        while todo:
            path = todo.pop()
            rel = str(path.relative_to(sources.parent))
            if style in out.setdefault(rel, set()):
                continue
            out[rel].add(style)
            text = path.read_text(encoding="utf-8")
            for line in text.split("\n"):
                code = line.split("#", 1)[0]
                todo += [sources / m for m in INCLUDE.findall(code)]
    return out


def includes(lines: list[str]) -> list[str]:
    """The files the ``include()`` statements of ``lines`` name, as
    paths from the folder of the UFOs."""

    return [m for line in lines for m in INCLUDE.findall(
        line.split("#", 1)[0])]
