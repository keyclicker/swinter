"""SW-19, for the record: square punctuation by default, round as `ss03`.

    uv run scripts/square_punctuation.py

Run once, on the sources of `83ff13fe`; it refuses sources that have
no `ss07`. It drives the kept tools, in both styles, and writes the
feature code they leave to be written by hand:

1. Old `ss03` comes back from `94749118` (`restore_glyphs.py`), through
   SW-18's renames: the spurred `Ģ` and both `ļ` take the names of
   today's letters; the plain `Ģ`, whose letter SW-18 made the
   alternate, stays out. A temporary `ss03` block names its rules.
2. Its round commas and quotes become the defaults, Inter's wedges go
   (`complete_twins.py ss03` first: the round twins old `ss03` missed,
   `Ḑ ḑ Ț`, the koronis, Greek `;`, tabular `, ;`; then
   `promote_alternates.py ss03 --orphans --own-groups`), and the
   block goes.
3. The square forms Inter's `ss07` and `ss08` miss are drawn by rule
   (`complete_twins.py ss07 ss08`, D-43), then promoted
   (`promote_alternates.py ss07 ss08 --kept-suffix round`): the round
   drawings stay as `X.round`.
4. Feature code: `ss03` takes the place of `ss07` and `ss08`, one rule
   per round drawing; `aalt` lists it; a class that named an alternate
   names its round drawing, and one that holds a glyph holds its round
   drawing too; `cv05`, `cv08` and `cv11` act on the round drawings as
   on the square ones, their rules on `.ss07` glyphs gone.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import ufoLib2

STYLES = {"Roman": "Regular", "Italic": "Italic"}
SOURCES = Path("sources")
FEATURES = SOURCES / "features"
OLD = "94749118"
"""The last revision with old `ss03`."""

SINCE = ["G.1=G", "l=l.1", "l.ss02=l"]
"""SW-18's renames since `OLD`: the glyphs that stay, by their new names."""

RENAMED = {"Gcommaaccent.1.ss03": "Gcommaaccent.ss03",
           "lcommaaccent.ss03": "lcommaaccent.1.ss03",
           "lcommaaccent.ss02.ss03": "lcommaaccent.ss03"}
"""Old `ss03` glyphs whose letter SW-18 renamed, to their new names."""

LEFT_OUT = {"Gcommaaccent.ss03"}
"""Old `ss03` glyphs whose letter SW-18 made an alternate."""

OPTIONS = ("cv05-l-straight.fea", "cv08-i-serif.fea",
           "cv11-single-storey-a.fea")
"""The switches whose rules the round drawings take too."""

SS03 = re.compile(r"^feature ss03 \{\n.*?\} ss03;\n\n", re.S | re.M)
SQUARE = re.compile(r"feature ss07 \{\n.*?\} ss07;\n\nfeature ss08 \{\n"
                    r".*?\} ss08;\n", re.S)
RULE = re.compile(r"sub (\S+) by (\S+);$")


def run(*args: str) -> str:
    """Run a kept script of `scripts/`; its output."""

    done = subprocess.run([sys.executable, *args], capture_output=True,
                          text=True)
    if done.returncode:
        sys.exit(f"{' '.join(args)}:\n{done.stderr}")
    return done.stdout


def old_ss03(style: str) -> list[str]:
    """Old `ss03`'s glyphs, by the names they come back under."""

    code = subprocess.run(["git", "show", f"{OLD}:{FEATURES}/Swinter-"
                           f"{style}.fea"], check=True, capture_output=True,
                          text=True).stdout
    block = re.search(r"^feature ss03 \{(.*?)^\} ss03;", code, re.S | re.M)
    names = re.findall(r"^\s*sub \S+ by (\S+);", block[1], re.M)
    return [n for n in names if n not in LEFT_OUT]


def restore(style: str) -> None:
    """Step 1: old `ss03` back, its rules in a temporary block."""

    names = old_ss03(style)
    run("scripts/restore_glyphs.py", style, OLD, *names,
        "--rename", *(f"{a}={b}" for a, b in RENAMED.items()),
        "--since", *SINCE)
    path = FEATURES / f"Swinter-{style}.fea"
    rules = "".join(f"sub {n[:-5]} by {n};\n"
                    for n in (RENAMED.get(n, n) for n in names))
    code = path.read_text()
    path.write_text(code.replace("feature ss07 {\n", "feature ss03 {\n"
                                 + rules + "} ss03;\n\nfeature ss07 {\n", 1))


