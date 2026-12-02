# Stage 0 record

The full entries of the issues finished up to 2026-12-01, from `completed.md`.
A record: frozen, never appended to or edited.
From now on an issue's details live in its PR and its commit.

## SW-72 What the exact diff still missed (review of #16)

Done 2026-12-01, #18. Each case from the review, a mutated copy of
the built fonts, 0 differences before:

- Hinting and flags: `gasp` added, a glyph program on `o`,
  `OVERLAP_SIMPLE` on `a`. Now `hinting:gasp`, `hinting:instructions`,
  `glyf:overlap_simple`: glyph programs, `fpgm`, `prep`, `cvt `,
  `cvar`, `gasp` and the `maxp` limits, the rendering flags of `glyf`
  per glyph and component; any table `tables.TABLES` does not know,
  byte for byte. Against Inter's hinted Regular: 11 `hinting`
  differences. `Adieresis` component 1 losing ROUND_XY_TO_GRID: 1.
- Locations: a `gvar` region on `a` peaking at `wght` 0.27, or at
  `opsz` 0.5: 41 glyphs each now. The grid holds the start, peak and
  end of every region (`gvar`, `cvar`, `HVAR`, `VVAR`, `MVAR`, `GDEF`)
  and every `FeatureVariations` bound with the F2Dot14 step outside
  it, as HarfBuzz lands on them. A swap for `wght` 0.2-0.5 against
  the same in 0.2-0.3 and 0.35-0.5: 1,554 differences, only coverage
  before. Inter: still 18 locations.
- Not read, reported as a `locations` difference instead of passing:
  `avar` version 2 and condition formats other than 1. Tested on a
  font changed in memory only; `fontc` writes neither.
- `cmap` format 14: targets compared, not only presence.
- Mode: a report says "exact" or its tolerances (summary, JSON
  `exact`, proof page). `swinter proof` and CI's summary refuse a
  report whose tolerances are not 0, read from the tolerances, not
  the `exact` field: kerning -1 is 147 differences exact, 2 with
  `--other-compiler`.
- Static fonts on the page: `swinter proof` needs a report for every
  static font of both sides (by hash) or `--variable-only`, and states
  their open counts. #10 run as the README says: "Static fonts: 207
  unexplained in 18 fonts".
- One build per side: `swinter build` empties `build/fonts` first
  (`paths.fonts_dir`), and `swinter proof` refuses a side whose fonts
  carry two build stamps (name id 5). #10's new variable fonts beside
  its base's static fonts: "0 open" before, refused now. Two builds of
  one dirty checkout share a stamp; the empty tree covers those.
- A static font on one side only: a report of its own from the folder
  diff (`font:only-in-font` or `-reference`), named on the page as
  added or dropped.
- One skia fallback (`swinter.skia.robust`) for overlaps and diff.
- Tests: a 0.25-unit move fails if points or deltas are rounded; the
  real-font static mutations run exact.

Time: variable fonts 7.2 to 7.9 s, 36 statics 14.1 to 14.2 s; Inter's
statics `--other-compiler` 35.8 s and 523 accepted, as before.
`pytest` 35 s. Not changed: the corpus is still built per font
(SW-38).

## SW-71 CI's base diff covers the variable fonts only

Done 2026-12-01, #18. Found in SW-52. The `Proof` job builds
`--static` on both sides and diffs both folders, `var` and `static`
(reports in `build/diff/` and `build/diff/static/`); README and
`AGENTS.md` say the same. Cost on 24 threads: 7 s more build per side
and 14 s more diff (260 CPU s).

## SW-13 Fontra for hand edits

Done 2026-12-01, #17. Measured on Roman and Italic through Fontra's
server protocol (`editFinal`) and a headless browser.

- Setup: Fontra 2026.10.2, from its git tag (PyPI stops at 0.5.2,
  Fontra Pak is desktop-only), `uv tool install` with its
  `requirements.txt` as constraints, built with Node 26. A user
  service on the build machine, serving a sandbox checkout only
  (branch `agents/hand-edits`, never pushed, kept at `origin/master`):
  the maintainer's debug view, and his manual edits for an agent to
  stage. How they are used: `AGENTS.md`.
- Opening changes no file. A glyph edit rewrites every layer of the
  glyph, byte-identical but the edited lines and a `<unicode>` added
  to its `public.background` glif (0 of 2,072 have one in the
  sources): `scripts/clear_background_unicodes.py` undoes it (SW-64).
  Kept: notes, guidelines, `public.markColor`, anchors, point names,
  `contents.plist`, `layercontents.plist`, the designspace.
