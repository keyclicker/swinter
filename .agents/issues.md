# Issues

Open work: tasks and found bugs. Ordered by stage, see
`general-plan.md`. Finished ones are deleted here and get one entry
in `completed.md`. Decisions, open or made, live in `decisions.md`.

Kinds: `task`, `bug`.

## Next

The port is merged and accepted (2026-12-01). The order of work from
here (D-28):

1. Stage 1, D-15 decided: four PRs, one at a time, each merged
   before the next starts: SW-150 (drop, done), SW-18 (letters,
   done), SW-19 (dots and quotes, next), SW-113 (the switches). Then
   the tag `v0.2`.
2. Stage 2, SW-33 first (it brings `cpsp` to Cyrillic and Greek).

SW-251 (single-storey `a`) fits between SW-18 and SW-113.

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

Three places work around `fontc` 2.0.1, each with its reason in the
code. Drop each when `fontc` handles it:

- `STAT` is rebuilt from the designspace 5 labels after compiling
  (`build_stat` in `tools/swinter/build.py`): `fontc` ignores labels.
- `ital` is a point axis (0..0 or 1..1) in the designspaces, so it
  reaches `STAT` but not `fvar`: `fontc` panics on a discrete axis.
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

## Stage 1: make it Swinter

D-15 is decided. Four PRs, one at a time, each merged before the
next starts; then the tag `v0.2`. All four change what text looks
like or which switches exist, so each needs the maintainer's
approval of its visual list (D-18).

| PR | Issue  | Does                                  | Default text |
| -- | ------ | ------------------------------------- | ------------ |
| 1a | SW-150 | done: 16 features and their glyphs    | unchanged    |
| 1b | SW-18  | done: `l G a 1` by default            | changed      |
| 1c | SW-19  | square dots and quotes by default     | changes      |
| 1d | SW-113 | new tags, `calt` cut, arrows, `aalt`  | changes      |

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

### SW-19 Stage 1c: square by default, round as a switch (task)

D-15 as amended 2026-12-02: the full square family (old `ss07` +
`ss08`) becomes the default, done as in SW-18; the full round family
becomes one switch; Inter's wedge commas and quotes go. Includes
Inter's coverage gap of `ss07`: 81 encoded characters per style have
no `ss07` rule but a component that `ss07` squares (`ĳ Ŀ Ț Ё і ї ј
Ӓ Ӧ ‼ ⅰ ∶`; counted in the variable fonts, and again from the
sources: 81 / 81). They follow once the components are swapped.

Counts, Roman / Italic, from the sources at `5ad74581` (`ufoLib2`,
the Regular and Italic masters; the masters of a style share glyphs)
and its parent `94749118` for old `ss03`; rules as `sub A by B` in
the feature blocks.

- Square, unchanged by the amendment: rules 232 / 226 (`ss07` 224 /
  218, `ss08` 8 / 8); own outlines swapped 7 / 11 (`period comma
  exclam question dotaccentcomb dieresistonos acutedotcomb.lc`;
  Italic also `dieresiscomb dialytikavaria quotereversed
  reversedsemicolon`); `.ss07` and `.ss08` glyphs merged 263 / 257,
  PUA code points freed 232 / 232.
- 33 of the merged per style are reached by nothing today: 31 named
  after a glyph that does not exist (`Io-cy.ss07`, the glyph is
  `afii10023`), 2 without a rule. They hold the right square form
  of their character: merge them by character, as the others.
- Round dots, kept, no longer deleted: the sources of `ss07` rules
  without an old `ss03` twin, 204 / 198, move to the round switch's
  names. Drawn: 8 / 9 (`period exclam question dieresiscomb
  dotaccentcomb dieresis.three acutedotcomb.lc`, `dieresistonos`
  contours plus a component; Italic also `dialytikavaria`); the rest,
  196 / 189, composites. Two of them, `comma.tf semicolon.tf`, carry
  the wedge comma and no `ss03` twin: build them on the round comma.
