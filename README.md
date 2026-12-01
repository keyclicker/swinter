# Swinter

Swinter is [Inter](https://github.com/rsms/inter) with a Swiss accent:
a bit more like the classic Swiss fonts, plus the maintainer's own
preferences. It starts as an exact copy of Inter and diverges on
purpose, one reviewed change at a time. Built with FOSS tools only, on
Linux first, mostly by agents.

## State

Work in progress, nothing to install yet. The sources are ported from
Inter's Glyphs files to UFO + designspace and build with `fontc`; the
fonts match Inter at `353b61b9f` and are still named `Inter Variable`.
Static fonts, renaming and every design change are still ahead: see
the [plan](.agents/general-plan.md) and the [issues](.agents/issues.md).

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

To see what a change does to the fonts, compare against a build of the
old state (a folder with its Roman and Italic):

```sh
uv run swinter diff build/fonts/var/InterVariable.ttf OLD/InterVariable.ttf
uv run swinter diff build/fonts/var/InterVariable-Italic.ttf \
  OLD/InterVariable-Italic.ttf
uv run swinter proof --before OLD   # build/proof/index.html
```

`swinter diff` compares by behaviour (shaping, kerning, marks,
outlines, tables), exactly: a point moved by one unit is a difference.
`--other-compiler` is only for Inter's own build. `swinter proof`
writes a page to judge the change by eye. Until the first release CI
runs only when started by hand, so run them yourself.

To look at the design itself, as pictures and as numbers:

```sh
uv run swinter render R a -m all    # glyphs from the sources: points,
                                    # metrics, every master
uv run swinter render R --ref FONT  # over a reference font's glyph
uv run swinter shape "зʼїзд" --at wght=700   # text in the built font
```

Both write a PNG and a JSON into `build/`; `--help` has the rest.

## Credits and licence

Swinter is a derivative of [Inter](https://rsms.me/inter/) by Rasmus
Andersson and the Inter Project Authors. Fonts and tools are licensed
under the [SIL Open Font License 1.1](LICENSE.txt), as Inter is.