- A kerning value edit changes 1 line; `groups.plist` and
  `kerning.plist` are otherwise rewritten byte-identical.
- Point edits in `R` and `asterisk.case`: `test_sources.py` 30 of 30,
  build OK, `swinter diff` shows the 2 glyphs and their 21 composites
  only.
- Multi-source editing (the pencil column of the Glyph sources panel)
  applies one edit to all 6 masters of a style.
- An incompatible edit (a point deleted in one master) is saved
  silently, flagged by an icon in the sources panel only;
  `test_sources.py` and `fontc` fail on it.
- Font Info edits copy the default master's `openTypeOS2WeightClass`
  and `openTypeOS2Panose` into every master (Black 900 to 400). No
  test saw it; `test_masters_declare_their_own_weight` does now.
- Source edits (one source's x-height) rewrite 6 `fontinfo.plist`,
  add `xyz.fontra.lineMetricsHorizontalLayout.zones` to every
  `lib.plist` (caught by `test_lib_holds_shared_keys_only` now) and
  drop the designspace's `copy` elements (caught by
  `test_static_designspace_shares_axes_masters_and_lib`).
- Features: Fontra inlines the `include` and writes the same code into
  every UFO (it warns so).
- A whole-UFO rewrite from outside (`ufoLib2` `save(overwrite=True)`)
  while Fontra runs leaves it with stale glyphs: stop it first.
- Not measured: SW-63.

## SW-52 `swinter diff` does not see outline changes under 2 units

Done 2026-12-01, #16.

- Exact by default: outline points (contour order and start aside),
  positions, and static outlines too. The raster shape check runs only
  with a shape tolerance; `--other-compiler` (1, 1 and 4 units) is
  for Inter's own build. A PR's list is the default diff.
- The ink of an outline difference is skia's XOR area, exact (was a
  raster at 4 units per pixel).
- Variable fonts had the blind spot too: the default point and
  position tolerance was 1 unit. One point of `H` moved by 1 unit in
  the Black master: 0 differences before, 40 glyphs after (`H` and
  its composites, 0.18 to 1.0 units).
- #10 (static builds of `f3491fbc` and `381a040c`): 207 glyphs in 18
  fonts, 52 own outlines and 155 composites; a decomposed point
  comparison with fontTools finds the same. 187 change the filled
  shape, 20 only points or contours (XOR 0, also on a 1/32-unit
  raster). Largest move 3.0 units (`uni1DE7`, Black Italic). Before:
  65 in 11 fonts at zero tolerance. #10's list said 198 in 21: its
  table has 18 fonts and misses 9 composites of `s.sups`.
- Two builds of one commit: no difference. Inter's statics with
  `--other-compiler`: 36 of 36 pass, 523 accepted, as before; exact,
  96,760 open differences.
- Folder diff of 36 statics: 14.8 s, as before; against Inter's 35.8
  s, as before. `pytest` 35.3 to 35.7 s.
- Still blind after #16, closed in #18 (SW-72): hinting, `glyf` flags,
  variations between the sampled locations, variation sequence
  targets, tolerant reports taken for lists, the static fonts in CI.

## SW-44 Overlap removal leaves slivers and overlaps in static fonts

Done 2026-11-30, #10.

fontTools' `removeOverlaps` merges in floating point (skia-pathops),
then rounds the result to the grid. Three causes, measured on the 36
static fonts:

- Twists: the variable fonts' outlines cross themselves in 6 glyph
  families (SW-50), loops of 0.001 to 1.06 unit² that wind
  backwards. skia kept each as a contour; rounded, a petal of up to
  2 units: the 57 `contour_count` findings.
- Abutting contours: edges that touch in floats overlap once rounded,
  up to 74 unit² along a 150-unit edge (`Ƭ`, `Ɗ`, `Ƥ`, `Ɓ`).
- Crossing vertices: the nearest grid point lies across the other
  edge, or leaves a spur of a split curve (`quoteleft.ss03`, Thin
  Italic `s`).

Fix, `tools/swinter/overlaps.py`, used by `remove_overlaps`: drop the
contours where the outline winds backwards (TrueType ink winds
clockwise; a contour drawn backwards fails the build instead), round,
then merge again or move one point by one unit, whichever leaves less
overlap, until skia finds none. No size threshold: in Inter the real
pinholes (2 unit², SW-51) are as small as the loops. 13 one-unit
moves in 9 fonts.