- Round commas and quotes, back from `94749118`: #28 deleted old
  `ss03`, 29 rules and 29 glyphs per style (composites 28 / 25;
  drawn `quoteright.ss03`, Italic also `reversedsemicolon.ss03
  quotereversed.ss03 quotedblreversed.ss03`). They are the round
  twins of 20 `ss07` sources (`comma semicolon reversedsemicolon
  commaaccent`, `comma.numr comma.dnom`, 14 `*commaaccent`), all 8
  `ss08` sources and `tcommaaccent.1` (SW-152). Those 28 old
  defaults, wedge, are deleted. With them come back, per master:
  2 kerning pairs (`public.kern1.L` / `quoteright.ss03`,
  `quoteright.ss03` / `public.kern2.m`), 50 members of 31 groups,
  61 anchors on 16 glyphs, 25 PUA code points (drop them, D-15), 27
  glyph libs, 3 to 5 background glyphs, and the lib entries
  `public.glyphOrder` (29), `public.postscriptNames` (17),
  `public.openTypeCategories` (16); in the feature code the class
  `@All` and the `aalt` list. After SW-18, `Gcommaaccent.1.ss03`
  goes with `G.1` and `lcommaaccent.ss02.ss03` follows the tailed
  `l`'s name.
- No rule today: 92 / 91 glyphs (82 / 82 with a code point outside
  the PUA) carry a dot, comma or quote through a component and have
  no `ss07`, `ss08` or `ss03` rule: the 81 above, and `Ț`
  (`uni021A`), `Ḑ ḑ`, Greek `;` and the koronis, which old `ss03`
  missed too. Each needs a round twin, a composite of today's glyph.
- Combinations with the kept options, each a glyph of its own and a
  rule: straight `l` (D-15 `cv01`) with `ldot lcommaaccent ldotbelow
  ldotbelowmacron`, today's defaults; serif `I` (`cv02`) with
  `Idieresis.1 Idieresisacute.1 Idotaccent.1 Idotbelow.1 Yi-cy.1`,
  today's; tabular `period colon comma semicolon colon.case` `.tf`,
  `comma.tf semicolon.tf` new as above; `colon.case`; `comma.numr
  comma.dnom` (`.ss03`), `period.numr period.dnom` (new: no `ss07`
  twin today); `exclam question` circled and squared (`ss01`,
  `ss02`), 4 new: Inter's `ss07` left them round. Inter reaches its
  combinations by rules of the option on the `.ss07` glyph (`sub
  Idieresis.ss07 by Idieresis.1.ss07`, 11 such rules in `cv05 cv08
  cv10 cv16`); SW-113 settles the order.
- The round switch then covers 324 / 317 glyphs (270 / 270 with a
  code point outside the PUA), counted as the glyphs whose components
  reach a drawn dot, comma or quote. Its suffix is the agent's call;
  its tag comes in SW-113.
- A test fails when a glyph that carries a dot, comma or quote, by
  its components or as a drawing in a list, has no round twin or no
  rule, or a round twin that still carries a square or wedge part.
- Dots drawn as contours, with no twin: `¡`, `exclamdown.case`,
  `‽`, `dieresistonos_narrow`, `acutedotcomb.cn`: redraw square, or
  build from components as `¿` is (`question` turned); today's
  drawing becomes the round twin. `÷` keeps round dots in Inter's
  `ss07`: ask the maintainer.
- The 81 / 81 without a rule (the 33 above serve some of them)
  change through a component, but their
  anchors are written out (SW-31) and their offsets were set for
  round marks; square marks sit lower (`dotaccentcomb` top anchor
  1539, square 1490, Regular). Fix offsets and anchors, so a mark
  stacked above lands where the `.ss07` twins put it; their round
  twins keep today's.
- The clashes of two defaults, `ŀ ļ Ģ`: no combined drawing is
  needed. `ldot` is `l` + `periodcentered`, `lcommaaccent` `l` +
  `commaaccent`, `Gcommaaccent` `G` + `commaaccent`: after SW-18
  the letter is final; swap the mark, keep the letter's offsets.
- Kerning: quotes join their `.ss08` groups (`quoteright.ss08`,
  `quoteleft.ss08`); `period` and `comma` share theirs already. The
  round twins keep the groups of the glyphs they were.
- The SW-152 glyphs get square dots too, though skipped; their round
  forms stay with them.
- A reader sees, by default: every dot, comma, colon, `! ?` and
  quote of default text; the switches `ss07 ss08` gone. Unchanged by
  the amendment. With the new switch: the round family, the dots as
  Inter's default, the commas and quotes as old `ss03`.
- Prove unchanged: the base with `ss07,ss08` on equals the PR's
  default, but for the 81 / 81 glyphs above, which change on
  purpose; the base with `ss03` (`94749118`) equals the PR with the
  round switch, but for the glyphs that gain a round twin.
- Risks: the restore touches every master's kerning, groups and lib
  (`tests/test_sources.py` checks they agree); the round switch
  joins `aalt`, where single alternates chain (SW-190).

### SW-251 The single-storey `a` as an option again (task)

D-15 as amended 2026-12-02. A small PR of its own, after SW-18
(it changes `a`) and before SW-113 (it numbers the switches).

