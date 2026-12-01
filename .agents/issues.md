# Issues

Open work: tasks and found bugs. Ordered by stage, see
`general-plan.md`. Finished ones move to `completed.md`. Decisions,
open or made, live in `decisions.md`.

Kinds: `task`, `bug`.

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
  with skia-pathops in simple glyphs (composites stay), names and
  `OS/2` values from `sources/Inter-*-Static.designspace` (SW-30).
  6.0 s for the 2 variable and 36 static fonts; `swinter build` stays
  2.2 s. `swinter diff` against Inter's `static-ttf/`: 36 of 36 pass,
  by exact rules (`accepted-differences.toml`, "Static fonts").
- Not used: `fontc --instance` builds only instances on a master (Inter
  Thin in 0.25 s); for Inter Bold it stops, "fontc doesn't
  interpolate".
- Left, waits for D-12: hinting, OTF (CFF), `Inter.ttc`, `Inter.otc`,
  static WOFF2. Each is a step on the static TTFs; facts and timings
  in D-12.
- Left with hinting: USE_MY_METRICS. Inter's static TTFs set it on
  1,273 to 1,517 composites per font, ours on none; hinted with
  `ttfautohint`, FreeType gave the same advance in 742,134 of 742,140
  renders without it (D-12).
- Components are flat (`flattenComponents` filter, depth 1), as Inter
  built them; keep it so for hinting.

### SW-10 Safety net (task)

- Shaping tests: text in, expected glyphs and positions out.
- `fontspector` lint with a baseline that may only go down. On the raw
  `fontc` build of Roman: 83 pass, 7 fail, 11 warn, 25 skip. Not
  triaged.
- Merge gate: `swinter diff` against the base branch. CI runs it on
  every PR since #5 (job `Proof`) and writes the counts into the job
  summary, but only reports: open differences pass. Left, by D-18:
  - the complete list of visual changes lands in the PR (D-21), with
    the proof page;
  - the PR states the changes it means to make, and the gate fails
    when the open differences are not exactly those;
  - a PR with any visual change is not mergeable until the maintainer
    approved it (a ruleset on `master`, with D-20);
  - an accept rule added in a PR counts as a visual change of that
    PR.
- Comparison with Inter's own build (`accepted-differences.toml`) is
  not in CI: it needs the reference fonts, D-16.
- Lint (`fontspector`) is not in CI yet.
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
`sources/features/Inter-*.fea`). A glyph added later, e.g. a new
`.tf` figure, joins none of them unless someone edits the feature by
hand; nothing fails.

Test idea: per feature, a rule from the suffix to the feature, checked
against the glyph set, e.g. every `X.tf` with an `X` has
`sub X by X.tf` in `tnum`, every `X.case` is in `case`, `.sups` in
`sups`, `.numr` in `numr`. Run it in `tests/test_sources.py`. A
generator is a later option; not needed while the glyph set is
Inter's.

### SW-34 `removeOverlaps` leaves composites a stale lsb (bug)

fontTools 4.69.1 `removeOverlaps` sets `hmtx` lsb to the new xMin of
each glyph it changes, not of the composites that use one. In Inter
Bold, `one.subs.ss01` kept lsb 98 for xMin 99, which also cleared
`head.flags` bit 1. A rasterizer that places the outline from the lsb
shifts such a glyph. `remove_overlaps` in `tools/swinter/static.py`
sets every lsb to xMin again afterwards. Drop that once fontTools does
it; report it upstream with a reproducer first.

### SW-35 Inter Thin's master panose disagrees with its instance (bug)

