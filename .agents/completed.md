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
- SW-17, 2026-12-01, #25: the family is Swinter, Swinter Display, Swinter
  Variable (D-31); WWS bit, `Optical Size`, nothing claims Inter's maker.
- SW-18, 2026-12-02, #31: tailed `l`, spurred `G`, tailed `a` (Roman)
  and alternate `1` by default; `cv05` gives the straight `l`.
- SW-19, 2026-12-02, #34: square dots, commas and quotes by default,
  the round family as `ss03` (`scripts/square_punctuation.py`).
- SW-20, 2026-12-02, #38: `ї` carries a narrow dieresis in an advance
  of its own (D-53): the apostrophe of `зʼїзд` 92 units off, Italic 91.
- SW-23, 2026-12-02, #38: no drawing (D-59): SW-19's square dot has its
  top on the capital height at Regular; text Black, 96 above, is left.
- SW-30, 2026-11-30, #6: the 18 static instances per style, Display too,
  in `Inter-*-Static.designspace`.
- SW-33, 2026-12-19, #48: marks act on Cyrillic and Greek; every
  Cyrillic letter has a `top`, and `d D O o` and the ring the anchors
  their cut letters hid (D-113).
- SW-34, 2026-11-30, #10: closed, `remove_overlaps` sets every lsb itself
  (SW-44).
- SW-40, 2026-11-30, #6: stale ruff exclude removed.
- SW-41, 2026-12-02, #38: `ϊ` takes the narrow dieresis and kerns as `ι`
  (D-54): the quote 40 units off, Italic 39; 80 since #39 (D-66).
- SW-44, 2026-11-30, #10: static overlap removal clean on the grid
  (`swinter.overlaps`); 125 lint findings gone.
- SW-52, 2026-12-01, #16: `swinter diff` is exact by default; the old
  tolerances only with `--other-compiler`.
- SW-55, 2026-12-02, #38: `ЇЇ` clear by 80 units at the least; `її`
  without kerning, its dots 1.15 gaps apart across the letters (D-53).
- SW-56, 2026-12-01, #25: version 0.1 in `version.txt` and the masters,
  `0.001` in the fonts; tags `v0.N` bump it (D-32).
- SW-71, 2026-12-01, #18: CI's `Proof` builds `--static` on both sides
  and diffs `var` and `static`.
- SW-72, 2026-12-01, #18: `swinter diff` sees hinting, `glyf` flags and
  every variation region; proof refuses tolerant or mixed builds.
- SW-81, 2026-12-16, #47: README shows the design, documents static
  builds and adds the font lint and proof workflow.
- SW-82, 2026-12-01, #23: sources renamed `Inter-*` to `Swinter-*`; fonts
  unchanged (`swinter diff`: none).
- SW-90, 2026-12-01, #22: `swinter compare` lays reference fonts over
  ours on one page; the maintainer marks glyphs and copies the marks.
- SW-100, 2026-12-01, #25: `swinter diff --rename` pairs renamed fonts;
  the comparison with Inter's build stays, names by exact rules; SW-130.
- SW-110, 2026-12-01, #28: `pnum` dropped with D-15's other 15 features
  (SW-150).
- SW-113, 2026-12-02, #35: D-15's tags (`cv01`-`cv05`, `ss01`-`ss04`),
  `calt` only `12:30`, arrows `ss03`, `aalt` rebuilt; glyph names kept.
- SW-130, 2026-12-01, #28: the comparison with Inter's build frozen at
  `v0.1`, its last build of Inter's design; whether to go on: D-37.
- SW-150, 2026-12-01, #28: 16 features, 145 / 104 glyphs and 122 / 85
  PUA code points dropped, 18 compact `f t` held; default text unchanged.
- SW-151, 2026-12-19, #48: no pair pulls the bars of `ff ft tf tt`
  together: four group pairs out of every master (D-120).
- SW-153, 2026-12-19, #48: the arms of `f t` are about a tenth shorter,
  their bars 20 to 40 off the left edge (D-120); text room: SW-391.
- SW-190, 2026-12-02, #35: `aalt` is one alternate substitution: every
  glyph its own list at every number, nothing past the end (D-46).
- SW-191, 2026-12-02, #31: the Italic glyph order lists no glyph it
  lacks (41 names); the built fonts differ in build time only.
- SW-192, 2026-12-02, #30: every kerning and mark test sets its glyphs
  or counts as not reachable by text; a `GPOS` gate compares every value.
- SW-250, 2026-12-11, #48: the round comma and quotes end in an upright
  cut, in every master; the Italic's drawn ones are turned over (D-92).
- SW-251, 2026-12-02, #32: the single-storey `a` is `cv11` again, every
  `a` of the Roman: 41 glyphs back, `ӓ ą̊` new; default text unchanged.