- Restore what #28 deleted with old `cv11` from `94749118`, Roman
  only. Counted with `ufoLib2`, glyphs in the parent and not in
  `5ad74581`, per Roman master, the same in all 6: 41 glyphs, 40
  composites and 1 drawn (`a.1.sups`); `a.1`, the other drawing,
  stayed (`ascript ascriptturn dhook qrthook` use it). Of the 41, 35
  are rule targets, 6 were reached by nothing: `acyrillic.1
  abrevecyrillic.1 aturn.1` (SW-48) and `abrevedotbelow.1.ss07
  acircumflexdotbelow.1.ss07 adotbelow.1.ss07`.
- With them: 37 rules (`cv11-single-storey-a.fea`, 36 targets, `a`
  and `acyrillic` both to `a.1`); 0 kerning pairs; 80 members of 9
  groups (`public.kern1.u` 34, `public.kern2.o` 36, the rest in
  `kern1.H kern1.a kern1.a.sups kern1.e kern1.zero.subs kern2.a
  kern2.m`); 205 anchors on all 41; 39 glyph libs; lib entries
  `public.glyphOrder` and `public.openTypeCategories` (41 each),
  `public.postscriptNames` (27); 36 PUA code points (drop them,
  D-15).
- Reach every `a`: 42 exported glyphs of `5ad74581` (Roman) are `a`
  or built on it; 7 have no `cv11` rule. Rules for `ӑ ɐ` and the 3
  dotted `.ss07` forms, whose glyphs come back; new glyphs and rules
  for `ӓ` (`adieresiscyrillic`) and `aringogonek`. Inter's switch
  left `ӑ ӓ ɐ` two-storey.
- A test fails when a glyph built on `a` has no single-storey twin
  or no rule.
- Against SW-18's new default `a` (the tailed one, old `a.2`): the
  single-storey form is its own drawing, `a.1`, and the tail does
  not touch it. Its rules start from the default names, so they
  replace the tailed forms as they replaced the plain ones.
- Against SW-19: the dotted forms (`adieresis.1 adotaccent.1
  adieresismacron.1 adotbelow.1 abrevedotbelow.1
  acircumflexdotbelow.1 adotmacron.1`) need square and round forms
  like every dotted glyph; whichever of the two lands second counts
  them.
- A reader sees: no change by default; a new switch. A visual change
  for his approval.

### SW-113 Stage 1d: rebuild the switches (task)

D-15's new tags, after SW-150, SW-18, SW-19, SW-251.

- Renamed, rules as left by 1a to 1c: `cv05` (inverted) to
  `cv01`, 15; `cv08` to `cv02`, 34; `cv07` to `cv03`, 1; `cv15` to
  `cv04`, 2; `ss05` to `ss01`, 67; `ss06` to `ss02`, 68. Each gets
  its name (`cvParameters`, `featureNames`).
- New since D-15's amendments of 2026-12-02: the round punctuation
  of SW-19 takes `ss04`; the single-storey `a` of SW-251 takes
  `cv05`. Each with its name.
- `ss03`, arrows: the 36 arrow statements of `calt.fea` (34 rules,
  2 `ignore`), 0 glyphs of their own. They read `hyphen.case` and
  `greater.case`, so `ss03` with `case` still works: test it.
