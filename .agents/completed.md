# Completed

Finished issues, one entry each: id, date, PR, outcome in at most two
lines. Sorted by id, not by date, so PRs that finish different issues
touch different lines. Details live in the PR and its commit; for the
issues below up to 2026-12-01, in `notes/stage-0-record.md`.

- SW-1, 2026-11-30, `2ae8af19` (D-26): one root commit, Inter's tree at
  `353b61b9f` without its binary files and history.
- SW-2, 2026-11-30, no PR: UFO + designspace built with `fontc`; see
  `general-plan.md`, "Stack".
- SW-3, 2026-11-30, #2 and #3: `swinter build` with `fontc`, 2.4 s; matches
  Inter's build up to 37 / 43 accepted differences.
- SW-4, 2026-11-30, #3: sources converted to 12 UFOs and designspaces by
  glyphsLib 6.7.1; editing data kept, backup layers dropped.
- SW-5, 2026-11-30, #2 to #4: `swinter diff` match report, 0 open
  differences; `swinter proof` preview page.
- SW-8, 2026-11-30, #5: CI, `Check` on Linux, macOS, Windows and `Proof`
  on PRs.
- SW-9, 2026-11-30, #5: Inter's site and old build removed; what later
  stages need kept in `notes/inter/`.
- SW-11, 2026-11-30, #8: `swinter render` and `swinter shape`: glyphs and
  text as PNG and JSON.
- SW-13, 2026-12-01, #17: Fontra serves a sandbox for hand edits; what it
  writes measured, the damage caught by tests.
- SW-30, 2026-11-30, #6: the 18 static instances per style, Display too,
  in `Inter-*-Static.designspace`.
- SW-34, 2026-11-30, #10: closed, `remove_overlaps` sets every lsb itself
  (SW-44).
- SW-40, 2026-11-30, #6: stale ruff exclude removed.
- SW-44, 2026-11-30, #10: static overlap removal clean on the grid
  (`swinter.overlaps`); 125 lint findings gone.
- SW-52, 2026-12-01, #16: `swinter diff` is exact by default; the old
  tolerances only with `--other-compiler`.
- SW-71, 2026-12-01, #18: CI's `Proof` builds `--static` on both sides
  and diffs `var` and `static`.
- SW-72, 2026-12-01, #18: `swinter diff` sees hinting, `glyf` flags and
  every variation region; proof refuses tolerant or mixed builds.
- SW-82, 2026-12-01, #23: sources renamed `Inter-*` to `Swinter-*`; fonts
  unchanged (`swinter diff`: none).
