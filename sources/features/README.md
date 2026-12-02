# OpenType feature code

All the feature code of both styles. It is hand-kept: no tool writes
or regenerates anything here (SW-32).

| File                          | Holds                                    |
| ----------------------------- | ---------------------------------------- |
| `Swinter-Roman.fea`           | the whole feature file of the Roman      |
| `Swinter-Italic.fea`          | the same for the Italic                  |
| the 26 they include           | one feature's rules each, no wrapper     |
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
- A rule set in a file of its own can serve several features:
  `cv01-one.fea` is in `cv01` and in `salt`, `cv02-four.fea` also in
  `ss01`. That is why those files carry no `cvParameters`: a feature's
  name is in the style's file.
- Roman only: `cv11` and `cv16`, with their two files. The Italic `a`
  is single-storey already.
- Not here: `kern`, `mark` and `mkmk`. `fontc` writes them from each
  master's `kerning.plist`, `groups.plist` and anchors.

## `# automatic`

In Inter's Glyphs sources the app rebuilt these blocks from glyph
names at every export: the classes `@Uppercase`, `@Lowercase` and
`@All`, and 14 features (`aalt locl sinf numr dnom case subs sups pnum
tnum ordn ss03 ss07 ss08`). The conversion wrote their code out once.
The marker now only says where the code came from: nothing rebuilds
it. A new glyph (`X.tf`, `X.case`, `X.ss07`, a new capital) joins a
feature or a class only when someone adds it by hand, and nothing
fails if they forget (SW-32).

## Dead or odd, kept as Inter had it

- `subs.fea` and `sups.fea` are included by neither style's file. The
  `subs` and `sups` features are `# automatic` code there, with other
  rules (`sub eight by eight.subs;`, where `subs.fea` has
  `sub [eight eight.tf] by eight.subs;`).
- The lookup `sub_tt2` ("used by ss05") is used by no feature;
  `accepted-base-differences.toml` accepts it in `swinter diff`.
- `languagesystem` names `DFLT` and `latn` only, so `mark` and `mkmk`
  do not reach Cyrillic and Greek (SW-33).
- Inter reused two tags: `cv06` and `ss03` once switched `r` to `r.1`,
  an `r` with a curved tail. That glyph is gone; `cv06` is "Simplified
  u" and `ss03` "Round quotes & commas". CSS written for an old Inter
  gets these.