- `calt`: 97 statements to one rule, the colon between figures. The
  colon of `12:30` rises today only by the general rule `sub @UC
  @CASE_L' @UC`; write it anew on a class of figures only (default
  and `.tf`): `@Numeral` holds `Tonefive` and alternates. Tests:
  `12:30` rises; `FAQ: no`, `HTTP://`, `C:\`, `1: a` do not. Gone
  with the rest of `calt`: the raised brackets that fail across
  words (`(Ukraine)`), the colon before a capital (`FAQ: Yes`), `*`
  dropping before a capital, the smiley, the unused `@Punctuation`,
  `Tonefive` twice in `@UC`.
- `aalt`: today 11 features, no `cv`. Rebuild for the single and
  alternate substitutions that stay: `cv01`-`cv05`, `ss01`-`ss04`,
  `zero`, `case`, `tnum`, `sinf`, `numr`, `dnom`, `sups`, `subs`,
  `ordn`, `locl`. Design it explicitly against SW-190 and test it at
  the shaping level, at every number.
- `case` is needed: with `calt` cut it is the only way to the raised
  signs. Measured: between capitals (`H?H`) `calt` alone gives 51 of
  the 52 `.case` glyphs, all but `exclamdown.case`; next to small
  letters it gives none, and `case` all 52.
- Glyph suffixes may follow the new tags (`I.1` to `I.cv02`): no
  font changes but `post` names. The agent decides and says so.
- `sources/features/README.md` follows.
- May take in SW-111 (the serif `I` misses `Ι Ί Ϊ Ĳ Ӏ Ⅰ`), or leave
  it for later.
- A reader sees: the switches under new tags; in default text,
  signs no longer rise beside capitals and figures (`(HH)` `H-H`
  `3+4` `:-)`), arrows only with `ss03`; `12:30` unchanged.
- Prove unchanged: each new tag shapes as its old tag on the base;
  `12:30`; every text without the cut contexts.

### SW-190 `aalt` as HarfBuzz applies it is not its lists (bug)

Found in SW-150 (#28). Per glyph, the compiled `aalt` is the features
it names, joined in order (`tests/test_switches.py`). HarfBuzz walks
it otherwise, measured on both variable fonts of #28 against the base:

- Chained, 3 glyphs per style: `fontc` writes glyphs with one
  alternate as a single substitution in one lookup, those with more
  as an alternate one in the next, so a glyph's alternate feeds the
  next lookup. In the base `ş`, whose own list is `ș` (`locl`),
  reached `ș.ss03` at 1 and `ș.ss07` at 2. Since #28 `ș` has one
  alternate and shares `ş`'s lookup: `ş ţ Ş` give plain `ș ț Ș` at
  every number. Normal text and `ss07` are unaffected.
- Lists of one, 31 glyphs per style: a single substitution applies
  at every number, so they give their one alternate past the end of
  the list too (`ș ț Ș`, quotes, `ģ ķ ļ ņ ŗ`, `.tf` punctuation).
- `swinter diff` names both: `cause.alternates_order` on the records
  where only glyphs differ from the base less its removals, 357 Roman
  / 172 Italic, open; `removed.alternates` in the summary;
  `known-causes.toml` gives the proof page's group its title and text.
  Its table goes with this issue.
- 13 Roman / 10 Italic records more are open without a cause: kerning
  and mark tests of `ş ţ Ş` (and `ᵃ ₐ` with `cv11`) at `aalt=2`, where
  the other glyph also kerns or carries its mark otherwise; the tool
  does not derive positions of a glyph the expected font did not set.
- Fix in SW-113: write `aalt` explicitly, decide what `ş ţ Ş` offer,
  and test every number as HarfBuzz applies it.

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


## Stage 2: shaping

### SW-20 `зʼї` renders wrong (bug)

Reported by the maintainer. Reproduced 2026-11-30 (#8) with `swinter
shape` on the variable Roman; not fixed. Left: the failing shaping
test, then the fix.

What is wrong: the apostrophe touches the left dot of `ї`.

- U+02BC and U+2019 are one glyph, `quoteright` (both code points in
  its `.glif`), so both behave the same. U+0027 is `quotesingle`.
- Least horizontal distance between the ink of the apostrophe and of
  the next letter, in font units (`gap` of `swinter shape`), at `wght`
  100 / 400 / 700 / 900:

  | Text        | 100 | 400 | 700 | 900 |
  | ----------- | --- | --- | --- | --- |
  | `ʼї`, `’ї`  | 76  | 15  | 4   | -5  |
  | `'ї`        | 228 | 133 | 112 | 95  |
  | `ʼі`        | 279 | 219 | 211 | 203 |
  | `ʼя`        | 376 | 298 | 297 | 299 |
  | `ʼє`        | 404 | 315 | 293 | 280 |
  | `ʼю`        | 335 | 298 | 263 | 234 |

  The gap before the apostrophe (`зʼ`) is 336 / 275 / 231 / 201.
- Cause: `ї` (`yi-cy`, a component of `idieresis`) has an advance of
  496 and ink from -80 to 578 in Regular: the dieresis hangs 80 units
  over each side. `quoteright` has a right side bearing of 80. No
  kerning pair covers it: `public.kern1.quotedblright` has 41 pairs
  (`я` -69, `є` -128), none with `public.kern2.idieresis`. `з` +
  `quoteright` is kerned by -40.
- Not Cyrillic alone: `l’ï` (U+00EF) has the same 15 units, `“ї`
  9 units, at `wght` 400.
- Fix options, not tried: a positive kerning pair of the quote groups
  with `public.kern2.idieresis` in all six masters of each style, or a
  narrower dieresis on `ї`. Related: SW-41, `rsms/inter#782`.

### SW-41 `’ϊ` overlap: the quote is kerned into the Greek dieresis (bug)

