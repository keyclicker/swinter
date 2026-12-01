# Decisions

Every decision of the project: the open ones first, then the decided
ones, newest first. The maintainer decides; agents prepare the options,
the facts and a recommendation.

Ids (`D-7`) are never reused or renumbered.

## Open

Waiting for the maintainer.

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

Recommended: 1 now, 3 when design PRs start; 2 only if unzipping
proves a real cost.

### D-12 Hinting for static fonts (was SW-7)

Needed before: SW-6.

Inter hints its static TTFs with `ttfautohint` and its static OTFs
with `psautohint`; its variable and web fonts ship unhinted. Hinting
mostly matters on Windows at low resolution.

Facts, from building `4f5f496` with Inter's pipeline (36 static fonts)
and from the tools' release pages, 2026-11-30:

| | `ttfautohint` (TTF)         | `psautohint` (OTF)            |
| --------- | --------------------- | ----------------------------- |
| State     | dormant: 1.8.4, 2021  | archived: 2.4.0, 2022         |
| Successor | `tilvisan` (Rust)     | `otfautohint` in AFDKO        |
| Time      | 0.16 s per font       | 1.5 s per font                |
| Size      | +27%, +6% as WOFF2    | about double                  |

- `ttfautohint-py` 0.6.1 (2026-07) has wheels for Linux x86_64, macOS
  and Windows; none for Linux arm64.
- AFDKO is active: 5.0.1, 2026-05.
- `tilvisan` writes TrueType hints and takes `ttfautohint`'s options.
  First released 2026; v0.2.2, 2026-11-20. Not tested here.
- No Rust tool was found that writes PostScript hints.

Options:

1. Hinted TTF only, no OTF. One hinting tool instead of two.
2. Both, as Inter: hinted TTF and hinted OTF (`otfautohint`).
3. Unhinted TTF only.

Recommended: 1.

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
2. Commit them under `reference/`. Simplest; every refresh adds about
   2 MB to history.
3. CI builds them from `4f5f496` with the old `Makefile` each run.
   Minutes per run, and the old toolchain no longer installs on a
   current Python.
4. Git LFS. Bandwidth quotas, one more tool.

Recommended: 1. Later gates compare against `master`'s build instead
(SW-10), so the reference matters only until the port is accepted.

## Decided

All by the maintainer, unless the entry says otherwise.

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
