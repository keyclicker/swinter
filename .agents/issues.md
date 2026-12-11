# Issues

Open work: tasks and found bugs. Ordered by stage, see
`general-plan.md`. Finished ones are deleted here and get one entry
in `completed.md`. Decisions, open or made, live in `decisions.md`.

Kinds: `task`, `bug`.

## Next

Stage 1 is done and tagged `v0.2` (2026-12-02). From here:

The dot job (SW-296) is finished: #38 and #39 (D-53 to D-67), the dot
rules (SW-325, #40; D-68 to D-73) and the quote rules (SW-326, #41;
D-74 to D-82). The maintainer judges them from the brief (D-52). He
did, and round two (SW-340, #44; D-83 to D-95) is what he chose: `ї`,
the full stops, the tails, `! ?`, the round family with circles and
an upright cut. From here:

1. SW-261: the maintainer said fix; the four symbols get
   single-storey forms.
2. His pick: the letter work (SW-151, SW-22, SW-153), or Stage 2
   (SW-33 first: it brings `cpsp` to Cyrillic and Greek).

Found in the dot job, small, each for his approval: SW-321 (`T.`),
SW-328 (the turned comma of `ģ`), SW-330 (the raised dots of Thin),
SW-343 (the Italic's round `! ?`), SW-344 (Display Black's round dots
over their zone), SW-345 (built fonts up to 2.3 under a floor).

Automatic casing waits for his call on D-50 (SW-297).

The trim (SW-363, D-100 to D-110) cut the fonts to a core of 992
characters; the 12 groups come back later, one by one: SW-364.

Any time, on the maintainer's word only: SW-151 (the kerning that
fuses `ff`, `ft`).

Stage 0 leftovers, fitted in without moving that order: SW-6
(hinted static TTFs, D-12), SW-60 (Thin zones), SW-61 and SW-62
(background layers and models, worth having for hand edits in
Fontra).

## Stage 0: port and tools

### SW-6 Static fonts (task)

Needed for software without variable font support (D-9). Inter builds
static TTF and OTF for 9 weights x upright/italic x text/Display.

- Old way: interpolated instance UFOs through `fontmake`; OTF hinted
  with `psautohint`; TTF hinted with `ttfautohint
  --stem-width-mode=qqq --no-info`, Regular as `--reference`;
  `Inter.ttc` and `Inter.otc` collections; WOFF2.
