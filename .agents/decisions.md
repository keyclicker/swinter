# Decisions

Every decision of the project: the open ones first, then the decided
ones, newest first. The maintainer decides; agents prepare the options,
the facts and a recommendation.

Ids (`D-7`) are never reused or renumbered.

## Open

Waiting for the maintainer.

### D-23 Raise the Windows line metrics to stop clipping? (SW-49)

Needed before: the first release.

`usWinAscent` 1984 and `usWinDescent` 494 equal `hhea`, as in Inter;
the fonts reach 2314 and -706 (Display Black), so GDI clips stacked
accents and deep marks. `fsSelection` has `USE_TYPO_METRICS`, so
DirectWrite and browsers take line spacing from `sTypo*` (1984, -494,
gap 0) either way.

Options:

1. Raise both to the extremes of all fonts (2314, 706). Nothing
   clipped; software that ignores the bit spaces lines wider: 3020
   instead of 2478 units, 1.47 instead of 1.21 em.
2. Keep Inter's values: same line spacing everywhere, clipping stays.
3. Raise them to cover the languages in scope only (e.g. Vietnamese
   stacks) and accept clipping of rare stacks.

Recommended: 1. It is what Google Fonts' vertical metrics guide asks
for (win metrics at the family's extremes, typo metrics for spacing,
`USE_TYPO_METRICS` on), and Swinter aims at every Latin, Cyrillic and
Greek language, stacked accents included. It is a visual change (line metrics):
shown in a PR and approved like any other.

### D-22 Thin zones are shallower than the Thin overshoots

Needed before: the zone class of SW-21 (Stage 3).

