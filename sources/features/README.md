# OpenType feature code

All the feature code of both styles. It is hand-kept: no tool writes
or regenerates anything here (SW-32).

| File                   | Holds                                |
| ---------------------- | ------------------------------------ |
| `Swinter-Roman.fea`    | the whole feature file of the Roman  |
| `Swinter-Italic.fea`   | the same for the Italic              |
| the 15 they include    | one feature's rules each, no wrapper |
| `subs.fea`, `sups.fea` | nothing the build reads (see below)  |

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
- A file holds rules only; its block in the style's file carries the
  name (`cvParameters`, `featureNames`).
- The tags are D-15's, final since SW-113: our own switches numbered
  from 01, the standard ones with their standard meaning.

  | Tag    | Switches to          | File                       |
  | ------ | -------------------- | -------------------------- |
  | `cv01` | straight `l`         | `cv01-l-straight.fea`      |
  | `cv02` | `I` with serifs      | `cv02-i-serif.fea`         |
  | `cv03` | alternate `ß`        | `cv03-germandbls.fea`      |
  | `cv04` | footless tabular `1` | `cv04-one_tf.fea`          |
  | `cv05` | single-storey `a`    | `cv05-single-storey-a.fea` |
  | `cv07` | flat-topped `t`      | `cv07-flat-t.fea`          |
  | `cv08` | steep tail of `Q`    | `cv08-q-steep-tail.fea`    |
  | `ss03` | arrows: `->`, `<=>`  | `ss03-arrows.fea`          |
  | `ss04` | round punctuation    | the style's file           |

  `cv05` is the Roman's only: the Italic `a` is single-storey.
  `cv06` waits for the leg of `R` (D-120).
  `ss01` (circled) and `ss02` (squared) went with the circled group
  (D-104): their tags wait for it in `trimmed.toml`.

- The block order is the lookup order, Inter's: `ss03` and `calt`
  stand where Inter's `calt` stood, `ss04` after them. The `cvNN` come
  last, in tag order: no two of them read the same glyph, so their
  order changes nothing.
- `calt.fea` holds one rule: the colon between figures rises (`12:30`).
  `case` raises the other signs on request.
- `cv01-l-straight.fea` goes back from the tailed `l`, the default
  since SW-18, to the straight one (`l.1`).
- `cv05-single-storey-a.fea` turns every `a` single-storey (SW-251):
  each glyph that is `a` or built on it has its twin built on `a.1`
  (`tests/test_features.py`). The Italic `a` is single-storey already.
- `cv07-flat-t.fea` and `cv08-q-steep-tail.fea` bring back what Inter
  drew where the letters stage gave a new shape (D-120): the `t` with
  a flat top, Inter's bar and advance (`t.2`, and every glyph built on
  `t`; the Roman's `₧` by a rule in its own file, the Italic draws
  it whole), and the tail of `Q` (`Q.1`). `tests/test_letter_rules.py`
  holds a rule for each form.
- `ss04` in each style's file turns the square punctuation, the
  default since SW-19, round: one rule per glyph that carries a dot,
  comma or quote, to its `.round` twin (`tests/test_features.py`).
  The `cv01`, `cv02`, `cv05` and `cv07` rules name the `.round` forms
  too, so the switches combine.
- `aalt` names the features whose alternates it offers, in order; the
  build puts every glyph's list into one alternate substitution
  (`swinter.build.join_aalt`, SW-190), and `tests/test_aalt.py` shapes
  every glyph at every number. A feature a glyph palette should offer
  joins the list by hand.
- `tests/test_features.py` pins the tags and their names,
  `tests/test_contexts.py` what `calt`, `ss03` and `case` do, and
  `tests/test_switches.py` what each switch does to each character
  and which features `aalt` names; a change on purpose rewrites the
  snapshot with `--write-switches`. No feature names the 18 compact
  `f` and `t` glyphs: the masters keep them,
  `public.skipExportGlyphs` keeps them out of the fonts (SW-152).
- Not here: `kern`, `mark` and `mkmk`. `fontc` writes them from each
  master's `kerning.plist`, `groups.plist` and anchors.

## `# automatic`

In Inter's Glyphs sources the app rebuilt these blocks from glyph
names at every export: the classes `@Uppercase`, `@Lowercase` and
`@All`, and 12 features (`aalt locl sinf numr dnom case subs sups tnum
ordn ss07 ss08`; SW-19 made the last two `ss03`, SW-113 `ss04`; SW-113
wrote `aalt` anew). The conversion wrote their code out once.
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