- SW-260, 2026-12-02, #34: the 8 dotted single-storey `a` are square,
  each with a round twin under `ss03`; `ӓ.1 ǡ.1` square by rule.
- SW-262, 2026-12-02, #33: Inter's lab, dropped with `docs/` by SW-9,
  is back as `swinter lab`: the built fonts, their own feature list.
- SW-270, 2026-12-02, #39: D-41 to D-44 decided; the kerning SW-19 set
  by rule was measured, and is one for both families now (D-62).
- SW-271, 2026-12-02, #38: square forms for the 31 glyphs D-40 left
  round, today's drawings as their `ss04` twins (D-56).
- SW-272, 2026-12-02, #35: `aalt` stays first, `¡` offers `¡.case` and
  `¡.round` as its features give them; open for his call as D-47.
- SW-274, 2026-12-02, #34: closed in its PR: `Ǡ ǡ Ȱ ȱ` take the 0.8
  scale of `ǟ`'s square dieresis in Black; the dot clears the macron.
- SW-275, 2026-12-02, #38: closed into SW-33 (D-60): the accent attaches
  to no Cyrillic letter; nothing to draw on `ї`.
- SW-277, 2026-12-02, #38: at Black the dot of `ỵ` stands off the tail,
  those of `Ͼ Ͽ ʘ` 80 from the letter (D-58); the tabular comma: SW-305.
- SW-278, 2026-12-02, #38: a capital `¿` in `case`, its dot on the
  capital height (D-57); `¡` in capitals is the square `¡` raised.
- SW-293, 2026-12-02, #38: `colon.case.tf.round` rises as
  `colon.case.round`, 4 to 39 units more.
- SW-296, 2026-12-02, #38 and #39: the dot job: geometry (D-53 to D-60),
  then one spacing and kerning for both families (D-61 to D-67).
- SW-301, 2026-12-02, #39: no pairs: under `case` the capital `¿` stands
  135 units or more from `Q T A Y H O`, unkerned as `¡` is.
- SW-305, 2026-12-02, #41: the round tabular comma's head stands over
  the round tabular full stop (D-78): `4,` 80 apart at Black for 38.
- SW-322, 2026-12-02, #39: a quote keeps 100 units, 80 in Display, from
  the mark beside it (D-67): `l’île` +63 at Regular, +148 at Black.
- SW-323, 2026-12-02, #41: a quote keeps the floor from the letter or
  figure beside it, whole glyphs (D-76): `‚j` +107 at Display Black.
- SW-324, 2026-12-02, #41: the floors hold at `opsz` 23 too, `Tü` +35
  at Black; `Ţü` has a floor from its own pair (D-76).
- SW-325, 2026-12-02, #40: the dot of `i` as wide as its stem, on the
  capital height; round dots of `ї` as heavy as square (D-68 to D-73).
- SW-326, 2026-12-02, #41: the quote rules: full stop and head as tall
  as the dot of `i` to Regular, `'` after `’` (D-74 to D-82).
- SW-332, 2026-12-02, #41: `tucked-pairs.toml` records D-63's 84 pairs
  per style; `--floors` takes them again, a test works each out.
- SW-340, 2026-12-11, #48: round two of the dot job: `ї` wider with a
  pair for `її`, full stops, tails, `! ?`, round circles (D-83 to D-95).
- SW-362, 2026-12-10, #42: tools to trim glyph groups and bring them
  back byte for byte but SW-360's dead pairs (`trimmed.toml`);
  `swinter diff --trimmed`.
- SW-363, 2026-12-10, #48: the trim: 12 groups cut, 992 characters
  and 1,445 glyphs left in the Roman (D-100 to D-110).
- SW-368, 2026-12-19, #48: the 12 Cyrillic cut letters typed in parts
  set as before, no mark beside its letter is left but Greek's (D-113).
- SW-374, 2026-12-11, #48: `--floors` takes the tucks of thinned
  kerning groups again, over the letters left; the test checks all (D-85).
- SW-378, 2026-12-19, #48: Pinyin is back by today's rules; a restore
  maps only its own group's code points (D-112).
- SW-381, 2026-12-19, #48: the ten Pinyin parts no character reaches
  are out of the fonts, skipped under `pua` (D-102); lint is at 4 open.
- SW-390, 2026-12-19, #48: the letters he picked: `a` at Black, `Q`,
  `t`, `f t`, `Я я` drawn; `cv07`, `cv08` keep Inter's `t`, `Q` (D-120).
- SW-393, 2026-12-19, #48: `ä ạ ậ ặ` and the Cyrillic `a` kern on the
  right in their own group; `l’` is -98 at Black, by `l` alone (D-120).
- SW-395, 2026-12-19, #48: ease five pairs for the new tail of `Q`
  alone and check the gaps between masters (D-121).