Each master declares alignment zones (`postscriptBlueValues`): 16
units deep in Thin and Display Thin, 24 in the others (32 above the
cap height in Black). Round shapes should end inside them. Counted
over every glyph of a master (#8, more in SW-21): the lowest smooth
point of round shapes, with how often it occurs.

| Master       | Zone | Depth of round bottoms       | Outside |
| ------------ | ---- | ---------------------------- | ------- |
| Thin         | -16  | -20 (53), -24 (34), -16 (12) | 108     |
| Display Thin | -16  | -16 (47), -20 (39), -24 (12) | 74      |
| Regular      | -24  | -20 (72), -24 (27)           | 12      |
| Black        | -24  | -20 (82), -14 (12), -24 (11) | 18      |

"Outside": bottoms up to 8 units below the zone. Above the cap
height, Thin has 70 tops 4 above its zone, Display Thin 51. One glyph
across its masters: the bowl of `a` ends at -24 / -26 / -18 in Thin /
Regular / Black. Zones steer the hinting of static fonts (D-12) and
are what a snapping script would aim at.

Options:

1. Deepen the Thin zones to what the glyphs do (24). No outline
   changes; hinting gets zones that hold the overshoots.
2. Keep the zones, pull the Thin overshoots in to 16. About 300
   points move by 4 or 8 units in two masters, each to be looked at:
   a thin stroke may want the larger overshoot.
3. Leave both: hinting flattens only part of the round glyphs.

Recommended: 1. It changes no outline, and the Thin overshoots look
deliberate: the same -20 and -24 as Regular. Taken until decided: no
snapping to the zones in the Thin masters.

### D-20 Require CI before merging into `master`

Needed before: merging the port.

CI (`.github/workflows/ci.yml`, #5) runs `Check` on three OSes and
`Proof` on every PR, but nothing stops a merge while it is red: the
repo has no branch protection or ruleset.

Options:

1. A ruleset on `master`: the three `Check` jobs required, `Proof`
   not (it only reports). Stacked PRs into `agents/*` stay free.
2. Nothing; the maintainer looks at the checks by hand.

Recommended: 1, once the stack of #1 to #5 is merged (the rule would
block merges while `master` has no CI).

### D-21 How a PR shows its proof page

Needed before: Stage 1 (design PRs).

CI uploads the page as the `proof` artifact: a zip to download and
unpack, linked from the job summary. Opening it in one click needs a
host, and every host needs a write permission CI has not got
(`contents: read` only).

Options:

1. Keep the artifact. No permission; two clicks and an unzip.
2. GitHub Pages, one folder per PR (`pages: write`, `id-token: write`
   in a separate workflow on `workflow_run`, so PR code never runs
   with write access). Pages has one site per repo: deploys of
   parallel PRs replace each other unless a branch holds all of them
   (`contents: write`).
3. A PR comment with the verdict and the artifact link
   (`pull-requests: write`, again via `workflow_run`).

Since D-18 the list of visual changes must be in the PR itself, so
the artifact alone no longer does.

Recommended: 3 now; 2 only if unzipping proves a real cost.

### D-12 Hinting for static fonts (was SW-7)

Needed before: the rest of SW-6.

Inter hints its static TTFs with `ttfautohint` and its static OTFs
with `psautohint`; its variable and web fonts ship unhinted. Hinting
mostly matters on Windows at low resolution. #6 builds the 36 static
TTFs unhinted; everything below is one more step on them.

Facts, from building `4f5f496` with Inter's pipeline (36 static fonts)
and from the tools' release pages, 2026-11-30:

| | `ttfautohint` (TTF)         | `psautohint` (OTF)            |
| --------- | --------------------- | ----------------------------- |
| State     | dormant: 1.8.4, 2021  | archived: 2.4.0, 2022         |
| Successor | `tilvisan` (Rust)     | `otfautohint` in AFDKO        |
| Time      | 0.16 s per font       | 1.5 s per font                |
| Size      | +27%, +6% as WOFF2    | about double                  |

- `ttfautohint-py` 0.6.1 (2026-07) has wheels for Linux x86_64, macOS
  and Windows; none for Linux arm64. `uv lock` takes it with the
  project's required environments: Linux arm64 gets the sdist, built
  from source there.
- AFDKO is active: 5.0.1, 2026-05.
- `tilvisan` writes TrueType hints and takes `ttfautohint`'s options.
  First released 2026; v0.2.2, 2026-11-20. Not tested here.
- No Rust tool was found that writes PostScript hints.

Facts on #6's static TTFs, tried outside the project, 2026-11-30, on
the 24-thread build machine:

- Hinted TTF: `ttfautohint-py` 0.6.1 with Inter's options
  (`--stem-width-mode=qqq --no-info`, the family's hinted Regular or
  Italic as `--reference`) runs on all 36: 0.11 s per font alone,
  0.46 s wall for 36 in parallel; 15.7 MB (Inter's 15.2 MB).
- Close to Inter's `static-ttf-hinted/`: every glyph of the 36 fonts
  in FreeType 2.13.2 at 9, 11, 12, 13, 14, 16 and 20 px, 742,140
  renders per mode. Monochrome, where hints place every pixel: 93.8%
  identical bitmaps. For scale: unhinted ours against Inter's unhinted
  87.9%, Inter's hinted against its own unhinted 11.3%. Grayscale:
  96.3% within 32/255 per pixel (31.5% identical, the unhinted fonts
  31.3%: sub-unit outline differences). Advances: identical in 742,134,
  although ours lack USE_MY_METRICS.
- OTF (CFF): `fontc` writes TrueType outlines only. Converting with
  fontTools alone works: quadratic to cubic (`qu2cu`, 1 unit) into
  CFF charstrings, 0.85 s for Inter Regular, 644 KB. `swinter diff`
  against Inter's `static-otf/Inter-Regular.otf` finds nothing beyond
  the TTF's accepted differences (by shape, no outline differs).
  Subroutinized with `cffsubr` 0.4.0 (wheels, bundles AFDKO's `tx`):
  0.8 s, 338 KB. `otfautohint` (AFDKO 5.0.1): 1.8 s wall, 10.4 s CPU
  per font, then subroutinized again: 369 KB (Inter's hinted OTF:
  626 KB, not subroutinized after hinting). `otfautohint` needs
  BlueValues and stems in the CFF Private dict; a TTF has none, so
  they would come from each master's `postscriptBlueValues`,
  `postscriptStemSnapH/V`, interpolated per instance. A second
  compiler is not needed.
- Collections and web fonts: `Inter.ttc` of 36 fonts with shared
  tables (fontTools `TTCollection`) in 0.18 s, 10.8 MB unhinted,
  13.8 MB hinted (Inter's, hinted: 13.3 MB). WOFF2 of the 36 statics:
  2.5 s wall in parallel, 0.62 s per font alone, 4.4 MB (Inter's
  `web/`: 4.2 MB). `Inter.otc` would follow from the OTFs the same way.

Options:

1. Hinted TTF only, no OTF: `ttfautohint-py`, a second of build time,
   plus `.ttc` and WOFF2 if wanted. One hinting tool, dormant upstream.
2. Both, as Inter: hinted TTF, and CFF OTF converted from it with
   fontTools, `cffsubr` and `otfautohint`; two more dependencies
   (AFDKO is large), blue zones per instance from the sources, about
   3.5 s per OTF.
3. Unhinted TTF only, as #6 builds now.

Recommended: 1. Hinting reproduces Inter's closely and costs under a
second; a CFF OTF adds nothing a TTF lacks for the software D-9 is
for, and doubles the hinting toolchain.

### D-13 Drop the Display optical size? (was SW-14)

Needed before: Stage 1.

Dropping it halves the masters (12 to 6) and all later drawing work.
The maintainer built static `InterDisplay` fonts in the fork, so it
may be in use.

Recommended: none yet. Decide on a proof page that shows text and
Display side by side at large sizes.

### D-14 Drop Italic? (was SW-15)

Needed before: Stage 1.

It doubles the drawing work.

Recommended: keep.

### D-15 Which features stay (was SW-16)

Needed before: Stage 1.

Inter has `cv01`-`cv16` and `ss01`-`ss08`, plus `calt`, `case`,
`dlig`, `frac`, `zero`, `tnum`, `sups`, `subs` and more. To prepare:
a page showing every alternate for the maintainer to tick.

### D-16 Where the reference fonts live for CI (was SW-28)

Needed before: SW-8.

`swinter diff` needs Inter's fonts from the old build (`make var` at
`4f5f496`, about 0.9 MB per TTF) wherever it runs. They are on the
build machine only, outside the repo. Inter's own v4.1 release files
do not work: they are not `353b61b9f`.

Options:

1. A GitHub release on this repo, e.g. tag `reference-4f5f496`, fonts
   as assets; CI downloads them. Keeps git history small; publishes
   Inter's fonts under our repo, which OFL allows.
2. Commit them under `reference/`, as plain files. Ruled out by D-19.
3. CI builds them from `4f5f496` with the old `Makefile` each run.
   Minutes per run, and the old toolchain no longer installs on a
   current Python.
4. Commit them under `reference/` through Git LFS (D-19): 2 variable
   and 36 static TTFs, 14 MB. Versioned with the code, nothing to
   publish by hand. Every CI checkout that fetches them counts
   against the account's LFS bandwidth quota (size not checked), so
   only the job that compares should fetch.

Recommended: 4, since D-19 made LFS the home of binary files. Later
gates compare against `master`'s build instead (SW-10), so the
reference matters only until the port is accepted; then it can go.

### D-17 Static fonts kern as the variable font, not as Inter's statics

Needed before: the first release with static fonts (SW-26).

Inter's static fonts kern 2 to 44 pairs per font otherwise than
Inter's own variable font at the same location: its static build
interpolated each instance's kerning from the sparse master kerning.
Ours are cut from the variable font, so they kern as it does. Checked
on all 36: every kerning, mark and shaping difference to Inter's
statics is the same as between Inter's variable font cut there and
Inter's statics; ours against that cut, none. Largest, in font
units: `Ƚ¬` 163 (Inter Black), `~Ж` 151 (Inter ExtraLight), `Ţũ` 149
(Inter Display Black), `Ẏ…` 128 (Inter ExtraLight). Listed in
`accepted-differences.toml`.

Options:

1. Keep: statics and the variable font agree, by construction.
2. Reproduce Inter's static kerning: per-instance kerning from sparse
   masters, a second kerning path.

Recommended: 1, taken until decided.

## Decided

All by the maintainer, unless the entry says otherwise.

### D-24 Scope: Latin, Cyrillic and Greek, finished

2026-12-01. Finish the coverage of the three scripts Inter has, and
make all of it consistently good. Other scripts may come later, not
now. What is missing, in numbers: SW-33 (marks), SW-53 (letters).

### D-19 Binary files go through Git LFS

2026-11-30. Never push a non-text file into the repo itself. Fonts,
images and archives are stored with Git LFS (`.gitattributes`);
`tests/test_repo.py` holds it. The tree had no binary file when this
was set up. Inter's 46 from the snapshot (`docs/`, removed in #5) stay
in the history of `master`'s root commit.

### D-18 Every visual change is shown and approved by a human

2026-11-30. A PR contains all its visual changes, not a sample, and
none of them merges without the maintainer's explicit approval.
Agents do not approve visual changes. How the tools hold this: SW-10
(the gate), D-21 (where the PR shows the list).

### D-11 No trademarks of proprietary fonts

2026-11-30. Never use them: not in files, code, commits, branch names,
PRs or comments. Name open fonts instead.

### D-10 The project's memory is files in `.agents/`

2026-11-30. `general-plan.md`, `issues.md`, `completed.md`,
`decisions.md`, flat, no subdirectory. Rejected: GitHub issues.

### D-9 Static fonts stay

2026-11-30. Not all software supports variable fonts, so we ship
static fonts next to the variable ones.

### D-8 A sane match, shown in a preview

2026-11-30. The port must match Inter in glyph set, character map,
features, kerning and metrics. Minor compiler differences are accepted
and listed, not fixed. The maintainer verifies on a preview page.

### D-7 Port everything, then drop

2026-11-30. Roman and Italic, text and Display, variable and static
all move to the new stack. What to drop is decided afterwards: D-13,
D-14, D-15.

### D-6 Port first, then redo the fork's fixes from scratch

2026-11-30. The new stack must reproduce Inter before any design
change. The changes in `keyclicker/inter` are redone on the new
format, not imported: more reliable than carrying patches across a
format change.

### D-5 Sources are UFO 3 + designspace

2026-11-30. Proposed by an agent after trying three formats on Inter,
accepted by the maintainer. It is the only format where both compiling
and scripted writing work today. Rejected: `.glyphspackage`
(`glyphsLib` cannot save one), `.fontra` (the conversion lost
instances, glyph names and export flags). Details: `general-plan.md`,
"Stack".

### D-4 The stack: `fontc`, `uv`, HarfBuzz, `fontspector`, Fontra

2026-11-30. The maintainer set the bar: modern, fast, reliable and
well maintained tooling. An agent proposed the tools after measuring
them on Inter; the maintainer accepted. Rejected: `fontmake` (19 s
against half a second), `fontbakery` (no pushes since 2025-11),
`diffenator3` as the gate (false kerning reports). Details:
`general-plan.md`, "Stack".

### D-3 Linux first, FOSS only, cross-platform

2026-11-30. We develop on Linux. The tools stay cross-platform; no
step may need one OS or proprietary software.

### D-2 Not for upstream

2026-11-30. Nothing here is meant to be PR'd to `rsms/inter`, so the
repo may be restructured freely.

### D-1 Start from a snapshot of official Inter, without its history

2026-11-30. Base: `rsms/inter@353b61b9f`, one root commit. Not the
fork `keyclicker/inter`, and not Inter's 1,955 commits and 76 tags.
Upstream fixes can still be cherry-picked from a temporary remote.
