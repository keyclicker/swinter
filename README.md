# Swinter

Swinter is [Inter](https://github.com/rsms/inter) with a Swiss accent:
a bit more like the classic Swiss fonts, plus the maintainer's own
preferences. It starts as an exact copy of Inter and diverges on
purpose, one reviewed change at a time. Built with FOSS tools only, on
Linux first, mostly by agents.

## State

Work in progress, nothing to install yet. The sources are ported from
Inter's Glyphs files to UFO + designspace and build with `fontc`; the
fonts are named Swinter, version 0.2: Inter's design at `353b61b9f`
with the first changes of Stage 1. Hinted static fonts and most design
changes are still ahead: see the [plan](.agents/general-plan.md) and
the [issues](.agents/issues.md).

## Build and check

Needs [uv](https://docs.astral.sh/uv/) and
[Git LFS](https://git-lfs.com/) (`git lfs install`, once, before you
clone); Linux, macOS or Windows.

```sh
uv sync                     # once
uv run swinter build        # build/fonts/var/*.ttf, *.woff2
uv run pytest
uv run ruff check
```

To see what a change does to the fonts, build both states with
`--static` and compare the whole build, variable and static (OLD is
the old state's `build/fonts`; both diffs 23 s on 24 threads):

```sh
uv run swinter build --static
uv run swinter diff build/fonts/var OLD/var --json build/diff
uv run swinter diff build/fonts/static OLD/static --json build/diff/static
uv run swinter proof --before OLD/var   # build/proof/index.html
```

`swinter diff` compares by behaviour (shaping, kerning, marks,
outlines, hinting, tables), exactly: a point moved by one unit is a
difference. `--other-compiler` is only for Inter's own build (with
`--rename Inter=Swinter`, as its files are named `Inter*`); a report
made with it says so, and `swinter proof` refuses it.
`swinter proof` writes a page to judge the change by eye: it draws
the variable fonts and counts the static reports, which it requires.
Until the first release CI runs only when started by hand, so run
them yourself.

To look at the design itself, as pictures and as numbers:

```sh
uv run swinter render R a -m all    # glyphs from the sources: points,
                                    # metrics, every master
uv run swinter render R --ref FONT  # over a reference font's glyph
uv run swinter shape "зʼїзд" --at wght=700   # text in the built font
```

Both write a PNG and a JSON into `build/`; `--help` has the rest.

To judge it against other fonts by eye, `uv run swinter compare --ref
FONT` writes a page, `build/compare/index.html`: each reference over
ours, glyph by glyph, in text, in kerning pairs and across the weights.

## Credits and licence

Swinter is a derivative of [Inter](https://rsms.me/inter/) by Rasmus
Andersson and the Inter Project Authors, made by the Swinter Project
Authors; its designers are Rasmus Andersson and Nick Levitsky. Fonts
and tools are licensed under the
[SIL Open Font License 1.1](LICENSE.txt), as Inter is.
