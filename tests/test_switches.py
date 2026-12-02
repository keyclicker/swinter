"""What every switch does to a single character, pinned per style.

A switch is a `GSUB` feature that text gets only when asked: `cv05`,
`ss07`, `tnum`, `aalt` by number, `locl` by language. For each, on the
built font, every character outside the private-use areas is shaped
alone with the switch and without it; where the glyphs differ, the
line ``tag[=value] [lang] U+XXXX: glyphs`` goes into a snapshot,
`switches/Swinter-<Style>.txt`, with the features `aalt` names on top.
`aalt` goes through every number its longest list has, and one past
the end. Two switches together get a line ``a+b U+XXXX: glyphs`` where
they give what neither gives alone (`cv05` and `ss07` on `ŀ`).

Single characters only: a rule with context (`frac`, `calt`) shows
only where one character is context enough. A change to a switch on
purpose (SW-18, SW-19, SW-113) rewrites the snapshot in one place:

    uv run pytest tests/test_switches.py --write-switches

which fails once, listing what changed: review it with
`git diff tests/switches/`, then run the tests again.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pytest
import uharfbuzz as hb
from fontTools.ttLib import TTFont

from swinter.diff.alternates import substitution_features
from swinter.diff.font import Font
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
SNAPSHOTS = Path(__file__).parent / "switches"

DEFAULT_ON = frozenset({"ccmp", "locl", "calt", "liga", "clig", "rlig",
                        "rclt"})
"""`GSUB` features HarfBuzz applies to all text: not switches. `locl`
is pinned per language instead."""

def aalt_names(fea: Path) -> list[str]:
    """The features the `aalt` block of a style's feature file names."""

    block = re.search(r"^feature aalt \{(.*?)^\} aalt;",
                      fea.read_text(encoding="utf-8"), re.M | re.S)
    return re.findall(r"^feature (\w+);", block.group(1), re.M)


def _languages(tt: TTFont) -> list[str]:
    """OpenType language tags whose `locl` the font has."""

    tags = set()
    for script in tt["GSUB"].table.ScriptList.ScriptRecord:
        for lang in script.Script.LangSysRecord:
            records = tt["GSUB"].table.FeatureList.FeatureRecord
            if any(records[i].FeatureTag == "locl"
                   for i in lang.LangSys.FeatureIndex):
                tags.add(lang.LangSysTag.strip())
    return sorted(tags)


def switch_lines(path: Path, style: str) -> list[str]:
    """The snapshot of one built font: see the module."""

    font = Font(path)
    names = font.glyph_order
    chars = sorted(cp for cp in font.cmap
                   if unicodedata.category(chr(cp)) != "Co")
    gsub = font.tt["GSUB"].table
    tags = sorted({rec.FeatureTag for rec in gsub.FeatureList.FeatureRecord}
                  - DEFAULT_ON)

    settings: list[tuple[str, dict[str, int], str | None]] = []
    for tag in tags:
        values = range(1, _longest(font.tt, tag) + 2) if tag == "aalt" \
            else (1,)
        settings += [(f"{tag}={v}" if tag == "aalt" else tag, {tag: v},
                      None) for v in values]
    settings += [(f"locl {lang}", {}, hb.ot_tag_to_language(lang.ljust(4)))
                 for lang in _languages(font.tt)]

    def glyphs(cp: int, features: dict[str, int], lang: str | None):
        return [names[g] for g in font.shape([cp], features, None,
                                             lang).gids]

    fea = ROOT / "sources" / "features" / f"Swinter-{style.title()}.fea"
    lines = [f"aalt names: {' '.join(aalt_names(fea))}"]
    plain = {cp: glyphs(cp, {}, None) for cp in chars}
    alone: dict[str, dict[int, list[str]]] = {}
    for label, features, lang in settings:
        for cp in chars:
            out = glyphs(cp, features, lang)
            if out != plain[cp]:
                alone.setdefault(label, {})[cp] = out
                lines.append(f"{label} U+{cp:04X}: {' '.join(out)}")

    # Two switches: what neither gives alone.
    pairs = [t for t in tags if t != "aalt"]
    for i, a in enumerate(pairs):
        for b in pairs[i + 1:]:
            one, other = alone.get(a, {}), alone.get(b, {})
            for cp in sorted(one.keys() | other.keys()):
                out = glyphs(cp, {a: 1, b: 1}, None)
                if out not in (one.get(cp, plain[cp]),
                               other.get(cp, plain[cp])):
                    lines.append(f"{a}+{b} U+{cp:04X}: {' '.join(out)}")
    return lines


def _longest(tt: TTFont, tag: str) -> int:
    """The longest list of alternates a glyph has in feature ``tag``."""

    lists = substitution_features(tt).get(tag, [])
    return max((len(outs) for _, entries in lists
                for _, outs in entries.values()), default=0)


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_switches_do_what_the_snapshot_says(style, request):
    lines = switch_lines(request.getfixturevalue(style), style)
    snapshot = SNAPSHOTS / f"Swinter-{style.title()}.txt"
    pinned = snapshot.read_text(encoding="utf-8").splitlines() \
        if snapshot.is_file() else []
    if lines == pinned:
        return

    gone = sorted(set(pinned) - set(lines))
    new = sorted(set(lines) - set(pinned))
    changes = "\n".join([f"- {line}" for line in gone[:20]]
                        + [f"+ {line}" for line in new[:20]])
    if request.config.getoption("--write-switches"):
        snapshot.parent.mkdir(exist_ok=True)
        snapshot.write_text("\n".join(lines) + "\n", encoding="utf-8")
        pytest.fail(f"rewrote {snapshot.name}: {len(gone)} lines gone, "
                    f"{len(new)} new. Review every one with `git diff "
                    f"tests/switches/`, then run the tests again.\n"
                    f"{changes}", pytrace=False)
    pytest.fail(f"{snapshot.name}: {len(gone)} lines gone, {len(new)} new "
                "(order aside); on purpose: --write-switches.\n"
                f"{changes}", pytrace=False)


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_aalt_offers_what_its_features_offer(style, request):
    """Per glyph, `aalt` is the features it names, joined in order: an
    entry leaves a list only with its feature or its glyph. How HarfBuzz
    walks the lists across lookups is another matter: SW-190."""

    from swinter.diff.alternates import feature_outputs

    font = TTFont(request.getfixturevalue(style))
    fea = ROOT / "sources" / "features" / f"Swinter-{style.title()}.fea"

    expected: dict[str, list[str]] = {}
    for tag in aalt_names(fea):
        for glyph, outputs in feature_outputs(font, tag).items():
            have = expected.setdefault(glyph, [])
            have += [x for x in outputs if x != glyph and x not in have]
    assert feature_outputs(font, "aalt") == expected