Found with `swinter shape` (#8). U+2019 or U+02BC before U+03CA: the
pair `public.kern1.quotedblright` + `public.kern2.iotadieresisgreek`
is -128 in Regular (advance 406 instead of 534), and the ink overlaps
by 51 / 114 / 132 units at `wght` 100 / 400 / 900. Same in Inter.
Check the other quote groups before the dieresis letters, test first.

### SW-55 `ЇЇ` touches, `її` is kerned far apart (bug)

Found 2026-12-01 while comparing the reference fonts
(`notes/reference-fonts.md`), with `swinter shape` on Inter's build
of `4f5f496`. Not fixed. Least ink gap and kerning at `wght` 100 /
400 / 900, in font units:

| Text       | Gap, `opsz` 14   | Gap, `opsz` 32     | Kerning, `opsz` 14 |
| ---------- | ---------------- | ------------------ | ------------------ |
| `ЇЇ`       | 12 / -107 / -218 | -116 / -173 / -294 | none               |
| `її`, `ïï` | 286 / 179 / 102  | 268 / 173 / 63     | +340 / +340 / +310 |

- `ЇЇ` (U+0407 twice: "her" in Ukrainian capitals): the two dieresis
  overlap. `Ї` advances 550 and its dieresis is 658 wide in Regular.
- `її`: the pair is kerned, so the second stem stands 836 units after
  the first where `іі` has 496: a hole inside the word.
- Same cause as SW-20: the dieresis is wider than its letter. What
  other fonts do (narrower dieresis, a ligature, kerning both cases):
  `notes/reference-fonts.md`, "Measured". Test first; fix with SW-20.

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

### SW-23 Lower the dot of `i` (task)

Scope to settle with the maintainer on a proof page: `j`, Cyrillic
`і ї ј`, dieresis and dot accents, and whether `! ? : ;` follow.

Measured 2026-11-30 (#8) with `swinter render i -m all --ref FONT`;
references scaled by 2.048. `i` is `idotless` + `dotaccentcomb`, so
the dot is one glyph, shared with `j` and every dotted letter.
"Dot" is its width x height, "Gap" the distance from the stem's top
to the dot, "Top - cap" the dot's top minus the cap height.

| Font                | Stem | Dot       | Dot y     | Gap | Top - cap |
| ------------------- | ---- | --------- | --------- | --- | --------- |
| Thin                | 46   | 94 x 94   | 1373-1467 | 255 | -23       |
| Regular             | 180  | 251 x 238 | 1301-1539 | 183 | +49       |
| Black               | 402  | 396 x 368 | 1232-1600 | 114 | +110      |
| Display Thin        | 46   | 94 x 94   | 1331-1425 | 275 | -65       |
| Display             | 170  | 232 x 232 | 1262-1494 | 206 | +4        |
| Display Black       | 400  | 426 x 384 | 1126-1510 | 70  | +20       |
| Nimbus Sans Regular | 170  | 172 x 215 | 1278-1493 | 205 | 0         |
| Nimbus Sans Bold    | 287  | 287 x 256 | 1237-1493 | 131 | 0         |
| TeX Gyre Heros Reg. | 170  | 213 x 213 | 1235-1448 | 162 | -45       |

- Ours is round and 1.39 times as wide as the stem in Regular (2.04
  in Thin, 0.99 in Black). Nimbus Sans has a square dot as wide as
  the stem; TeX Gyre Heros a square one 1.25 times the stem.
- In the text masters the dot is centred on y 1420 (the `LC mark
  center` guideline) at every weight, so it grows up and down from
  there and its top passes the cap height by 49 in Regular and 110 in
  Black. Nimbus Sans keeps the top on the cap height and grows down.
- To put the top on the cap height, the dot moves down 49 units in
  Regular and 110 in Black, and up 23 in Thin.
- Relative to the x-height our dot is not higher: its bottom is at
  1.16 x-heights, Nimbus Sans' at 1.19. It looks high because our
  x-height is 4.2% taller and the dot larger.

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

### SW-250 Straight terminals for the round commas and quotes (task)

D-15 as amended 2026-12-02. The round commas and quotes of old
`ss03`, restored as the round family's in SW-19, do not end in
straight terminals; the square ones and the classic Swiss fonts do.
His words: "the only problem, rounded has not straight terminals,
they need to be redrawn in next stages". Redraw the drawn ones
(`quoteright.ss03`, Italic also `reversedsemicolon.ss03
quotereversed.ss03 quotedblreversed.ss03`, names before SW-19); the
composites follow. With the punctuation work (SW-23, SW-155). A
visual change for his approval.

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
