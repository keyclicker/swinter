# Swinter: general plan

The manifest. What we build, by which rules, with which tools, in which
order. Tasks and bugs live in `issues.md`, decisions in `decisions.md`.

## What it is

Swinter is Inter with a Swiss accent: a bit more like the classic
Swiss fonts, plus the maintainer's own preferences. It starts as an
exact copy of Inter and diverges on purpose, one reviewed change at a
time.

## Goals

1. Redo the changes from the earlier fork (`keyclicker/inter`, branch
   `swinter`): its default alternates, its `ss07` fix, its name.
2. Remove the Inter features we do not need.
3. Redraw `R`, `a` and `Q` after Nimbus Sans and other open
   Swiss-style fonts.
4. Lower the dot of `i`, as classic Swiss fonts have it.
5. Fix the `зʼї` rendering bug.
6. Make the Cyrillic prettier: research other Swiss-style Cyrillics
   first.
7. Clean up badly snapped outlines.
8. Fix the issues we find, and the ones people reported on
   `rsms/inter`.
9. Finish the coverage of Latin, Cyrillic and Greek: every living
   language written in them has its letters and shapes right. Other
   scripts: maybe later, not now. A stable core first: the fonts are
   trimmed to 1,002 characters, and the cut groups, Greek among them,
   come back one by one (D-100, D-105).

## Rules

- **Not for upstream.** We never PR to `rsms/inter`, so we are free to
  restructure the repo.
- **Linux first, FOSS only.** We develop on Linux, but the tools stay
  cross-platform: nothing may need one OS, or proprietary software
  such as the Glyphs app.
- **Tools first.** Agents do the work, so building, rendering and
  testing a font must be fast and scriptable before design starts.
- **Tooling is modern, fast, reliable and well maintained.** A tool
  that fails one of the four needs a reason to stay.
- **Port first, match Inter, then change.** The new stack must
  reproduce Inter before any design change. The fork's fixes are
  redone from scratch on the new format, not imported.
- **A sane match.** Same glyph set, character map, features, kerning
  and metrics. Minor compiler differences are accepted and listed, not
  fixed.
- **People verify by eye.** Every PR shows all the visual changes it
  makes, on a preview the maintainer can open. Nothing visual merges
  without the maintainer's explicit approval.
- **Port everything, then drop.** Roman and Italic, text and Display,
  variable and static fonts all move to the new stack. What to drop is
  decided afterwards. Decided 2026-12-01: Display and Italic stay;
  Display is almost the primary design (D-13, D-14). Features: D-15.

## Stack

Chosen 2026-11-30, after trying each tool on Inter.

| Job             | Tool                                        |
| --------------- | ------------------------------------------- |
| Sources         | UFO 3 + `.designspace`                      |
| Compiler        | `fontc`                                     |
| Scripted edits  | `ufoLib2`, `fontTools`                      |
| Environment     | `uv`, with a lockfile                       |
| Shaping, render | HarfBuzz: `hb-shape`, `hb-view`, `uharfbuzz` |
| Merge gate      | our own HarfBuzz comparison against `master` |
| Lint            | `fontspector`                               |
| Visual report   | `swinter proof`, our own static page        |
| Hand editing    | Fontra                                      |

One CLI wraps it: `uv run swinter build | render | shape | diff |
lint | proof`. It replaces the `Makefile` and most of `misc/tools/`.

Outputs: variable TTF and WOFF2, plus static fonts for software that
cannot use variable ones.

Why, in numbers (Inter Roman, variable font, one machine):

- `fontc` compiles it in about half a second: 0.44 s from Glyphs,
  0.38 s from UFO, 0.52 s from Fontra sources. The old `fontmake`
  pipeline needs 19 s for Roman and Italic.
- `ufoLib2` loads and saves a 3,025-file master in under 0.5 s each
  way, byte-identical.
- `fontspector` runs 130 checks in 1.4 s.

Not used:

- `.glyphspackage` as the source: `glyphsLib` reads it but cannot save
  one; Fontra's Glyphs backend writes only outlines, components,
  anchors, guidelines and features.
- `.fontra` as the source: converting Inter with Fontra's own tool
  lost named instances, production glyph names and export flags. One
  command away if it matures.
- `fontmake`: slow, superseded by `fontc`.
- `fontbakery`: no pushes since 2025-11; `fontspector` replaces it.
- `diffenator3`: as the gate, 69 s a run, and it reported 121,564
  kerning changes where shaping showed none. Its HTML report is not
  used either: the proof page is `swinter proof`.
- FontForge, Runebender: legacy or dead. Glyphs, RoboFont: proprietary.

## Stages

| # | Stage                                                 | Goals |
| - | ----------------------------------------------------- | ----- |
| 0 | Port to the new stack, matching Inter; build the tools |       |
| 1 | Make it Swinter: prune, rename, redo the fork's fixes | 1, 2  |
| 2 | Shaping: `зʼї`, marks on Cyrillic and Greek; test first | 5, 9  |
| 3 | Outline cleanup                                       | 7     |
| 4 | Latin: `R`, `a`, `Q`, the `i` dot                     | 3, 4  |
| 5 | Cyrillic: research report, then redraw in batches     | 6     |
| 6 | Coverage: the trimmed groups, the missing letters     | 9     |
| 7 | Upstream issues, then the first release               | 8     |

Design stages (4, 5) work the same way: a reference study, two or
three variants in one master on a proof page, the maintainer picks,
then the choice goes to every master and every dependent glyph.
