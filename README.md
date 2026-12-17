<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"
            srcset="docs/images/logo-dark.svg">
    <img src="docs/images/logo.svg" alt="swinter" width="273">
  </picture>
</p>

<p align="center">
  Inter with a Swiss accent.
</p>

<p align="center">
  <a href="#build">
    <img src="docs/images/badge-fontc.svg" alt="fontc"></a>
  <a href="#inspect-the-design">
    <img src="docs/images/badge-ufo.svg" alt="UFO"></a>
  <a href="#credits-and-license">
    <img src="docs/images/badge-license.svg" alt="OFL-1.1"></a>
</p>

<p align="center">
  <a href="#build">Build</a> ·
  <a href="#inspect-the-design">Inspect</a> ·
  <a href="#check-the-build">Check</a> ·
  <a href="#credits-and-license">Credits</a>
</p>

Swinter is a fork of [Inter](https://rsms.me/inter/) that borrows details
from classic Swiss typefaces. Start with the small things. Look at the
dot on the **i**, the full stop and the spacing around quotation marks.

The family is a work in progress, based on Inter at `353b61b9f`.
You can build variable and static fonts on Linux, macOS or Windows
before the first release. See the [plan](.agents/general-plan.md)
and [open issues](.agents/issues.md) for what comes next.

![Zürich in four weights of Swinter](docs/images/preview.png)

<p align="center">
  <em>Look at the dots over the ü and i as the strokes get heavier.</em>
</p>

## Build

Install [uv](https://docs.astral.sh/uv/) and [Git LFS](https://git-lfs.com/).
Enable Git LFS before cloning so Git downloads the font sources.

```sh
git lfs install
git clone https://github.com/keyclicker/swinter.git
cd swinter
uv sync
uv run swinter build
```

The build uses `fontc` to compile the Roman and Italic families. Find
the variable TTF and WOFF2 files in `build/fonts/var/`. To build the
static fonts too, run `uv run swinter build --static`.

## Inspect the design

Swinter stores the outlines in UFO files and describes how they vary in
designspace files. Inspect the **i** and the full stop across the source
masters, then shape a word in the compiled font.

```sh
uv run swinter render i period -m all
uv run swinter shape "Zürich" --at wght=700
```

Look in `build/` for the PNGs and their JSON reports. In an OpenType
editor, switch on stylistic set `ss04` to compare round punctuation
with Swinter's default square marks.

## Check the build

CI runs on demand. Run the tests and lint the built fonts locally.
The first run of `swinter lint` downloads the pinned fontspector binary.

```sh
uv run pytest
uv run ruff check
uv run swinter lint
```

To compare with another typeface, pass a font file to
`uv run swinter compare --ref` and open `build/compare/index.html`.

### Compare two builds

Build both revisions with `--static`. Set `OLD` to the absolute path of
the earlier checkout's `build/fonts` directory. In the newer checkout,
run both diffs before generating the proof.

```sh
uv run swinter build --static
uv run swinter diff build/fonts/var "$OLD/var" --json build/diff
uv run swinter diff build/fonts/static "$OLD/static" --json build/diff/static
uv run swinter proof --before "$OLD/var"
```

Open `build/proof/index.html` to inspect the variable fonts and the
static reports. The diff checks outlines, hinting, kerning, marks,
shaping and tables. Even a point moving one unit counts. The proof
requires exact comparisons. For Inter's own build, use
`--other-compiler --rename Inter=Swinter` with `swinter diff` alone.

## Credits and license

Swinter is a derivative of [Inter](https://rsms.me/inter/) by Rasmus
Andersson and the Inter Project Authors, made by the Swinter Project
Authors; its designers are Rasmus Andersson and Nick Levitsky. Fonts
and tools are licensed under the
[SIL Open Font License 1.1](LICENSE.txt), as Inter is.
