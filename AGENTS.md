# Swinter

A "Swiss" version of [Inter](https://github.com/rsms/inter): Inter moved
a bit towards the classic Swiss fonts, plus the maintainer's own
preferences. Built with FOSS tools only, on Linux first, mostly by
agents.

Not a fork to send back: nothing here is meant to be PR'd to
`rsms/inter`.

## State

The tree is still an unmodified snapshot of `rsms/inter@353b61b9f`
(v4.1 + 14 commits):

- `src/`: Glyphs sources, `Inter-Roman.glyphspackage` and
  `Inter-Italic.glyphspackage`
- `Makefile`, `misc/tools/`: Inter's `fontmake` build
- `docs/`: Inter's website

The port to the stack in `.agents/general-plan.md` has not started:
`SW-3` in `.agents/issues.md`. Rewrite this section when it lands.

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
  renumbered. Next issue id: the highest in `issues.md` and
  `completed.md`, plus one. `SW-7`, `SW-14`, `SW-15` and `SW-16` are
  retired: they became `D-12` to `D-15`.
- Write facts, with numbers and how they were measured. No session
  narration.

## Rules

- Linux first, FOSS only. The tools stay cross-platform: no step may
  need one OS, or proprietary software such as the Glyphs app or
  RoboFont.
- A change to what the font renders or shapes ships with a preview the
  maintainer can open and judge. No preview, not done.
- Never use the trademarks of proprietary fonts: not in files, code,
  commits, branch names, PRs or comments. Name open fonts instead.
- Reference fonts (Nimbus Sans, TeX Gyre Heros) are for looking and
  measuring. Never copy outlines from a font whose licence is not
  OFL-compatible.
- Keep `LICENSE.txt` and Inter's copyright: the fonts stay OFL-1.1.