Proof: `swinter lint` 11,071 findings to 10,933, the 125 of SW-44 and
13 simple-glyph overlaps filed under SW-45; 0 open. Against the base,
198 glyphs change in 21 fonts (52 own outlines, 146 composites on
them), no advance; largest move 3.0 units (`uni1DE7`, Black Italic,
the removed petal), all others up to 1.23. No glyph lost a real
contour: each drop is a loop or a rounding piece, and matches Inter's
statics. `swinter diff` against Inter's statics: 36 of 36 with the
same rules. Variable fonts byte-identical but for the version stamp.
`swinter build --static` 6.3 s, as before.
`tests/test_overlaps.py` fails on the old step in Inter Thin, Regular
and Light Italic.

## SW-34 `removeOverlaps` leaves composites a stale lsb

Closed 2026-11-30, #10. The static build no longer calls fontTools'
`removeOverlaps` (SW-44); `remove_overlaps` replaces glyphs itself
and sets every lsb to xMin as part of the step. The fontTools bug
(4.69.1: only the changed glyphs get a new lsb) does not reach us.

## SW-11 Agent tools

Done 2026-11-30, #8.

`swinter render` draws glyphs from the UFO sources, no build: one
glyph with its points (corner, smooth, off-curve told apart), handles,
contour starts, components, anchors, metric lines, alignment zones,
guidelines, bearings and rulers; `-m all` for the six masters of a
style, `--at` for an interpolated location (fontTools'
`VariationModel`), `--focus p14` to zoom until every unit has a grid
line, `--ref FONT` over a reference font's glyph, `--before REV|DIR`
over the glyph at a git revision or in another folder, 13 glyphs or
more as a sheet. `swinter shape` sets text in a built font: glyph
names, clusters, advances, offsets and the ink gap to the next glyph
as a table, the line as a picture, `--at` repeated for a grid of
texts by locations, `--ref FONT` for two fonts on one text with the
differing clusters marked. Both write a PNG and a JSON under `build/`.

- Numbers: per glyph the points with type and the metric line they sit
  on, bounding box, advance, bearings, anchors, components, ink widths
  along `--cut y=N|x=N` (non-zero winding, exact to 0.01 unit), the
  commonest ink width each way, and checks for six marks of bad
  snapping. A reference font gives boxes and cuts, never points.
- Time, wall clock with `uv run`, 24-thread build machine: one glyph
  0.30 s, six masters 0.33 s, four glyphs over a reference 0.39 s, a
  sheet of 66 glyphs 0.40 s, six masters against a git revision
  0.54 s; `shape` 0.18 to 0.23 s. Python starts in 0.09 s of that.
- One rasterizer: HarfBuzz (`uharfbuzz.RasterDraw`), as `swinter diff`
  uses; shapes that are not font glyphs go through a CFF font built in
  memory (SW-43). New dependency: Pillow 13.0.0, to compose layers,
  set labels in its built-in font and write PNG; wheels for the four
  locked platforms.
- Tests: 75 new (geometry, canvas, render, shape), 1.7 s; pictures are
  checked by facts (size, the marker's colour at a known point).
- Every glyph of a Roman and an Italic master draws without error
  (3,017 and 2,932 glyphs, 12 s per master as sheets of 120), and
  every glyph of both styles interpolates.
- Used on SW-20, SW-21, SW-22 and SW-23, whose entries hold what was
  found; SW-41 and D-22 came out of it. What they cannot do: SW-42.

## SW-40 Stale ruff exclude in `pyproject.toml`

Done 2026-11-30, #6. The exclude of `docs` and `misc` went with the
folders SW-9 removed.

## SW-30 Static instances for Display

Done 2026-11-30, #6.

`sources/Swinter-Roman-Static.designspace` and
`Swinter-Italic-Static.designspace` hold the 18 static fonts per style
(9 text, 9 Display): family, style, style map, PostScript name and
location, panose and WWS names in the instance lib's
`public.fontInfo`. Axes, masters and lib are those of the variable
designspace (a test holds them equal); `fontc` would put all 18 into
`fvar` (tried), so they are a second file (SW-36). `fvar` keeps its 9.

`scripts/glyphs_to_ufo.py` writes them from Inter's Glyphs instances
(glyphsLib 6.7.1) and fails on any instance parameter it does not
carry over; rerun, every other file of `sources/` stays byte-identical.
The static build applies them by the UFO spec's rules (`ufo2ft`'s):
no names in code. Against Inter's 36 static TTFs, `name`, `OS/2`,
`head`, `hhea`, `post` agree but for the git commit and Inter Thin's
panose (SW-35).