The Thin master says panose 2 11 2 3 2 0 2 2 0 4, its instance and
every other master and instance 2 0 W 3 0 0 0 2 0 4. Inter's static
build took the master's for Inter Thin; ours takes the instance's, an
accepted difference. The master value reaches no font now (the
variable font takes the default master's). Settle which is meant, then
make the sources agree.

### SW-36 One designspace per style (task)

The static instances live in `sources/Inter-*-Static.designspace`, a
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

### SW-38 Folder diff takes 35 s for 36 static fonts (task)

`swinter diff build/fonts/static REF` builds the test corpus anew for
every font (2.4 to 6.7 s of each run's 9 to 25 s) and rasterizes
68,963 glyphs of other structure for the shape check (2 units per
pixel). Corpus per style once, shared by its 18 fonts, would save
most. Fine while statics are checked now and then, not in a loop.

### SW-11 Agent tools (task)

- `render`: one glyph from source, with nodes, metrics and a reference
  font overlaid.
- `shape`: text to a PNG and a glyph list, from a built font.
- Timing budget: a build plus a check in seconds.

### SW-12 Proof pages (task)

One HTML page per PR: before and after, reference overlays, a size
waterfall, English and Ukrainian text, a weight slider. Attached to
the PR by CI.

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
  JSON; the job summary links it. A base without the uv project (today
  `master`) is skipped with a notice.
- Left: the page as a link on the PR itself (an artifact is a zip to
  download); GitHub Pages or a PR comment needs write permissions,
  D-21.
- Left: overlays of the reference fonts (Nimbus Sans, TeX Gyre Heros)
  for Stage 4; a third font set would do.
- Left: glyphs without a code point appear only when their outline
  differs, drawn from the diff's paths; the character set lists
  `cmap` only. Stage 1 and D-15 need every alternate on a page.
- Left: design variants side by side (two or three "after" sets), as
  Stages 4 and 5 work.
- Known limit: a kerning difference after a private-use character
  shows only next to a digit or punctuation; browsers put a letter
  into another script run. The page says so on the sample.

### SW-13 Fontra for hand edits (task)

Set it up for the maintainer on the UFO sources. Not tried yet.
Fontra's PyPI package is stale (0.5.2, 2024-09): install from git or
use Fontra Pak.

## Stage 1: make it Swinter

### SW-17 Rename the family to Swinter (task)

In the sources, not as a build option. The licence declares no
Reserved Font Name. The fork used `Swinter Variable` for the variable
fonts, so they never replace a stock Inter installed beside them.

### SW-18 Make the fork's default alternates the default glyphs (task)

`cv01` (alternate one), `cv05` (l with tail), `cv10` (G with spur),
`ss07` (square punctuation), `ss08` (square quotes).

The fork added those features' lookups to `ccmp` at build time
(`misc/tools/default-features.py`). Do not port that: swap the glyphs
in the source. Check: default text renders like the fork's build.

`rsms/inter#797` (bad kerning between the `G` spur and round letters)
then hits the default `G`.

### SW-19 Redo the `ss07` coverage fix (task)

In Inter, 50 glyphs keep round dots with `ss07` on, e.g. `Ёёіїј¡¿`.
Causes, from `keyclicker/inter@c567373f1`:

- 31 `.ss07` glyphs are named after a glyph that does not exist
  (`Io-cy.ss07`, but the base is `afii10023`), so nothing maps to them.
- 16 alias glyphs have no twin (`icyrillic` is `i`).
- `questiondown`, `exclamdown`, `exclamdown.case` have none.

Still without a twin in the fork: composites of several parts (`ij`,
`‼`, `Ldot`, roman numerals). Moot for every glyph whose `ss07` form
becomes the default in SW-18.

## Stage 2: `зʼї`

### SW-20 `зʼї` renders wrong (bug)

Reported by the maintainer; not investigated. Find which apostrophe
is involved (U+02BC, U+2019, U+0027), write the failing shaping test,
then fix.

## Stage 3: outlines

### SW-21 Badly snapped outlines (bug)

Agents reported points that miss the grid or the alignment zones. Not
verified. Start with a lint report by class (off-zone points, missing
extremes, kinks, near-duplicates), then fix class by class. Skip
glyphs that Stage 4 redraws or Stage 1 drops.

## Stage 4: Latin

### SW-22 Redraw `R`, `a`, `Q` (task)

References: Nimbus Sans, TeX Gyre Heros (both installed on the build
machine), for looking only. Dependents to carry along: `Я`, `æ`,
accented forms, `ª`, superscripts, small caps, the `cv11` and `cv16`
forms of `a` if they survive D-15.

### SW-23 Lower the dot of `i` (task)

Scope to settle with the maintainer on a proof page: `j`, Cyrillic
`і ї ј`, dieresis and dot accents, and whether `! ? : ;` follow.

## Stage 5: Cyrillic

### SW-24 Cyrillic research report (task)

Compare Inter's Cyrillic with other Swiss-style ones; Nimbus Sans
has Cyrillic. Upstream threads to read: `rsms/inter#314` (type.today's
review), `#696`, `#221`, `#233`, `#369`, `#136` (`ц`, `К`), `#562`
(Bulgarian, Macedonian, Serbian forms), `#879` (Serbian `љ`), `#844`
(`Гд` kerning), `#871` (accent marks on Cyrillic).

## Stage 6: upstream issues and release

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

### SW-33 Marks do not attach on Cyrillic and Greek (bug)

Inter registers `mark` and `mkmk` (and `cpsp`) for `DFLT` and `latn`
only; its `cyrl` and `grek` script records hold `kern` alone. HarfBuzz
picks the `cyrl` record for Cyrillic text, so combining marks stay at
their default place: `а` + U+0301 (the Ukrainian stress mark) gives
the acute an offset of (0, 0), where Latin `a` + U+0301 composes or
attaches. Same in Inter and the port. Check with `hb-shape`, fix the
`languagesystem` lines of the feature code, test first. Related:
`rsms/inter#871`.

### SW-25 Triage the upstream issues (task)

`rsms/inter` had 136 open issues and 14 open PRs on 2026-11-30, last
push 2024-11. Candidates beyond the Cyrillic ones: `#788` and `#826`
(vertical alignment), `#781` (`@` before a digit), `#782` (space
around apostrophes and quotes), `#820` (U+0313), `#831` (composite
`Ю`), `#880`, `#833`, `#355` (hinting).

### SW-26 First release (task)

Own version line (Inter's `version.txt` says 4.2), release artifacts,
install instructions for Linux, macOS and Windows.