- Done (#6): the 36 unhinted TTFs, `swinter build --static` into
  `build/fonts/static/`, named as Inter names them. Cut from the
  variable fonts with `fontTools.varLib.instancer`, overlaps removed
  with skia-pathops in simple glyphs (composites stay), clean on the
  integer grid since #10 (`swinter.overlaps`, SW-44), names and
  `OS/2` values from `sources/Swinter-*-Static.designspace` (SW-30).
  6.0 s for the 2 variable and 36 static fonts; `swinter build` stays
  2.2 s. `swinter diff` against Inter's `static-ttf/`: 36 of 36 pass,
  by exact rules (`accepted-differences.toml`, "Static fonts").
- Not used: `fontc --instance` builds only instances on a master (Inter
  Thin in 0.25 s); for Inter Bold it stops, "fontc doesn't
  interpolate".
- To do, by D-12: hint the 36 static TTFs with `ttfautohint-py`,
  Inter's options. Each output below is a step on the static TTFs;
  facts and timings in D-12.
- To do with hinting: USE_MY_METRICS. Inter's static TTFs set it on
  1,273 to 1,517 composites per font, ours on none; hinted with
  `ttfautohint`, FreeType gave the same advance in 742,134 of 742,140
  renders without it (D-12).
- Open, not decided by D-12: `Inter.ttc`, static WOFF2.
- Later (D-12): OTF (CFF) and `Inter.otc`, as one more output step.
- Show hinted fonts in the modes a reader sees (grayscale,
  subpixel), not 1-bit: D-12.
- Components are flat (`flattenComponents` filter, depth 1), as Inter
  built them; keep it so for hinting.

### SW-10 Safety net (task)

- Shaping tests: text in, expected glyphs and positions out.
- Done (#9): `swinter lint`, `fontspector` 1.9.2 (profile
  `universal`) on the 2 variable and 36 static fonts, each family on
  its own, 1.7 s. FAIL and WARN are findings, one per glyph or item;
  `accepted-lint.toml` holds all 11,071 of today's, triaged, by exact
  rules that fail on a new finding and on a gone one. Same rule code
  as `swinter diff --accept` (`swinter.accept`). The binary is the
  pinned release, SHA-256 checked, cached per user; CI runs the lint
  on Linux, macOS and Windows.
- The triage, against Inter's own build of 4f5f496: every finding
  occurs there too, except 125 in static fonts (SW-44). Real defects:
  SW-44 to SW-49. Rules by kind: 10,230 `defect`, 592 `inherited`,
  239 `check`, 10 `naming`.
- #10 fixed SW-44: 10,933 findings now (10,092 `defect`), all in
  Inter's build too.
- Merge gate: `swinter diff` against the base branch, exact, of the
  whole build, variable and static (#18). CI's `Proof` job (#5) runs
  it on a PR and writes the counts into the job summary, but only
  reports: open differences pass; a report made with tolerances fails
  the job, and `swinter proof` refuses it. Since D-20 CI runs on
  demand only and `Proof` needs a PR, so until the first release the
  agent runs the diff locally. Left, by D-18:
  - the complete list of visual changes lands in the PR body (D-21);
    the proof page stays local and goes to the maintainer;
  - the PR states the changes it means to make, and the gate fails
    when the open differences are not exactly those;
  - an accept rule added in a PR counts as a visual change of that
    PR;
  - not now (D-20): a ruleset on `master` that blocks a PR with
    visual changes until the maintainer approved it.
- Comparison with Inter's own build (`accepted-differences.toml`) is
  not in CI: it needs the reference fonts in the repo, SW-57.
- Done in #3, `tests/test_sources.py`: master compatibility,
  agreement of family values across masters, dense kerning, ufoLib2
  round trip.

### SW-29 Drop the `fontc` workarounds (task)

Four places work around `fontc` 2.0.1, each with its reason in the
code. Drop each when `fontc` handles it:

- `STAT` is rebuilt from the designspace 5 labels after compiling
  (`build_stat` in `tools/swinter/build.py`): `fontc` ignores labels.
- `ital` is a point axis (0..0 or 1..1) in the designspaces, so it
  reaches `STAT` but not `fvar`: `fontc` panics on a discrete axis.
- `aalt` lists are joined into one lookup (`join_aalt`, SW-113).
- Name id 4 is set by `openTypeNameRecords` in every master: `fontc`
  builds it from family + style and ignores `postscriptFullName`.
  Checked 2026-11-30: still needed, without it Roman's name id 4 is
  `Inter Variable Regular` instead of `Inter Variable`.

### SW-31 Propagate anchors into composites again (task)

UFO has no anchor propagation, so the converter wrote the propagated
anchors (glyphsLib 6.7.1, as Inter's build) into every composite.
Moving an anchor in a base glyph no longer moves it in the composites.
Ways out:

- keep baked anchors, and give agents a script that re-propagates
  them after edits; it must reproduce the anchors in `sources/` first
  (newer glyphsLib does not, see SW-27);
- strip them from composites and let the build propagate, if `fontc`
  honours ufo2ft's `propagateAnchors` filter (not tested).

Until then: an edit of anchors in a base glyph needs the same edit in
its composites.

### SW-32 Features that Glyphs generated are frozen code now (task)

In the Glyphs sources, 14 features were "automatic": the app rebuilt
them from glyph name suffixes on every export (`aalt locl case sups
subs tnum pnum ordn numr dnom sinf ss03 ss07 ss08`). The conversion
wrote out their code as it was (`# automatic` in
`sources/features/Swinter-*.fea`). A glyph added later, e.g. a new
`.tf` figure, joins none of them unless someone edits the feature by
hand; nothing fails.

Test idea: per feature, a rule from the suffix to the feature, checked
against the glyph set, e.g. every `X.tf` with an `X` has
`sub X by X.tf` in `tnum`, every `X.case` is in `case`, `.sups` in
`sups`, `.numr` in `numr`. Run it in `tests/test_sources.py`. A
generator is a later option; not needed while the glyph set is
Inter's.

Found 2026-12-01: `sources/features/subs.fea` and `sups.fea` are
included by neither style's file, and their rules differ from the
written-out `subs` and `sups` features (`sub [eight eight.tf] by
eight.subs;` against `sub eight by eight.subs;`). Delete them, or
decide they are what was meant.

### SW-35 Inter Thin's master panose disagrees with its instance (bug)

The Thin master says panose 2 11 2 3 2 0 2 2 0 4, its instance and
every other master and instance 2 0 W 3 0 0 0 2 0 4. Inter's static
build took the master's for Inter Thin; ours takes the instance's, an
accepted difference. The master value reaches no font now (the
variable font takes the default master's). Settle which is meant, then
make the sources agree.

### SW-36 One designspace per style (task)

The static instances live in `sources/Swinter-*-Static.designspace`, a
copy of the variable designspace with other instances, because `fontc`
2.0.1 writes every instance into `fvar` (18 instead of 9, tried). A
test keeps axes, masters and lib equal. Merge the two once `fontc` can
leave instances out of `fvar` (designspace 5 `<variable-fonts>`, or an
option); then the static build reads the one file.

### SW-37 Static fonts are 4% larger than Inter's (task)

36 unhinted TTFs: 12.50 MB, Inter's 11.97 MB; as WOFF2 4.41 MB against
4.19 MB. Likely cause, not checked: `fontc` converts curves to
quadratics on all masters at once, so a static instance has the
points every master needs; Inter converted each instance alone. Try
`qu2cu` + `cu2qu` per static font, measure size and the shape diff.
The same joint conversion makes the loops of SW-50. #10 (SW-44) left
the size alone: 12,496,916 to 12,497,452 bytes.

### SW-38 Folder diff takes 35 s for 36 static fonts (task)

`swinter diff build/fonts/static REF` builds the test corpus anew for
every font (2.4 to 6.7 s of each run's 9 to 25 s) and rasterizes
68,963 glyphs of other structure for the shape check (2 units per
pixel). Corpus per style once, shared by its 18 fonts, would save
most. Fine while statics are checked now and then, not in a loop.
Since SW-52 only `--other-compiler` rasterizes: our own statics against
each other take 14.8 s, against Inter's 35.8 s (24 threads).

### SW-70 Outline differences of other structure have no distance (task)

Found in SW-52. `swinter diff` gives an outline difference its exact
ink (`ink_difference_units2`, skia XOR area) and, when both outlines
have the same points, `max_point_delta`. A dropped contour or a merged
seam has no distance, so the proof page shows 0 for it. #10 measured
"moved by" with a script of its own: the Hausdorff distance of the
filled outlines (3.0 units at most). Add it to the diff for outlines
of other structure.

### SW-73 The proof page draws no static glyph (task)

Found in SW-72. Since #18 `swinter proof` requires a report for each
static font and states their open counts ("Static fonts: 207
unexplained in 18 fonts, listed in their reports, not drawn here" for
#10), but the page draws none of them: the maintainer reads the JSON
to see what changed. Draw static differences on the page, a group
per kind as for the variable fonts.

### SW-75 Diff run time grows with the cross product of locations (task)

Found in SW-72. Locations are every combination of the sampled values
per axis (`locations.compare_locations`). Inter: 18, 7.5 s for the
Roman. One extra `gvar` region on `wght` and `opsz` (start, peak and
end on each): 60 locations, 16.7 s (reviewer's measure).

### SW-74 Lookups that only `FeatureVariations` reach count as unreached (bug)

Found in SW-72. The test corpus is shaped at the default location, so
a lookup that a `FeatureVariations` record swaps in elsewhere (`rvrn`)
is reported as "reached by no test" in both fonts; the shaping at the
condition bounds is compared (SW-72) but not counted. Loud, not
blind: it fails the diff. Inter has no `FeatureVariations` today.

### SW-42 What `render` and `shape` cannot do yet (task)

Found while using them (#8). Add each when a task needs it:

- `render`: measures ink only along horizontal and vertical cuts, so
  the true thickness of a diagonal or a curve is not a number yet;
  kerning is not drawn (background layers: SW-61); a reference glyph is
  found by character only (`--ref-char` for the rest), and only in a
  compiled font, not in another UFO; a label that finds no free room
  is left out (the JSON has every point); the legend is one line and
  is cut off on a page narrower than about 700 pixels.
- `render --ref` and `shape --font` open a single font only: a font
  collection (`.ttc`) ends in a `TTLibFileIsCollectionError`
  traceback.
- `shape`: one line per text, no wrapping; the gap between two glyphs
  is horizontal only; anchors are not drawn; it does not say which
  lookups fired.
- No command lists the findings of `swinter.render.checks` for a whole
  font; a loop over the 12 masters takes 2.8 s. That report is the
  first step of SW-21.

### SW-342 `swinter render --size` divides by zero on a small sheet (bug)

Found in SW-340. `uv run swinter render quoteright.round comma.round
-m all --before HEAD --size 420` ends in a traceback:
`ZeroDivisionError` in `tools/swinter/render/draw.py`, `window`,
where the scale of a cell came to 0. One glyph in one master at that
size draws; six masters, each before and after, do not. The default
size (1560) draws them all.

- A size too small for its cells should say so, or the cells should
  wrap.

### SW-345 Built fonts stand up to 2.3 units under a floor (bug)

Found in #44's review (SW-340, D-91); not new, the base has it. The
floors of D-64, D-67 and D-76 hold on the sources as `dot_kerning.py
--floors` and `tests/test_floors.py` measure them: cubic curves
flattened to half a unit, a unit allowed. In the built fonts they do
not hold to the unit.

Measured on the built variable fonts at the 12 masters: every quote
beside every encoded letter and figure and the form `cv01` to `cv05`
give it, the capitals of D-64 and the arm of D-55, both families, set
by HarfBuzz, on the quadratic outlines flattened to 0.001:

- 518 pairs under their floor, in 10 masters (none in Thin); the
  base 533. Display Black has 258 (Roman) and 170 (Italic), the base
  202 and 256; each other master 6 to 18.
- Under by more than 0.1 / 0.3 / 1 / 2 units: 448 / 338 / 32 / 13;
  the base 480 / 303 / 102 / 0.
- The worst, 2.32: `Ư Ứ Ừ Ử Ữ Ự` before `‘` at Display Black Italic;
  2.07 in the Roman, `ĩ‘` 2.09 there. The base's worst: 1.33, `„Ợ`
  at Display Black.
- 277 of the 518 are of the square family: not a matter of round
  shapes.
- The floor governs all 518: none stands on a pair of `KEPT`, `NAMED`
  or the record (`tucked-pairs.toml`). 509 are pairs of a quote and
  a letter that `--floors` wrote itself, 7 a capital's, 2 an arm's:
  each stands right on its floor. 72 more settings under it are of
  `⅟`, which the floor holds out (`OVERHUNG`).
- Between the masters, at each 100 of `wght` and `opsz` 14, 23 and
  32: 1,022 pairs (the base 1,177), 39 by more than a unit (107).

Two causes:

- The measure is coarse. On the sources' own curves flattened to
  0.002, 139 pairs of a quote and a letter stand under the floor at
  the masters (the base 143): 73 by more than 0.1, 36 by more than
  0.3, the worst 0.92 (`„į` with `ss04` at Display Regular; the
  base's 0.51).
- The compiler's quadratic curves stand off the cubic ones: `G` by
  1.69 units, `Ư` 1.37, the quotes 0.81 to 0.95 at Display Black;
  `o` 1.37, `G` 1.32, the quotes 0.56 to 0.71 at text Regular (the
  largest distance between the two outlines, seven glyphs measured).
  `Ư‘` at Display Black: 80.00 as `--floors` measures it, 79.85 on
  the fine curves, 77.93 built.

`’ї` with `ss04` at Display Black, where the review met it: 80.2 on
the sources, 79.9 built (the Italic 80.6 and 80.2). The comment of
`tests/test_dots.py` on `’ϊ`, 79.8 built, is the same thing.

- What it leaves, his call: a reserve in `--floors` (about 2.5 units
  would cover the worst measured; it moves most floor pairs by 1 to
  3 units); measuring finer in the script and the test (closes the
  first cause only, moves up to 139 pairs by a unit); measuring the
  quadratic outlines the compiler makes (closes both, needs the
  compiler's conversion in the script and the test); or D-67 says
  the floor is one of the sources, to the unit.

### SW-43 Drop the throwaway font of the canvas (task)

`uharfbuzz` 0.57 rasterizes glyphs of a font only: the draw callbacks
of `hb_raster_draw_t` (`hb_raster_draw_get_funcs`) are not exposed.
`tools/swinter/canvas.py` therefore packs every other shape into a CFF
font built in memory (`_scratch_font`, 10 ms of a 125 ms render). Feed
the paths to the rasterizer directly once `uharfbuzz` allows it.

### SW-45 No overlap flags in the fonts (bug)

Found by `swinter lint` (#9), inherited from Inter's build. No glyph
sets the `glyf` overlap flags. The variable fonts have overlapping
contours or components in 1,496 glyphs (Roman: 560 simple, 936
composites) and 1,446 (Italic); each static font in 137 to 168
composites (components overlap, e.g. `Ç`, `Ą`; 13 simple glyphs
filed here were SW-44 and went with it). FreeType and macOS
need `OVERLAP_SIMPLE` / `OVERLAP_COMPOUND` to anti-alias an overlap
right; without, the seam can render dark or light. Set the flags in
the build (nothing sets them now: a step after `fontc` for every
glyph with an overlap), then `swinter diff` must show no change and the rules of
SW-45 go.

Inter's notes marked 9 glyphs `!post:RemoveOverlap`, a directive of
its old pipeline, dropped in #20 (`e39970a5`): `D`, `Enghecyrillic`
(`Ҥ`), `Kabashkircyrillic` (`Ҡ`), `Yhook` (`Ƴ`), `Zhook` (`Ȥ`),
`btopbar` (`ƃ`), `tsecyrillic` (`ц`) in both styles, `Phook` (`Ƥ`)
and `Thook` (`Ƭ`) in Italic only: 16 per style, 96 `.glif` files at
`e39970a5^`. Check that the flags reach them.

### SW-54 The reference fonts are not fetched by the tools (task)

`notes/reference-fonts.md` lists 11 open families (35 font files,
5.0 MB). `swinter render --ref` and `swinter shape --font` take one
by path; no command fetches them. They are on the build machine only,
outside the repo, so a comparison cannot be repeated on another
machine or in CI, and nothing checks that a file is the listed
version.

- Upstreams, as fetched 2026-12-01: a tag archive and an attached
  tarball on GitHub, a zip from gust.org.pl, a tarball from
  ftp.gnu.org, six families from `google/fonts` at commit `3be84ec`,
  a zip from the publisher's site (Fixel: its URL carries no version).
- Two archives hold no licence text (TeX Gyre Heros, Fixel); for
  those it came from the licence's own site.
- Proposal: a pinned download with SHA-256 per file, cached per user,
  the way `fontspector` is fetched (`swinter.lint.fontspector`,
  SW-10): URL, version and digest in the tools, the licence text
  saved beside each font, a name instead of a path (`--ref
  nimbus-sans`). Nothing enters the repo (D-19).

### SW-60 Deepen the Thin alignment zones to 24 (task)

D-22, step 1. `postscriptBlueValues` of Thin, Thin Italic, Display
Thin and Display Thin Italic are 16 deep (`[-16, 0, 1118, 1134, 1490,
1506]`, Display x-height 1056 to 1072); the other masters 24. Make the
three zones of the four 24 deep, as the others: the metadata then
describes the drawing. No outline moves. `fontc` ignores the values
(D-22: every table identical but the `head` timestamp), and
`ttfautohint` takes its zones from the outlines, so no font changes;
`swinter render` and its `near-line` check do. Once it lands, snap
to 24 in the Thin masters, never to 16.

### SW-61 `swinter render` draws background layers (task)

D-29. The 2,072 background layers are kept as editing aids, but no
tool of ours shows them (moved here from SW-42). Draw the layer under
the glyph, in its own colour, with `-m all` and `--focus` as for the
outline; in the JSON, its contours and which glyph it matches (SW-62).

### SW-62 Write down which glyph each glyph follows (task)

D-29. About half the background layers are another glyph laid under
as a model (`e` over `o`, `3` over `8`: 47% of 2,072, D-29). A frozen
copy goes stale once its model is redrawn. Write the relations down
as a text list (glyph follows glyph, per master where they differ),
from the point-by-point match of D-29, so a tool can lay the current
model under a glyph (in `swinter render`, beside SW-61's layer). The
list is also the order of work for a redraw: the model first, then
the glyphs that follow it.
Seed: Inter's glyph notes "based on /x", "mirror of /x", "/x + /y"
(123: 81 Roman glyphs, 42 Italic; by keyword, then by hand); move them
into the list once it exists.

### SW-157 Typos and Glyphs recipes in Inter's glyph notes (task)

#20 cleaned the stale notes. Left, counted 2026-12-01 in Regular and
Italic (a note is the same in every master of a style, tested):

- 7 misspelled words in 6 notes: "effectiv" (`Istroke`,
  `afii10146`), "Rougly" (`Softsign-cy`), "somtimes" (`dyogh`),
  "brining" (`h`, both styles), "basline" and ".dnomf" (`fraction`,
  both styles).
- 3 slips of grammar: "Historically origin" (`commercialMinusSign`),
  "based of off" (`upWhiteArrow`, both), "yet is must"
  (`dblgravecmb`).
- 3 notes name a Glyphs plugin (RMX): `Koppacyrillic`, `m.sc`,
  `section` (both styles).
- About 20 per style are recipes for the Glyphs app (offset curve
  and round corner filters, metric keys, "Update Metrics"). Decide
  whether they stay as history or become steps in FOSS tools.
- The Italic `X` carries `tcurl`'s recipe ("offset curve 32, no
  auto"): misplaced.

Text only, no font changes. Glyphs that Stage 1 deletes take their
notes along.

### SW-57 Commit Inter's reference fonts through Git LFS (task)

D-16, option 4. Inter's build of `4f5f496` (2 variable and 36 static
TTFs, 14 MB) is on the build machine only, outside the repo, so a
comparison with Inter (`accepted-differences.toml`) cannot be repeated
anywhere else.

- Into `reference/`; `.gitattributes` already sends `*.ttf` to LFS. A
  note beside them: what built them, from which commit.
- `4f5f496` is the old root commit (D-26): the tree of `2ae8af19` plus
  47 binary files, so the fonts' sources are those of `master`'s root.
- Only a job that compares fetches them: each checkout that does
  counts against the LFS bandwidth quota. `Check` checks out with
  `lfs: true` today; it must leave `reference/` out.
- Since the port is accepted (D-8), gates compare against `master`'s
  build; the reference measures Swinter against Inter.

### SW-59 Where a PR's rendered images are stored (task)

D-21: a PR body may show a few rendered images when its change is
small. The image must live somewhere the PR body can link to, and the
repo holds binary files only through Git LFS (D-19, D-26). Not chosen
yet; options, none tried:

- Drag them into the PR body in GitHub's web editor: GitHub hosts
  them, nothing enters the repo. Not checked whether an agent can
  upload them without the browser.
- Commit them through LFS on the PR branch and link the file: LFS
  quota, and every image lands in `master`'s history with the PR's
  squashed commit (D-25).
- A separate branch or repo for images, through LFS: kept out of
  `master`, still in the account's LFS quota.
- Assets of a GitHub release, one per PR or a shared one.

### SW-12 Proof pages (task)

One HTML page per PR: before and after, reference overlays, a size
waterfall, English and Ukrainian text, a weight slider. Built locally;
the agent that finishes the PR sends it to the maintainer (D-21).

- Done (#4): `swinter proof --before DIR [--after DIR] [--diff JSON]`
  writes a static site (HTML, CSS, JS, `data.js`, the four fonts) in
  0.3 s. Side by side, two-colour overlay, flip and blink; sliders for
  every `fvar` axis and the size, every feature as a switch; the
  differences of `swinter diff` in kinds, each with examples and the
  full list; an inspector per difference with the locations it
  differs at; English and Ukrainian text, 13 sizes, the character set
  with changed glyphs marked. Checked in Chromium 157 and Firefox
  161, light and dark, 1280 and 390 px wide.
- Done (#5): CI builds the page for every PR against the base
  branch's build and uploads it as the `proof` artifact, with the diff
  JSON; the job summary links it. A base without the uv project (such
  as `master` before the port) is skipped with a notice. CI runs on
  demand only since D-20, and the page is not meant for the PR (D-21).
- Done (#22, SW-90): overlays of the reference fonts are a page of
  their own, `swinter compare`, not a third font set of this one.
- Left: glyphs without a code point appear only when their outline
  differs, drawn from the diff's paths; the character set lists
  `cmap` only. Stage 1 and D-15 need every alternate on a page.
- Left: design variants side by side (two or three "after" sets), as
  Stages 4 and 5 work. Until then `swinter compare --ref` takes a
  variant build as a reference: one variant over ours at a time.
- Known limit: a kerning difference after a private-use character
  shows only next to a digit or punctuation; browsers put a letter
  into another script run. The page says so on the sample.

### SW-91 Compare page: glyphs without a code point (task)

`swinter compare` lists characters, as the proof page does (SW-12):
the grid and the Glyph tab take a glyph by its code point. An
alternate shows only through its feature (the page's "features" panel),
is not in the grid and cannot be marked: of our 2,987 glyphs the page
shows 2,834. A reference names its glyphs its own way, so a pair
needs the feature that reaches each: `swinter.diff.layout` finds such
recipes. Stage 1's page of all alternates (D-15) may settle it for
both pages.

### SW-92 A reference font the browser refuses (bug)

A browser checks a font more strictly than fontTools and HarfBuzz do.
`FreeSans.otf` 0412.2268 fails the OpenType Sanitizer 9.3.0 (`CFF:
Failed validating CharStrings INDEX`): Chromium 158 does not load it,
so `swinter compare` measures it and the page cannot draw it.

- Now: the page says "This browser refuses FILE" and shows its text as
  missing glyphs; the build says nothing.
- Used for the maintainer's page (2026-12-01): a copy with every
  charstring redrawn through fontTools' `T2CharStringPen`, kept
  outside the repo; hints go, 1 of 6,272 ink boxes differs.
- Ways out, none tried: check each face at build time with the
  sanitizer (`opentype-sanitizer` on PyPI, one more dependency) and
  warn; repair on the way into the site.

### SW-93 The pages' scripts have no tests (task)

pytest covers what `swinter proof` and `swinter compare` write, not
what `proof.js` and `compare.js` do with it. `compare.js` holds logic
a wrong number would hide in: `matchWeight` (the reference's weight by
stem), `scaleOf`, `metricsAt` (heights between measured locations).

- Checked by hand, 2026-12-01, Chromium 158, screenshots of the Glyph
  tab measured in pixels: with cap heights matched, `H` and `R` of
  Nimbus Sans, Geist and two more start and end on the same rows as
  ours; with x-heights matched, `x` does.
- `metricsAt` interpolates between the locations of
  `swinter.compare.facts.grid_of`. They include the masters of `H`,
  `x`, `d`, `p` read from `gvar` (Roboto has one near `wght` 710, at
  no named weight), so heights are exact there; a `CFF2` variable
  font's masters are not read.
- A way: Node's test runner on the functions that touch no DOM, run
  from pytest when `node` is there.

### SW-94 Compare page: few measured locations for a large font (task)

Every glyph's box and the kerning pairs are measured at no more than
64 locations and 120,000 boxes per font (`swinter.compare.facts`,
`BULK_LIMIT`, `BULK_BOXES`), or the page's data would not load: a
reference of 10,318 characters and three axes has 476 locations where
its heights are measured, and 350,000 boxes at only 34 of them
made a file of 18 MB.

- Now: such a font gets the numbers of 10 weights at its default
  width and optical size (4.9 MB); the page takes the nearest and says
  which. Heights, stems and the rendering follow every axis.
- Ours and the other references are under both limits: nothing
  thinned.
- Ways out, none tried: boxes for one glyph at a time, loaded when it
  is shown; leaving private-use characters (8,576 of that font's) out
  of the measured set.

### SW-63 What Fontra writes, not measured yet (task)

SW-13 measured glyph, kerning, Font Info, source and feature edits.
Not yet, each to measure the same way (what the files say after a
save) before the maintainer relies on it:

- editing a background layer or a guideline;
- adding, deleting or renaming a glyph (`contents.plist`,
  `public.glyphOrder`, `public.postscriptNames`, groups, kerning,
  features that name it);
- how `public.markColor` is shown.

Until then, `AGENTS.md` keeps these out of hand edits.

### SW-64 Fontra writes `<unicode>` into background glifs (bug)

Fontra 2026.10.2 gives a saved glyph's `public.background` glif the
code points of the default layer (SW-13); the sources have none there.
No font changes, but every hand edit then carries noise into its diff,
and `scripts/clear_background_unicodes.py` is one more step to forget.
Ways out, none tried:

- upstream: report it, so Fontra writes non-default layers without
  code points; the script goes once a fixed release is installed;
- our tooling: one step that takes a hand-edit session to a branch
  (check, normalize, carry over) instead of the manual path in
  `AGENTS.md`, plus a test in `tests/test_sources.py` that fails on a
  code point outside the default layer.

### SW-80 One home for what the commands share (task)

After #18 lands: it edits `diff/`, `proof/` and `overlaps.py`.
The rule to reach: a command is a package, a top-level module is a
library that commands share, and no command imports another. As of
`b717a62d`:

- `Location = dict[str, float]` is defined four times: `axes.py`,
  `diff/font.py`, `proof/groups.py`, `proof/partner.py`. Keep the one
  in `axes.py`.
- `diff/font.py` (`Font`, `Shaped`) is imported by `render/overlay.py`
  and `shape/shaper.py`: move it to `swinter/font.py`.
- `OutlinePen` there and `OpsPen` in `geometry.py` record the same
  `(op, points)` list: on all 2,987 glyphs of the built Roman, drawn
  by HarfBuzz, the two give equal lists, and `shape` and `render`
  already use `OpsPen` for that. They differ only for a pen call with
  several curve points (`OpsPen` splits it) and for components
  (`OpsPen` follows them). One pen, in `geometry.py`; if both stay,
  that line goes with them.
- `build.py`, `static.py`, `overlaps.py` and `version.py` are one
  command: `build/{__init__,static,overlaps,version}.py`. Nothing
  outside the build imports the last three. But `TARGETS` of
  `build.py` is imported by `render/sources.py` and
  `shape/__init__.py`: `Target` and `TARGETS` first move to a shared
  module.
- #18 adds two more of the kind: `skia.py`, shared by
  `diff/outlines.py` and `overlaps.py` (fits the rule), and `proof`
  importing `diff.report.describe_tolerances` (does not).
- Default output paths: `render`, `shape`, `build`, `lint` and the
  site of `proof` use `paths.build_dir(repo_root())`. `diff` writes
  its JSON to `Path("build", "diff")` and `proof.load_reports` looks
  for it there: relative to the current directory, so a run from a
  subfolder writes a second `build/`. Each command spells its own
  subfolder (`fonts/var` in four modules). One function per output in
  `paths.py`.
- Two `find_fonts` with different contracts: `lint.find_fonts(given,
  fonts_dir)` returns the TTFs of files and folders, the built ones
  by default; `proof.fontset.find_fonts(paths)` returns one font per
  style, of four file types. `diff.run_folders` globs `*.ttf` a third
  way. One finder, or two names.
- The tools may become a project of their own later (2026-12-01).
  So their code reaches into `sources/` only through declared paths
  (`paths.py`), never by a path spelled in a command.

No font changes: `swinter diff` against the base shows none.

### SW-81 Refresh the README (task)

After #18 lands: it edits the README and adds `swinter build
--static` there. Still stale then: "Static fonts, renaming and every
design change are still ahead", but the 36 static fonts build since
#6. `swinter lint` is not mentioned.

### SW-230 What the better diff sees against Inter's build (task)

Found in SW-192, `master` (`5ad74581`) against Inter's build at
`4f5f496`, `--other-compiler --rename Inter=Swinter --accept
accepted-differences.toml`. Every record of the old tool keeps its
verdict, none went away, the rule problems are the same. New open
records:

- Variable fonts: the `GPOS` gate finds none: every kerning, mark and
  `cpsp` value of every glyph both fonts have equals Inter's at the 18
  locations, within 1 unit. Shaping: 3 per style, `ʼĢ` `ʼņ` `ʼț` with
  `aalt=2` on `ʼ` and `aalt=1` on the letter, isolated: SW-190's
  records "open without a cause" (`ʼ`'s list of one applies past its
  end, the expected font sets no alternate there).
- Static fonts: 210 `GPOS` records (1,044 glyph pairs, 3 to 26 records
  per font), 62 isolated kerning tests (`~Ж Ĺ~ Ľ~ Ж~ Ƚ~ [ȉ`), and 86
  of the `ʼĢ` class. The kerning is the `old-pipeline` mechanism
  accepted for 53 shaped ids: Inter's statics interpolated each
  instance's kerning; 560 of the 1,044 pairs are those ids' own, and
  Inter's variable font kerns all of them as ours does (the gate finds
  no difference between the variable fonts).
- No rule added: the file is frozen at `v0.1` (D-37). If D-37 keeps
  the comparison live, these need rules first.

### SW-231 `aalt` recipes name alternates HarfBuzz does not give (bug)

Found in SW-192. `Layout` gives an alternate the recipe `aalt=N`, N
its place in its glyph's own alternate lookup; HarfBuzz walks the
lists otherwise (SW-190). In #28's base, `,` with `aalt=2` sets
`comma.dnom`, and that was the cheapest recipe of `comma.numr.ss07`.
Kerning and mark tests now notice it and try the glyph's other
recipes (`Layout.respell`: 41 mark targets per style on `master`);
feature examples still trust the recipe. Fix: derive `aalt` recipes
with `alternates.simulate`, as HarfBuzz applies them, with SW-113.
SW-113 made our `aalt` one lookup: only older references still need it.

### SW-232 Kerning across scripts that no text sets (task)

Found in SW-192. Class kerning puts glyphs of several scripts in one
class, so the tables kern pairs such as Latin `A` with Greek `Ψ π τ`:
13,355 Roman / 12,932 Italic pairs on `master`, 19 % of each style's
kerning targets. A browser splits text into runs by script and
kerns within a run only, so no reader sees them; the diff counts them
"not reachable by text" and its `GPOS` gate compares their values.
Decide whether they stay: they cost class table size and hide real
pairs in the counts. Not urgent.

### SW-233 What "set or counted" leaves out of the reach counts (task)

Found in the review of SW-192 (#30). The report says every kerning
and mark target is set by a test or counted not reachable by text;
two kinds are neither, though the `GPOS` gate compares both by value:

- Glyphs with no recipe get no test and no count (`Layout`, pairs and
  marks skip them): the review counted 37, on `master` 11 per style
  occur in the pairs and marks tests are made from (`a.1`, `u.1`,
  `three.1`, the `.cn` marks, `_part.*`).
- "Composed" attachments (1,586 Roman, 1,511 Italic) are reachable:
  U+034F between base and mark keeps HarfBuzz from composing them.

Fix: count the first as "no recipe", try U+034F before calling an
attachment composed, and word the report as it then holds.

### SW-291 What `swinter diff` cannot see of a context rule (task)

Found in SW-113's review, by faults planted in the compiled Roman and
diffed with `--retag --cut calt --aalt` against the base. Its corpus
sets one or two characters and each feature's examples come from the
fonts' own rules, so a three-character context never shows, and a rule
a font lost takes its example with it. Five plants left no open record
(`ss03` without `->`; the colon rule without the `.tf` figures, with
`1:b`, with capitals; a hyphen raised before a figure);
`tests/test_contexts.py` now fails on each: `calt` and `ss03` are
pinned as compiled rules, `ss03-arrows.fea` to Inter's 36 statements,
and the colon is shaped over every pair of characters.

Left uncovered: any other feature's context rules (`frac`, `ordn`,
`locl`, `ccmp`) keep the blind spot; and `--cut` gives a kept rule's
loss the cause `cut`. A fix in the tool: examples of three and more
characters from both fonts' rules, and a statement of the kept
contexts that fails when one stops changing.

### SW-292 Proof page chips act by tag across a renumbering (bug)

Found in #35's review. The feature chips of `swinter proof` turn a
tag on in both fonts, so across SW-113's renumbering the `ss03` chip
shows round punctuation before and arrows after, `cv05` the straight
`l` before and the single-storey `a` after; the Italic `cv05` chip
carries the base's label and does nothing; the old tags are listed
too. Fix: pair the chips through `--retag`, as `swinter diff` does.

### SW-294 Switches that ignore their neighbours (bug)

Found in #35's review, all inherited from Inter (`master` the same):

- `ss01` and `ss02` with `tnum` give plain tabular figures, not
  circled or squared ones.
- With `sups` or `subs`, `12:30` keeps the full-size raised colon
  between small figures.
- Unused `cvParameters` name ids are 0xFFFF (`FeatUITooltipTextNameID`
  and two more); check what the specification takes for "none", 0 or
  0xFFFF.

### SW-295 What `join_aalt` leans on (task)

Found in #35's review; its synthetic fonts held both:
`swinter.aalt.lookups_of` reads the feature list only, not
`FeatureVariations`: an `aalt` swapped by a variation would not be
joined. The removal of the second lookup leans on `fontTools.subset`'s
`subset_lookups` to renumber every index; `tests/test_aalt.py` joins
two lookups beside a third on a small font, but checks no index.
Read `FeatureVariations` once a font has any; test the renumbering.

## Stage 1: make it Swinter

D-15 is decided. Four PRs, one at a time, each merged before the
next starts; then the tag `v0.2`. All four change what text looks
like or which switches exist, so each needs the maintainer's
approval of its visual list (D-18).

| PR | Issue  | Does                                  | Default text |
| -- | ------ | ------------------------------------- | ------------ |
| 1a | SW-150 | done: 16 features and their glyphs    | unchanged    |
| 1b | SW-18  | done: `l G a 1` by default            | changed      |
| 1c | SW-19  | done: square dots and quotes          | changed      |
| 1d | SW-113 | done: new tags, `calt` cut, `aalt`    | changed      |

Counts below: measured on `17d6cf74`. Glyphs reached: the fontTools
subsetter's closure of the variable fonts from every code point
outside the PUA, with the listed features, plus components in the
sources (`ufoLib2`). Rules: statements of the feature code, parsed
with feaLib (a class rule counts once).

Order: 1a frees the old tags `ss01`-`ss03` and drops the twins of
dropped glyphs (`udieresis.1.ss07`), which 1b and 1c would
otherwise carry. 1b before 1c: 1c's composites then sit on the
final letters (`ŀ ļ Ģ`). 1d needs `cv01` and `ss01`-`ss03` free.
`cpsp` for Cyrillic and Greek moved to SW-33 (Stage 2): the change
that turns it on, `languagesystem cyrl` and `grek`, also turns on
`mark` and `mkmk` there, and that needs SW-33's shaping tests first.

### SW-152 The compact `f` and `t` wait for the maintainer (task)

Old `cv12` and `cv13`: their features go (SW-150), their drawings
stay until the maintainer has looked at them as a start for SW-153.
18 glyphs per style: `f.1 fdotaccent.1 feng.1 t.1 tpalatalhook.1
tcedilla.1 tcaron.1 tcommaaccent.1 tdotaccent.1 tdotbelow.1
tlinebelow.1 tcircumflexbelow.1 tdieresis.1` and five `.1.ss07`
forms. Also in `dlig` (joined bars), dropped too.

- Since SW-150 they are in `public.skipExportGlyphs`, beside the 30
  `_part.*` there: kept in the sources, in no font, named by no
  feature, so no "unreached glyph" cleanup sees them.
  `tests/test_features.py` names them, so nothing deletes them by
  accident. Their kerning stays: 36 group members per style and the
  pair `public.kern1.r` / `t.1` (0); `fontc` leaves skipped glyphs
  out of `kern`.
- SW-19 squares their dots with the rest.
- Ends when he decides: a start for SW-153, or deleted.

### SW-261 `ª ℀ ℁ ⎀` keep their default `a` under `cv05` (task)

Found in SW-251. `cv11` turns every letter `a`, Latin and Cyrillic
(D-15's amendment), and `ᵃ ₐ` (`a.1.sups`, `a.1.subs`, as Inter's
switch did). Four symbols keep their `a`, as in Inter's switch:
`℀ ℁ ⎀` are built on `a.sups`, the tailed one since SW-18 (refitted,
D-38 call 5); `ª` is drawn (2 contours), Inter's double-storey `a`
(SW-210).

- `ordn` runs before `cv11` and sets `ª` for an `a` after a figure:
  with `cv11` and `ordn`, `1a` still gives the double-storey `ª`
  (HarfBuzz, #32's build: `one ordfeminine`; `cv11` alone gives
  `one a.1`).
- Twins would be composites of `a.1.sups`, refitted by SW-18's rule,
  and a single-storey `ª` (a drawing, or `a.1.sups` and the bar).
- The maintainer decides whether "every `a`" includes them; look at
  them with SW-210's `ª`.

The maintainer said fix (2026-12-02): every `a` includes them. `ª ℀
℁ ⎀` get single-storey forms under `cv05` (`cv11` above), and `1a`
with `ordn` and `cv05` gives a single-storey `ª`; upright only, as
the switch. After the dot job.

### SW-210 Kerning and composites of the new default letters (bug)

Found in SW-18 (#31), which made Inter's alternates of `l G a 1` the
default glyphs and took their kerning as Inter grouped them, with the
exceptions D-38 lists (`promoted-spacing.toml`). What Inter's
alternates bring, measured on the sources of `5ad74581`, Regular:

- The tailed `a` kerns as group `public.kern1.atail`: 23 pairs, where
  the two-storey `a` had 73 in `public.kern1.a`. `aT`, `aY`, `aW` are
  0 now (were -140, -151, -104). Its composites sit in three other
  groups: `á` and 31 more in `public.kern1.u`, `ấ ẩ` in
  `public.kern1.H`, Cyrillic `а ӑ ӓ` and the `.ss07` forms in
  `public.kern1.ltail`; `ɐ` in `kern1.e` and `kern2.t` (`master`'s:
  `kern2.m`). The accented tailed `l` kern on the right as `H`,
  `ƚ ł ɫ ɬ` as `t`.
- Composites built on the new letters with no switch of their own were
  refitted by rule (D-38, call 5): the fractions on `one.numr` and
  `one.dnom`, `ǉ`, `₲`, `Ⓖ` and the squared G, `ӓ`, `ą̊`, `⎀`, `℀ ℁`.
- 20 more `overlaps_bit` findings in the variable fonts (`½ ⅐ ⅒ ⅓ ⅕ ⅙
  ⅟` both styles, `⅑ ℀ ℁ ӓ ⎀` Roman, `⅛` Italic), in SW-45's rules of
  `accepted-lint.toml`: the new letters' own overlapping contours, not
  parts placed on each other. Contour areas less their union
  (`skia-pathops`, Regular) are the letter's alone: `½` and `one.numr`
  174, `ӓ` and `a`, `⎀` and `a.sups`. SW-45 sets the flags.
- `ª` and the superscript `ˡ` keep the old shapes, as `master` with
  the switches on does: no switch reached them. Look at them with the
  rest.
- The `ss07` forms of `ŀ ļ Ģ` and U+E247 (private-use `ŀ`, Regular
  advance 736 to 804) and the `ss06` squared G `🄶` now hold the new
  letters; `master`'s switches never set them so. `swinter diff`
  names it `promoted_twin`; look at them with the rest.

Redo the kerning of the tailed `a` with SW-22's redraw of its tail, by
measuring, not by copying a group; look at the refitted composites
then.

The dot job left it for SW-22 (D-38, decided). Since #39 the round `ä
ạ ȧ ǟ ậ ặ` are in `public.kern1.ltail` with their square twins (D-62).
`aT` is 0 where `nT` is -140; Fixel and IBM Plex Sans kern `aT` as
`nT` (-149), Roboto, Noto Sans and Geist do not kern it.

### SW-211 `swinter diff` cannot see a part in a merged static outline (bug)

Found in SW-18. `promotions.redrawn_composites` finds a refitted glyph
that the build decomposed (`₲`: `G` plus a bar) by looking for the
promoted glyph's contours, moved as a whole, in its outline. The
static fonts remove overlaps, which merges the `G` with the bar
(`swinter.overlaps`), so the static diff leaves `₲` open in all 36
fonts and `⎀` in 14 of the 18 upright ones: 1,334 records on #31's
head (`₲` 36 outlines, 25 advances, 829 marks, 24 gate records of its
anchors; `⎀` 14 outlines, 392 marks, 14 gate records) and
`xAvgCharWidth` in `SwinterDisplay-Bold`, which `₲`'s width moves
across a rounding. The variable diff explains both
(`promoted_composite`).

- Fix: prove it as regions, not contours: the font glyph is the
  promoted part united with the rest of the reference glyph less the
  part it replaced (`skia-pathops`, which the build has). Exact, and
  the offset of the part must be found first.

The maintainer said not now (2026-12-02): do not start or offer it
until he asks or a PR is blocked by it.

### SW-273 `swinter diff` cannot see scaled or turned parts in static outlines (bug)

Found in SW-19, as SW-211. `promotions.redrawn_composites` finds a
part the build decomposed when it is scaled or turned
(`period.numr` on `period` at 0.8, `¿` on `?` turned) or stacked on
a redrawn glyph (`Ǡ` on `dotmacron.lc`), by mapping the part's
contours. The static fonts remove overlaps, which moves start points
and merges contours, so the static diff leaves 13 glyphs open
(`dotmacron.lc dotmacroncomb.uc period.numr period.dnom ¿ ‽ ⸘ Ǡ ǡ
ǡ.1 Ȱ ȱ`, and `¡`, D-41): 289 outline records over the 36 fonts on
#34's head. The variable diff explains all but `¡`. Fix with
SW-211's region test.

The maintainer said not now (2026-12-02): do not start or offer it
until he asks or a PR is blocked by it.

### SW-276 A mark over a stack of marks (bug)

Found in the review of #34; both as on `origin/master` (HarfBuzz:
the same positions there). A third, the quote before `ї`, went with
SW-20 (#38):

- A further combining mark on `Ǡ ǡ Ȱ ȱ Ȫ ȫ` lands on the stack, gap
  0: it hangs on the letter's `top`, below the dot and the macron.
- `ё ӓ ӧ` + U+0301 is not attached at all: the acute sits after the
  letter.

### SW-290 Look at the switches SW-113 rebuilt (task)

SW-113 renamed the switches to D-15's tags, cut `calt` to the
colon of `12:30`, moved the arrows to `ss03` and wrote `aalt` anew;
its calls are D-45 to D-49. `swinter diff` names the two kinds of
change (`known-causes.toml`): `cut`, text set as the base with `calt`
off, and `aalt_relisted`, each glyph its own list. Look at both with
the maintainer: the raised signs he loses in default text (`(HH)`
`H-H` `3+4` `FAQ: Yes`), the arrows behind a switch, the lists a
glyph palette shows. Ends with his word on D-45 to D-49.

Looked at 2026-12-02: D-45, D-46, D-47, D-49 accepted. Open: D-48,
which colon rises, waits for D-50, automatic casing (SW-297).

Nine records per font stay open without a cause, by design: six for
the feature list gaining `ss03`, one for its name "Arrows", and two
for `<-0` and its private-use `less.case` twin (U+E097) with `ss03`
on. The base's `calt` raised `<-` before a figure (`less.case
hyphen.case zero`); head sets `less hyphen zero`, `ss03` with `case`
the raised form. It is the cut, not an arrow: `<-` before a figure is
no arrow in either. The diff gives no cause to a test of a feature
the base lacks.

`ss03` alone sets the low arrow between capitals and figures (`A->B`,
`1->2`: `arrowright`), where the base's `calt` set the raised one
(`arrowright.case`); `ss03` with `case` sets as the base did (9,330
strings, #35's review).

### SW-300 `(j [j {j` touch at Black (bug)

Found in the dot job's measurement; not dot work: the hook of `j`
reaches under the bracket. Least horizontal gap (`swinter shape`), at
`wght` 400 / 700 / 900: `(j` 135 / 50 / -22, Display 65 / 4 / -49;
`[j` and `{j` 155 / 79 / 14, Display 81 / 24 / -26; the Italic within
1 unit. `(i` has 148 at Black. As on `v0.2` and in Inter. A kerning
pair of the opening brackets with `j`'s group, or a look at the hook;
test first.

### SW-302 What the wide dieresis of Latin `ï` leaves open (task)

Found in #38. Latin `ï Ï` keep Inter's wide dieresis (D-54), 616 wide
on an advance of 496 at Regular. Least distance between the inks, any
direction, at `wght` 100 / 400 / 700 / 900:

- `ï)`: 180 / 71 / 8 / 0, Display 102 / 18 / 0 / 0: it touches from
  Bold, as in Inter. A pair of `ï` with the closing brackets would be
  the fix, by the floor of D-55. `ïï` (held apart by +340), `ÏÏ` and
  `Yï` are pairs no language sets.
- A quote beside it went with #39: 100 units at the least, 80 in
  Display (D-67).
- `ΪΪ` touches at Black, where the narrow dieresis is 46 units wider
  than `Ϊ`'s advance; no language sets it.

The quote before `ϊ` went with #39: 80 units at the least (D-66).

### SW-303 `swinter diff` has no name for what the dot job did (task)

Found in #38: its 2,908 open records in the variable Roman carry no
cause. Three kinds the tool could name, each checkable as
`switched_back` is:

- A new round twin that is the base's default glyph, point for
  point: 31 `X.round` (D-56), found as glyphs without a counterpart
  and as `ss04` and `aalt` tests that differ. #38 proved it on the
  sources: 372 of 372 twins equal their glyph at `d4b003b2`.
- A composite the build decomposes: 10 letters whose part is not
  exported (`dieresiscomb.narrow`), the capital `¡`, and `Ͼ Ͽ ʘ`,
  whose dot is scaled in the Black masters, so they are simple glyphs
  at every weight. 14 "component depth" records and 6 flag counts.
  The ink is the same but for rounding: in 5 light static fonts
  points of `Ͼ Ͽ ʘ` move by 1 unit, where no master scales the dot.
- Kerning that follows from a regrouping: `ї Ї ϊ Ϊ` kern as `і І ι Ι`
  now (D-53); 1,393 kerning and 471 mark records in the Roman, each
  a pair with one of the 8 letters and twins.

#39 has two more, 6,098 open records in the variable Roman, none with
a cause:

- A round glyph that took its square twin's advance, its ink moved by
  half the change (D-61): 25 advance and 33 outline records in the
  Roman, 44 and 50 in the Italic. A glyph built on one of them and
  held in place is the same ink to 1 unit of rounding between the
  masters (`comma.round` on the round quote): 24 glyphs.
- Kerning that follows from a group joined or a pair copied to a twin
  (D-62): 3,600 kerning, 531 `GPOS` and 127 mark records in the Roman
  name a round glyph. #39 proved them on the sources instead: no
  glyph pair kerns otherwise in the two families.

#40 has 2,635 open records in the variable Roman and 2,511 in the
Italic, none with a cause; each kind could be named and checked:

- An outline that follows a part: 275 glyphs in the Roman, 267 in the
  Italic, every one built on `dotaccentcomb`, `dieresiscomb` or the
  narrow dieresis, or one of the 19 that draw the dot again.
- A mark set on a `top` that followed its dot: 1,963 mark records in
  the Roman (1,863 in the Italic), 120 `GPOS` records of `mark` and
  `mkmk`, and the 5 shaping records, a soft-dotted letter and an
  accent with `ccmp` off.
- Kerning a floor found anew: 165 kerning (149) and 105 `GPOS`
  records, each a pair of `ї ϊ ΐ ï` or a round twin of them.

#41 has 12,558 open records in the variable Roman and 12,335 in the
Italic, 206,428 in the 36 static fonts, none with a cause; 2 more per
font, the `name` ids with the commit, are accepted. It named each
open one by program, from the sources of base and branch; the tool
could do the same:

- An outline or an advance whose glyph draws otherwise in the
  sources, parts followed: 78 glyphs and the 2 advances per style.
- Kerning whose very glyph pair kerns otherwise in a master of the
  sources, pair names opened to their glyphs: 11,304 kerning and
  1,153 `GPOS` records in the Roman (11,146 and 1,088), 14,756 glyph
  pairs (14,468). A kerning test with a straight quote may differ by
  the advance alone.
- What follows from those: 21 mark records of the round `Ŀ` per
  style, `OS/2 xAvgCharWidth` in 2 static fonts and `hhea
  minRightSideBearing` in 5, set by the four dots above.
- The build names the glyphs anew: `Tcommaaccent` is `uni021A` in the
  fonts and the sources' `uni021A` is `uni021A.1` (SW-331), so a
  record's name is found by the glyph's place in the order, not by
  `public.postscriptNames`.

### SW-304 The serif `Ï Ї` are in no kerning group (bug)

Found in #38, from Inter. `I.1` (`cv02`) is in `public.kern1.H` and
`public.kern2.B`; `Idieresis.1`, `Yi-cy.1`, `Idieresisacute.1` and
their round twins are in none, so `ТЇ` or `ЇА` with `cv02` have no
kerning where `ТІ` has. Three stray pairs name the serif `Ї`:
`Yi-cy.1.round` before and after `public.kern*.idieresis`, +140, and
in the Italic `Yi-cy.1` after it; they kept the wide dieresis of `ï`
off it, and it carries the narrow one since #38. Give the serif
letters `I.1`'s groups and drop the pairs; a kerning change for the
maintainer's approval.

Since #39 the two pairs the round glyph had alone are gone (D-62).
Left: the Italic's `public.kern1.idieresis` before `Yi-cy.1`, now
on both twins.

### SW-320 Quote pairs and the rare letters with a mark (bug)

Found in #39, which keeps a quote off the mark of a letter (D-67) and
a level under the pairs it gave the square quotes (D-63), both for
the letters most text is set in: Latin to Extended-A, Greek with
tonos, the Cyrillic of the Slavic languages. The rest, least distance
between the inks (`scripts/dot_kerning.py`, `Inks`), the sources:

- Inter's own pairs of the square quotes, as on `v0.2`: a quote before
  a polytonic Greek capital with a mark at its left takes `A`'s pair,
  and `Ἀ Ἁ Ἂ Ὰ ᾈ` touch it in every master. 79 encoded glyph pairs
  under the level at Regular, 15 touching; 121 and 45 at Display
  Black.
- The new pairs, for Vietnamese, Latin Extended-B, IPA, polytonic
  Greek and the Cyrillic of other languages: 13 to 21 encoded glyph
  pairs under the level per Roman master, none touching. The closest:
  `’ȁ` 91 at Display Regular and 11 at Display Black, `ứ“` 151 at
  Regular and 111 in Display, `’ҷ` 95 at Display Black.

D-67's floor for these letters too: `WRITTEN` in the script names the
ranges; Vietnamese and polytonic Greek first.

### SW-321 `T.` kerns less than in any reference (task)

Found in #39's measurement, from Inter; not dot work. Kerning at a
capital height of 1490, Regular, `T.` / `Y.` / `P.` / `F.`: ours -69
/ -69 / -81 / -81, at every weight but Black. Roboto -223 / -216 /
-332 / -239, Source Sans 3 -241 / -207 / -254 / -163, PT Sans -217 /
-228 / -277 / 0, Geist -210 / 0 / -231 / -168, IBM Plex Sans -171 /
-128 / -213 / -171, Fixel -149 / -213 / -277 / 0, Noto Sans -125 /
-125 / -271 / -125. A look with the maintainer, then measured pairs;
with the letter work or Stage 7.

### SW-327 The stem of `j` is a unit wider than that of `i` (bug)

Found in #40, from Inter. `jdotless` in the Regular masters: its stem
runs from 157 to 338, 181 units; `idotless` has 180. The dot of `i` is
180 (D-68) and stands flush on the right edge of `j`'s stem, a unit
inside its left. Thin, Black and the Display masters agree to the
unit. Move the left edge to 158 when `j` is next touched; the test
allows `j` its unit (`tests/test_dot_rules.py`, `FLUSH`).

### SW-328 The turned comma of `ģ` is Inter's wedge (bug)

Found in #41, from SW-19. `gcommaaccent` carries
`commaaccentrotate.cn`, a drawing of its own, 10 points, that SW-19
did not square: 328 units long in Thin and 423 at Regular, a wedge.
The comma below `ķ ļ ņ` is the square comma at nine tenths, 422 long
from Thin to Regular since D-77, so one Latvian line sets two kinds.

`ģ` has no round twin: both families set the wedge.

- Fix, a visual change for his approval: the turned comma is the
  comma below, turned round, its foot where the wedge's is; the
  wedge stays as the round twin. 1 part, `ģ` and a new twin.

### SW-329 What the floor of a quote and a letter leaves out (task)

D-76 keeps a quote 100 units, 80 in Display, from every letter and
figure the fonts encode, 1,551 glyphs with the forms of `cv01` to
`cv05` (`scripts/dot_kerning.py`, `letters_of`, `BEFORE`, `AFTER`).
Not eased:

- A letter before a low quote or a reversed one, which no language
  sets. Since #41, against `a70f0f32`, at each 100 of `wght` and
  `opsz` 14, 23, 32, default text (none with `ss04`): 10 glyph pairs
  in the Roman and 20 in the Italic touch at one place each, that
  stood 0.1 to 9.4 units apart: `ɋ ʐ ɀ ʠ ḻ` before `‚ „`, in the
  Italic `ɖ ɭ ɳ ʯ қ` too. 18 glyph pairs (24) come newly under 40
  units, `ṯ‚` 27.5 at `opsz` 23 Thin the closest; `ǂ‛` 10.3 at
  Display ExtraLight. From Inter, older: `J‚` touches at Display
  Black.
- A quote beside a sign that is no letter or figure: brackets, `¿ ¡`,
  the dashes, currency, another quote, the modifier letters. Not
  measured.
- `⅟`, whose bar is drawn 400 units past its advance.
- The forms other switches give: tabular and old-style figures,
  superscripts, `zero.slash`, capitals' punctuation under `case`.
  Not measured.
- The primes `′ ″`, their own drawings and groups. Not measured.

Sweep each with `Inks`, as `floors` does for the letters; ease what
a language sets.

### SW-330 The raised dots of Thin are short bars (task)

From D-74 and D-82, for the maintainer's eye. The middle dot, the
Greek raised dot and the dot of `ŀ Ŀ` are the full stop, 56 by 196 in
Thin and 58 by 216 in Display Thin: `paral·lel`, `coŀlegi`, `A · B`.
Read at 14 px and large they are the dots of the line; alone between
two words the bar is nearer to a short dash stood up than to a dot.

- If he wants a dot there: `periodcentered` keeps Inter's square, 90
  by 90, as a part of its own, as `ʘ Ͼ Ͽ` do; the colon and the
  semicolon stay with the full stop.

### SW-331 `Ţ` kerns apart from `T`, and takes `Ț`'s name (bug)

Found in #41, from Inter. Two things about `Tcommaaccent`, U+0162:

- It has pairs of its own beside its group's, `T`'s: before the group
  of `u` -69 from Thin to Regular in both sizes, where `T` has -151
  and -190 to -220, and `T`'s value in the Black masters; before `z`
  and the hyphen -69 for -93 and -151; before `x` -69 at Black for
  -11. `Ț`, U+021A, kerns as `T`. D-76 gave `Ţü` a floor from its own
  pair. Likely a slip of Inter's: drop the own pairs so `Ţ` kerns as
  `T`; a kerning change for his approval.
- `public.postscriptNames` names it `uni021A`, the code of `Ț`; the
  build then calls the sources' `uni021A` `uni021A.1`. Both render
  right; a tool that maps names through the lib does not (SW-303).
  Name it `uni0162`.

### SW-333 The floor sweep is near a third of the tests' time (task)

Since #41 the floor is kept for 1,551 letters and figures beside the
quotes, at 27 places per style: `scripts/dot_kerning.py --floors` 54
s (15 s before), `tests/test_floors.py` 43 s of `pytest`'s 146. Both
cut each glyph to the segments near the other's box before they
measure; without that the run was 64 s for 468 letters.

- Next, if it grows: one pass that finds the pairs whose boxes come
  within 1.5 floors, and only those are settled and tested.
### SW-297 Automatic casing (task)

Waits for D-50. Since D-15 (SW-113) `calt` raises only the colon of
`12:30`; the maintainer may bring Inter's raised signs back, fixed and
on by default. Build what D-50 decides; D-48 follows from it.

Takes SW-155 (a lower hyphen) with it: a lower hyphen makes the rule
more needed. On a scale from the x-height middle (0) to the capital
middle (100), our plain hyphen sits at 41, the brackets at 49; Nimbus
Sans' hyphen at 14. A visual change for his approval.

### SW-298 The stage plan still holds what the dot job took (task)

Found 2026-12-02. `general-plan.md`, "Stages", puts `зʼї` in Stage 2
and the `i` dot in Stage 4. The dot job (SW-296) did both before
Stage 2 (SW-20, SW-41, SW-55 and SW-23, closed in #38). Bring the
table in line when the maintainer
confirms the change of direction (`general-plan.md` changes only on
his word).

### SW-299 Stale lines in `issues.md` (task)

Found 2026-12-02, left as they were:

- "Stage 1: make it Swinter" still reads as work to do: "Four PRs,
  one at a time ... then the tag `v0.2`", and its table. Stage 1 is
  done and tagged.
- SW-48: "SW-150 deleted them with `cv11`", "`cv16` maps `а ӑ ɐ` but
  misses `ӓ`": `cv16` is gone (SW-18), the single-storey `a` is back
  as `cv05` with `ӓ` (SW-251, SW-113).
- SW-261's body names the switch `cv11`; it is `cv05` since SW-113
  (its heading is fixed).

### SW-151 Remove the kerning that fuses `ff` and `ft` (task)

The maintainer, 2026-12-01: "i don't like this effect at all,
honestly. i would remove it completely", and on order, "kernings is
a quick fix". On his word only, "not now, but soon". No ligature
and no fused option either (D-15 drops `dlig`). Width and side
space are later: SW-153.

- No ligature is involved: the bar pairs are kerned. On the build
  of `babc1f19`, Regular: `f` has side bearings 20 and 32; `ff` is
  kerned -80 (ink gap 20), `ft` -70 (gap 30), `tt` not at all (gap
  92).
- Group pairs `public.kern1.f`, `.t` with `public.kern2.f`, `.t`
  (`ff ft tf tt`), sources at `17d6cf74`: Thin -30 0 -40 0, Regular
  -80 -70 -50 0, Black -90 -90 -80 -40, Display -60 -70 -20 -70;
  Italic as Roman. Measure every master.
- Every pair where two bars meet, other scripts too: the `t` groups
  also hold `ŧ`, `ʇ`, `τ`, `π`, `ӻ` and the tailed `ł`; find each
  pair of bar glyphs, not only `f` and `t`.
- Show him the gap at two or three sizes to choose from, in every
  master.
- Meets SW-150 only in `groups.plist` and `kerning.plist`.


### SW-360 `G` is not kerned against `A T V X Y` since #31 (bug)

Found 2026-12-10, while the trim's tools were built (SW-362). Every
master holds 7 pairs on `public.kern1.G`, a group no master has since
#31 (`0496fbc3`) made the spurred `G` the default: they kern nothing.
Regular: `A` -46, `T` -61, `V` -46, `X` -11, `Y` -46, `idblgrave` 0,
`idieresis` 69. Kerning `G` again is a visual change, for the
maintainer's approval; `scripts/restore_glyphs.py` leaves the dead
pairs out of a restore ("dead pairs left out").

### SW-361 `_part.bottom_rthook_uc` is unused in the Italic (bug)

Found 2026-12-10 (SW-362). The 6 Italic masters keep the part, every
designspace skips it, and no Italic glyph holds it; the Roman builds
on it. Delete it from the Italic, or find the glyph that lost it.

### SW-366 The cut takes a whole line of two statements (bug)

Found 2026-12-10 in #42's review. `swinter.trim.cut_features` reads a
line as one rule: `sub a by b; sub alpha by beta;` goes whole when
`alpha` is cut, and `sub a by b;` with it, unseen. No feature file
holds such a line today. Fix: a line of more than one statement that
names a cut glyph is a problem, for a hand.

### SW-367 `--trimmed` with `--promoted`, `--retag` or `--cut` (risk)

Found 2026-12-10 in #42's review. `swinter diff --trimmed` is tested
alone. With a promotion, a retag or cut rules, the expected font and
the excuses of `shaping.EXCUSES` meet in ways no test sets: a promoted
switch may excuse kept text a trim changed. Test each pair, or refuse
them together until then.

### SW-369 A partial restore leaves the record wrong (bug)

Found 2026-12-11 in #42's second review (`record_check.py`). `latrare`
restored before `greek`: the Roman `lambda` comes back with U+03BB
while `greek`'s entry still lists it, the Italic lacks it, and nothing
is printed. `pua` restored first: 7 private-use code points move to
other entries without their `unmapped` mark. Before the first restore.

### SW-370 A restore across revisions loses real pairs (bug)

Found 2026-12-11 in #42's second review (`x3`). With entries completed
by hand across revisions, 9 real kerning pairs per master are lost
(`‴` before `δ`, `θ`); only "9 pairs waiting" in a count line shows
it. Name each pair that waits, and for what. Before the first restore.

### SW-371 A restored glyph on a skipped part is built flat (bug)

Found 2026-12-11 in #42's second review. A glyph that comes back on a
part a still-cut group skips is decomposed by the build: `latrare`
without `marks` gives 16 such glyphs, `uni0214` off by under half a
unit at Black Display. `swinter diff` reports it; the hand list does
not name it. Before the first restore.

### SW-372 A part comes back with its character, unprinted (question)

Found 2026-12-11 in #42's second review. A part returns with its code
point whichever group brings it: `polytonic` alone brings 8 of
`greek`'s letters, `ɩ` of `ipa` and 22 private-use code points; a cut
does the opposite. Print it; the rule is the maintainer's call when
the first group comes back. Before the first restore.

### SW-373 88 cut glyphs that kept text reaches (task)

Found 2026-12-11 in #42's second review (`reach.py`). Of the cut
glyphs the subsetter's closure says kept text reaches, 58 show only in
records filed as following (under `aalt` where looked), 30 in no
kept-text record at all. Check each once. Before the first restore.

### SW-375 `swinter proof` holds every diff report whole (bug)

Found 2026-12-11 in #43's review. `load_reports` reads each `swinter
diff` JSON whole; the trim's 36 static reports hold 3.8M open
differences. Its page was built under `ulimit -v 20000000`: 2 min 6 s,
peak resident 15.0 GB (`/usr/bin/time -v`); at 12 GB it runs out of
memory. The page draws no static glyph: read the static reports as a
stream and keep their counts.

### SW-376 The kept groups are in prose only (task)

Found 2026-12-11 in #43's review. `trimmed.toml` holds the cut groups;
the kept ones, `living` (D-109) and `greeksym` with `Ω Δ μ` (D-110),
were a script outside the repo. No record a tool reads says which
letter stays for which language, so a restore or a new cut cannot
check it. Record them too, `living` with its languages and
Hyperglot's version, and test that each language stays written.


## Stage 2: shaping

### SW-33 Marks do not attach on Cyrillic and Greek (bug)

Inter registers `mark` and `mkmk` (and `cpsp`) for `DFLT` and `latn`
only; its `cyrl` and `grek` script records hold `kern` alone. HarfBuzz
picks the `cyrl` record for Cyrillic text, so combining marks stay at
their default place: `а` + U+0301 (the Ukrainian stress mark) gives
the acute an offset of (0, 0), where Latin `a` + U+0301 composes or
attaches. Same in Inter and the port. Check with `hb-shape`, fix the
`languagesystem` lines of the feature code, test first. Related:
`rsms/inter#871`.

The same lines bring `cpsp` to Cyrillic and Greek (D-15): `cpsp`
is registered for `DFLT` and `latn` only. Naming `cyrl` and `grek`
in the feature code turns it on there (feaLib on a copy, 2026-12-01;
not tried with `fontc`). So `cpsp` ships in this PR, not in Stage 1.

Measured 2026-12-01 with Hyperglot 0.8.2 on Inter's fonts (living
languages, primary orthography, base characters): of 605 languages
that have all their letters, 29 fail its mark attachment check, the
same in Roman and Italic.

- Greek, both: Modern Greek (13.4 million speakers), Pontic Greek.
  By this check Inter supports no Greek language.
- Cyrillic, about 10: Evenki, Dido, Bezhta, Nanai, Khinalugh, Archi,
  Gilyak, Itelmen. Ukrainian, Russian, Bulgarian and the other large
  ones pass: they need no unencoded letter + mark.
- Latin, 20: Zapotec, Buamu, Kom, Ifè, Navajo, Southern Nuni, Lyele,
  Kako, Marshallese and others. `latn` has `mark`, so these have
  another cause, not looked at: probably base letters without the
  anchor.

From SW-275 (closed into this one, D-60): the stress mark on `ї` is
the same bug, not a dot problem. `ї` + U+0301 or U+0300 (stress in
Ukrainian dictionaries) leaves the accent unattached, 168 units
behind the letter (HarfBuzz: offset 0, 0), as after `е ё`. `ї Ї` have
their `top` anchor on the dots, the narrow ones since #38: once marks
attach on `cyrl`, the accent stacks over the dots as on `ä` (146
above them). Check `ї́ ї̀ Ї́` in this issue's test, text and Display,
Roman and Italic; nothing to draw.

### SW-111 `cv08` skips plain Greek, `Ĳ`, `Ӏ` and roman numerals (bug)

`cv08` (I with serifs) maps `I` and polytonic `Ἰ Ἱ …`
(`uni1F38.1`), but not `Ι Ί Ϊ`, `Ĳ`, `Ӏ` (U+04C0) or `Ⅰ Ⅱ …`
(`hb-shape`, Roman). Add the missing glyphs and rules, every master.

### SW-112 Capital `Ţ` has no `locl` rule and a swapped name (bug)

The source glyph `Tcommaaccent` is U+0162, `T` + `cedillacomb`;
`uni021A` is U+021A, `T` + `commaaccent`. Their production names
collide: `Tcommaaccent` is built as `uni021A`, the real U+021A as
`uni021A.1` (cmap of the variable fonts). `locl` for `ROM` and `MOL`
maps `Scedilla`, `scedilla`, `tcedilla`, not the capital `Ţ`. Rename
the glyph (`Tcedilla`), then add `sub Tcedilla by uni021A;`.

### SW-154 `@Uppercase` misses four capitals (bug)

Found 2026-12-01 in the feature audit (variable fonts of
`babc1f19`). The class lacks U+021A `Ț`, U+212A (Kelvin sign),
U+212B `Å` (Angstrom sign) and U+2183 `Ↄ`. `cpsp` reads it, so they
get no capital spacing (`calt`'s use goes with SW-113). It is frozen
code from Glyphs (SW-32): check it against every capital of the font
in a test.

### SW-156 `cpsp` widens capitals in mixed case too (task)

`cpsp` is one rule, `pos @Uppercase <16 0 32 0>`: +32 units per
capital, 1.6% of the size, with no context, so in "Hand" the `H`
gets +32 too. The application decides when to turn it on (InDesign's
All Caps is reported to; Chromium does not for `text-transform:
uppercase`); a context would be our own choice. Decide with SW-33,
which brings `cpsp` to Cyrillic and Greek.

## Stage 3: outlines

### SW-21 Badly snapped outlines (bug)

Agents reported points that miss the grid or the alignment zones.
Verified 2026-11-30 (#8): real, in every class. Start with a lint
report by class over the whole font (SW-42), then fix class by class.
Skip glyphs that Stage 4 redraws or Stage 1 drops.

Measured with `swinter.render.checks` on every glyph's own contours
(components are not followed), thresholds in that module. Findings /
glyphs that have one; "almost" is `almost-straight`, "extreme"
`missing-extreme`, "tiny" `tiny-segment`:

| Master        | off-grid | near-line | almost  | extreme | kink  | tiny   |
| ------------- | -------- | --------- | ------- | ------- | ----- | ------ |
| Thin          | 50/13    | 269/166   | 552/193 | 67/34   | 62/42 | 24/18  |
| Regular       | 17/4     | 170/82    | 206/104 | 40/21   | 0     | 4/3    |
| Black         | 8/3      | 98/55     | 617/186 | 54/28   | 61/39 | 8/7    |
| Display Thin  | 50/12    | 197/118   | 533/183 | 36/16   | 56/36 | 115/83 |
| Display       | 40/7     | 119/61    | 408/160 | 29/14   | 17/12 | 92/66  |
| Display Black | 29/9     | 126/59    | 609/185 | 42/22   | 59/37 | 95/67  |

Italic: the three Display masters have 1,539, 1,962 and 1,937
off-grid points (107, 127 and 132 glyphs), the text masters 88, 35
and 107. Every Italic master has about 1,300 missing extremes in
about 400 glyphs: slanted outlines keep the upright nodes, likely
meant. `almost-straight` skips near-vertical lines in Italic.

The smooth flag of a point differs between the masters of 87 roman
glyphs (`D`: smooth in some masters, a corner in others). The build
ignores the flag; an editor does not, and a kink check reads it.

Looked at with `swinter render GLYPH -m all --focus pN`, each visible
at 6 to 60 pixels per unit:

- `c`, Thin: points 4, 5, 15, 16 are at (934.79, 242.34), (924.78,
  224.33), (918.78, 895.66), (930.19, 875.95); the five other masters
  are on the grid.
- `ampersand`, Display Thin: 22 of its points are off the grid, e.g.
  (360.93, 711.7); the other masters none.
- `section`: points 6 and 7 are 2 units apart in Thin, 1 unit in
  Black and in all three Display masters, not in Regular. The curve
  from point 58 rises 10.4 units above both its ends in Regular and
  Display, 37.5 in Thin, with no node at the top.
- `a`: the bowl's lowest point is at -24 / -26 / -18 in Thin / Regular
  / Black and -16 / -16 / -19 in Display, where the zones end at -16 /
  -24 / -24 and -16 / -24 / -24: 8 units outside the zone in Thin, 2
  in Regular. Thin has a smooth point (24) 1.05 units off the line
  through its handles.
- `S`, Regular: bottom at -26, 2 outside the zone; Thin: bottom at
  -24 and top at 1512, 8 and 6 outside.

The zones of the two Thin masters are the largest class. They are 16
units deep, the round shapes go further: in Thin 66 bottoms end 4
below the baseline zone and 42 end 8 below it, 70 tops end 4 above
the cap zone; Display Thin 52, 15 and 51. In Regular and Black the
zones (24 deep) hold the commonest depths, -20 (72 and 82 points) and
-24 (27 and 11); 8 and 18 bottoms end 8 below them. D-22 decided it
in two steps: the Thin zones go to 24 (SW-60, no outline moves);
then, here, the overshoot of round shapes is made consistent within
each master (Thin has bottoms at -16, -20 and -24), a visual change
with its own approval. `near-line` also catches shapes that
pass a line by accident (a mark 3 above the cap zone): look before
fixing.

### SW-50 Degenerate segments make loops in the variable fonts (bug)

Found in #10 (SW-44). Some master segments have their handles the
wrong way round: Inter Thin `iota`, from (430, 47) to (422, 45), has
the handles (422, 45) and (430, 47): a straight line that stops and
goes on. `fontc` converts the curves of all masters to quadratics
together, and there the segment becomes a loop of 0.08 unit² that
winds backwards. The variable fonts carry these loops; the static
build drops them since #10 (`swinter.overlaps`). Cut at the 36
static locations, loops are in: Thin and Thin Italic `iota`, `pi`,
`l.ss02`, `uni026C.ss02` (and 37 composites on them); Bold Italic to
Black Italic and the Display ones `s.sups`, `uni1DE7` (0.001 to 1.06
unit²). Inter's own static fonts have the same specks inside one
contour (0.5 to 0.67 unit², `s.sups` and `uni1DE7`, Display Black
Italic). Fix in the sources, with SW-21: place the handles on the
segment, then the loops leave the variable fonts. A visual change of
the variable fonts.

2026-12-01, the maintainer: fix it completely, the drawing there is
sloppy anyway. So not only the segments that loop at the 36 static
locations: every segment of this kind in the 12 masters, until the
static build finds no loop to drop.

### SW-51 Pinholes and hairline gaps from Inter (bug)

Found in #10, also in Inter's own static fonts. `ɦ` and `ɧ` have a
counter of 1.35 x 3.18 units (2 unit², Inter ExtraLight) to 4.9 x 7.9
(14 unit², Light Italic) where the hook meets the stem, in the text
Italics and ExtraLight. Display Italic `Ɵ`, `ϴ`, `Ө`, `Ѳ`: the bar
ends 0.07 units short of the bowl at (1283, 664), so its two counters
are one contour (the `contour_count` rule of SW-10). Invisible at text
sizes; a speck under hinting and at large sizes. Fix in the sources:
close or open them for good.

## Stage 4: Latin

### SW-22 Redraw `R`, `a`, `Q` (task)

The tail of `a` and the leg of `R` are one job and one PR, their
curves in one rhythm (the maintainer, 2026-12-01). `Q` may follow on
its own.

- Research first, then draw. The classic Swiss fonts have two kinds
  of tail: kind 1, as in Nimbus Sans and TeX Gyre Heros; kind 2,
  subtler, which he sees in Roboto's `a` and Geist's `R`. Show both
  kinds over ours across the weights (`swinter compare`), let him
  choose, then draw. Outlines from open fonts only.
- Light weights keep the tailed `a` of Inter's `cv16`, the default
  after SW-18: "'a' that inter has in cv16 tail is fine for lighter
  widths, i would keep it." Bolder weights get another tail, "and it
  should rythme with R tail curvature".
- `Я` is drawn as its own shape in the same job, never a mirrored
  `R`: "i wouldn't do Я as R, it's a diferent letter. when we write
  it with a pen leg has different curvature than R, so it's not just
  mirror letter".
- Inter's own `R` (straight leg) stays as an option, a new `cvNN`
  (D-15): "R should have feature that makes it like in normal
  Inter".

References: Nimbus Sans, TeX Gyre Heros (both installed on the build
machine), for looking only. Dependents to carry along: `Я` (in
rhythm, not mirrored), `æ`, accented forms, `ª`, superscripts, small
caps.

Measured 2026-11-30 (#8): the Regular master against Nimbus Sans
Regular scaled by 2.048 to our 2,048 units per em, with `swinter
render R a Q --ref FONT --cut ...`; "ours / Nimbus Sans". TeX Gyre
Heros Regular gives the same boxes for `R` and within 17 units for
`a` and `Q`. Proportions first: cap height 1490 / 1493, x-height 1118
/ 1073 (ours is 4.2% taller), `H` stem 190 / 190, `H` bar 168 / 168.

`R`:

- Advance 1318 / 1479, ink width 1076 / 1200, side bearings 180 and
  62 / 190 and 88.
- Stem 190 / 190; top bar 167 / 168; middle bar 169 / 168, at y 578
  to 747 / 643 to 811, so the counter is 576 / 514 high.
- Bowl: 1018 / 1139 wide from the stem's left edge, stroke at its
  widest 189 / 197.
- Leg, the main difference. Ours is a straight diagonal: from y 671
  (x 676 to 890) to the baseline (x 1036 to 1256), 218 wide along a
  horizontal cut, 28.6 degrees off the vertical. Nimbus Sans has a
  curved leg that turns vertical: 228 wide at y 600, then 183 to 196
  wide with its left edge at x 1113 to 1122 from y 450 down to y 150,
  and a foot that flares right at the baseline (x 1157 to 1391, 234
  wide).

`a`:

- Advance 1150 / 1139, side bearings 90 and 158 / 86 and 43, ink
  width 902 / 1010.
- Top 1132 / 1104, bottom -26 / -47.
- Stem 180 / 170 wide at y 745. Ours ends square on the baseline (x
  823 to 992). Nimbus Sans ends in a tail to the right: ink from x 813
  to 1096 at y 60, 129 beyond the stem's right edge.
- Arm at the top left: ours ends in a slanted cut from (122, 867) to
  (296, 811); Nimbus Sans in a flat one, lower: its underside is at y
  756 at x 250, ours at 825.
- Bowl counter, as a box: 271 133 812 559 / 264 102 797 530; strokes
  top 162 / 158, bowl top 151 / 140, bowl bottom 158 / 147.

`Q`:

- Advance 1566 / 1593, side bearings 122 and 122 / 78 and 74.
- Bowl (`O`): 1322 / 1442 wide, y -20 to 1510 / -47 to 1518; side
  strokes 185 / 190, top and bottom 176 / 168.
- Tail. Ours is its own contour, a bar with flat ends from y 466
  inside the counter (x 722 to 918) to y -140 (x 1180 to 1376), 197
  wide, 37 degrees off the vertical; it stays 68 units inside the
  bowl's right edge. Nimbus Sans: shorter and flatter, 50 degrees
  off the vertical (its lower edge moves 24 units per 20 of height),
  ends cut square to its direction, from inside the counter (ink 952
  to 1034 at y 380, none at y 420) to a tip at x 1499, y 0, 21 inside
  the bowl's right edge, and a lowest point of -121.

To redo: Nimbus Sans Bold was compared with our Black (advance 1368 /
1479 `R`, 1222 / 1139 `a`, 1612 / 1593 `Q`), but it matches our
`wght` 700: `H` stem 307 against our 305 (`notes/reference-fonts.md`,
2026-12-01). Measure its widths against `--at wght=700`.

### SW-153 Width and side space of `f` and `t` (task)

Later, after SW-151, and it starts with a detailed measurement. The
maintainer: "spacing and width for them should be revisited, let's
settle on that"; "width - later". Nothing is fixed beyond D-15: no
fused pairs, no ligatures.

Ink width, `wght` 400, at a cap height of 1490, and as a share of
the width of `n` (sources at `babc1f19`):

- Ours, `f`: 706 at `opsz` 14 (0.79; side bearings 20 and 32), 661
  at 20 (0.75), 572 at 32 (0.66; 15 and 40). `t`: 609 at 14 (0.68).
- Nimbus Sans and TeX Gyre Heros, one design for every size: `f`
  491, `t` 491 (0.58).
- Inter's compact `f.1` 486 (0.54) and `t.1` 441 (0.49) cut the bar
  on the left (side bearing 158): held by SW-152.

His view: "display size width of f and probably t is very much
swiss". So the Display `f` keeps its width, and the wider text `f`
is an optical-size choice, not an error: no wholesale narrowing.
What to look at in every size is the room beside the bars, ours 15
to 20 units on the left and 32 to 40 on the right, minus the kerning
(SW-151). The job: measure against references at a matching optical
size, then side bearings and the text master's bar length by eye,
on a proof page, in every master.

### SW-155 A lower hyphen (task)

A candidate for the punctuation work. Regular, centre of the ink
box: `:` 526, `-` 636 (`–` and `—` too), `)` 651; their `.case`
forms 743 to 745. The old `calt` raised all three in `:-)`; D-15
drops that rule. Nimbus Sans has a lower hyphen, and the face lines
up by itself. The maintainer: "why not alighing those characters
that way by default? without calt".

A lower hyphen takes its dashes along, and every glyph built from
them; the arrows of `ss03` (SW-113) read the hyphen too. A visual
change for his approval.

Goes with SW-297, automatic casing (D-50).

### SW-343 The Italic's round `! ?` stand off the Roman's (task)

Found in SW-340 (D-88, D-94). With `ss04` the white between the dot
and the stem is Inter's, and in the Italic not the Roman's: `?` has
346 / 199 / 99 units in Display Thin / Regular / Black for 258 / 167
/ 75, `!` 84 at text Black for 92. The square ones agree in both
styles (115 at Black, 88 at Display Black).

- A redraw of the Italic's round `?` in the three Display masters,
  and of the stem of `!` at Black; `¡ ¿` follow. Then
  `ROUND_BANG_GAP` of `tests/test_quote_rules.py` holds one number
  per master. A visual change for his approval.

### SW-344 Display Black's round dots stand over their zone (task)

Found in #44's review (SW-340, D-89). The capital's overshoot zone of
Display Black ends at 1514. Inter's round dots ended at 1510 there;
made circles about their centre (D-89, D-90) they end at 1522
(`dieresiscomb.round`, 402 across for 402 by 378) and 1518
(`dotaccentcomb.round`, 400 for 426 by 384); 17 and 26 glyphs follow
by component. Not meant: a circle that keeps its centre grows both
ways, and no rule looked at the zone. In
the text masters Inter's round dots stand far over it already (1545
at Regular, 1617 at Black for zones to 1514 and 1522), so the round
family has no rule here at all. The round superscript `i j` end at
1734, 19 over the square ones, as Inter's did (1730).

- Decide where a round dot may end: on the square dot's line with an
  overshoot inside the zone, or free as Inter has it. Then one rule
  for all six masters, and `top` follows. Only a hinted static font
  would show the zone (SW-6). A visual change for his approval.

## Stage 5: Cyrillic

### SW-24 Cyrillic research report (task)

Compare Inter's Cyrillic with other Swiss-style ones; Nimbus Sans
has Cyrillic. Upstream threads to read: `rsms/inter#314` (type.today's
review), `#696`, `#221`, `#233`, `#369`, `#136` (`ц`, `К`), `#562`
(Bulgarian, Macedonian, Serbian forms), `#879` (Serbian `љ`), `#844`
(`Гд` kerning), `#871` (accent marks on Cyrillic).

## Stage 6: coverage

### SW-53 Missing letters of Latin, Cyrillic and Greek (task)

Goal 9, D-24. Measured 2026-12-01 with Hyperglot 0.8.2 on Inter's
fonts (the reference build of `4f5f496`; `hyperglot --status living
--no-shaping`: living languages, primary orthography, base
characters). Roman and Italic give the same counts.

| Script   | Languages with all letters | Of about |
| -------- | -------------------------- | -------- |
| Latin    | 527                        | 554      |
| Cyrillic | 83                         | 92       |
| Greek    | 2                          | 3        |

"Of about" is a count over the database's records, not the tool's
own figure. What is missing, largest languages first:

- Cyrillic, 9 languages: Kurdish in Cyrillic `Ԛ Ԝ`; Abkhazian `Ҟ Ԥ`;
  Yagnobi and Northern Yukaghir `Ԝ`; Khanty and Chukchi `Ԓ`; Orok
  `Ԩ`; Tundra and Forest Enets `Ԑ`. Each with its lowercase.
- Latin: Sukuma `Ɪ`; Teso `ᵋ ᵓ ᶤ ᶶ`; Lobi and Phuie `Ⱳ ⱳ`; Masana,
  Ndrulo and Nawdm `Ɦ`; Medumba, Fe'Fe' and Tigon Mbembe `Ɑ`; Central
  Mazahua `ⱥ`; Tikar, Ngomba, Tojolabal, Karo and Awetí `Ꞌ ꞌ`; Comox
  `Ɬ`; letters with U+0331 below for Nuer, Tlingit and Squamish, with
  U+0320 for Chickasaw.
- Greek: Arvanitika Albanian, `ε` with U+0331 and with U+0330.
- A plain check of the characters finds 21 Latin languages short,
  the tool 27. The 6 others are not explained.

Languages that have their letters but do not shape right: SW-33.

To do, in this order:

- A coverage check in the tools (a command or a test), with these
  numbers as a baseline that only goes up.
- A second source before a script is called finished: Hyperglot is
  one database (CLDR exemplar characters, `gflanguages`).
- Draw the letters after Stages 4 and 5, so they are born in the
  final design, in all 12 masters, each on a proof page.

### SW-364 Bring back the trimmed groups (task)

D-100, D-105. The maintainer wants most of them back once the core is
stable. Each is a visual PR of its own: `uv run
scripts/restore_glyphs.py --group ID`, then what it prints (rules made
since the cut, the floors, snapshots, `swinter diff` against the base,
the proof page). First fix SW-369 to SW-373: before them, no real
restore. Cut at the revision the record names; characters (Roman
glyphs):

- [ ] `greek` 73 (83): modern Greek. Its return wakes the checks that
  sleep for it (`pytest -rs` names them): the straight quotes' pairs
  against the raised dot's group, the dots of `ϊ Ϊ`, two arms of D-55.
- [ ] `polytonic` 263 (311): after `greek`; most of its lines wait
  for it.
- [ ] `cyrnorth` 53 (67), `cyrhist` 38 (40): Cyrillic.
- [ ] `translit` 136 (252), `latrare` 151 (219), `pinyin` 10 (34):
  Latin.
- [ ] `ipa` 184 (176), `marks` 92 (108), `punct` 41 (59).
- [ ] `circled` 74 (115): with `ss01` and `ss02` (D-104); 107 of its
  feature lines wait for `marks`.
- [ ] `pua` 360 (55): Inter's private-use code points. `--group pua`
  brings them all back, though D-15 dropped them: likely never.

What a group needs of another waits for it in the record and comes
back with it; `tests/away.py` `FLOORS` rise with each. SW-53's counts
are of the set before the trim.

Unwritten until then (Hyperglot 0.8.2; D-100, D-109): Greek 13.4M,
its alphabet but `Ω Δ μ` (D-110); Mandarin 920M and Hakka 48M in
Pinyin, which lack `Ǔ ǔ Ǖ ǖ Ǘ ǘ Ǚ ǚ Ǜ ǜ Ẑ ẑ` (`pinyin`, `translit`);
Romanian in Cyrillic, its secondary orthography (`Ӂ ӂ`, `cyrnorth`).
Of the 672 orthographies the fonts wrote, 82 are no longer written,
the other 80 of languages under a million speakers. Cut on purpose
(D-109): auxiliary letters of 11 languages, Serbian and Bosnian
`ǅ ǆ Ǉ ǈ ǉ Ǌ ǋ ǌ`, Danish `Ǻ ǻ`, Agni and Bissa `Ʊ ʊ`, Southern
Dagaare `ɦ`, Assyrian Neo-Aramaic `Ḏ ḏ`, Icelandic `Ǫ ǫ`, Algonquin
`Ȣ ȣ`, Tlingit's and Ume Sami's; and Central Yupik's base clusters
`u͡g u͡r` (U+0361).

### SW-341 A restored group brings back the old dots (task)

From SW-340 (D-83 to D-95), for SW-364. `restore_glyphs.py` gives a
glyph back as it was cut. What it builds on a part that stayed takes
the part's new shape; its own placing, anchors and drawn dots are
those of `c1d93586`. To redo after each restore, before its diff
(names of the Roman; the Italic has the same but where said):

- Built on the full stop or the comma: placed for the old head (text
  Regular 220 by 196, Display Black 400 by 384) and the old tail.
  `quote_rules.py` `follow` with the heads of D-86, for `punct` (`‼ ⁇
  ⁈ ⁉ ‽ ⸘ ․ ‥ ‧ ⁏` and their round twins), `greek` (the raised dot
  and `;`, with the pairs of the `anoteleia` group), `marks` (U+20DB,
  U+20DC, U+20E8), `ipa` (`raisedcolonmod`), `latrare` (`ǃ`).
- `‽ ⸘` (`punct`) draw a stem of their own over the full stop, held
  whole: its foot stands at 466, so the white over the dot is 82 at
  Black where `! ?` keep 115, and 128 at Display Black for 88 (D-88).
  Add `interrobang` and its round twin to `BANGS` of
  `dot_round_two.py` and of `tests/test_quote_rules.py`, and cut or
  draw the stem (`stems`); `⸘` is `‽` turned and follows.
- `⁏` in the Italic is drawn, square and round: add it to `TURNED`
  of `dot_round_two.py`, turn it over and give it its extremes
  (`turned`, `extremes`; D-93).
- `circled`: the circled and squared `! ?` hold `! ?` scaled; at
  Black their stems moved (D-88): look at each in its ring.
- The comma below: `Ḑ ḑ` (`translit`) and the koronis (`polytonic`)
  hang `commaaccent`, deeper now (D-87): no sign may end under
  `LOWEST` of `tests/test_quote_rules.py`.
- `greek`: `ϊ Ϊ` carry the narrow dieresis of D-83 on the advance of
  `ι Ι`: measure `ϊϊ`, the arms of D-55 and the floors again.
  `dieresistonos_narrow` draws the narrow dots: `dot_rules.py`
  `drawn` with D-83's widths.
- Round dots built on a part, with `top` on the old dot: `anchors`
  of `dot_round_two.py`. `translit` 74 glyphs, `latrare` 24, `pinyin`
  16, `cyrnorth` 11, `polytonic` 5, `greek` 2, `ipa` 1, `marks` 1. A
  mark set over a round dot inside a glyph (`pinyin` and `translit`:
  `dieresisacutecomb.lc.round` and the like) keeps its distance from
  the dot: move it by the dot's rise.
- Round dots drawn again are Inter's ovals: `circle` of
  `dot_round_two.py`, by D-89. `greek` `dieresistonos.round`,
  `dieresistonos_narrow.round`; `polytonic` `ͼ ͽ` round, in the
  Italic `dialytikavaria.round`; `translit` `acutedotcomb.cn.round`,
  `acutedotcomb.lc.round`; `marks` U+0352, U+0365, U+1DC0, U+1DC1,
  U+1DF2 to U+1DF4 round; `punct` `commercialMinusSign.round`,
  `referencemark.round`; `ipa` U+034B round. `DRAWN_ROUND` of
  `tests/test_dot_rules.py` rises with each.
- Then `dot_kerning.py --floors`: the tucks of the group's kerning
  groups are taken again with the letters that came back (D-85), the
  floors found for them.

Found by the components and the contours of the cut glyphs at
`c1d93586` (a dot of 4 or 12 points, a comma of 15 or 23): a list to
start from, each glyph to be looked at.

### SW-365 Two lint findings the trim brought (task)

Found 2026-12-10 (SW-363); `swinter lint` has them open, the trim may
only take ids out of `accepted-lint.toml`. Neither is a change to a
glyph that stays:

- `contour_count:contour-count:plusminus.tf`, both variable fonts:
  the glyph lost its private-use code point (`pua`), and the check now
  takes its expected count from the name, `±`'s: a heuristic, not a
  statistic.
- `suspicious_sidebearings:large-rsb-variation:tcaron`, the Italic
  variable font: a z-score over all glyphs (11.13); fewer glyphs move
  it, `ť` is as before.

Both read as kind `check`; accepting them is the maintainer's call.

### SW-368 The fonts still set cut letters, some with a stray mark (bug)

Found 2026-12-10 (SW-363). A letter the trim cut is still set by
the font, not by a fallback font, two ways:

- Typed composed: HarfBuzz decomposes a precomposed character the
  font lacks into parts it has. 161 cut characters per style; in
  Regular 92 draw the base's ink, 69 other ink, 53 of them by 50
  units or more (Italic 91, 70, 53; Black 87, 74, 65). Set and other
  ink by group, Regular: translit 89/24, latrare 39/16, cyrnorth
  12/12, pinyin 10/8, polytonic 6/6, greek 4/3, marks 1/0.
- Typed decomposed (`d` + U+0327 for `ḑ`, `O` + U+0328 for `Ǫ`,
  `ж` + U+0306 for `ӂ`): the shaper composed it into its glyph; now
  the mark sits by its anchors. Of the 442 such spellings `swinter
  diff` names (`cut_glyphs`, `aalt` aside), 205 draw other ink in
  Regular, 169 by 50 units or more (Italic 208, 163; Black 211, 190).

Both counted on static fonts against a build of the base: each text
shaped alone, its contours compared. Where the base glyph lacks the
anchor, the mark strays: `d` has `bottomr`, not `bottom`; `O`'s
`ogonek` is at y 744; the 12 Cyrillic letters `Ӂ ӂ Ӓ ӓ Ӛ ӛ Ӫ ӫ Ӭ ӭ
Ӹ ӹ` set their mark beside the letter, unattached (SW-33). Fix the
anchors, or let each come back with its group.

## Stage 7: upstream issues and release

### SW-27 Mark attachment that newer glyphsLib propagates (task)

The port keeps Inter's anchors (glyphsLib 6.7.1). glyphsLib 6.17.2,
which follows the Glyphs app's propagation, attaches more; tried on
`4f5f496` and measured with `swinter diff`. Worth bringing back one by
one, each with a preview:

- U+0342 (Greek perispomeni) gets `_top` and attaches; in Inter it
  attaches nowhere.
- `j` + U+0300: `j` gets a top anchor, the grave sits above it.
- `IJ` (U+0132) gets anchors and takes marks.
- Stacked Vietnamese marks (`ằ`, `Ǖ` + U+0300): a further mark goes
  above the stack, not into it.
- `d` + U+F6C3 attaches.

Seen on the proof page of that state, to settle there:

- On the digraphs `ǈ ǉ ǋ ǌ ĳ` the newer propagation moves a mark from
  the first letter to the second (`ǈ` + U+0300: grave on `j`, not on
  `L`). Glyphs takes the anchor of the last component, Inter's build
  took the first.
- `ɫ`, `Ẳ`, `ẳ` + U+0300 look worse with it: the grave lands beside
  the tilde or the hook.
- Proper anchors for the three marks below: `_bottom` for U+032C,
  `_top` for U+1DCE; U+0358 needs a top-right anchor no base has.

Do not take these from 6.17 wholesale, it also broke marks: U+032C
(caron below) got `_top` and sits above the letter, U+0358 (dot above
right) got `_bottom` and drops below the baseline (`o͘` in Pe̍h-ōe-jī),
U+1DCE (ogonek above) got `_ogonek`. It also zeroed `dotbelow`'s width.

Related, a design call: kerning across U+0323. Inter kerns `dotbelow`
like a base (ufo2ft's mark filtering set); 6.17 + `fontc` let the
bases kern across it. Inter's behaviour is kept.

### SW-46 GDEF classes of marks (bug)

Found by `swinter lint` (#9), inherited from Inter. 34 combining marks
encoded in Inter's PUA (U+EEA9 to U+EEDD, `acutesubcomb` to
`tildevertsupcomb`) are zero-width non-marks: 33 have no GDEF class,
`commaturnsupcomb` is a base. The enclosing
marks U+0488, U+0489, U+20DD, U+20DE are not in the mark class
(U+0488 and U+0489 are zero-width bases); `dotbelow` (U+0323) is a
mark with an advance (495 in Regular). A shaper that classes glyphs by
GDEF treats them as bases: no mark positioning, no zeroed advance.
Check each with `hb-shape` before and after; it is a visual change.

89 rules of `ccmp.fea` wait for marks with private-use code points
only, so only text typed in PUA reaches them (reported, not
re-checked).

### SW-47 Letters without their other case (bug)

Found by `swinter lint` (#9), inherited from Inter. 15 letters have no
case partner: U+01C6 `dž` (no U+01C4), U+0264, U+0265, U+0266,
U+026A, U+026C, U+0277, U+029D (IPA letters, capitals added to
Unicode later), U+019B, U+023A, U+023E, U+0376, U+03FA, U+052F, U+2132.
Text-transform and case-insensitive matching fall back to another
font. Coverage work for the "every Latin, Cyrillic and Greek
language" goal; draw the missing partners.

### SW-48 Glyphs nothing reaches (bug)

Found by `swinter lint` (#9), inherited from Inter. In Roman,
`uni0430.1` (single-storey `а`), `uni04D1.1` (`ӑ`) and `aturn.1`
existed but no feature mapped to them: SW-150 deleted them with
`cv11`, which switched Cyrillic `а` to the Latin `a.1`. `cv16` maps
`а ӑ ɐ` but misses `ӓ` (`hb-shape`, Roman).
Both styles carry five `.cn` marks no lookup uses (`uni1DC4.cn`,
`uni1DC6.cn`, `koronisaccentleft.cn`, `macrondieresiscomb.cn`,
`tildemacroncomb.cn`), and two parts no glyph uses as a component,
`_part.t_base` and `_part.tcurl_base`: 7 glyphs per style, without
a code point, a GSUB output or a composite using them (fontTools,
variable fonts). No GSUB rule outputs any of the 21
`.cn` glyphs, so 24 of the 620 `sub` rules of `ccmp.fea`
(`sub a circumflexacutecomb.cn by acircumflexacute;`) never match.
Counting feature reach from Unicode text, 124 glyphs per style are
reached by nothing (reported, not re-checked). Decide per glyph: join
a feature or drop it. Related: SW-32,
D-15.

### SW-49 Windows clips tall stacks (bug)

Found by `swinter lint` (#9), inherited from Inter. `usWinAscent` is
1984 and `usWinDescent` 494 (equal to `hhea`), but the highest point
is 2314 (`Ǻ`, Display Black) and the lowest -706 (U+0347, Black). GDI
clips what lies outside them. The fonts set `USE_TYPO_METRICS`, so
raising the two changes line spacing only in software that ignores
that bit, which is the call of D-23. Decided: raise them; the work is
SW-58, which closes this.

### SW-58 Raise the Windows line metrics (task)

D-23, option 1; closes SW-49. Set `usWinAscent` 2314 and
`usWinDescent` 706, the extremes of all fonts (`Ǻ`, Display Black;
U+0347, Black).

- No master sets `openTypeOS2WinAscent` or `openTypeOS2WinDescent`
  now: the compiler writes `hhea`'s 1984 and 494. Set both in all 12
  masters; `tests/test_sources.py` keeps family values equal across
  masters. Check that the 36 static fonts follow.
- The rules of `family/win_ascent_and_descent` in `accepted-lint.toml`
  go with it.
- A visual change (line metrics): its own PR, its list of changes,
  the maintainer's approval (D-18).

### SW-25 Triage the upstream issues (task)

`rsms/inter` had 136 open issues and 14 open PRs on 2026-11-30, last
push 2024-11. Candidates beyond the Cyrillic ones: `#788` and `#826`
(vertical alignment), `#781` (`@` before a digit), `#782` (space
around apostrophes and quotes), `#820` (U+0313), `#831` (composite
`Ю`), `#880`, `#833`, `#355` (hinting).

### SW-26 First release (task)

Version `1.0`, a signed tag `v1.0` (D-32), release artifacts,
install instructions for Linux, macOS and Windows. Before it, CI runs
on PRs and pushes to `master` again (D-20).