## SW-9 Strip the repo

Done 2026-11-30, #5.

Removed 230 files, 10.4 MB: `docs/` (85, Inter's website), `misc/`
(134: the old build scripts, `fontbuildlib`, vendored `ttf2woff`,
Glyphs and RoboFont scripts, docker and vm files, Unicode 12.1 data),
`.github/` (5: Inter's workflows, funding, issue templates),
`Makefile`, `Pipfile`, `Pipfile.lock`, `src/googlefonts-fixes.yaml`,
`CONTRIBUTING.md` (the Glyphs workflow), `CODE_OF_CONDUCT.md` (Inter's
contact).

Kept in `notes/inter/` (15 files, 143 KB, moved with history), as
nothing in the new build reads them but later stages need them: stem
widths, scaler values for sups, dnom and small caps, the fraction
table (Stages 3, 4); Inter's lab sample texts, feature samples and
language list (SW-12, D-15); end-user install notes and `inter.css`
(SW-26). Dropped as derivable or dead: the Unicode data (Python has
it), a word list of unclear licence, an old `e` drawing at 2816 UPM.

New `README.md`. `.gitattributes`: LF checkouts on every OS (the UFO
round trip is byte-exact). `.gitignore` cut to `/build/`, Python and
editor files. New `.editorconfig`, hands off `sources/`.

## SW-8 CI

Done 2026-11-30, #5.

`.github/workflows/ci.yml`, on every PR and on pushes to `master`;
`contents: read`, no secrets, superseded runs cancelled, 20 min
timeouts, uv cache on `uv.lock`.

- `Check` on Linux, macOS, Windows: `uv sync --locked`, ruff, pytest,
  `swinter build`. First run green on all three, no platform fix
  needed. Wall time: Linux 1m00s, macOS 2m07s, Windows 2m30s; pytest
  is most of it (43 s, 94 s, 111 s; 23 s on the build machine). The
  Linux build is the `fonts` artifact (1.7 MB).
- `Proof` (PRs, Linux, 1m00s): builds the merge commit and the base
  branch, `swinter diff` per font (14 s each) with
  `accepted-base-differences.toml` (the git commit in name ids 3 and
  5, the dead lookup `sub_tt2`), `swinter proof`, the `proof` artifact
  (page + diff JSON, 2.0 MB), counts in the job summary. On #5: 4
  differences per font, 0 open.
- `Proof` fails only when the tooling breaks (PR build, diff exit 2,
  proof). Open differences are a warning annotation and a list in the
  summary: a design PR changes glyphs on purpose, a person judges. A
  base without `pyproject.toml` + `uv.lock` (today `master`) or with a
  failing build gives a notice and a pass.
- Not in CI: Inter's reference fonts (D-16), `fontspector` (SW-10).
  Open: D-20 (required checks), D-21 (the page as a link).

## SW-5 Match report and preview for the port

Done 2026-11-30: the report in #2 and #3, the preview in #4.

`swinter diff` compares by behaviour; `accepted-differences.toml`
lists every difference by exact id, with its cause and hit count: 0
open for Roman (37) and Italic (43). None of them is visible in text:
name records, the `STAT` axis name, `cvXX` name ids, a composite flag
and one dead lookup. `swinter proof` turns the two JSON files into the
preview page: Inter and the port side by side, overlaid or flipped.

Checked independently of `swinter diff`: 632,205 base + mark
sequences per style at 3 locations between masters shape the same in
both fonts (HarfBuzz); `maxComponentDepth` is 1 as in Inter.

The first conversion did not match: a newer glyphsLib moved anchors,
and three marks attached on the wrong side of about 2,000 letters per
style. An independent review and the proof page both found it;
`swinter diff` had tested each mark on one base and showed 8 records.
The converter is now pinned to Inter's glyphsLib, and the diff tests
every mark on every base. What the newer anchors would improve: SW-27.

## SW-4 Convert the sources to UFO + designspace

Done 2026-11-30, #3 (converter in #2).

`scripts/glyphs_to_ufo.py` (run once, 13 s, output byte-identical on a
second run) wrote `sources/`: 12 master UFOs, one designspace 5 per
style, the feature code in `sources/features/` (`Inter-Roman.fea`,
`Inter-Italic.fea` + Inter's hand-written files). `src/*.glyphspackage`
are gone.

- glyphsLib pinned to 6.7.1, Inter's own (`fontmake` 3.9). Anchors,
  widths and `openTypeCategories` equal the UFOs of `make var` at
  `4f5f496`, all 12 masters checked. 6.17.2 had moved three marks to
  the wrong anchor and zeroed `dotbelow`'s width (SW-27).
- Now in the sources, not in build scripts: family `Inter Variable`,
  the 9 text instances with their PostScript names, name ids 4 and 25,
  STAT labels (axis labels, `ital` as a point axis), the
  `decomposeTransformedComponents` and `flattenComponents` filters
  (Inter's `--flatten-components`), version 4.002.
- Kerning made dense: 1,329 (Roman) and 1,305 (Italic) sparse rules
  filled into the masters that lacked them, by `lookupKerningValue`,
  as fontmake did. Without it, `fontc` kerned 53 pairs differently
  (`Ẏ…` −197 instead of −69).
- Kept for editing, counted against the Glyphs master layers by the
  script (Roman / Italic, per style over 6 masters): notes 1,032 / 642
  (172 / 107 glyphs), mark colours 3,840 / 3,324, guidelines 1,548 /
  1,419, background layers 1,067 / 1,005, category overrides 630 / 90,
  subcategory overrides 84 / 84. Notes are stored as ufoLib reads them
  (lines stripped, no blank lines); components in backgrounds are
  decomposed (609 / 541 layers).
- Dropped on purpose: backup layers (1,826 / 403, with 801 / 171
  guidelines and 686 / 137 backgrounds), side-bearing formulas (kept as
  numbers), other Glyphs lib keys and user data, the Display instances
  (SW-30), the WWS names of the Display masters. The 14 automatic
  features are frozen code (SW-32).
- `tests/test_sources.py`: ufoLib2 load + save is byte-identical for
  all 12 UFOs; fontinfo outside a per-master list, shared lib keys,
  build filters, groups, features and kerning rules agree across
  masters; masters are compatible (contours, point types, components,
  anchors). 27 tests, 14 s.

## SW-3 Build with `uv` and `fontc`

Done 2026-11-30, #2 and #3.

`uv run swinter build`: `fontc` 2.0.1 on `sources/*.designspace`, then
version stamp (`version.txt` + git commit in name ids 3, 5 and
`head`, `-dirty` for a tree with changes), STAT from the designspace
labels, WOFF2. 2.4 s wall for both fonts (fontc 0.4 s per font, WOFF2
1.8 s); `fontmake` took 19 s. `uv.lock` has `fontc` wheels for Linux,
macOS, Windows.

Match against Inter's `make var` at `4f5f496`, by `swinter diff` (18
locations: `wght` 100..900 × `opsz` 14, 32): 0 outline, 0 kerning, 0
mark, 0 `fvar`, 0 `avar`, 0 MVAR/metric, 0 GDEF differences; component
depth 1 as in Inter. 37 (Roman) and 43 (Italic) differences remain,
each accepted by exact id in `accepted-differences.toml` (7 / 6
rules): Mac name records and the STAT axis spelling (old
post-processing), the git commit (build time), FeatureParams writing
"no name" as 0xFFFF, a name copy at 256+ and USE_MY_METRICS (compiler),
and the dead lookup `sub_tt2` (in Inter's source). Every GSUB and GPOS
lookup but that one is reached by a test. Independent check: every
Unicode nonspacing mark on every letter, digit and symbol at 3
between-master locations, 632,205 sequences per style, 0 differ.
Open: SW-29.

Raw `fontc` on the Glyphs sources had 670 / 682 differences; the
cause of `Ҋ`, `₫`, `đ` at heavy weights: flipped components keep their
reversed winding and cancel overlaps. Details in #2.

## SW-2 Choose the stack and the source format

Done 2026-11-30. Outcome in `general-plan.md`, "Stack".

Tried on Inter Roman: `fontc` 2.0.1 from `.glyphspackage`, from UFO +
designspace and from `.fontra`; `ufoLib2` 0.19.1 and `glyphsLib`
6.17.2 round trips; `fontspector` 1.9; `diffenator3` 1.1.4. UFO +
designspace won: the only format where both compiling and scripted
writing work today.

## SW-1 Start the repo from an Inter snapshot

Done 2026-11-30, commit `4f5f496`; rewritten 2026-12-01 as `2ae8af19`
(D-26).

One root commit holding the tree of `rsms/inter@353b61b9f` without its
47 binary files (D-26). Inter's history (1,955 commits, 552 MB) and
its 76 tags are left out: a clone of `master` is about 10.5 MiB
(2026-12-01). Upstream fixes can still be cherry-picked from a
temporary `upstream` remote.
