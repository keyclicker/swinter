# OpenType feature code

All the feature code of both styles. It is hand-kept: no tool writes
or regenerates anything here (SW-32).

| File                          | Holds                                    |
| ----------------------------- | ---------------------------------------- |
| `Swinter-Roman.fea`           | the whole feature file of the Roman      |
| `Swinter-Italic.fea`          | the same for the Italic                  |
| the 12 they include           | one feature's rules each, no wrapper     |
| `subs.fea`, `sups.fea`        | nothing the build reads (see below)      |

## How it is wired

- Every master's `features.fea` is one line,
  `include(features/Swinter-Roman.fea);` (`Swinter-Italic.fea` in the
  Italic masters). `tests/test_sources.py` keeps the six of a style
  equal.
- `include()` paths count from `sources/`, the folder that holds the
  UFOs, also inside this folder: `include(features/calt.fea);`.
- A style's file holds the glyph classes, the `languagesystem` lines
  and every feature block, in the order the font applies them. A block
  either includes a file from here or holds its rules itself.
- A `cvNN` file holds rules only; its block in the style's file
  carries the name (`cvParameters`).
- Both styles have the same features, but `cv11`: the Roman only.
  `cv05-l-straight.fea` goes back from the tailed `l`, the default
  since SW-18, to the straight one (`l.1`); `cv01`, `cv10` and `cv16`
  went when their alternates became the default glyphs.
- `cv11-single-storey-a.fea` turns every `a` single-storey (SW-251):
  each glyph that is `a` or built on it has its twin built on `a.1`
  (`tests/test_features.py`). The Italic `a` is single-storey already.
- `ss03` in each style's file turns the square punctuation, the
  default since SW-19, round: one rule per glyph that carries a dot,
  comma or quote, to its `.round` twin (`tests/test_features.py`).
  The `cv05`, `cv08` and `cv11` rules name the `.round` forms too, so
  the switches combine.
- The set is D-15's after Stage 1c (SW-150, SW-18, SW-19) and SW-251;
  SW-113 still renames some. `tests/test_features.py`
  pins the set, `tests/test_switches.py` what each switch does to
  each character and which features `aalt` names; a change on
  purpose rewrites the snapshot with `--write-switches`. No feature
  names the 18 compact `f` and `t` glyphs: the masters keep them,
  `public.skipExportGlyphs` keeps them out of the fonts (SW-152).
- Not here: `kern`, `mark` and `mkmk`. `fontc` writes them from each
  master's `kerning.plist`, `groups.plist` and anchors.

## `# automatic`

In Inter's Glyphs sources the app rebuilt these blocks from glyph
names at every export: the classes `@Uppercase`, `@Lowercase` and
`@All`, and 12 features (`aalt locl sinf numr dnom case subs sups tnum
ordn ss07 ss08`; SW-19 made the last two `ss03`). The conversion
wrote their code out once.
The marker now only says where the code came from: nothing rebuilds
it. A new glyph (`X.tf`, `X.case`, `X.ss07`, a new capital) joins a
feature or a class only when someone adds it by hand, and nothing
fails if they forget (SW-32).

## Dead or odd, kept as Inter had it

- `subs.fea` and `sups.fea` are included by neither style's file. The
  `subs` and `sups` features are `# automatic` code there, with other
  rules (`sub eight by eight.subs;`, where `subs.fea` has
  `sub [eight eight.tf] by eight.subs;`).
- `languagesystem` names `DFLT` and `latn` only, so `mark` and `mkmk`
  do not reach Cyrillic and Greek (SW-33).
