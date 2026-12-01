# Swinter

A "Swiss" version of [Inter](https://github.com/rsms/inter): Inter moved
a bit towards the classic Swiss fonts, plus the maintainer's own
preferences. Built with FOSS tools only, on Linux first, mostly by
agents.

Not a fork to send back: nothing here is meant to be PR'd to
`rsms/inter`.

## State

Ported to the stack in `.agents/general-plan.md`; the design is still
Inter `353b61b9f` (family name `Inter Variable`). The port waits for
the maintainer's look at its preview (`swinter proof`). Stage 0
continues: static fonts (SW-6), safety net (SW-10). Inter's old build,
website and templates are gone (SW-9); everything in the tree is used.

- `sources/`: UFO 3 masters (`Inter-*.ufo`, 6 per style),
  `Inter-Roman.designspace`, `Inter-Italic.designspace`, feature code
  in `features/` (masters only `include` it). Anchors, widths and GDEF
  categories are Inter's (glyphsLib 6.7.1); notes, mark colours,
  guidelines and background layers are kept for editing
- `sources/Inter-*-Static.designspace`: the static fonts, 18 per
  style: same axes, masters and lib as the variable designspace (a
  test holds them equal), other instances, with their names, panose
  and WWS names. Separate because `fontc` puts every instance into
  `fvar`
- `tools/swinter/`: the CLI; `tests/`: pytest
- `accepted-differences.toml`: known differences from Inter's build,
  by exact id and hit count
- `accepted-base-differences.toml`: differences every PR has against
  its base build (the git commit in the names, a dead lookup)
- `.github/workflows/ci.yml`: on every PR and on `master`. `Check`:
  ruff, pytest, build on Linux, macOS, Windows; the Linux fonts as the
  `fonts` artifact. `Proof` (PRs): diff and proof page against the
  base branch's build, the `proof` artifact, counts in the job
  summary. It reports and never fails on differences; it passes with a
  notice when the base has no uv project (today `master`)
- `notes/inter/`: what Inter knew and the build does not read: stems,
  scaler values for sups and small caps, sample texts, install notes.
  See its README
- `scripts/glyphs_to_ufo.py`: the one-off conversion, kept for record

Commands:

```sh
uv sync                     # once
uv run swinter build        # build/fonts/var/*.ttf, *.woff2, ~2.5 s
uv run swinter build --static   # + build/fonts/static/*.ttf (36), ~6 s
uv run swinter build Inter-Bold # one static font and its variable font
uv run swinter diff FONT REFERENCE --accept accepted-differences.toml
                            # ~7 s per variable font
uv run swinter diff build/fonts/static REF/static-ttf \
    --accept accepted-differences.toml   # folders: 36 fonts, ~35 s
uv run swinter proof --before DIR   # build/proof/index.html, <1 s
uv run pytest               # incl. source and mutation checks, ~30 s
uv run ruff check
```

Static fonts are cut from the variable fonts (`tools/swinter/static.py`):
an edit to the sources reaches them through the variable font, so
`swinter build` alone is the loop; `--static` when the statics matter.
Two static fonts compare by shape: other points pass when the outlines
are within `--shape-tolerance` (4 units); variable fonts compare by
points.

`swinter proof` writes the page a person judges a change on: before
and after in the browser's own rendering, the differences of `swinter
diff` grouped by kind, text, sizes, the character set. `--before` is
the old fonts (a folder with the Roman and the Italic), `--after`
defaults to `build/fonts/var`, the diff JSON to `build/diff/`. Run
`build`, then `diff` per font, then `proof`: a JSON made for other
font bytes is refused. The site is static; never commit it.

Editing sources with scripts: use `ufoLib2`; load + save changes no
byte. Keep per master what must agree (`tests/test_sources.py`): every
kerning rule in every master, the same groups, lib and features.
Anchors in composites are written out, not propagated (SW-31).

## Memory

Agents keep no memory between sessions. `.agents/` is the project's.

| File              | Holds                                            |
| ----------------- | ------------------------------------------------ |
| `general-plan.md` | the manifest: goals, rules, stack, stages        |
| `issues.md`       | open work: tasks and found bugs                  |
| `completed.md`    | finished issues, moved here from `issues.md`     |
| `decisions.md`    | every decision: open ones first, then the made   |

- Read `general-plan.md`, `issues.md` and `decisions.md` before you
  start.
- Change `general-plan.md` only when the maintainer changes direction.
- Found a bug, a risk or an open question? Add an issue, even if you
  will not fix it now.
- Finished an issue? Move it to `completed.md` in the same PR: date,
  PR, outcome in a few lines.
- Need the maintainer's call? Add it under "Open" in `decisions.md`:
  options, facts, a recommendation. Take the conservative path until
  it is decided; when it is, move it to "Decided" with the date.
- Issue ids (`SW-12`) and decision ids (`D-7`) are never reused or
  renumbered. Next issue id: the highest in `issues.md`,
  `completed.md` and the "was SW-" notes of `decisions.md`, plus one.
- Write facts, with numbers and how they were measured. No session
  narration.

## Rules

- Linux first, FOSS only. The tools stay cross-platform: no step may
  need one OS, or proprietary software such as the Glyphs app or
  RoboFont.
- A PR shows every visual change it makes: all of them, not a sample.
  Visual is anything a reader could see: outlines, widths, kerning,
  mark positions, substitutions, line metrics. The list is `swinter
  diff` against the base; the PR body states it and the proof page
  shows it. A PR meant to change nothing visual shows an empty list.
- Nothing visual merges without the maintainer's explicit approval of
  that list. An agent never approves a visual change, its own or
  another agent's, and never accepts one by adding an accept rule.
- The repo holds text only. A binary file (font, image, archive)
  goes through Git LFS, by the patterns in `.gitattributes`; a test
  fails otherwise. Build output is not committed at all.
- Never use the trademarks of proprietary fonts: not in files, code,
  commits, branch names, PRs or comments. Name open fonts instead.
- Reference fonts (Nimbus Sans, TeX Gyre Heros) are for looking and
  measuring. Never copy outlines from a font whose licence is not
  OFL-compatible.
- Keep `LICENSE.txt` and Inter's copyright: the fonts stay OFL-1.1.