def round_default(style: str) -> None:
    """Step 2: the round commas and quotes the defaults, the block gone."""

    run("scripts/complete_twins.py", style, "ss03")
    run("scripts/promote_alternates.py", style, "ss03", "--orphans",
        "--own-groups")
    path = FEATURES / f"Swinter-{style}.fea"
    code, n = SS03.subn("", path.read_text(), count=1)
    assert n == 1, f"no ss03 block in {path}"
    path.write_text(code)


def square_default(style: str) -> dict[str, str]:
    """Step 3: the square forms drawn and promoted; each alternate to
    the default that took its drawing."""

    run("scripts/complete_twins.py", style, "ss07", "ss08", "--free", "Ldot",
        "--like", "dotmacron.lc=dieresismacroncomb.lc",
        "--turned", "exclamdown=exclam")
    out = run("scripts/promote_alternates.py", style, "ss07", "ss08",
              "--keep", "ss07", "--keep", "ss08", "--kept-suffix", "round",
              "--orphans", "--own-groups")
    return {m[2]: m[1] for m in re.finditer(r"^(\S+) takes (\S+) ", out,
                                             re.M)}


def write_features(style: str, took: dict[str, str]) -> None:
    """Step 4 for one style's feature file (see the module)."""

    font = ufoLib2.Font.open(SOURCES / f"Swinter-{STYLES[style]}.ufo")
    skip = set(font.lib.get("public.skipExportGlyphs", []))
    rounds = [n for n in font.lib["public.glyphOrder"]
              if n.endswith(".round") and n[:-6] not in skip]
    path = FEATURES / f"Swinter-{style}.fea"
    code = path.read_text()
    assert "feature ss07;\nfeature ss08;\n" in code, f"no aalt in {path}"
    code = code.replace("feature ss07;\nfeature ss08;\n", "feature ss03;\n")
    block = ("feature ss03 {\nfeatureNames {\n  name \"Round punctuation\";"
             "\n};\n" + "".join(f"sub {r[:-6]} by {r};\n" for r in rounds)
             + "\n} ss03;\n")
    code, n = SQUARE.subn(lambda _: block, code)
    assert n == 1, f"no ss07 and ss08 in {path}"

    def members(m: re.Match) -> str:
        out: list[str] = []
        for name in m[2].split():
            name = took[name] + ".round" if name in took else name
            if name not in out:
                out.append(name)
        for name in list(out):
            twin = name + ".round"
            if twin in font and twin not in out and name not in skip:
                out.insert(out.index(name) + 1, twin)
        return f"{m[1]}[ {' '.join(out)} ];"

    code = re.sub(r"^(@\w+ = )\[(.*?)\];", members, code, flags=re.M | re.S)
    path.write_text(code)


def write_options(names: set[str]) -> None:
    """Step 4 for the shared switches (see the module)."""

    for fea in OPTIONS:
        path = FEATURES / fea
        out = []
        for line in path.read_text().splitlines():
            m = RULE.match(line)
            if m and m[1].endswith(".ss07"):
                continue
            out.append(line)
            if m and m[1] + ".round" in names and m[2] + ".round" in names:
                out.append(f"sub {m[1]}.round by {m[2]}.round;")
        path.write_text("\n".join(out) + "\n")


def main() -> None:
    for style in STYLES:
        if "feature ss07 {" not in (FEATURES / f"Swinter-{style}.fea"
                                    ).read_text():
            sys.exit(f"Swinter-{style}.fea has no ss07: run it on 83ff13fe")
    names: set[str] = set()
    for style, master in STYLES.items():
        restore(style)
        round_default(style)
        write_features(style, square_default(style))
        names |= set(ufoLib2.Font.open(SOURCES / f"Swinter-{master}.ufo"
                                       ).keys())
    write_options(names)


if __name__ == "__main__":
    main()
