# Swinter

A "Swiss" version of [Inter](https://github.com/rsms/inter): Inter moved
a bit towards the classic Swiss fonts, plus the maintainer's own
preferences. Built with FOSS tools only, on Linux first, mostly by
agents.

Not a fork to send back: nothing here is meant to be PR'd to
`rsms/inter`.

## State

Ported to the stack in `.agents/general-plan.md`, merged into `master`
and accepted by the maintainer (2026-12-01). Named Swinter, version
0.2 (`version.txt`, D-31, D-32); the design is Inter `353b61b9f`
less 16 switches (SW-150), with the tailed `l`, spurred `G`, tailed
`a` and alternate `1` by default (SW-18), and square dots, commas and
quotes, the round ones under `ss04` (SW-19). The switches carry D-15's
tags, `calt` raises only the colon of `12:30` (SW-113). The dot job
(SW-296) is done: `ї Ї ϊ Ϊ` carry a narrow dieresis and `ї Ї` their
own width, the last round dots are square, `¿` has a capital form;
the round family has the advances and the kerning of the square one,
the square quotes tuck as Inter's default ones did, and a floor
keeps a capital off the dots after it and a quote off the mark
beside it, at every weight (D-53 to D-67). The dot rules followed
(SW-325): the dot of `i` is as wide as its stem, ends on the capital
height in every master and keeps one height from Thin to Regular
(D-68 to D-73). The quote rules closed it (SW-326): the full stop is
the head of comma and quotes, the straight quotes end with the curly
ones and stand as their head does, and a quote keeps the floor from
the letter beside it at `opsz` 14, 23 and 32 (D-74 to D-82). Then
the trim (SW-363): the fonts keep a
core of 1,002 characters, 1,485 glyphs in the Roman and 1,452 in the
Italic: Latin with Vietnamese and Pinyin, the letters of every living
language of a million speakers or more, Cyrillic, figures, signs and
symbols. Greek, the phonetic alphabet, the circled characters with
`ss01` and `ss02`, and 8 more groups wait in `trimmed.toml`, to come
back one by one; until then Greek is the only such language unwritten
(D-100 to D-110, D-112, SW-364). A mark typed after a letter sits on
it, in Cyrillic and Greek too, and the cut letters typed in parts set
their mark as they did (D-113). Round two of the
dot job (SW-340) is what the maintainer chose from its brief: the
dots of `ї` are as wide as the dot of `i` on a wider letter, and a
pair keeps the dots of `її` 1.5 gaps apart; the full stop is as tall
as the dot of `i` in Thin and all of Display, and the square of
`v0.2` again at text Regular; the comma hangs lower, and the
combining comma below is that comma, with a round twin, the one glyph
the trim did not leave; `! ?` hold the full stop whole; with `ss04`
every dot is a circle, the round dots of `ї` as large as its advance
holds, and the comma and quotes end in an upright cut (D-83 to D-95).
The letters stage (SW-390) is what he picked of its page: at Black
`a` stands on its whole stem, the tail of `Q` is a straight bar cut
square, the top of `t` is cut and taller, the bars of `f t` are
shorter and no kerning makes them touch, `Я я` are drawings of their
own; `cv07` and `cv08` bring back Inter's `t` and tail of `Q`
(D-120). The leg of `R` waits for his pick (SW-22).
What comes next: "Next" in `.agents/issues.md`.

- `sources/Swinter-*.ufo`: 12 UFO 3 masters: Thin, Regular, Black, each
  as text and Display, Roman and Italic
- `sources/Swinter-{Roman,Italic}.designspace`: the variable fonts, axes
  `wght` 100-900 and `opsz` 14-32; `-Static.designspace`: the 18
  static instances per style (SW-36)
- `sources/features/`: feature code; the masters only `include` it
- `tools/swinter/`: the CLI; `tests/`: pytest
- `accepted-differences.toml`: known differences from Inter's build,
  names and version included; frozen at `v0.1`, the last build of
  Inter's design (SW-130, D-37);
  `accepted-base-differences.toml`: those every PR has against its base
- `accepted-lint.toml`: the `fontspector` findings known and triaged
- `known-causes.toml`: causes `swinter diff` names for open
  differences, with their issue; the proof page shows them, the
  records stay open
- `promoted-spacing.toml`: the spacing SW-19 changes beyond its
  switches, glyph by glyph (`swinter diff --spacing`)
- `tucked-pairs.toml`: the pairs the square quotes took from Inter's
  default ones (D-63), with Inter's values, and the slack a tuck
  keeps its level by; `dot_kerning.py --floors` takes them again
  from it
- `trimmed.toml`: the groups of glyphs cut from the fonts, each with
  all it took and the revision it was cut at (`swinter.trim`)
- `tests/switches/`: what every switch does to each character, per
  style (`tests/test_switches.py`)
- `.github/workflows/ci.yml`: on demand only until the first release
  (D-20); `Check` on Linux, macOS and Windows; `Proof` needs a PR, so
  a manual run skips it
- `notes/inter/`: what Inter knew and the build does not read: stems,
  scaler values, sample texts
- `notes/reference-fonts.md`: the open reference fonts and what each
  is for
- `scripts/glyphs_to_ufo.py`: the one-off conversion, for the record;
  `clear_background_unicodes.py`: after Fontra (SW-64);
  `delete_glyphs.py`: delete glyphs from every master of a style, with
  their kerning, groups and lib entries; `restore_glyphs.py`: bring
  them back from a git revision, the same way (SW-251), or a trimmed
  group with `--group`; `trim_glyphs.py`: cut groups of
  `trimmed.toml` (SW-362);
  `promote_alternates.py`: make a switch's alternates the default
  glyphs (SW-18, SW-19); `complete_twins.py`: draw by rule the twins
  a switch misses, glyphs built on what it swaps (SW-19);
  `square_punctuation.py`: SW-19's edit of the sources, for the
  record; `dot_geometry.py`: the same for the dot job's first PR,
  `dot_kerning.py` for its second (SW-296), `dot_rules.py` for the
  dot rules (SW-325), `quote_rules.py` for the quote rules (SW-326),
  `dot_round_two.py` for the dot job's second round (SW-340),
  `trim_counts.py` for the counts of the trim (SW-363),
  `pinyin_rules.py` for Pinyin's return (SW-378), `mark_anchors.py`
  for the anchors a typed mark needs (SW-33), `letter_rules.py` for
  the letters stage (SW-390), `skip_parts.py` for the Pinyin parts no
  character reaches (SW-381)

## Commands

`uv sync` once, then `uv run <command>`. Details are in each
command's `--help`. Output goes to the ignored `build/`: never commit
it.

- `swinter render GLYPH...` (0.3 s): see glyphs of the sources, no
  build: points, metrics, every master, over a reference font or a
  git revision; numbers as JSON
- `swinter build` (2.5 s): the variable fonts, in a fresh
  `build/fonts`; `--static` (6 s) when the 36 static fonts matter
- `swinter shape TEXT...` (0.2 s): see how a built font sets a text:
  glyphs, positions, gaps; two fonts on one text
- `swinter diff FONT REFERENCE` (10 s): prove what a change did, and
  did not do, to the font's behaviour; exact, `--other-compiler`
  against Inter's own build only, with `--rename Inter=Swinter`. Each
  kerning and mark test sets the glyphs it was made for, or is counted
  not reachable by text; besides, the `GPOS` gate compares every
  kerning, mark and positioning value glyph by glyph. A test follows
  from removed glyphs, private-use characters or features only where
  the font sets it exactly as the reference less those removals; a
  glyph that something kept reached stays open.
  `--promoted TAG,...` for a change that made switches the default:
  the reference is shaped with them on; `--switch-back TAG` names the
  font's switch that brings the whole old family back, and
  `--back-reference FONT` a build that has what it brings back and
  the reference lacks (old `ss03`'s commas: `94749118`); `--spacing
  TOML` states the spacing it changes besides, each value checked.
  `--retag OLD=NEW,...` for switches moved to other tags; `--cut TAG`
  for rules cut from a feature that stays, `--aalt TAG,...` for `aalt`
  rewritten from the features it names: records set as the reference
  so get the causes `cut` and `aalt_relisted` (SW-113).
  `--trimmed trimmed.toml` for a change that cuts groups: their
  characters, glyphs and switches are removals, each named by its
  group; a kept glyph that changes stays open, and kept text the cut
  changes gets the cause `cut_glyphs` (SW-362). A restore needs none.
  Against the base, diff both folders of a `--static` build, `var`
  and `static` (23 s), one at a time: on a folder it starts a worker
  per core, over 1 GB each (SW-382). Run it, `pytest` and `--floors`
  as `systemd-run --user --scope -q -p MemoryMax=14G -- env
  PYTHON_CPU_COUNT=6 uv run …`, so a runaway kills only itself; never
  `json.load` a report, they pass 1 GB
- `swinter lint` (2 s): `fontspector` on the built fonts (`build
  --static` first) against its baseline, `accepted-lint.toml`
- `swinter proof --before DIR` (<1 s): the page the maintainer judges
  a change on; `--lead TEXT` shows lines before over after, first
- `swinter compare --ref FONT...` (3 s): the page he lays reference
  fonts over ours on, marks what he prefers and copies the marks
- `swinter lab` (<1 s): Inter's lab page on the built fonts, to try
  any text, size, weight, `opsz` and feature by hand
- `pytest` (2.5 min) and `ruff check`: before every push. CI runs on
  demand only until the first release (D-20), so these two are the
  only gate

## Before you edit sources

- Edit with `ufoLib2` scripts: load + save changes no byte.
- Delete glyphs with `scripts/delete_glyphs.py`: every layer, kerning,
  groups and lib of a style's masters at once; it refuses while a
  glyph that stays holds one. Rules that name them are edited by hand.
- Bring deleted glyphs back with `scripts/restore_glyphs.py REV`:
  every layer, kerning, groups and lib they had at REV, less their
  private-use code points (D-15); `--since` reads REV through later
  renames. Rules are written by hand.
- Cut a group of glyphs with `scripts/trim_glyphs.py ID`, from its
  entry in `trimmed.toml`: every master, the skip lists, notes, code
  points, the feature lines and class members that name it, its
  switches' files; a part it leaves to kept glyphs only stays in the
  sources and leaves the fonts (`skipped`); the record takes all of
  it. `restore_glyphs.py --group ID` brings it back and prints what
  is left by hand. Private-use code points wait for their group
  (D-112). Check shared parts for other groups' non-private code
  points (SW-369, SW-372). Groups cut at one revision and
  restored in any order leave the sources byte for byte as they
  were, but the dead pair of
  SW-360 in each master and text written by hand, such as
  `sources/features/README.md` on `ss01` and `ss02`
  (`tests/test_trim_glyphs.py`). A line naming
  two groups comes back with the last of them; a class member, with
  its own.
- What `trimmed.toml` holds is out of the sources, and the rules here
  that name it (`ϊ Ϊ`, the Greek raised dot, `ʘ Ͼ Ͽ`) hold again when
  its group comes back. Tests pass over exactly the glyphs, groups,
  characters and switches it holds (`tests/away.py`), and so does
  `dot_kerning.py --floors`: a tuck on a kerning group a cut took
  members from is taken over the letters left (D-85). The scripts
  kept for the record and their lists name the design before the cut.
- A group comes back with the dots, commas, quotes and stems of the
  day it was cut, not with the rules made since: SW-341 lists what a
  restore must redo, glyph by glyph and by which script.
- Make alternates the default with `scripts/promote_alternates.py`:
  the drawing moves to the default's name, kerning follows it; it
  prints the feature lines to rewrite by hand. `--orphans` takes the
  alternates no rule names, `--kept-suffix` names the old drawings
  (`.round`), `--own-groups` keeps a default's group where its
  alternate had none.
- A switch that misses glyphs built on what it swaps (`ss07` squares
  the dot, not `ĳ`): `scripts/complete_twins.py` draws their twins by
  rule (D-43) before the promotion.
- `tests/test_sources.py` holds what must agree across masters:
  compatible outlines, every kerning rule in every master, the same
  groups, lib and features.
- `ї Ї ϊ Ϊ` carry `dieresiscomb.narrow`, not `dieresiscomb`: a part
  no font holds (`public.skipExportGlyphs`, in the masters and the
  designspaces), with a round twin; `ї Ї` are wider than `і І` to
  hold it. Latin `ï Ï` keep the wide dieresis (D-54). Its dots are as
  wide as the dot of `i` to Regular, three quarters of the stem at
  Black; `ї Ї` take their advance from it, and a kerning pair keeps
  the dots of `її ЇЇ` 1.5 gaps apart (D-83, D-84; `YI` and `GROUPED`
  of `scripts/dot_round_two.py`): change dots, advance and pair
  together (its glyph note; `tests/test_dots.py` and
  `tests/test_dot_rules.py` hold what must stay true).
- The dot of `i` is `dotaccentcomb`: as wide as the stem of
  `idotless`, from `BOTTOM` of `scripts/dot_rules.py` to the capital
  height, one height from Thin to Regular (D-68). About 240 glyphs
  follow it by component; the dieresis of the Italic,
  `dieresistonos`, the narrow dieresis, the superscript `i j` and ten
  rare marks draw it again and must be moved with it (`DRAWN`,
  `BY_RATIO`). A dot under
  an accent stays on its line; `tests/test_dot_rules.py` holds the
  rules.
- With `ss04` every dot is a circle, as wide as tall, in the Italic
  one that leans: the round dot of `i` and the round dieresis by the
  diameters of `scripts/dot_round_two.py` (`ROUND_DOT`, `ROUND_PAIR`).
  The round full stop keeps its width, but for Black (412 to 410); the
  dots of the round `! ¡ ?` are the round full stop's (428 to 410 at
  Black); the small `i j` get a circle of the ink their oval had (189
  by 164 to 176 at Regular). 16 are drawn (`tests/test_dot_rules.py`);
  `top` follows the top of the dot it sat on (D-89, D-90).
- The round dots of `ї` (`dieresiscomb.narrow.round`, `ROUND_YI`)
  reverse D-71: not as heavy as the square ones but as large as the
  square letter's advance and pair hold with the dots of `її` 1.5
  gaps apart, the gap never tighter than Inter's (D-91). A change to
  the advance or the pair of `ї` changes them.
- The full stop is `period`, and the head of `comma`; a quote is the
  comma with its head's top on the capital height, a low quote that
  quote on the baseline, `commaaccent` the comma at nine tenths, and
  the combining comma below, `commabelowcmb`, is `commaaccent` on its
  own anchor, with a round twin (D-95). The
  full stop is as tall as the dot of `i` in Thin and at every weight
  of Display; text Regular has the square of `v0.2` (D-74, D-86). The
  comma ends 313 units under the baseline, 303 in Display, deeper at
  Black (D-87), and no comma below a letter may end under the lowest
  sign of the fonts.
  A change to one of them goes through all: `scripts/quote_rules.py`
  has the rule of each glyph built on them (the colon keeps its top,
  the middle dot its middle); `ʘ Ͼ Ͽ` draw a dot of their own.
  `tests/test_quote_rules.py` holds the rules.
- `! ?` hold the full stop whole, never scaled; in the Black masters
  their stem keeps Inter's white over it, 115 and 88 units, so a
  change to the full stop there moves the end of the stem (D-88;
  `cut_stem` of `scripts/dot_round_two.py`).
- The round comma and quotes are one drawing, `quoteright.round`: its
  tail ends in an upright cut (D-92). The Italic draws its reversed
  quotes, `quotereversed` and the round two: each is its model
  turned over, with a point more where a curve turns (D-93; `TURNED`,
  `turned` and `extremes` of `scripts/dot_round_two.py`), to be
  turned again after a change to `quoteright` or `quoteright.round`.
- `'` ends where `’` ends and has the side bearings of its head; `"`
  is two of it (D-75). The Greek raised dot has its own kerning
  group, `anoteleia`, not the straight quotes' (D-79).
- A round twin `X.round` has the advance, the kerning groups and the
  glyph pairs of `X` (D-61, D-62; `tests/test_families.py`): change
  both or neither. A pair that tucks a quote keeps the distance
  Inter's own pairs of the square quotes keep in that master (D-63,
  D-80; `tests/test_dots.py` works each one out from
  `tucked-pairs.toml`: 85 in the Roman, 84 in the Italic).
- The floors: 100 units, Display 80, between a capital and the dots
  after it and between a quote and every letter or figure the fonts
  encode, whole glyphs, at each 100 of `wght` and at `opsz` 14, 23
  and 32 (D-64, D-67, D-76; `tests/test_floors.py`). A pair Inter
  kerned by name stands (`KEPT`, `NAMED`, the record's).
- After a change to a dot, a mark, a quote or a letter beside one:
  `uv run scripts/dot_kerning.py --floors` (1 min) takes the tucks
  again and finds the floors anew from the sources; run twice it
  changes no byte. It overwrites every pair of a quote and a letter
  that is not in `KEPT`, `NAMED` or the record: a pair kerned by
  hand (Fontra) must be added to `KEPT` first, or the next run
  loses it.
- The letters (D-120; `scripts/letter_rules.py` has the numbers,
  `tests/test_letter_rules.py` holds the rules): the stem of `t` is
  `_part.t_base`, its top cut, and `t.sups` draws it again; the bars
  of `f t` start `ROOM` off the left edge and no pair pulls two bars
  together; the tail of `Q` is a bar at 43 degrees; the Black `a` of
  the Roman stands on its stem; `Я я` are drawn, never `R` in a
  mirror. A letter built on `f t` follows it (`users`): `ŧ` has the
  advance of `t` (one more in Italic) and a stroke as long as its
  bar. The subscript has the advance of its superior in both styles.
  `ä ạ ậ ặ` and the Cyrillic `a` kern on the right as their own group,
  `adieresis`, no longer
  with the tailed `l` (SW-393).
- The five exceptions for the tail of `Q` belong to `Q` alone
  (D-121). Keep the pairs of its group for `Q.1` and the other
  round capitals. Check the interpolated gaps in `tests/test_floors.py`.
- Inter's `t` and `Q` are kept for `cv07` and `cv08`: `t.2` and a
  `.2` copy of every glyph built on `t`, on the flat stem
  `_part.t_base.2`, and `Q.1`, with Inter's advances, in the kerning
  groups of their defaults. A change of `t` or `Q` leaves them; a new
  glyph built on `t` needs its `.2` copy and a rule. The compact
  `t.1`, in no font (SW-152), stand on the flat stem too. `cv06` is
  reserved for Inter's `R`.
- Anchors in composites are written out, not propagated (SW-31): an
  anchor moved in a base glyph needs the same move in its composites.
- Every Cyrillic letter has a `top`, placed as `scripts/mark_anchors.py`
  says (D-113). A glyph that gets its first anchor needs `base` in the
  masters' `public.openTypeCategories`: Inter's GDEF classes name only
  glyphs it gave anchors, and a mark attaches to a base glyph only
  (`tests/test_marks.py`).
- The features Glyphs generated are frozen code (SW-32): a new
  suffixed glyph (`.tf`, `.case`) joins no feature by itself.
- A switch changed on purpose: `pytest tests/test_switches.py
  --write-switches`; the diff of `tests/switches/` is what it changed.
- Sources use Glyphs' names (`yi-cy`), built fonts production names
  (`uni0457`). Name a glyph by its character and both tools find it.
- The Thin masters' alignment zones are 16 deep, shallower than their
  overshoots; D-22 deepens them to 24 (SW-60). Snap to 24 there, never
  to 16. Overshoot depths change only in the cleanup of SW-21, as a
  visual change.
- Kept in the UFOs for editing: notes, mark colours, guidelines,
  background layers (D-29: about half show the glyph a shape was built
  from, SW-62). Anchors, widths and GDEF categories are
  Inter's (glyphsLib 6.7.1).
- A glyph note holds design intent and what must stay in sync ("redraw
  together with /X"): the same text in every master of a style, `/name`
  naming a real glyph (tested). What a glyph is built from goes into
  SW-62's list, not a new note; open bugs into `.agents/issues.md`.
- The loop: edit, `swinter render GLYPH -m all --before HEAD`, then
  `swinter build` and `swinter shape` or `swinter diff`. Static fonts
  are cut from the variable ones, so they follow.

## Fontra

The maintainer's debug view of the sources first, then a way for him
to make manual edits that an agent stages. Agents do not edit with
it. What it writes: SW-13 in `notes/stage-0-record.md`.

- It serves a sandbox checkout only (branch `agents/hand-edits`, never
  pushed), never a worktree an agent works in. Keep the sandbox at
  `origin/master`, so he sees the real sources.
- A change there means nothing unless he says he made edits to stage;
  anything else is accidental: discard it.
- His edits: outlines, anchors, components, widths, kerning values.
  Not Font Info, sources or axes, features: those it writes wrong,
  partly unseen (SW-13). Not measured yet: SW-63. The pencil column of
  the Glyph sources panel edits all 6 masters at once; an edit in one
  master only may break compatibility, saved without a warning.
- Only `glyphs*/*.glif` and `kerning.plist` may come out of the
  sandbox.
- On his word only: stop Fontra; `git status` in the sandbox: stage
  the glyphs he names, ask about any other changed glyph, revert
  anything else and tell him; run `scripts/clear_background_unicodes.py`
  (SW-64); carry the change to a new branch from `origin/master` and
  reset the sandbox; `pytest`, `ruff check`, `swinter render GLYPH -m
  all --before origin/master`, `build`, `diff` against the base,
  `proof`; open the PR with the full list of visual changes for his
  approval; start Fontra again.

## Memory

Agents keep no memory between sessions. `.agents/` is the project's.

| File              | Holds                                            |
| ----------------- | ------------------------------------------------ |
| `general-plan.md` | the manifest: goals, rules, stack, stages        |
| `issues.md`       | open work: tasks and found bugs                  |
| `completed.md`    | finished issues, one entry each, sorted by id    |
| `decisions.md`    | every decision: open ones first, then the made   |

- Read `general-plan.md`, `issues.md` and `decisions.md` before you
  start.
- Change `general-plan.md` only when the maintainer changes direction.
- Found a bug, a risk or an open question? Add an issue, even if you
  will not fix it now.
- Finished an issue? In the same PR, delete it from `issues.md` (and
  from "Next") and add its entry to `completed.md` at its place by id:
  id, date, PR, outcome in at most two lines. Details go into the PR
  body and the commit message.
- A PR edits memory files only where its own issues and decisions
  live: no drive-by edits of other entries. That keeps two unrelated
  PRs from conflicting.
- Need the maintainer's call? Add it under "Open" in `decisions.md`:
  options, facts, a recommendation. Take the conservative path until
  it is decided; when it is, move it to "Decided" with the date.
- Issue ids (`SW-12`) and decision ids (`D-7`) are never reused or
  renumbered; they need not be consecutive. A new issue takes the next
  id of the range its task was handed out with; without a range, the
  highest issue id anywhere in `.agents/`, plus one.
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
- A PR is easy to parse (D-21): a short body that says what the change
  does, then the complete list of visual changes; a few rendered
  images only when the change is small. Nothing heavy in the PR. The
  proof page stays local: the agent that finishes the PR sends it to
  the maintainer.
- Nothing visual merges without the maintainer's explicit approval of
  that list. An agent never approves a visual change, its own or
  another agent's, and never accepts one by adding an accept rule.
- `master` is linear: one signed, squashed commit per PR, no merge
  commits (D-25). To land a PR, rewrite its branch to one signed
  commit on top of `master`, then fast-forward `master` to exactly
  that commit; GitHub marks the PR merged and keeps the signature.
- The repo holds text only. A binary file (font, image, archive)
  goes through Git LFS, by the patterns in `.gitattributes`; a test
  fails otherwise. Build output is not committed at all.
- Never use the trademarks of proprietary fonts: not in files, code,
  commits, branch names, PRs or comments. Name open fonts instead.
- Reference fonts (Nimbus Sans, TeX Gyre Heros and the others in
  `notes/reference-fonts.md`) are for looking and measuring. Never
  copy outlines from a font whose licence is not OFL-compatible.
- Keep `LICENSE.txt` and Inter's copyright: the fonts stay OFL-1.1.
