# Decisions

Every decision of the project: the open ones first, then the decided
ones, newest first. The maintainer decides; agents prepare the options,
the facts and a recommendation.

Ids (`D-7`) are never reused or renumbered.

## Open

Waiting for the maintainer.

### D-122 Choices left by the combined proof (#48)

- `R` (SW-22). Keep the straight leg or draw the curved leg of #45
  or the turned leg. Prefer the curve for the join the maintainer
  liked in #45. Either new leg leaves the old one under `cv06`.
- `f t` (SW-391). Keep the new spacing or tighten the text pairs.
  At Regular the tighter trial takes 70 units out of `ff` and `ft`,
  35 out of `tf` and `tt`. Display stays as drawn. Check the whole
  groups before adopting it. Keep the positive pairs of Cyrillic
  `тт тъ гт`: without them `тт` touches at Display Thin.
- `a`. Keep Inter's old foot behind a switch or leave it out.
  Recommend leaving it out: only the heavier Roman changes and
  `cv05` already offers the single-storey form.
- Stress on `ю` (SW-380). Prefer centring the anchor as on `Ю` over
  keeping it on the bowl. At Regular the middle of the acute's ink
  is 166 and 59 thousandths of an em right of the advance midpoint
  on `ю́ Ю́`. HarfBuzz with mark positioning gives 52 and 57 in Roboto,
  66 and 66 in Noto Sans and 49 and 49 in Onest.

### D-50 Automatic casing (SW-297)

Needed before: SW-297; D-48 waits for it. The maintainer reconsidered
the cut of `calt` (D-15, SW-113), his words: "Inter handles it very
cool". He may bring Inter's raised signs back, fixed, on by default;
2026-12-02: "will be decided later". Until then `calt` raises only the
colon of `12:30`, and `case` raises any sign on request.

Facts, HarfBuzz with default features, one upright font per family
(2026-12-02):

- Inter's rules (`inter-baseline`, `sources/features/calt.fea`): 51
  signs rise beside any capital or figure, one side is enough; besides,
  the smiley `:-)` and 13 arrows.
- A comparison found 23 problems in them: 13 wrong results, 5 gaps, 5
  matters of taste. The main one: one side is enough, so `(Tuesday)`,
  `(in 2020)`, `f(1)`, `a[0]` get one bracket up and one down.
  Upstream: `rsms/inter#826`, `#737`, `#828`.
- Open fonts by default: Onest raises the hyphen, the dashes and the
  colon after a capital or figure; Geist, Hanken Grotesk and Golos Text
  make arrows only; Nimbus Sans, TeX Gyre Heros, Liberation Sans and
  Roboto do nothing. The classic Swiss fonts raise little or nothing.
- Shapers turn on by default only these substitution features: `calt
  liga clig rlig rclt ccmp locl`. A feature of our own (`ssNN`) cannot
  be on by default, so the rules would live in `calt`. Chromium drops
  `calt` under non-zero letter-spacing unless the page names it.
- Our plain signs sit high already: on a scale from the x-height middle
  (0) to the capital middle (100), the hyphen at 41, the brackets at
  49; Nimbus Sans' hyphen at 14. A lower hyphen (SW-155) makes the
  rule more needed.

Options:

1. Keep the cut (D-15): only `12:30`.
2. Restore Inter's rules as they were, their faults included.
3. Rewrite them on two rules: a sign rises only between two capitals
   or figures; brackets rise as a pair or not at all.

Recommendation: 3, in `calt`; the arrows stay in `ss03`, no smiley.
D-48 then follows from it.

### D-48 Which colon rises (SW-113)

Needed before: SW-290. A new choice: the narrow reading of D-15's "the
colon between figures" (`12:30`).

- Base: `calt` raised the colon after any capital, figure or cap-high
  sign unless a small letter followed, and between two of them with up
  to two spaces each side. Among others: `12:30`, `12 : 30`, `12:`,
  `:30`, `1:²`, `HTTP://`, `C:\`, `FAQ: Yes`, and `FAQ: no` under
  `numr`.
- Head: one rule, `sub @Figures colon' @Figures`, `@Figures` the 20
  figures `0`-`9` and their tabular forms (with the private-use ones,
  U+E071-E07A). HarfBuzz, every character before and after the colon
  (2,452 x 2,452), each of the 38 fonts: it rises for exactly those
  400 pairs (pinned in `tests/test_contexts.py`). Of the list above
  only `12:30` rises.
- Size: of every pair of characters, 1,512 per font had a colon raised
  by the base, 0 now; plus the longer contexts above.

- Beside it: a colon that rises now stands alone. In `12:30–13:00`,
  `7:05–9:15`, `(12:30)`, `[1:1]` the colon sits at the figures'
  middle (744 of 2048, Regular), the dash at 636 and the bracket at
  651; the base raised all three together. `case` does so again.

Options: also `12 : 30` (spaced ratios); also `12:` and `:30`.

Recommendation: as taken: the one context D-15 names; `case` raises
any colon on request.

2026-12-02: waits for D-50. Inter's rules, restored or rewritten,
would decide which colon rises with the other signs.

### D-37 Comparing with Inter once Swinter departs from it

Needed before: nothing waits on it; SW-130 took option 1.

`accepted-differences.toml` proves "the design is Inter's" for the
build of `v0.1` (sources as `94749118`): `swinter diff
--other-compiler --rename Inter=Swinter`, 38 of 38 fonts pass, 0 open.
SW-150 is the first change of the design. Its build against Inter's,
the same way: every new record follows from a removed glyph, code
point or switch (the diff says so, `follows_from`), but `aalt`'s
changed alternates (69 per font), `xAvgCharWidth`, the dropped names
and feature lists, and the `sub_tt2` rule (1 hit of 2).

1. Freeze it at `v0.1` (done): what still equals Inter is what no
   exact base diff since `v0.1` lists. `swinter diff` of a build
   against `v0.1`'s lists every change since, and names what follows
   from a removal.
2. Keep it live with exact rules: each PR adds its departures. Some
   20,000 ids per variable font for SW-150 alone.
3. A list of what Swinter removed on purpose (glyph names, tags),
   which the Inter diff reads: a record that follows only from it
   passes. Exact by glyph, new code, and it turns the attribution
   into acceptance.

Recommendation: 1. The base diffs, each approved, already are the
record; 2 does not scale, 3 is a mechanism to accept by kind.

### D-35 Names over the recommended lengths

Needed before: the first release (SW-26).

D-31's pattern makes some names longer than `fontspector` 1.9.2 likes
(both accepted in `accepted-lint.toml`, kind `naming`):

- PostScript name (id 6) over 27 characters, WARN:
  `SwinterDisplay-ExtraLightItalic` 31, `-ExtraBoldItalic` 30,
  `-SemiBoldItalic` 29 (Inter's: 29 and 28). The check's reason: old
  PostScript printers. The format's limit is 63.
- Variable instance name over 32, FAIL: `Swinter Variable ExtraLight
  Italic` 34, `Swinter Variable ExtraBold Italic` 33 (Inter's longest:
  32). The check's reason: Word on Windows 10 and 11 then misplaces
  some accents. Not tried here.

1. Keep D-31's names; try those two instances in Word before the
   release.
2. Shorten the styles everywhere (`XLight`, `XBold`): breaks the
   pattern, and the names show in font menus.
3. Shorten the variable fonts' family: against D-31.

Recommendation: 1, and revisit only if Word breaks.

## Decided

All by the maintainer, unless the entry says otherwise.

### D-121 Clear the tail of `Q` (SW-395)

2026-12-19, by the lead, for the maintainer's review. The new tail
crossed into the next glyph because `Q` still kerned like `D`. In
Display Black Roman, HarfBuzz and pathops on the built font found
that `QA` needed 50 more units and `QX` 79 just to separate the ink.
Changing the tail would change the drawing picked for L4. Changing
the group would move the other round capitals and Inter's `Q` under
`cv08` too.

Give `Q` alone exceptions before the groups of `A X ₄`, before `Ж`
(its own pair within `X`) and before the underscore. Ease the tuck
only as far as zero. Allow 40 units of white, half the Display
quote floor, to keep a visible gap in the tighter size. Measure in
all directions at each 100 of weight and `opsz` 14, 23 and 32
(`scripts/letter_rules.py`, `tests/test_floors.py`).

### D-120 The letters: his picks, and Inter's shapes under switches

2026-12-19. The maintainer, on the page of the letters stage: option
A of L1, L3, L4, L5, L6 and L7; of L6 and L7 "almost good"; no pick
for L2, the leg of `R`: "Looks confusing. Remake the presentation of
the question." `scripts/letter_rules.py` has every number, per
master; the Italic takes the Roman's, with the lean taken out.

- L1, `a`: in the Black masters of the Roman the foot stands on the
  whole stem, the notch between bowl and foot at most 150 high, a
  corner: the outline laps over itself nowhere. Text
  Black is 1230 wide (1260), Display Black 1204 as before; `a.sups`
  871 (937) and 768 (778). Thin and Regular keep Inter's tail; the
  Italic `a` is single-storey.
- L3, `Я я`: drawings of their own, the shapes they had: a new leg
  of `R` leaves them (SW-22).
- L4, `Q`: the tail is a straight bar, 43 degrees off the vertical,
  cut square; 0.90, 0.80 and 0.63 of the stem of `O` thick at Thin,
  Regular and Black; it stands 300, 285 and 255 units inside the
  counter and ends at -120, -140 and -150.
- L5, `t`: the top is cut at 28 degrees (20 at Black, 21 at Display
  Black) and the stem taller by half of what the cut drops: 12, 48
  and 73 units in text, 12, 45 and 77 in Display. The marks above go
  up with it.
- L6, `f t`: each arm of the bars shorter (Regular: `f` 50 and 43
  units, `t` 12 and 22) and the bars 20 to 40 off the left edge.
  Regular: `f` 728 wide (758), `t` 678 (670). The superiors by the
  share of their stem, side bearings kept. The room left of the text
  bars is open: SW-391. A letter built on `f t` follows it in both
  styles, wherever it sets it: `ŧ` has the advance of `t` (one unit
  more in the Italic) and a stroke as long as its bar. A subscript
  has the advance of its superior (found in #48's review).
- L7: the group pairs of `f t` before `f t` are out: `ff ft tf tt`
  were -30 0 -40 0 at Thin, -80 -70 -50 0 at Regular, -90 -90 -80 -40
  at Black; Display -80 0 -60 -40, -60 -70 -20 -70, -150 -100 -130
  -100. Closes SW-151.
- A letter whose default shape the stage changes visibly keeps
  Inter's drawing under a switch, as `cv01` to `cv05` do for SW-18
  (the chief of staff, on the maintainer's "do we leave inter's R and
  T as options?"; his to reverse). `cv07`: Inter's `t`, flat top, bar
  and advance, and every glyph built on it: 12 copies per style and
  the Roman's `₧`, named `.2` (`t.1` is Inter's compact `t`, SW-152,
  which stays on Inter's stem). `cv08`: Inter's tail of `Q`, `Q.1`.
  `cv06` is reserved for Inter's `R` and comes with the leg he picks.
  None for `a`, a fill at Black and no new shape, nor for the arms of
  `f t`. The copies stand in the kerning groups of their defaults:
  the pairs of L7 are out for them too.
- `ä ạ ậ ặ` and the Cyrillic `a` kerned on the right with the tailed
  `l` (`public.kern1.ltail`). They have their own group now,
  `public.kern1.adieresis`, with every pair of `ltail` and its tuck
  in `tucked-pairs.toml`, so the foot of the Black `a` holds no
  closing quote off `l д ц щ`. Before `’ ” ʼ` in Roman Black, text
  and Display respectively, both sets had -98 and -35 on `master`,
  -90 and -42 after the dots. Now `l д ц щ` take -98 and -48 and
  the six forms of `a` take -60 and -42 (SW-393).

### D-114 `cut_at` names the master commit a group was cut from

2026-12-19, by the design agent, asked by the chief of staff. The trim
and the dots land as one squashed commit; a `cut_at` that named a
commit of the branch would name nothing after it, and the restore
reads the glyphs there. `cut_at` stays `c1d93586` (#42): the commit
the trim's branch started from, on `master`, whose sources hold every
group. Rule: a group is cut at a revision that still has it, so never
at the trim's own commit. `tests/test_repo.py` holds both: each
`cut_at` is an ancestor of HEAD, and its own `trimmed.toml` has no
entry of the groups cut there.

### D-113 A typed mark sits on its letter: Cyrillic, Greek, and the cut

2026-12-19, by the chief of staff on the maintainer's 1.6 ("help me
to decide"), his to reverse: fix the root, not the symptom. A cut
letter typed as letter and mark (`ж` + U+0306 for `ӂ`), and any text
so typed, sets the mark on the letter as the precomposed letter did.

- `mark`, `mkmk` and `cpsp` act on Cyrillic and Greek: the feature
  code names `cyrl` and `grek` (`languagesystem`); GSUB is the same
  for them as `DFLT` was. Closes SW-33. The 12 Cyrillic letters of
  `cyrnorth` typed in parts draw the cut letters' ink at this step.
  The later `a` changes `ӓ` above Regular and `ss04` uses the new
  round dots.
- Every Cyrillic letter has a `top` (`scripts/mark_anchors.py`): 25
  had none in the Roman, 29 in the Italic, and the Italic `Һ` had it
  at the origin. By Inter's placing: the cap height or the x-height,
  the middle of the ink between baseline and that height; an Italic
  letter takes its Roman's where Inter gave the Roman one. A letter
  with no anchor before becomes a base glyph in the GDEF classes, or
  no mark attaches (15 per master).
- Latin, where the precomposed letter hid a missing anchor: `cedilla`
  of `d D` where `ḑ Ḑ` hung their comma, `ogonek` of `O o` under the
  middle of `Ǫ ǫ`'s ogonek, carried into the 48 composites that
  wrote out the old one (`Ơ Ỡ`, SW-31); the ring has a `top` and
  `å Å ů Ů` take it, so `ǻ Ǻ` stack (SW-27).
- Measured on static fonts against the base, each text alone (1.6:
  the cut characters the fonts still set, other ink, by 50 units or
  more; 1.7: 424 spellings of letter and mark, other ink, by 50 or
  more). Regular: 1.6 161, 70, 53 before; 151, 50, 35 now; 1.7 189,
  165 before, 177, 79 now. Italic 161, 70, 53 to 151, 50, 35; 192,
  159 to 180, 82. Black 161, 75, 65 to 151, 55, 41; 195, 174 to 183,
  105.
- In those spellings, Greek and polytonic
  (`΅ ῭ Ώ Ὼ`, the raised dot) wait for `greek` (SW-341); the rest
  stack a second mark a little higher or lower than the precomposed
  letter drew it (`Ṥ`, `ȭ`, `Ȱ`), or take the cedilla Unicode names
  where Inter drew a comma (`ḑ Ḑ`).
- Still open are `bottom` on Cyrillic (SW-379), stress on `ю`
  (SW-380) and marks on `Δ μ Ґ ґ` (SW-396).

### D-112 Pinyin comes back

2026-12-19. The maintainer: "Ok, let's bring Pinyin back; everything
else stays." `restore_glyphs.py --group pinyin` brings `Ǔ ǔ Ǖ ǖ Ǘ ǘ Ǚ
ǚ Ǜ ǜ`, 36 glyphs per style: its own 34 and `acute_compact`
`grave_compact`, parts it shares with `translit` and `ipa`. 1,002
characters, 1,482 glyphs in the Roman and 1,450 in the Italic. Amends
D-100 and D-101.

- "Everything else stays": ten private-use code points of `pua`, on
  Pinyin's marks, came back with them. The restore now leaves
  private-use code points to their group. For other shared code
  points see SW-369 and SW-372
  (`restore_glyphs.py` `_codepoints`; `tests/test_trim_glyphs.py`).
  Until then nothing reaches the capital marks, their round twins
  and the two parts: by D-102 they are out of the fonts, skipped
  under `pua` (`scripts/skip_parts.py`, SW-381): ten glyphs fewer in
  each style.
- By the rules made since the cut (SW-341): the round dieresis is a
  circle (D-89, D-90), so the mark over it inside a round Pinyin mark
  rises with it, 6 units in Thin, 7 at Black, 12 at Display Black
  (`scripts/pinyin_rules.py`). `--floors` changes no pair.
- Checked against SW-369 to SW-373 for this group: the record matches
  the sources, no pair waits, no glyph comes back on a skipped part,
  no other group's code point comes back.
- `accepted-lint.toml` takes back Pinyin's 9 overlap ids of
  `c1d93586` (SW-45).

### D-110 `Ω Δ µ` keep their Greek code points

2026-12-11, by the chief agent. The trim kept `Omega` and `Delta` for
the ohm sign U+2126 and the increment U+2206, and `micro` for U+00B5,
but cut U+03A9, U+0394 and U+03BC with `greek`. People type the Greek
code points, and NFC turns U+2126 into U+03A9: `.notdef` for a glyph
the font holds. The three join the kept group `greeksym`, Greek
letters used as symbols: `Ω Δ` carry both code points again and `μ`
is `mugreek` again, a component of `micro`, as the base had them; no
drawing. D-108's bits are the same: Greek and Coptic was claimed for
`π` already, code page 1253 stays off. 989 characters become 992.

### D-109 Every living language of a million speakers stays written

2026-12-11, by the chief agent, by the rule the maintainer agreed to
(he may reverse it): every living language of a million speakers or
more (Hyperglot 0.8.2, its `speakers`) that the fonts wrote stays
written, its base letters capital and small, typed composed or
decomposed. Greek, and Mandarin and Hakka in Pinyin, stay cut, as he
chose: they are the only three such languages the fonts no longer
write. The letters, 58 characters, leave their dropped groups
(`pinyin`, `translit`, `latrare`, `ipa`) for a kept group of their
own, `living`, with their suffixed forms, round twins and parts (no
record a tool reads holds it yet: SW-376):

- Lingala 15M `Ǎ ǎ Ǐ ǐ Ǒ ǒ`, Zarma 3.6M `Ǎ ǎ Ǒ ǒ`;
- Kanuri 8.6M `Ǝ ǝ Ɍ ɍ`; Mossi 7.8M and Agni 1.5M `Ɩ Ʋ ɩ ʋ`;
- Madurese 6.7M `Ḍ ḍ Ṭ ṭ`; Hassaniyya 3.1M `Ḍ ḍ Ḥ ḥ Ṭ ṭ Ẋ ẋ Ẓ ẓ`;
- Kabyle 5.6M `Ɣ ɣ Ǧ ǧ Ḍ ḍ Ḥ ḥ Ṛ ṛ Ṭ ṭ Ẓ ẓ`; Atlas Tamazight 5M and
  Tachelhit 4.7M `Ɣ ɣ ʷ Ḍ ḍ Ḥ ḥ Ṛ ṛ Ṭ ṭ`;
- Ewe 5M `Ɖ ɖ Ƒ Ɣ ɣ Ʋ ʋ`; Fon 2.2M `Ɖ ɖ`; Kabiyè 1M `Ɖ ɖ Ɣ ɣ Ɩ ɩ Ʋ ʋ`;
- Pular 3.8M `Ɠ ɠ`; Timne 2.5M and Ibibio 2M `Ʌ ʌ`;
- Nuer 1.7M, Dinka, Northeastern Dinka and Guinea Kpelle 1.3M each
  `Ɣ ɣ`; Dagbani 1.2M `Ɣ ɣ Ɨ ɨ Ʒ ʒ`; Masai 1.5M `Ɨ ɨ Ʉ ʉ`;
- Kirmanjki and Dimli 1.5M each `Ǧ ǧ`; Serer 1.4M `Ƈ ƈ Ƥ ƥ Ƭ ƭ`;
  Venda 1.3M `Ḓ ḓ Ḽ ḽ Ṋ ṋ Ṱ ṱ`.

Romanian keeps its Latin; its secondary orthography in Cyrillic
(`Ӂ ӂ`, `cyrnorth`) is no longer written (D-100).

Checked on the build (Hyperglot 0.8.2): all 26 are written again.
Every base and auxiliary grapheme of the 591 orthographies whose
letters stay, NFC and NFD, 1,244 forms, shaped on both builds: 43
differ in each style. They stay cut, the rule being base letters of
the large languages (Geist and Fixel carry none of them either):

- Serbian 9.5M and Bosnian 3M, auxiliary `ǅ ǆ Ǉ ǈ ǉ Ǌ ǋ ǌ`:
  `.notdef`;
- Danish 6M, auxiliary `Ǻ ǻ`: set from parts, other ink;
- Agni 1.5M and Bissa 590k, auxiliary `Ʊ ʊ`: `.notdef`;
- Southern Dagaare 1.1M, auxiliary `ɦ`: `.notdef`;
- Assyrian Neo-Aramaic 829k, its Latin, auxiliary `Ḏ ḏ`: `.notdef`,
  U+0331 is cut too;
- Icelandic 330k, auxiliary `Ǫ ǫ`: set from parts, other ink;
- Algonquin 3,330, auxiliary `Ȣ ȣ`: `.notdef`;
- Tlingit 100, auxiliary `Ǫ ǫ` with marks, and Ume Sami 100, `Ǖ ǖ`:
  other ink;
- Central Yupik 10k, its base clusters `u͡g u͡r`: `.notdef` for
  U+0361. Its letters stay, its text does not: D-100 counts it lost.

### D-108 OS/2 claims only the ranges the fonts hold

2026-12-10, by the trim agent. The Unicode ranges and code pages of
OS/2 are those the sources declare, less any the font holds no
character of, as fontTools reads them off `cmap` (`build.held_ranges`).
The trim takes code page 1253 (Greek), Greek Extended, private use
and combining marks for symbols; Greek and Coptic stays, for the
Greek symbols (D-110). Hebrew, alphabetic presentation forms,
combining half marks and specials were claimed without a character
before. A group brought back sets its bits again by the same rule.
Metadata only: no glyph changes.

### D-107 Notes that name a cut glyph say so

2026-12-10, by the trim agent. 13 notes of glyphs that stay named a
cut one (`/Gamma` in `Ge-cy`'s, `/ezhcurl /ezhreversed` in
`three.1`'s): the link would name no glyph (`test_sources`). The cut
writes `Gamma (trimmed: greek)`; the restore puts the note back word
for word where no one changed it since.

### D-106 `swinter diff --trimmed`: a declared cut, all else as strict

2026-12-10, the chief agent's specification, sharpened by #42's
review. The characters, glyphs and switches `trimmed.toml` declares
are removals, each named by its group. A test follows from them only
where a trimmed character is in it or beside it, or a removed switch
is set in it. Kept text the cut changes (`d` + U+0323, once set as
`ḍ`) gets the cause `cut_glyphs` and stays open and counted. A glyph
that stays and changes in any way stays open. OS/2 ranges, `head` and
`hhea` bounds and GDEF mark sets follow only when they move exactly as
the removals move them (`tests/test_diff.py` tries to cheat it).

### D-105 The way back: one record, one command per group

2026-12-10, the maintainer: "coming back without pain is a
requirement". `trimmed.toml` holds, per group, its glyphs per style,
code points, switches, the revision it was cut at, and every feature
line, class member and note the cut took; besides, what tests and
`dot_kerning.py --floors` need without history. `restore_glyphs.py
--group ID` brings a group back and prints what waits and what is
left by hand. Measured on a copy of the cut: all 12 groups restored
one by one, in three orders, give back the sources byte for byte but
12 dead pairs (SW-360); text the cut's PR wrote by hand stays as it
is: `sources/features/README.md` says `ss01` and `ss02` went. Tests
and `--floors` pass over exactly what the record holds
(`tests/away.py`); a check with nothing left to test skips, naming
the group it waits for, and a tuck measured with members a cut took
keeps its value until they come back (SW-374).

### D-104 `ss01` and `ss02` go with the circled group

2026-12-10, the maintainer's set. The circled and squared letters and
figures were most of what the two switches gave; their feature blocks,
`aalt` lines, names and files went with them, and their tags wait for
the group in `trimmed.toml`. `ss01` also turned `+ − × ÷ ⁄` into
`⊕ ⊖ ⊗ ⨸ ⊘`: those stay as characters of their own, typed, and no
switch reaches them from the plain signs. The other switches keep
their tags (D-15, SW-113).

### D-103 A character kept only as a part loses its code point

2026-12-10, by the trim agent, from the maintainer's set. 42 code
points (41 in the Italic) of dropped groups sat on glyphs that stay as
parts of kept ones (`Λ` in `₳`, `γ`, `ε`, `ϴ` in `Ө`, superscript
letters): they are unencoded, the glyphs stay. `Ω Δ µ` are not
among them (D-110). All 360 private-use
code points go (`pua`); `0`-`9` keep their tabular forms through
`tnum`.

### D-102 What goes with a group, what stays

2026-12-10, by the trim agent. A dropped glyph takes its alternates
and round twins; a part stays while a kept glyph uses it. A round twin
follows its base: `⨸`'s stays, though the circled group held it by
name. What a kept switch gives a kept character stays, though a
dropped group held it: `ʳ ᵛ ʲ` (`sups`) and `ᵢ ⱼ ᵣ ᵥ` (`subs`,
`sinf`), unencoded, with their 3 round twins. Every rule of a kept
feature whose input stays gives what it gave, but `ccmp`'s 104
compositions into dropped precomposed letters and `aalt`'s dropped
alternates (`lost_rules`, SW-363's PR). A glyph a shared feature file
names is cut in both styles or neither: `dblgravecmb` stays in both
(the Roman needs it).

What no character reaches after the cut (cmap, any feature, a part of
a glyph the fonts hold; checked on the build with the subsetter's
closure) goes too, with the group whose cut stranded it: such as
`three.1` (its users, the ezh letters) and `ogonek.o` (its private-use
code point). A part a kept glyph still holds stays in the sources and
leaves the fonts, skipped until its group comes back (the record's
`skipped`): 13 in the Roman, 12 in the Italic, such as `Λ` in `₳` and
`Ӡ` in `Ʒ`, which the build flattens into their users. 38 Roman and
29 Italic glyphs built on them draw their contours in another order,
the same drawing (variable fonts, 8 locations; 36 and 27 in a static
font, where `ƙ` and `Ƭ` may also start a contour elsewhere).

### D-101 The set: 16 groups stay, 12 go

2026-12-10. The maintainer, on the trim page: "Swinter trim: custom.
Drop: pinyin, translit, latrare, ipa, cyrnorth, cyrhist, greek,
polytonic, circled, punct, marks, pua. Result: 931 characters, 1,381
glyphs, 474 drawn."

- Stay: core, latin, vi, africa, cyr, cyrasia, cyrminor, greeksym,
  figures, supsub, currency, arrows, math, keys, letterlike, shapes;
  and `living`, 58 letters from the dropped groups (D-109);
  `greeksym` holds U+03A9, U+0394 and U+03BC too (D-110).
- Every number here comes from `uv run scripts/trim_counts.py BEFORE`,
  BEFORE a `--static` build of `cut_at`.
- Built, before and after: Roman 2,452 to 992 characters, 2,899 to
  1,445 glyphs; Italic 2,454 to 992, 2,853 to 1,413 (with Pinyin back,
  D-112: 1,002 characters, 1,482 and 1,450 glyphs). Drawn and
  exported source glyphs: 866 to 461 in the Roman, 899 to 476 in the
  Italic, which draws more of its own. The page's 931, 1,381 and 474
  were its estimate by group, before D-109 and D-110; these are the
  fonts'.
- What went: 1,460 characters in the Roman, 1,462 in the Italic, 345
  and 347 of them private use. The record lists 1,475: 15 (13 in the
  Italic) were mapped only by glyphs out of the fonts already (`t.1`)
  or by the other style (`unmapped`).
- WOFF2, the variable fonts, in kB of 1,000 bytes, rounded: Roman
  360 to 195, Italic 394 to 211. The name table carries the commit,
  so each build moves them by a few hundred bytes.
- Cut per group, characters (Roman glyphs, a part shared by two
  groups in each): pinyin 10 (34), translit 136 (252), latrare 151
  (219), ipa 184 (176), cyrnorth 53 (67), cyrhist 38 (40), greek 73
  (83), polytonic 263 (311), circled 74 (115), punct 41 (59), marks
  92 (108), pua 360 (55); 1,465 Roman glyphs in all, each once.

### D-100 Trim the coverage to a stable core first

2026-12-10. The maintainer: "I kind of want to bring most of it back
some day. but i want stability of core first." The fonts carried
2,452 characters, most of them Inter's, unreviewed in Swinter's
design; each change to a dot, a quote or a letter had to be carried
through all of them (SW-296: 73 glyphs per style followed the full
stop alone). The core keeps Latin with Vietnamese, the Latin of
Africa's large languages (Hausa, Yoruba, Igbo, Swahili, Lingala, Ewe,
Kabyle and more), Cyrillic, figures, signs and symbols, and every
living language of a million speakers or more but Greek and Pinyin
(D-109). Of the 672 orthographies the fonts wrote (Hyperglot 0.8.2:
primary, local and secondary, in Latin, Cyrillic and Greek), it no
longer writes 82: 81 lack a letter, Central Yupik a mark of its base
clusters (U+0361 in `u͡g u͡r`). Two are of languages of a million
speakers or more: Greek 13.4M, and Romanian 26M in Cyrillic, its
secondary orthography (`Ӂ ӂ`); the largest of the other 80 is
Tawallammat Tamajaq, 810k. Pinyin, Mandarin's and Hakka's, is a
transliteration to Hyperglot, outside the 672. The cut groups come
back later, one by one, each as a visual PR (D-105).

Amended by D-112: Pinyin is back, 1,002 characters.

### D-95 The combining comma below is the comma below a letter

2026-12-11, decided in #44's review by the chief of staff, on the
maintainer's rule that the commas match. U+0326 (`commabelowcmb`),
set under a letter that has no glyph with the comma (`k̦ d̦ m̦`), was
Inter's wedge still, -146 to -556 at Regular, beside the comma of
`ķ ș`, -159 to -650.

- It is `commaaccent` as a part, its `_bottom` on the mark's own
  anchor, in all 12 masters (`below` of `scripts/quote_rules.py`).
- Built on a part `ss04` swaps, it gets a round twin by rule,
  `commabelowcmb.round` on `commaaccent.round` (`complete_twins.py`),
  and its rule in `ss04`: Inter's wedge was the same in both
  families. One glyph more: 1,446 in the Roman, 1,414 in the Italic.
- `tests/test_quote_rules.py` holds it; the round twin is one more
  round mark below, which no text sets under a letter with a round
  twin of its own (`tests/test_mutations.py`: 221 such attachments
  for 97).

### D-94 What round two leaves as it is

2026-12-11, by the design agent, for the maintainer's review.

- The Italic's round `! ?` do not keep the Roman's white over the
  dot: Inter drew them apart (`?` 346 / 199 / 99 in Display for 258 /
  167 / 75, `!` 84 at Black for 92). Each keeps its own; a redraw is
  SW-343.
- Display Black's round dot of `i` and round dieresis keep Inter's
  `top`, 13 over the dot and 32 under the top of the dieresis; the
  other masters' follow the dot (D-89).
- The turned comma of `ģ` (SW-328) and the raised dots of Thin
  (SW-330) are as they were.
- A cut group that comes back brings the dots it was cut with:
  SW-341 lists what each must redo.
- Display Black's round dots stand 4 to 8 units over the capital's
  overshoot zone, where Inter's ended inside it: SW-344.
- A round dot is as wide as tall and keeps the tension of Inter's
  curve: its radius differs by up to 7 units around (the dot of the
  round `!` at Black, 410 across), 4 in Display Black's dieresis.

### D-93 The reversed quotes of the Italic: the Roman's, turned over

2026-12-11, by the design agent. Replaces `mirror` of D-81, which
moved a drawn glyph by the differences of its model and failed on a
Black head. The Italic draws `‛` and, in the round family, `‛ ‟`
where the Roman turns a part over (`quotereversed`,
`quotereversed.round`, `quotedblreversed.round`).

- Each is its model with the lean taken out, mirrored about the
  middle of the single glyph's advance, point for point backwards,
  the lean put back: what the Roman's component does. The double one
  is two of it, the Roman's step apart.
- Before, a drawn point stood up to 1.0 unit off that place in the
  square quote and up to 2.6 in the round one; at Regular the round
  one 84, where Inter drew its inner edge another way.
- A glyph turned over leans the other way under its points, so its
  curves passed them: by up to 18.7 units in the round quote (Thin),
  11.3 in the square one; Inter's own drawings by up to 10.3. Each
  curve that passes its ends gets a point where it turns, in all six
  masters on its own curve (`extremes`): 2 points in the square
  quote, 4 in the round one. The outline stays within 0.5 units.
  Found in #44's review.
- `tests/test_quote_rules.py` holds each against its model, and that
  no curve of one passes its ends.

### D-92 The round comma and quotes end in an upright cut (SW-250)

2026-12-11, by the maintainer (Q7, answer A); the drawing by the
design agent. Amends D-60: the round family is part of the dot job's
second round on his word, SW-250 with it. His words in D-15: "the
only problem, rounded has not straight terminals".

- One drawing, `quoteright.round`; the round comma, the other round
  quotes and `;` are built on it. Its tail ended in a cut aslant,
  the lower end 44 units right of the upper one. The lower end
  stands under the upper one now, and both edges of the tail arrive
  level and leave the head upright, their handles 0.6 of the way to
  the corner, as in the square comma (0.57 to 0.65). The head, the
  depth, the 23 points and the advance stay.
- The cut is as tall as the end was: 92 at Regular, 137 at Black, 90
  and 137 in Display. Thin was a leaning hairline with a ring, its
  end 8 tall: it gets a hook with a cut of 40, the square comma's,
  and its outer edge starts at the head's rightmost point.
- The Italic: the lean is taken out about half the x-height, the
  rule applied, the lean put back; the cut leans as the square
  comma's does. Its drawn reversed quotes follow by D-93.
- Looked at point by point in Thin and Black, and from Thin to Black
  at 16 px and large, Roman and Italic. Drawn by rule, not by hand:
  for his eye.

### D-91 The round dots of `ї`: circles the advance holds

2026-12-11, by the maintainer (Q6, answer A: "ї dots should never be
streched"; of the gap, Q1: "resulting distance between dots looks too
tight, i would make it just a bit bigger"). Reverses D-71, whose
ovals were as heavy as the square dots. The gaps were put right in
#44's review: the first numbers set every gap but Thin's tighter than
Inter's.

- The round `ї` has the advance and the pair of the square one (D-61,
  D-62, D-83, D-84). In them the two circles follow one rule: the gap
  is Inter's or wider, never tighter; the diameter is the largest
  that leaves the dots of `її` 1.5 gaps apart with the pair counted
  (two diameters and 2.5 gaps are the advance and the pair), and no
  larger than a dot of the round dieresis (D-90). Diameter and gap:

  | Master       | Inter's       | Now          |
  | ------------ | ------------- | ------------ |
  | Thin         | 94 x 94, 80   | 106, 92      |
  | Regular      | 196 x 237, 80 | 215, 80      |
  | Black        | 299 x 338, 68 | 325, 68      |
  | DisplayThin  | 94 x 94, 48   | 94, 48       |
  | Display      | 177 x 232, 60 | 195, 60      |
  | DisplayBlack | 282 x 378, 52 | 317, 55      |

- Thin: the diameter is the round dieresis's and the gap takes the
  rest. Display Thin keeps Inter's dots and gap (D-90): 2.08 gaps.
  Display Black: the gap 3 wider than Inter's, the master his remark
  was about; the diameter is what that leaves.
- They stand on the middle the pair had and on the centre line of
  the round dieresis; `top` follows their top (D-89).
- In the built fonts `її` with `ss04` stands 1.50 gaps apart at
  Regular and Black of both sizes (1.15 to 1.19 before; without the
  pair 1.00 to 1.38), and 1.49 to 3.06 from `wght` 100 to 900 at
  `opsz` 14, 23 and 32: the most is `ЇЇ` in Display Thin.
- The floor of D-67 from `’` to the round dots of `ї` at Display
  Black is 80. The sources keep 80.2 (Roman, the pair +16) and 80.6
  (Italic, +15), on outlines flattened to a hundredth of a unit. The
  built fonts measure 79.9 and 80.2 there (80.5 and 80.4 before): the
  compiler's quadratic curves, SW-345.

### D-90 The diameters of the round dots

2026-12-11, by the maintainer (Q6, answer A, and of Display: "i
would probably make round dots a bit smaller in display sizes, at
least for light fonts (text is fine)"); the numbers by the design
agent. Amends D-78's last point and D-59's: the round family has
rules of its own. His words: "circular dots can be wider than stem,
like in other fonts. i would make different rules for them".

- The dot of `i`: the stem at Black, Inter's width at Regular (1.39
  stems), the round full stop at Thin in text (2.3 stems). The round
  dieresis: the width it had. Before and now:

  | Master       | Dot of `i`      | Dieresis        |
  | ------------ | --------------- | --------------- |
  | Thin         | 94 -> 106       | 94 -> 106       |
  | Regular      | 251 x 238 -> 250 | 237            |
  | Black        | 396 x 368 -> 402 | 352 x 338 -> 352 |
  | DisplayThin  | 94              | 94              |
  | Display      | 232             | 232             |
  | DisplayBlack | 426 x 384 -> 400 | 402 x 378 -> 402 |

- Display Thin keeps Inter's 94, where answer A had 108: his change.
  Display Regular keeps 232, looked at beside text Regular from 20
  to 48 px: its dot is to its full stop (250) as the text one is to
  its own (250 to 270), so it wants no less. Light and ExtraLight of
  Display follow between the two.
- Each keeps its centre: the Black dot of `i` ends 127 units over
  the capitals for 110, and 97 over its stem for 114; a round dot
  below a letter comes as much closer to it.
- Evidence, dot width in stems, lightest / Regular / heaviest: Onest
  1.88 / 1.35 / 1.21, Fixel 2.25 / 1.34 / 1.12, Inter 2.04 / 1.39 /
  0.99. Ours: 2.30 / 1.39 / 1.00 in text.

### D-89 A round dot is a true circle

2026-12-11, by the maintainer (Q6: the round dots "should never be
streched"); which glyphs, by the design agent. Inter flattened its
round dots as the weight grew: 396 by 368 on `i` at Black, 428 by 398
under `!`.

- Every round dot drawn in the sources is a circle, as wide as tall
  within 2 units, in every master: 16 dots. Made so: the dot of `i`,
  the round dieresis and the narrow one (D-90, D-91), the round full
  stop of Black (412 by 406 becomes 410), the dots of the round
  `! ¡ ?` at Black (428 by 398 becomes the round full stop's 410,
  the edge away from the stem where it was) and of the superscript
  `i j` (a circle of the ink the oval had: 189 by 164 becomes 176 at
  Regular). `÷` and the warning sign had circles. What is built on
  them follows.
- In the Italic a round dot is that circle, leaning as Inter's did.
- `top` follows the highest point of a round glyph it sat on (SW-31):
  29 glyphs at Regular, 60 at Thin and Black, 3 to 7 in Display. A
  mark stacked on a round dot keeps its distance.
- Evidence: Onest and PT Root UI keep circles at every weight.
- `tests/test_dot_rules.py`: a round dot is a circle; the diameters.

### D-88 `! ?` hold the full stop whole; at Black the stem keeps its white

2026-12-11, by the maintainer (Q3, answer A); the stems by the design
agent. In the Black masters of the text size `! ?` held the full stop
at 0.914 of its height, 408 by 351 beside 408 by 384: Inter's, from
before the square dots.

- The dot of `! ?` is the full stop as it is, in every master;
  `¡ ¿` and the capital forms are these, turned over.
- At Black the stem keeps the white Inter left over the dot: 115 in
  text, so the stem ends 33 higher; 88 in Display, where the full
  stop is 46 shorter (D-86) and the stem 46 longer. The cut of `!`
  slides along the edges of its stem; the neck of `?`, 34 tall,
  moves whole, and the curve into it keeps its other end: its handle
  at the neck takes its share of the rise, no point is added.
- The round `! ? ¡`: the same white under the new circle (D-89), 92
  in text, the stem 12 shorter (5 and 13 in the Italic).
- From Thin to Regular the stems stay, as in D-74: the white follows
  the full stop, 247 and 217 at Regular as in `v0.2`.

### D-87 The tail of the comma ends lower

2026-12-11, by the maintainer (Q5, answer A). Amends D-74, where the
comma kept its depth, and the numbers of D-75 and D-77.

- Every point of the comma under the baseline moves down along the
  lean: 40 units in text, 30 in Display. The head and the hook stay
  as drawn. The comma ends at -313 in Thin and Regular for -273, -394
  at Black for -354; Display -303, -303 and -368 for -273, -273 and
  -338.
- A quote is that comma with its top on the capital height: `’`
  begins at 981 / 945 / 712, Display 971 / 971 / 784 (1021 / 1021 /
  752, 1001 / 1001 / 768). `'` and `"` end with it (D-75), `; ‚ „ ‛
  ‟` follow.
- The comma below a letter (D-77) reaches -632 / -650 / -652,
  Display -639 / -601 / -618 (-596 / -582 / -624, -612 / -574 /
  -629). The lowest sign of the fonts ends at -654, so no line and
  no bound of the fonts moves; a test holds the comma above it.

### D-86 The full stop: `v0.2`'s at text Regular, shorter at Display Black

2026-12-11, by the maintainer (Q2 and Q4, answer A). Amends D-74.

- Text Regular: 220 by 196 becomes 234 by 232 again, the square of
  `v0.2`: D-74 had taken a fifth of its ink. The dot of `i` stays
  196 tall, so in text only Thin's full stop, 56 by 196, is as tall
  as its dot.
- Display Black: 400 by 384 becomes 400 by 338, the height of its
  dot of `i`. In Display the full stop is as tall as the dot at every
  weight. Text Black keeps 408 by 384 over a dot of 260.
- The head of comma and quotes, `: ; ! ? …`, the middle dot and what
  else `scripts/quote_rules.py` walks follow, by its rules.
- `'` has the side bearings of the head (D-75): at text Regular 14
  units narrower, 470 for 484, `"` 810 for 824.

### D-85 What follows in the kerning: `'`, the tucks, the floors

2026-12-11, by the design agent, by the rules of D-62 to D-80; no
new rule but the last point.

- Inter's pairs of `'` move by what its side bearing lost (D-79):
  `A'` -97 to -90 at text Regular.
- The tucks of D-63 are taken again for the new head and tail (D-80).
  The level, the least distance Inter's own seven pairs leave, square
  family, before and now: Thin 252 and 234, Regular 248 and 203,
  Black 162 and 154; Display 161 and 144, 164 and 145, 104 and 109.
  The longer quote comes down to the letter; Inter's own pairs are
  not touched.
- The floors of D-64, D-67 and D-76 are found again. The largest
  moves: `‘J` -320 to -165 at Black, where the head 40 units lower
  meets the hook; `ɨ‘` +78 at Black; a low quote before `ғ` 91
  tighter at Display Black, under the shorter head.
- One kerning for both families stays (D-62): a floor is taken over
  both, so the round shapes move pairs the square family sets too.
  Black Italic: `Yë Yö Уё` 1 unit looser, by the round dieresis.
- New (SW-374): a pair of the record on a kerning group the trim
  took members from is taken again like the others, over the letters
  left; D-105 kept it as it stood, and the longer quote made that
  stale. Of the 84 pairs per style, 71 are taken; 11 wait for a glyph
  or an emptied group, 2 for a group left with no written letter
  (`γ‘`, `’ɛ`), as they stand. What the letters that left give by
  themselves, measured on the sources before this change: `’C`
  tighter in ten masters, 0 to -44 at text Regular, once held by
  the Greek `Ο Θ Φ`; at Black `B‘` -13 to -26 and `s‘` -18 to -41,
  once held by `β` and `ε`. Every other move of the 50 is the
  quote's.
- A tuck within 0.01 units of its level keeps it (`slack` of
  `tucked-pairs.toml`, read by the script and the test), as the tuck
  test has always measured.
  Without it `‘л` at Black, 0.003 short of the level at -130, was
  eased to -129. A floor has no slack. Found in #44's review.

### D-84 `її ЇЇ`: the dots 1.5 gaps apart, by a pair if need be

2026-12-11, by the maintainer (Q1: "resulting distance between dots
looks too tight, i would make it just a bit bigger (it's ok, that
it's becoming wider, we will fix it with god kernings)"); the
numbers by the design agent. Amends D-53: its 1.15, and "no kerning".

- In `її` and `ЇЇ` the dots stand 1.5 gaps apart across the two
  letters, so each pair stays with its stem. What the advance (D-83)
  lacks of that is a kerning pair of the two glyphs: 0 / 20 / 26 in
  Thin / Regular / Black, Display 0 / 8 / 28 (the Italic a unit
  less). It is in every master, 0 included, and both families set
  it (D-62).
- No pair for `ії`, whose dots stand 1.75 gaps or more from the dot
  of `і`, and none for `Її`, whose dots stand on two lines. The pair
  acts across a combining mark too.
- In the built fonts `її` stands 1.49 to 1.54 gaps apart from `wght`
  100 to 900 at `opsz` 14, 23 and 32, in the Italic to 1.55 (both
  ends in Display: `wght` 600 and Thin); it was 1.15 to 1.22.
- Still no ligature (D-70). Where kerning is off the advance alone
  holds 1.31 gaps at Regular and 1.11 at Display Black.
- Evidence (D-53): PT Sans 2.0 at Regular and 1.64 at Bold, Noto
  Sans 1.5.

### D-83 `ї Ї`: dots as wide as the dot of `i`, a wider letter

2026-12-11, by the maintainer (Q1, answer A, the gap his change: see
D-84). Reverses D-70; new numbers for D-53.

- The dots of `ї Ї` are as wide as the dot of `i` from Thin to
  Regular and three quarters of the stem at Black; they were 0.93 of
  the dot at Regular and 0.69 of the stem at Black. They keep their
  height and their line (D-68).
- The gap stays near D-53's; answer A had it tighter (100 and 72,
  Display 72 and 56). The letter grows by what the dots gained.
  Dot, gap and advance, before and now:

  | Master       | Dot        | Gap        | `ї`        | `Ї`        |
  | ------------ | ---------- | ---------- | ---------- | ---------- |
  | Thin         | 46         | 158 -> 140 | 442        | 510        |
  | Regular      | 168 -> 180 | 106 -> 108 | 564 -> 610 | 564 -> 610 |
  | Black        | 276 -> 300 | 90 -> 88   | 746 -> 794 | 746 -> 794 |
  | DisplayThin  | 46         | 108 -> 96  | 328 -> 336 | 382        |
  | Display      | 156 -> 170 | 80         | 484 -> 532 | 484 -> 532 |
  | DisplayBlack | 264 -> 296 | 68 -> 72   | 676 -> 744 | 676 -> 744 |

  The Italic the same, leaning; its advances 1 more where `і`'s are.
- `ї` is 0 / 114 / 188 units wider than `і`, Display 22 / 110 / 172
  (0 / 68 / 140 and 14 / 62 / 104). `Ї` has the advance of `ї`, or
  of `І` where that is wider. The stem stays in the middle: the
  letter and its anchors move right by half of what it gained. The
  serif `Ї` of `cv08` keeps its advance, wider already.
- A quote keeps the floor from the dots (D-66, D-67): the least
  white from `’` to the dots of `ї` is 190 units in text and 103 in
  Display (189 and 107).
- Evidence: Geist sets the dots of `ї` as wide as its dot of `i`
  (1.00 at every weight).

### D-82 The dot in `ʘ Ͼ Ͽ` stays a dot; the raised dots follow

2026-12-02, by the chief agent under D-52 (the rule), by the design
agent in the build (the three glyphs). `ʘ Ͼ Ͽ` were built on the full
stop; as tall as the dot of `i` (D-74) their dot would be a bar 56 by
196 in Thin, and `ʘ` a ring with a stroke, another sign.

- They keep Inter's dot, drawn into each as a contour of its own, in
  every master: the fonts set them point for point as before (no
  record in the diff). The small `ͼ ͽ` drew theirs already.
- The raised dots follow the full stop: `·`, `ŀ Ŀ` and the Greek
  raised dot are 56 by 196 in Thin, their middle or their top where
  it was. `paral·lel` and `coŀlegi` were looked at from Thin to Light
  at 14 px and large: the dot reads as the dots of `i` beside it do.
  For the maintainer's eye: SW-330.
- Evidence: Hanken Grotesk's lightest weight has a middle dot as tall
  as its full stop, 58 by 194 beside 57 by 195. Noto Sans and Source
  Sans 3 set their full stop in `ʘ`, and theirs is a dot at every
  weight (108 by 130 and 163 by 176 at the lightest).

### D-81 The Italic: drawn and looked at

2026-12-02, by the chief agent under D-52. Phase 1 had measured the
Roman only. Every rule of D-74 to D-80 runs on the six Italic masters
with the lean taken out and put back; the pictures were looked at from
Thin to Black, text and Display. Its third point is D-93's now
(2026-12-11).

- The comma, the comma below a letter and the quotes lean as their
  stems do: a head 56 by 196 leaning 9.4 degrees is the dot of `i`
  beside it. Nothing was drawn apart for the Italic.
- The straight quote leans; its bottom and its side bearings are the
  Roman's to the unit. Display Thin Italic had an advance of 480 for
  the Roman's 248, a slip of Inter's: 270 now, as the Roman.
- Three glyphs the Italic draws where the Roman turns a part over:
  the reversed quotes and the reversed semicolon (U+201B, U+201F,
  U+204F). They follow their model point by point
  (`scripts/quote_rules.py`, `mirror`); found by comparing the two
  styles' lists of changed glyphs, 78 in each.
- `"` has the Roman's step between its strokes in every master: in
  Display Thin Italic Inter had 168 for 184, so `"` there is 454 as
  in the Roman.
- The floors of D-76 and the tucks of D-80 are set for the Italic by
  the same code; `tests/test_floors.py` and `tests/test_dots.py` hold
  both styles.

### D-80 The tucks of D-63, taken again for the new head

2026-12-02, by the chief agent under D-52. D-63 gave the square quotes
84 pairs of Inter's default quotes, each by the difference of the side
bearings and eased to the level Inter's own pairs keep. A quote with
another head has other side bearings and another level, so the pairs
are taken again, by the same code (`take`, `tucks`).

- The record: `tucked-pairs.toml` holds the 84 pairs per style with
  Inter's value in every master and the side bearings Inter's quotes
  had, read once from the sources before D-63. `scripts/dot_kerning.py
  --floors` takes them again from it; `tests/test_dots.py` works each
  pair out by the rule, in every master, and compares.
- The level, the least distance Inter's own seven pairs leave, square
  family, before and after: Thin 292 and 252, Regular 223 and 248,
  Display Thin 246 and 161; Italic 268 and 233, 200 and 223, 225 and
  146. The taller head of the Thin masters comes down to the letter;
  the shorter one of Regular leaves more. Display Regular (164) and
  the Black masters keep theirs, and their tucks.
- Pairs of kerning groups that moved, tighter and eased: Thin 38 and
  10, Regular 30 and 15, Display Thin 38 and 10; Italic 41 and 10, 33
  and 13, 40 and 10. Tighter by what the side bearing gained, 17 units
  in Thin and 7 at Regular: the white is the one Inter drew. Four
  pairs #39 dropped as slight are pairs again (3 in the Italic).
- Inter's own pairs are not touched: the closest of them stands 161
  units apart at Display Thin for 246, by the head alone.

### D-79 The stroke keeps Inter's pairs, by its side bearings; no tucks

2026-12-02, by the chief agent under D-52. The straight quotes shared
`public.kern1/2.quotedbl` with the Greek raised dot: 18 pairs of
groups, one value at every weight.

- The raised dot and its round twin get a group of their own,
  `anoteleia`, with a copy of each pair: nothing of theirs moves.
- Each pair of the stroke moves by what its side bearing lost (D-75),
  never past 0, so the white is the one Inter drew: `A'` -162 to -95 /
  -97 / -104 in Thin / Regular / Black, Display -173 / -63 / -98;
  `'J` -337 to -270 / -272 / -279. `'s`, -70 at Display Regular and
  -30 at Black, is 0.
- The stroke gets none of the curly quote's tucks: it has no hook to
  tuck under. `it's` is 195 / 144 / 72 units wider than `it’s` in Thin
  / Regular / Black; it was 329 / 274 / 158.
- Evidence: Roboto, Noto Sans, PT Sans and IBM Plex Sans kern `A'` as
  `A’`; Geist kerns the straight one alone, as Inter did.

### D-78 The round family: `ŀ Ŀ`, the tabular comma, the Thin dot

2026-12-02, by the chief agent under D-52. The round family keeps
Inter's dots, commas and quotes (D-71); three things of its own. Its
last point is amended by D-90 (2026-12-11): the round dots have
rules of their own.

- `Ŀ` with `ss04` carried the round dot of `i` moved down, beside a
  round raised full stop in `ŀ`. It takes `periodcentered.round` on the
  middle of the old dot, as the square `Ŀ` did in D-72; a mark on it
  moves by up to 19 units with its `top`.
- SW-305: the head of the round tabular comma stood beside the middle
  of the round tabular full stop: 3 units right in Thin, 5 at
  Regular, 43 left at Black, 40 and 26 right in Display Thin and
  Regular (the middle of the widest ink, curves followed). It stands
  over it now, in both styles; the round tabular semicolon moves as
  its comma, its dot where Inter set it over the head. `4,` with
  `tnum` and `ss04` at Black: 80 units apart for 38; `1,5` 162 and
  168 on the two sides for 119 and 208. Display Black does not move.
- The round Thin dot stays, 0.70 to 0.77 of the square one's ink: a
  round light dot is two stems wide in Roboto (2.07), Noto Sans
  (2.02), IBM Plex Sans (2.18) and Fixel (2.23), as ours (2.04). The
  square dot grew tall because a square a stem wide needs the height.

### D-77 The comma below a letter follows the comma

2026-12-02, by the chief agent under D-52. `commaaccent` is the comma
at nine tenths (seven in the Black masters), hung under `Ģ Ķ Ļ Ņ Ŗ Ș Ț`
and their small letters. It keeps its top, Inter's distance from the
letter, and its head is the head of D-74.

- Thin: 327 units long becomes 422, to -596; Regular 455 becomes 422,
  to -582; Display Thin 318 becomes 440, to -612. Regular reached
  -614 before: no line grows.
- Looked at in the build, Thin and Display Thin, Roman and Italic, 14
  px and large: a stroke with a hook under the letter, the comma of
  the same line. It reads as the comma below; no drawing of its own.
- Not touched: the turned comma above `ģ`, Inter's own drawing since
  before SW-19 (SW-328).
- Evidence, the comma below `ķ` beside the comma, lightest weight:
  Onest hangs the comma itself (190 by 381 for 190 by 382), Nimbus
  Sans the comma at nine tenths (204 by 457 for 214 by 513).

### D-76 A quote keeps the floor from the letter beside it

2026-12-02, by the chief agent under D-52. Mends SW-323 and SW-324.
D-67 kept a quote off a mark; a quote also ran into arms, bars and
tails: on `v0.2` a low quote touched `j` and `Ø` at Display Black, 189
glyph pairs stood under 80 units there in default text and 163 with
`ss04`.

- The rule: 100 units in text, 80 in Display, any direction, between
  the whole glyphs, each family by itself and one value for both;
  past 0 where two stand under it unkerned, by up to 600 units (the
  grave of `Ὺ` stands 434 before its letter's origin). At each 100 of
  `wght`, at `opsz` 14 and 32 and half way, 23, where the floor is
  90: a distance does not run straight between the sizes.
- Which pairs: every letter and figure the fonts encode, 1,551 glyphs
  with the forms of `cv01` to `cv05`, after an opening or a closing
  quote, a low one or a straight one, and before a high or a straight
  one. Kept for Latin to Extended-A, Greek with tonos and Slavic
  Cyrillic alone, `'`, 99 units narrower a side at Display Regular
  (D-75), newly touched 86 glyph pairs per style at a named instance:
  `Ư"` 0 units at Display Black for 41, `"nǐ"` 0 at Display Regular
  for 73 (the review of #41). Not a modifier letter, a sign (and `ʼ`
  is a quote itself); not `⅟`, whose bar is drawn past its advance;
  not a letter before a low or a reversed quote, which no language
  sets (SW-329).
- The sweep, base against branch: each of 10 quotes beside each of
  those glyphs, both orders, both families, 27 places per style. No
  quote before a letter, and no letter before a high or a straight
  quote, newly touches or comes newly under 40 units; none with
  `ss04`. Left, a letter before a low quote: 10 glyph pairs in the
  Roman and 20 in the Italic touch at one place each that stood 0.1
  to 9.4 units apart (`ɋ ʐ ɀ ʠ ḻ` before `‚ „`, in the Italic `ɖ ɭ
  ɳ ʯ қ` too), and 18 and 24 come under 40 (the closest `ṯ‚` 27.5);
  `ǂ` before a reversed quote 10.3. On the way 6,848 places that
  touched in the Roman, and 6,244 in the Italic, no longer do.
- Encoded glyph pairs a floor eases, D-64's and D-67's found anew
  among them, default text, Thin / Regular / Black: 182 / 486 / 598,
  Display 1,113 / 1,185 / 3,611; naming a round twin 148 / 488 / 628
  and 1,279 / 1,323 / 4,075. The Italic 152 / 430 / 604 and 1,160 /
  1,092 / 3,636. Of the Roman's, every letter in place of the first
  ranges adds 168 / 424 / 514 and 898 / 942 / 2,746. At Display Black
  a low quote before `j` +107 and before `Ø` -110 to +40, `đ”` +98,
  `κ“` +72, `r’` +12; text Black `‚j` +21. `Ư"` stands 82 / 81 / 80
  units apart at Display Regular / Bold / Black, `"nǐ"` 91 / 89 / 87.
- A floor found anew may come down where the narrower head leaves
  room: up to 158 glyph pairs per master in default text.
- The cost: the pairs are written by the letter's name, so the
  variable Roman is 890,520 bytes for 870,100 (`GPOS` 169,772 for
  150,746) and the Italic 918,216 for 896,300.
- `opsz` 23: `Tü` had 70 units at `wght` 900; +35 at both Black
  masters. `Ţü` kept Inter's own pair, which passes the group's floor
  by: it has a floor of its own, eased from where it stood, -151 to
  -34 at Black and -230 to -123 at Display Black.
- A pair that names its letter stands, tighter or looser than the
  groups' pair, and the floor starts from it: Inter's four of the low
  quote (`„Ч „Ψ „Ъ „т`, `NAMED`), the pairs of `tucked-pairs.toml`
  that name a letter (`”д ‘Д ß“`), and `Tü Yä` (`KEPT`, D-38). `„Ъ`
  is -104 in every master, as Inter has it.
- Evidence, least distance at the heaviest weight, `r’` / `‚j` / `к“`
  / `đ”` at a capital height of 1490: Nimbus Sans 194 / 211 / 251 /
  161, Source Sans 3 173 / 188 / 201 / 151, Noto Sans 169 / 136 / 177
  / 113, IBM Plex Sans 177 / 221 / 222 / 164, Geist 151 / 105 / 183 /
  61. The least of 11 open fonts: Roboto, a low double quote before
  `j`, 42. None touches.

### D-75 The straight quotes: as long as `’`, with the white of its head

2026-12-02, by the maintainer (the rule: height, alignment and spacing
of the curly apostrophe) and the chief agent under D-52 (the numbers).

- The bottom of `'` is the bottom of `’`, in each master: Thin 1040 to
  1021, Regular 923 to 1021, Black 824 to 752; Display 1056, 984 and
  880 to 1001, 1001 and 768. It was 1.24 / 1.12 / 0.90 of the curly
  quote's length, by no rule; Inter had 1.00 before the square comma.
- Its side bearings are those of the head of `’`: 256 / 210 / 196 to
  189 / 145 / 138, Display 100 / 176 / 116 to 111 / 77 / 52. Advance
  563 / 614 / 762 to 429 / 484 / 646, Display 248 / 520 / 586 to 270 /
  322 / 458.
- `"` is two of them, the Roman's step apart in both styles (340 at
  Regular): 794 / 954 / 1279 to 660 / 824 / 1163, Display 432 / 826 /
  1088 to 454 / 628 / 960. No other advance changes.
- The stroke keeps its width, 194 at the top at Regular, and its
  taper.
- Text typed with straight quotes reflows: `'` is 134 / 130 / 116
  units narrower, 198 at Display Regular.
- Evidence, length over the curly quote's, lightest / Regular /
  heaviest: Source Sans 3 0.97 / 0.97 / 0.96, Fixel 1.07 / 1.01 /
  1.00, Nimbus Sans 1.06 / 1.00. The side bearings of stroke and head
  agree in Geist (94 and 94, every weight) and Onest (141 and 141).

### D-74 The full stop and the head, as tall as the dot of `i`

2026-12-02, by the maintainer (the head of the quote as tall as the
dot of `i`) and the chief agent under D-52 (which masters, the
widths). The full stop is the head of comma and quotes (D-69), so it
is one decision. Amended 2026-12-11: text Regular and Display Black
by D-86, the depth of the comma by D-87, `! ?` by D-88.

- Thin 90 by 90 becomes 56 by 196, text Regular 234 by 232 becomes
  220 by 196, Display Thin 80 by 80 becomes 58 by 216. Display Regular
  (216 by 216) and the Black masters (408 by 384, 400 by 384) stay.
  From `wght` 100 to 400 the full stop is as tall as the dot at every
  weight, in both sizes.
- Width: 1.22 stems in text and 1.27 in Display, as at Regular.
- Text Regular loses a fifth of the full stop's ink, 54,288 square
  units to 43,120: 1.29 by 1.15 px at 12 px for 1.37 by 1.36. Looked
  at at 12, 14 and 16 px in running text: lighter by a little, found
  as before.
- Black stays: every font measured has a heavy full stop taller than
  its dot, and 408 by 260 would be a slab.
- What follows, 73 glyphs of the fonts in the Roman and 73 in the
  Italic: the comma keeps its tail and its depth, 273; a quote is the
  comma with its head's top on 1490, 469 long in text for 363 / 505 in
  Thin / Regular; `: ;` keep the top of the upper dot, `! ?` their
  stems. At Regular the tail of the comma ends 14 units left of the
  narrower head. No advance changes.
- Evidence, the full stop's height over the dot's, and its width in
  stems: Hanken Grotesk, lightest, 0.97 and 1.35 (58 by 195); Nimbus
  Sans Regular 0.99 and 1.24; Hanken Grotesk Regular 1.01 and 1.19.
  Heaviest: Nimbus Sans 1.17, Geist 1.32. Ours was 0.46 / 1.18 / 1.48
  in text and is 1.00 / 1.00 / 1.48.

### D-73 What the dot rules moved in the floors

2026-12-02, by the chief agent under D-52. `scripts/dot_kerning.py
--floors` after D-68 to D-72; `tests/test_floors.py` holds as it was.
12 pairs move in the Roman and 11 in the Italic, each with its round
twin. All but one ease; `Уї` is found anew and is 1 to 4 units
tighter in three masters, where the narrower dots leave the room.

- The round dots of `ї ϊ` are larger (D-71) and bind: a quote before
  `ї` +4 to +15 and +7 to +17 at Display Black, before `ϊ` +17 to +28
  at Display Regular and +56 to +67 at Display Black; before a
  closing quote `ї` +6 to +16 and `ϊ` 0 to +6, Display Black only.
- A capital over the dots, taller in the Thin masters: `Уї` -34 to
  -4 at Display Thin, -13 to -9 at Regular, +3 to +6 at Black; the
  Greek upsilon before `ϊ` +22 to +26 at Regular, the epsilon +35 to
  +45 at Black and 0 to +8 at Display Regular.
- `ï` before an opening quote +39 to +43 at Black; `ΐ` after one +20
  to +24 at Display Thin.
- The narrower dot of `i` (D-68) frees 6 to 8 units at Regular in
  every pair of D-64; no pair is tucked further for it: a floor only
  eases.
- One comparison changed in `tests/test_dots.py`: a distance on the
  built font may be a unit under its floor, as the floors on the
  sources may. The build turns the curves of a round dot into
  quadratic ones: the round apostrophe stands 79.8 units from the
  oval dots of `ϊ` in the Italic at Display Regular, 80 in the
  sources.

### D-72 What follows the dot of `i`

2026-12-02, by the chief agent under D-52. 246 glyphs carry
`dotaccentcomb` by component and follow D-68 by themselves; these do
not:

- Drawn again, on the same line: the dieresis of the Italic, the
  dialytika with tonos (`ΰ`), the narrow dieresis. Each dot takes the
  new height and its share of the new width on its own centre, so the
  gap of `ä ö ü` grows by what the dots lose: 340 to 358 in Thin, 224
  to 240 at Regular, 202 to 214 in Display Regular.
- By D-56's rule, from their round twins: ten rare marks. The dots of
  one glyph take one size, the largest that fits them all; the rule
  had sized each by itself.
- The dots of `ΐ` go onto the line of the dieresis, as those of `ΰ`:
  they sat 44 units above it in Thin and 29 under it at Black, where
  the centre of Inter's round ones is. Its tonos keeps 70 units from
  them: in Display Regular, where Inter had lowered the dots as in a
  stack, it rises the 66 units they rose and stands 77 off (it had
  74; on the line without that, 40). Display Black has 60, for 55.
- The superscript `i j` (and `ᵢ ⱼ`) follow the rules of D-68 on their
  own stem, not a ratio: the dot as wide as that stem and flush on it
  (148 to 171 at Regular, 56 to 47 in Thin), its height by D-56's
  rule, the gap changed as that of `i` is. By ratio alone the dot
  came out 136 wide on a 171 stem.
- Under an accent (`ǖ ǘ ǚ ǜ ǟ ǡ ȫ ȱ ḯ ῗ ῧ` and their capitals, 34
  letters) the dieresis and the dot stand on their line and the
  accent keeps the distance it had from their top. At Black Inter
  flattened them to 0.8: the plain dot is as tall now as the
  flattened one was, 260 for 264, and the stack is 34 units lower.
  Display Regular keeps the foot Inter gave it, 42 under the line,
  to keep the stack short: 24 units taller than it was, on the line
  it would be 66. The Thin masters stack as the Regular ones, their
  dots being the same: Inter had raised them 16 units in Thin. So
  Display Thin is lowered by the same 42, which fades to 0 at
  Display Black. Where a stack ends, against before: in Thin 1 unit
  lower under an acute or grave, 5 higher under a caron (`Ǚ` 2262 to
  2267), 5 lower under a macron, 62 lower under the perispomeni; in
  Display Thin 24 higher, 1 lower under a caron, 29 higher under the
  perispomeni.
- A letter's dot Inter set within 16 units of its line stands on it:
  `Ḃ` in Display Thin, 11 units under the capitals' line.
- A dot over a mark or beside an ascender keeps its foot (`ṏ ṻ ṧ ṥ ḃ
  ḋ ḟ ṫ ẗ`): it grows upward.
- A dot below is the dot of `i` moved down, as in Hanken Grotesk and
  Noto Sans. Its top hangs where it hung: 128 units under the
  baseline at Black, 210 in Display; in Thin 232, where Regular's
  hangs, for 252.
- `Ŀ` takes the raised full stop for the dot of `i` it drew, as `ŀ`
  has it and `L·L` is typed, on the old dot's centre: 234 x 232 for
  196 x 196 at Regular.
- `top` is on the dot it sat on, in every glyph (SW-31): 116 anchors
  in Thin, 122 at Black and in Display Thin.

### D-71 The round dots of `ї`: as heavy as the square ones

Reversed by D-89 to D-91 (2026-12-11): the round dots are circles.

2026-12-02, by the chief agent under D-52. The maintainer: the round
dots of `ї` "doesn't match the boldness of the square ones". #38 had
fitted circles into the square mark's width: 180 x 180 at Regular
where the round dieresis has 237 x 237 and the square `ї` 168 x 196,
77% of the square dot's ink, 67% at Black, 59% at Display Black, and
shorter than every other round dot.

- The round narrow dieresis has the height and the line of the round
  dieresis, and is an oval as wide as the advance of `ї` holds with
  the dots of two letters 1.15 gaps apart (D-53), never wider than
  the round dieresis' own dot. Width x height, gap:

  | Master       | Before        | Now           | Ink  |
  | ------------ | ------------- | ------------- | ---- |
  | Thin         | 94 x 94, 80   | 94 x 94, 80   | 0.77 |
  | Regular      | 180 x 180, 90 | 196 x 237, 80 | 1.11 |
  | Black        | 284 x 272, 78 | 299 x 338, 68 | 1.11 |
  | DisplayThin  | 80 x 80, 48   | 94 x 94, 48   | 0.70 |
  | Display      | 162 x 162, 68 | 177 x 232, 60 | 0.96 |
  | DisplayBlack | 268 x 252, 60 | 282 x 378, 52 | 0.94 |

  Ink: of a round dot against a square one of `ї`.
  The Italic the same, leaning.
- The gap at the widest point is three quarters of the square pair's:
  round dots part above and below it. #38 had 0.85.
- In Display the oval stays 4 and 6% under the square dot's ink: the
  advance is the square letter's (D-61) and holds no more. In the
  Thin masters it is the round dieresis' own dot, a 94 circle, which
  Inter drew lighter than the tall square one of D-68.
- The round dot of `i` and the round dieresis are not touched: the
  round family keeps Inter's dots, larger and higher than the square
  ones (D-59, last point). A round dot a stem wide would have 21%
  less ink than the square one.
- No open font has both families: the measure is our own round
  dieresis.

### D-70 The square dots of `ї` keep their width; no ligature

Reversed by D-83 and D-84 (2026-12-11), but for the ligature.

2026-12-02, by the chief agent under D-52. The maintainer wants the
dots of `ї` to look like the dot of `i`; in Display Regular he tried
them 1.23 times as wide, 192 for 156, which leaves 13 units between
the dots of `її` for 99 inside one.

- They keep 168 and 156 at Regular, 276 and 264 at Black (D-53). The
  dot of `i` came to them (D-68): the dots of `ї` were 0.86 of it and
  are 0.93 in text and 0.92 in Display. Thin: the stem's 46, as the
  dot of `i`; the gap 158 and 108 on the same centres.
- Evidence, the dots of `ї` against the dot of `i` at Regular: Fixel
  0.91, Noto Sans 0.88, PT Sans 0.85. Geist has 1.00 with a gap of
  84, under what D-53 settled.
- As wide as the dot of `i`, with D-53's gap and the dots of two
  letters 1.15 gaps apart, `ї` would be 24 units wider at Regular and
  28 in Display Regular: 92 and 90 over `і`, where PT Sans has 22.
- The advance of `ї Ї`, the gap and the kerning of #38 and #39 are
  not changed. The dots are as tall as the dot of `i`, as before.
- No ligature for `її` or `ЇЇ`. It pays only if `ї` goes back to the
  width of `і`, and then the dots of `її` stand 54 units apart at
  Regular and overlap by 36 at Black wherever the feature is off:
  under letter-spacing in every browser. Fixel has both in `liga`;
  without them its dots stand 17 apart at Regular, and its `Її`
  overlaps at Black with them.

### D-69 The head of the quote and the dot of `i`

2026-12-02, by the chief agent under D-52. The maintainer: the head
of the apostrophe "should match the height of i dot", comma and full
stop perhaps too.

- Position: the two tops are on one line in every master (D-68).
  They were 56 apart in Thin, 96 at Black, 128 in Display Thin.
- Size: right at Regular. In Display Regular the dot of `i` is as
  tall as the head, 216: the dot goes to the head, not the head to
  the dot. Nimbus Sans: head 212, dot 215, full stop 213. The head is
  the full stop, point for point, in every master; cut to the old
  dot's 192 it would stand beside a full stop of 216 in `;` and `.,`,
  and head and dot would both be shorter than the dot and the full
  stop of Nimbus Sans (215, 213), Geist (206, 237) and Hanken Grotesk
  (246, 248).
- With the taller dot the gap over the stem in Display Regular is
  218, as tall as the dot: Nimbus Sans 204 for 215. It was 242 for
  192.
- Text Regular stays: dot 196, head 232. The text masters have 372
  units between x-height and capitals, Display 434; a dot of 232
  would leave 140 over the stem for 176. Whether the full stop of
  the text masters comes down instead: SW-326.
- Not a rule for the other weights. In Thin the dot is a stem wide
  and 196 tall and the full stop a square of two stems, 90 x 90: a
  full stop one stem wide is a third of a pixel at 14 px. At Black
  the dot is flattened to keep its gap. Geist: full stop over dot,
  by height, 0.93 / 1.15 / 1.32 from its lightest to its heaviest.

### D-68 The dot of `i`: as wide as its stem, on the capital height

2026-12-02, by the chief agent under D-52, on the maintainer's rules:
the square dots tall in the light weights, the dot of `i` as wide as
its stem, the dots on top on one line. It reverses D-59's first two
points.

| Master       | Stem | Dot before, from | Dot now, from   | Gap |
| ------------ | ---- | ---------------- | --------------- | --- |
| Thin         | 46   | 64 x 115, 1319   | 46 x 196, 1294  | 176 |
| Regular      | 180  | 196 x 196, 1294  | 180 x 196, 1294 | 176 |
| Black        | 402  | 402 x 330, 1256  | 402 x 260, 1230 | 112 |
| DisplayThin  | 46   | 54 x 73, 1289    | 46 x 216, 1274  | 218 |
| Display      | 170  | 182 x 192, 1298  | 170 x 216, 1274 | 218 |
| DisplayBlack | 400  | 400 x 338, 1152  | 400 x 338, 1152 | 96  |

The Italic the same, the dot leaning with its stem.

- As wide as the stem of `i`, and flush on it: it was 1.39 stems in
  Thin, 1.09 at Regular, 1.17 and 1.07 in Display, and a unit off the
  stem's middle in Thin, Regular and Black. Nimbus Sans: 172 on 172
  at Regular, 286 on 286 at Bold.
- Its top on the capital height in every master, where the quotes
  end: it was 56 under it in Thin, 128 in Display Thin, 96 over it at
  Black. Nimbus Sans and Hanken Grotesk have it there at every
  weight. Text Black comes down, 330 to 260 tall, the gap 138 to 112:
  0.28 stems, as Geist at its heaviest (113). A static text Black set
  large showed its dot over the capitals and the apostrophe.
- One height from Thin to Regular, 196 in text and 216 in Display:
  only the width follows the stem. The Thin dot is tall, 4.3 and 4.7
  times its width; Hanken Grotesk 3.5 (58 x 201), Geist 2.1. It has
  more ink than the wide one had, 9,016 square units for 7,360, and
  reads the same at 14 px.
- Display Regular 216: D-69.
- The gap over the stem is never under 112 units in text and 96 in
  Display: 0.77 px at 14 px.
- Every dot on top stays on the one line, as before, the capitals'
  372 higher, 434 in Display; a test holds it now, and that `j`, the
  dieresis and the dots below are built on the dot of `i`, `: ; ! ? …
  ·` and the heads of comma and quotes on the full stop.
- The round family is not touched (D-71).
- `j` in the Regular masters has a stem a unit wider than `i`: SW-327.

### D-67 A quote keeps the floor from the mark beside it

2026-12-02, by the chief agent under D-52 (SW-322). Inter's square
quotes have no pair that keeps a quote off a letter. The apostrophe of
`l’île` stood 66 / 12 / 0 units from the circumflex at Regular / Bold
/ Black and touched in Display from Regular; a closing quote after `í`
(`aquí’`) touched from Display Bold. French, Italian and Catalan elide
before an accented vowel in every paragraph, and D-61 had brought the
round apostrophe closer still (`’î` 89 to 38 at Regular).

- The rule, D-55's floor: a quote may not come closer than 100 units
  in text, 80 in Display, in any direction, to the mark or dot of the
  letter beside it. Each family by itself, one value for both. A pair
  that tucks is eased; where the two stand under the floor without
  kerning, the pair goes past 0, as for `ї ϊ` (D-66). At every weight
  (D-64, last point).
- "Unless they would touch" was read as "unless they stand under the
  floor": to the letter, `‘î` would keep its 4 units at Black and `’î`
  its 38 at Regular with `ss04`, and the floor could not hold at
  every weight.
- For every letter with a mark above it in Latin to Extended-A, Greek
  with tonos and the Cyrillic of the Slavic languages, `i j` with
  their dot, and the forms `cv01` to `cv05` give them: 195 in the
  Roman, 187 in the Italic. On both sides: after an apostrophe or an
  opening quote, before a closing quote of either kind (`café”`,
  `„má“`). The typewriter quotes `' "` too, most typed of all
  apostrophes: `l'île` 146 / 87 / 37.
- 27 letters need it, 89 pairs in the Roman and 91 in the Italic, 110
  with the round twins. Narrow letters under a wide mark: `î ï ì í ĩ ī
  ĭ ĵ`, `ΐ ϊ ї`. A Greek capital with its tonos before it: `Ά`, which
  took `A`'s pair, `’Ά` -260 → -149 at Regular, -270 → +6 at Black
  (55 units apart and touching, SW-320). The caron of `ľ ď ř ŕ Ľ`
  before a closing quote, in Display. `ë ё ŝ`, a tuck eased in
  Display. The other vowels stand clear without a pair: `l’été` 293,
  `qu’à` 276, `café”` 262 at Regular, 125 to 190 at Display Black.
- Values, the Roman, Regular / Black, then Display Regular / Black:
  `’î` +63 / +148, +129 / +165; `“î` +51 / +145, +107 / +149; `î”`
  +53 / +144, +98 / +163; `’ï` +61 / +64, +149 / +193; `'î` 0 / +64,
  0 / +67; `’ì` and `í’` +53 / +158 in Display only; `ř”` +27 / +47
  in Display, +86 at Display Thin.
- The round quotes are wider and bind: at Regular the square
  apostrophe stands 129 units from the circumflex, the round one 101.
- Against `l’il`: the apostrophe stands further from the stem of `î`
  than from that of `i` by the value of the pair, 63 units at Regular
  and 148 at Black. The circumflex is that much wider than the stem;
  the floor wins.
- Left out: a reversed quote after a letter and the low quotes, which
  no mark above reaches; the letters outside those ranges (SW-320); a
  quote beside an arm or a stroke, where no mark is (SW-323).
- Evidence, `’î` at Regular / Bold / heaviest: most fonts touch.
  Roboto 58 / 20 / 2, Geist 68 / 31 / 9, Source Sans 3 22 / 0 / 0,
  Noto Sans 0, Inter 61 / 19 / 0. The ones that solve it: IBM Plex
  Sans kerns the pair by +64 (154 / 90), Fixel by +11 and +45 from
  Bold, Nimbus Sans stands 121 / 119 without. Ours 129 / 121 / 114.

### D-66 The apostrophe before `ї` stays; a quote keeps the floor

2026-12-02, by the chief agent under D-52. After D-53 the apostrophe
of `зʼїзд` stands 200 / 194 / 189 units from the dots of `ї` at
Regular / Bold / Black; a reviewer of #38 saw a small hole there.

- Not closed. `ї` is the apostrophe's nearest neighbour among the
  vowels already: `ʼї` 200, `ʼю` 265, `ʼі` 289, `ʼє` 293 at Regular,
  and on its other side `зʼ` 278, `бʼ` 329. A pair for `ʼї` would set
  the apostrophe against the dots and leave the larger white on its
  left. At 14 px and large, Regular to Black, it stands as evenly as
  in `пʼять` and `бʼю`.
- Against the fonts made for Ukrainian (D-51), white on both sides of
  the apostrophe in `зʼї`, Regular: ours 278 + 200, PT Sans 326 + 146,
  Geist 237 + 118, Fixel 237 + 97, Noto Sans 178 + 77. In `бʼю`: ours
  329 + 265, PT Sans 262 + 315, Fixel 279 + 317. The sum is PT Sans';
  ours puts more of it before `ї`, whose dots those fonts let the
  apostrophe come close to.
- What is kept instead: D-55's floor, 100 units in text and 80 in
  Display, between a quote and the narrow dots after it, each family
  by itself. The round quotes lost side bearing (D-61) and came to 76
  before `ї` at Display Black: `ʼї` +4 there, an opening quote +7. A
  quote before `ϊ` stood 40 apart at Display Black, 25 in the round
  family (SW-302): +17 at Display Regular, +56 at Display Black, an
  opening quote +20 and +59. No value in the text masters.
- The same floor for every letter with a mark, on both sides: D-67.

### D-65 `Yä` stays

2026-12-02, by the chief agent under D-52. The maintainer found `Yä`
too tight by eye and asked for the measurement to decide. Least
distance between the two inks, any direction, at a capital height of
1490, Regular / Bold / heaviest:

| Font            | `Yä`            | `Yö`            |
| --------------- | --------------- | --------------- |
| Swinter         | 202 / 180 / 160 | 200 / 149 / 105 |
| Swinter Display | 181 / 127 / 80  | 99 / 88 / 80    |
| Noto Sans       | 196 / 157 / 131 | 242 / 183 / 145 |
| Roboto          | 221 / 123 / 79  | 222 / 149 / 115 |
| Golos Text      | 152 / 99 / 62   | 162 / 119 / 82  |
| Geist           | 170 / 80 / 21   | 168 / 111 / 73  |
| IBM Plex Sans   | 160 / 48        | 219 / 86        |
| PT Sans         | 126 / 87        | 138 / 91        |
| Source Sans 3   | 126 / 30 / 0    | 192 / 80 / 37   |
| Fixel           | 165 / 46 / 0    | 132 / 27 / 0    |

- `Yä` is among the loosest of the fonts that kern it at Regular,
  and looser than all of them from Bold. Nimbus Sans, which kerns `Yä`
  less than half as much as `Ya`, has 221 / 223. No pair of its own.
- The pair that touched was `Yö`: 12 at Black and 0 at Display Black
  before D-64, the tightest but for Fixel.
- D-64's floor moves `Yä` by 1 unit, in Display Black only.

### D-64 A floor between a capital and a dotted small letter

2026-12-02, by the chief agent under D-52. A pair made for the plain
vowel pulled the dotted one into the capital: `Yö` 12 units apart at
Black and touching at Display Black, `Yë` and `Уё` touching in both,
`Тё Гё` touching at Display Black, `Tü` 71 and 30, `Vö` 29 at Display
Black. Inter has the same: `Yö` 13 at its heaviest.

- The rule, D-55's: a pair that tucks may not bring a capital closer
  to a dotted small letter than 100 units in the text masters, 80 in
  Display, the round twin counted; it is eased to that, never past 0.
  One value for both families, a pair of the capital's group with the
  letter and with its round twin.
- For the pairs a language sets, 19 per style: `F T` before `ü`; `Y`
  before `ä ö ë i`; `G` before `ä ö ë ė`; `V` before `ö ë`; `W` before
  `ä ö ë`; `У` before `ё і`; `Г Т` before `ё`. `Yë` is set by no
  language known here: it goes with `Yö`.
- Eased, kerning before to after, the Roman: `Yö` -282 to -189 at
  Black, -280 to -129 at Display Black; `Yë Уё` -282 to -171, -280 to
  -106; `Тё Гё` -280 to -265 at Display Thin, -240 to -185 at Display
  Regular, -260 to -124 at Display Black; `Уё` -200 to -195 at Display
  Regular; `Tü` -104 to -69, -230 to -158; `Vö` -180 to -129
  and `Vë` to -106, `Wä Wö Wë` -130 to -99, -129, -106, `Gö Gë Gė`
  -60 to -36, `Yi Уі` -29 to -6, all at Display Black; `Fü` -69 to
  -65 at Black; `Yä` -100 to -99 at Display Black. The Italic within
  35 units of these; there `Gä` too, -30 to -19 at Display Black.
- The round dieresis is larger and binds first in Display: `Тё` at
  Display Regular needs -237 for the square `ё` and -195 for the
  round one at the master, and both get -185, the weights beside it
  counted.
- Left out, under the floor in some master and set by no language:
  `Fÿ Tÿ`, `Xä`, `Kġ Xġ Gċ Gġ`, `Tż`, Greek `Υϋ Γϋ Τϋ`. A pair that
  does not tuck is not pushed apart.
- Not eased: `Ţü`, Inter's own pair (-151 at Black, -230 at Display
  Black), which outranks the group's floor: 46 apart at Black, 30 at
  Display Black, 8 with `ss04` (SW-324).
- Evidence, `Yö` at the heaviest weight: Noto Sans 145, Roboto 115,
  Golos Text 82, Geist 73, Source Sans 3 37, Fixel 0; ours 12 and 0,
  now 105 and 80. The floor is our own number (D-55).
- At every weight. Kerning runs straight from master to master, a
  distance does not: kept at the masters alone, the floor sagged to
  71 for the round `Тё` near `wght` 200 in Display and to 77 for `Уї`
  (D-55). Every floor of the dot job holds at each 100 of `wght` from
  100 to 900, at the optical sizes of the masters, both styles and
  families: what a weight between two masters lacks goes to both
  (`Тё` 10 units more at Display Thin and Regular, `Уї` 1 to 4).
  `uv run scripts/dot_kerning.py --floors` finds the values anew
  after a dot or a mark has changed.

### D-63 The square quotes get the pairs that tuck

2026-12-02, by the chief agent under D-52. Inter kerned its default
quotes, the wedges, with 112 pairs (111 in the Italic), and the
square ones of its old `ss08` with 27 of their own (26). Since SW-19
made the square quotes the default, default text had lost `.”` and
`,’` (-116 at Regular), `A“` (-267), `L“` (-174), `‘J` (-302), `’.`
(-203).

- The square quotes get each pair that tucks the default ones and
  that they lack: 75 pairs of groups and glyphs in the Roman, 78 in
  the Italic. A pair they have keeps Inter's value for them, 15 (14):
  `A’` -220, `’s` -170. So does a glyph whose group they kern, 4:
  `’я`.
- By the side bearings: the value less what the square quote's side
  bearing is smaller by than the round one's, so the white is the one
  Inter drew, and never past 0. At Regular +22: `.”` -94, `A“` -245,
  `‘J` -280; Black -18, Thin +52 and +82 by the side.
- Eased to Inter's own level. Its pairs for the wedges are one value
  at every weight (`o“` -128, `r“` -81 from Thin to Black) and run a
  letter into the heavy end of a square or round quote from Bold:
  `r“` touches at Display Black in Inter's round set. Its pairs for
  the square quotes are drawn master by master and leave 223 units at
  Regular, 162 at Black, 164 at Display Regular, 104 at Display Black
  (`A’ ’A ‘A o’ ’o ‘o ’s`, the least). No new pair leaves less than
  its family's own pairs do, for the letters of Latin to Extended-A,
  Greek with tonos and the Cyrillic of the Slavic languages. So a
  small letter before a closing `“` stays unkerned as it was (`o“ e“
  r“ t“`: 9 pairs eased to nothing, 6 in the Italic; `u“` keeps -28
  at Regular, `a“ n“` -39), and what has
  room tucks: after `. , …`, `A L` before `“`, a quote before `J`,
  `/`, `4`, `.`, `,`. From 56 of the 75 pairs at Display Black to all
  of them at Regular.
- Not taken: the 8 pairs that push apart in some master (`r’ u’ ’t
  ’v` +29 to +32, `ď“` +69, `α’ γ’ ΐ’` +69 from Black): the square
  quotes stand clear without them, `r’` 184 at Regular. And `’ΐ`
  -128, which ran the quote into the dieresis (SW-41).
- Evidence, kerning of `.’` at Regular: Source Sans 3 -236, Roboto
  -174, PT Sans -170, IBM Plex Sans -149, Inter -116, Nimbus Sans
  -114; ours -94. `A“`: PT Sans -189, Golos Text -170, Source Sans 3
  -152, IBM Plex Sans -139, Roboto -123; ours -245, from Inter's
  -267. A small `r` before `“`: 0 in PT Sans, +16 in Roboto, +75 in
  Source Sans 3.
- The level is the masters'. Between two of them a pair comes up to
  46 units under what Inter's own pairs leave there (`θ“` at `wght`
  800 in Display, 107 for 153); none under 100.
- Rare letters the level is not kept for: SW-320.

### D-62 One kerning for the square and the round family

2026-12-02, by the chief agent under D-52; the maintainer: "It should
be unified". At Regular 8,426 glyph pairs kerned otherwise with
`ss04` (5,585 in the Italic; `ufoLib2`, every glyph with a round twin
beside every glyph, both orders): 5,091 through the quotes, which had
groups of their own, 2,430 through the right side of `ä ạ ȧ ǟ ậ ặ`
(`ltail` against `u`, Roman only), the rest through pairs of single
glyphs. Now none, in any master.

- A round glyph is in the kerning groups of its square twin: 12
  glyphs moved, the 6 quotes and the 6 `a`. The groups of the round
  left quotes are gone; those of the right ones keep the triple prime,
  as Inter set it, under its own name.
- A pair that names a glyph names its twin too, with the square
  family's value. A pair the round glyph had alone goes, 37 per
  master: `F… T… P… Y… v…`, `F. P.`, the middle dot beside `T V X Y
  K L W Z`, `ḯ`, `ŀ` before `Đ`. Default text does not change.
- Why the square family's: every well-made font measured kerns `T…`
  exactly as `T.` (Roboto -223, Source Sans 3 -241, PT Sans -217,
  Geist -210, IBM Plex Sans -171, Fixel -149, Noto Sans -125). Only
  Inter's default set them apart, -174 for -69, a value kept from
  Thin to Black; its square forms kern the ellipsis as the full stop.
- The round quotes lose with it the pairs that kept Inter's wedges
  off a letter (`r’` +32, `ΐ’` +69): they stand as the square ones do,
  which never had them. What that needs: D-67 for a mark, SW-323 for
  an arm.
- Seen on the way: Inter's `T.` -69 is the weakest of them all
  (SW-321).
- A test holds it (`tests/test_families.py`).

### D-61 A round glyph takes its square twin's advance

2026-12-02, by the chief agent under D-52. 44 of the 362 round glyphs
had another advance than their twin in some master: the quotes 612
for 510 at Regular, `!` 589 for 554. A line reflowed when `ss04` was
switched, and one kerning cannot serve two widths.

- Every round glyph has the advance of its square twin, in every
  master, and a test demands it. No open font has two families; Inter
  itself kept the advance of `. , : ; ?` in its old `ss07`.
- The ink stays as far from the middle of the advance as it was: both
  side bearings change by the same. The round quotes: 160 to 109 at
  Regular, 224 to 157 at Thin, 120 to 123 at Black; Display 100 to 46
  and 64 to 33 at Black. `!` 160 to 142 at Regular.
- A double quote is two single ones the square pair's step apart, not
  its old ink centred: centred, the round `”` would be 4 units wider
  than its advance at Display Black. So it keeps the side bearings of
  the single quote, as in both families before; the step 435 to 460
  at Regular, 545 to 474 at Display Black. `‼ ⁈ ⁉` are two marks side
  by side the same way.
- A letter keeps its left side: the straight `ŀ` of `cv01` gains its
  30 units on the right, Display Black only. An advance within 2
  units of the square one is Inter's rounding, mostly the Italic's:
  the ink stays where it is.
- The cost: the round quotes are 58 units wider than the square ones
  at Regular and stand in the same advance, closer to their
  neighbours by 51 units a side, 30 at Display Black. Read at 14 px
  and large, both styles: the round family sets a little tighter
  around quotes and reads as the square one does. What it brought
  too close to a mark: D-67; to an arm: SW-323.

### D-44 Kerning of the square and round families (SW-19)

Needed before: SW-270. SW-19 took the first option of each; each is
stated in `promoted-spacing.toml` and checked value by value by
`swinter diff`. Sizes: HarfBuzz, the Roman variable font against
`master` with `ss07`, `ss08` on.

1. The square forms keep their default's kerning exceptions where
   Inter's `.ss07` forms had none: `ë ö ü ÿ ẅ Ḷ Ḹ ḹ Ṫ Ṭ Ṿ Ẏ Ỵ ẓ ʝ`,
   the Roman `!`, the Italic serif `Ї`; `ä` its pairs with `T V Y`
   (D-38 call 2). 127 of 853,776 pairs tested differ from `master`
   with the switches on (letters, figures and punctuation of Latin,
   Cyrillic, Greek), all of them `ä ë ö ü ÿ` after `T`-, `V`- and
   `Y`-like letters (HarfBuzz, default instance; 126 in the Italic;
   108 to 130 in each static font, some also `…! ,! .!`): `Tä` -81
   where the switch set -150,
   `Të` -104 for -160, as `master` sets them by default. Option: the
   switch's kerning.
2. The square numerator and denominator commas keep their groups
   (`public.kern1/2.period.numr`, `.dnom`); Inter's were in none.
   Option: no kerning, as the switch.
3. `cpsp` reaches the 80 square capitals (`Ä Ė Ḃ Ẏ Ё …`): +32 units
   of advance, 16 on each side, as it gave the round ones; Inter's
   `.ss07` capitals were not in `@Uppercase`. Option: none, as the
   switch.
4. The round family kerns as old `ss03` did (HarfBuzz: equal to
   `94749118` with `ss03`): `‛ ‟` have no kerning, where Inter's
   wedges had `L‛` -93, `,‛` and `…‛` -279 (Regular); `L’` -120 for
   the wedge's -80 (Display). Option: the wedges' kerning on the round
   forms.
5. A twin drawn by rule (D-43) takes its glyph's groups and pairs, in
   both families. Option: none.

Recommendation: as taken: 1 to 3 keep the kerning of `master`'s
default text; 4 is old `ss03` as Inter set it; SW-270 measures them
with the rest.

2026-12-02, decided by the chief agent under D-52, on the measurement
of the dot job: calls 1, 2, 3 and 5 as taken; call 4 is replaced. The
maintainer's direction was one kerning for both families: the round
family has the advances, the groups and the pairs of the square one
(D-61, D-62), and the square quotes got the pairs that tuck (D-63).
Call 1's `Tä` -81 for `Ta` -150 is what well-made fonts do (D-38).

### D-39 Calls of taste in SW-251

Needed before: SW-113 renames `cv11`. SW-251 took the first option
of each. Inter's `cv11` (`94749118`) set `a.1`, 33 composites and `ᵃ ₐ`
as it drew and kerned them; #32 keeps all of that (HarfBuzz, 18
instances, every letter it covered alone, with every mark, and both
ways with every encoded partner that SW-18 left as it was, with and
without `ss07`: equal but for the accented spurred G, D-38 call 3).
The calls are where Inter's switch did not reach. Sizes: kerning
with every encoded partner, both orders, per Roman master, from the
sources (`ufoLib2`, `lookupKerningValue`); "looser" counts pairs
#32 sets wider than the option.

1. `ӑ` turns into `abrevecyrillic.1`, `а` into `acyrillic.1`; both
   kern as their Latin twins `ă.1` and `a.1` (`public.kern1.u`,
   `public.kern2.o`). Inter's switch gave `а` `a.1` itself, so `а`
   kerns as Inter set it. For `ӑ` Inter's switch did nothing: it
   stayed double-storey, so either option is new there. Option: the
   groups Inter stored for the two glyphs it never reached,
   `public.kern1.a` and `public.kern2.a` (today the right side of
   `n m h`, the left of the tailed `a`): per glyph 595 to 692 pairs
   per master, -150 to +160 units, 121 to 233 looser; for both
   glyphs 1,190 to 1,384 pairs, 242 to 466 looser.
2. `ɐ` turns into `aturn.1` (`a.1` turned) and keeps the groups
   Inter stored for it: `public.kern1.e`, `public.kern2.m`. Option:
   the default `ɐ`'s since SW-18, `kern1.e` and `kern2.t` (D-38
   call 8): 348 to 531 pairs, -170 to +130, 112 to 232 looser.
3. `ӓ` and `ą̊`, which have no twin at Inter, are built as their
   defaults are, on the single-storey parts: `ӓ.1` is `ä.1`, as `ӓ`
   is `ä`; `ą̊.1` is `å.1` with the ogonek of `ą.1` at its offset,
   with `ą.1`'s advance and anchors, as `ą̊` has `ą`'s. They kern as
   `ä.1` and `ą.1`. Option: none drawn; no other construction was
   tried.

Seen, not a call of SW-251: under `cv11`, `Ĝ Ğ Ġ Ģ Ǥ Ǧ Ǵ Ḡ Ɠ` kern
with every single-storey `a` as `G` does, -20 to -80 units against
Inter's `cv10` with `cv11`, which gave them no kerning (D-38 call 3).

Recommendation: as taken. 1 and 3 give one `a` one spacing in both
scripts; 2 is Inter's data for a glyph whose sides fit its groups
(a stem on the left as `m`, a bowl on the right).

2026-12-02, decided by the chief agent under D-52: as taken. Nothing
in it carries a dot, and the dot job's measurement found no reference
font that sets these pairs otherwise.

### D-38 Calls of taste in SW-18

Needed before: SW-210's redo of the new letters' kerning and refits.
#31 took the first option of each; only call 1 is "as Inter drew it".
Sizes, one method for all: HarfBuzz on #31's variable fonts, at the
6 masters per style; each pair of the glyph with every encoded
letter, figure, punctuation mark and symbol that #31 does not change
(private use left out), the sum of both advances, against `master`
with only that call's switch on; "looser" counts pairs #31 sets wider.

1. `ӏ` (U+04CF), `ⅼ` (U+217C), `ȴ`, `ɭ` keep the straight `l`
   (`l.1`). The switch left them straight too; nothing changes.
   Option: the tailed one. Palochka is no `l`, `ⅼ` is a numeral
   beside `Ⅰ ⅰ`, `ȴ ɭ` end in their own curl and hook.
2. `ä ã ā`, left side: the old default's own pairs, not the switch's
   (Inter's tailed forms lack six pairs with `T V Y`; without them
   `Yä` overlaps by 59 units, Display Black). Against `cv16` on: 106
   to 132 pairs per Roman master differ, -31 to +180 units, 98 to 132
   of them looser. Option: the switch's kerning.
3. The accented spurred G (`Ĝ Ğ Ġ Ģ Ǥ Ǧ Ǵ Ḡ Ɠ`) kern as `G`; the switch
   gave them no kerning at all. Against `cv10` on: 3,834 to 4,986
   pairs per master, -140 to +93, 63 looser. `ŀ`: the left side as the
   tailed `l`, the right side as `master`'s `ŀ` (its dot:
   `public.kern1.H` and +69 against `Đ Ɨ`), where the switch gave the
   right side none. Against `cv05` on: 59 to 96 pairs, +10 to +200,
   all looser: the tailed `ŀ`'s right side bearing is larger
   (Regular 68, `master` 0). Option: no kerning, as the switch; or
   `ŀ` on the tailed `l`'s row (Display Black `ŀч` ink gap 34, the
   review's measure).
4. `Ⓖ` and `🄶` (`G.squared`): the spurred G at the old G's offset,
   centred like it. On `master` neither changed with `cv10`: `ss06`
   gives `G.squared` before `cv10` runs, so Inter's `G.1.squared`
   (its G 7 to 43 units left of centre) was reachable by no text;
   #31 deletes it. Option: draw them from `G.1.squared` anyway.
5. Glyphs built on a new letter with no switch of their own, refitted
   by rule: each part sits at the previous part's offset plus its
   advance, with the gaps of `master` (fractions, `℀ ℁`, `ǉ`; checked
   against `master` once, in #31); `₲` and `ӓ` take their letter's
   advance, `ą̊` the ogonek of the new `ą`, `⎀` keeps its `a`
   centred, `Ⓖ 🄶` as call 4. Every part, advance and anchor of these
   18 / 14 glyphs is pinned in `tests/refits/`, the fractions' rule
   tested besides. The switch never set them. Size of the refit, the
   option "Inter's offsets": fractions -1 to -22 units per figure
   (`⅒` twice), `℀ ℁` +2 to +32, `ǉ` +29 to +85.
6. `ӓ ą̊ ₲` kern as `ӑ`, `ą` and `G`, the promoted glyphs next to
   them; they had no switch. Option: the old letter's row (`ӓТ` -140
   where `аТ` is 0, Regular).
7. `cpsp` gives `G` and its 9 accented forms +32 (every master), as
   it gave `master`'s `G`; Inter's switch skipped `G.1`. Option: none.
8. The rest keeps Inter's groups of the alternates, as the switch
   set them: accented tailed `a` in `public.kern1.u` (`ấ ẩ` in `H`,
   Cyrillic and `.ss07` forms in `ltail`), `ɐ` in `kern1.e` and
   `kern2.t` (`master`'s `ɐ`: `kern2.m`), accented tailed `l` in
   `public.kern1.H`, `ƚ ł ɫ ɬ` in `t`. Option: each with its letter.

Recommendation: as taken. 2, 3, 6 and 8 come back in SW-210, with
measured kerning, together with SW-22's tail; 5 there with a look at
each refit.

2026-12-02, decided by the chief agent under D-52, on the measurement
of the dot job (HarfBuzz, kerning at a capital height of 1490,
Regular): as taken.

- Call 2, `Tä` looser than `Ta`: Golos Text -128 for -192, PT Sans
  -164 for -224 (Bold -92 for -224), Nimbus Sans -82 for -202; ours
  -81 for -150. Roboto, Noto Sans and IBM Plex Sans kern both alike,
  and `Tä` then touches in Roboto at its heaviest (58 apart at Bold)
  and stands 75 apart in IBM Plex Sans at Bold; ours 199 at Black.
- Call 3, the accented `G` as `G`: `Ğa` is set as `Ga` in Roboto, IBM
  Plex Sans, Noto Sans, Source Sans 3, PT Sans, Fixel, Golos Text and
  Geist. Nimbus Sans kerns no accented letter. `ŀ`: as taken.
- `Yä`: D-65. The kerning of the tailed `a` (`aT` 0 for `nT` -140)
  waits for SW-22's redraw of the tail (SW-210).

### D-60 What left the dot job: SW-275 and SW-250

2026-12-02, by the chief agent under D-52. SW-250 came back into it
with D-92 (2026-12-11).

- SW-275 (the stress mark on `ї`) is no dot problem: the combining
  acute attaches to no Cyrillic letter, it stands 168 units behind
  `ї е ё` alike (HarfBuzz: offset 0, 0). It is SW-33's, `mark` for
  `cyrl`; closed into it.
- SW-250 (straight terminals for the round commas and quotes) is a
  redraw of drawings, not a fix of the dot system: Stage 4.

### D-59 What the dot job leaves as Inter has it

2026-12-02, by the chief agent under D-52. Measured, found within
what well-made fonts do, not changed. Its first two points, the dot's
size and height, are reversed by D-68 (2026-12-02), on the
maintainer's rules for the dots. Dot of `i`, width x height in
stems, Thin / Regular / Black:

| Font           | Thin        | Regular     | Black       |
| -------------- | ----------- | ----------- | ----------- |
| Swinter        | 1.39 x 2.50 | 1.09 x 1.09 | 1.00 x 0.82 |
| Swinter Display | 1.17 x 1.59 | 1.07 x 1.13 | 1.00 x 0.84 |
| Geist          | 1.13 x 2.33 | 1.05 x 1.17 | 1.03 x 0.70 |
| Hanken Grotesk | 1.35 x 4.70 | 1.19 x 1.37 | 1.03 x 0.91 |

- Dot size per weight. The Thin dot is stretched already: 64 x 115
  on a 46 stem.
- Dot height (SW-23, closed): the top against the capital height is
  -56 / 0 / +96 in text, -128 / 0 / 0 in Display. Regular sits on it
  since SW-19, as in Nimbus Sans and Hanken Grotesk. Text Black
  stays 96 above, on purpose: on the capital height its dot would be
  402 x 276 and the gap to the stem 96 for 138; the text masters are
  the small sizes, where the gap counts more.
- The full stop (1.96 / 1.30 / 1.01 stems; Geist 1.97 / 1.35 /
  1.01), the colon, the gap of `ä ö ü` (1.14 dots at Regular), the
  side bearings of `. , : ;`, equal in both families already.
- "One skeleton, two shapes" holds for advances and kerning groups
  (SW-296, step 3), not for the dots: the round dot is larger and
  higher on purpose (Regular 251 x 238 at 1301 to 1539 for 196 x 196
  at 1294 to 1490), `top` follows it in 119 of 329 twins, and moving
  them buys nothing a reader sees.

### D-58 Black: `ỵ Ͽ Ͼ ʘ` eased, the round tabular colon raised

2026-12-02, by the chief agent under D-52 (SW-277, SW-293). In the
four Black masters only:

- `ỵ`: the dot moves 70 to 78 units right, off the tail: 80 between
  them, where there were 12 to 15 (the round one 50 to 72). Moving it
  down instead would take 125 to 155, off the line of the other dots
  below. At their heaviest: Source Sans 3 144, Noto Sans 117, Roboto
  74, IBM Plex Sans 66.
- `Ͼ Ͽ ʘ`: the inner dot scaled about its centre to stand 80 from the
  letter, 0.86 to 0.97; there were 22 to 73 (Noto Sans: 209, 161,
  88). `Ͽ` is `Ͼ` mirrored: its dot sat 16 to 46 units off the
  mirrored place, which is why it was the tightest (26); it goes
  there first, then both take one scale. The measurement had scaled
  each by itself, `Ͽ` to 0.75.
- `colon.case.tf.round` rises as `colon.case.round`: 16 / 29 / 39
  more at Thin / Regular / Black, 4 to 8 in Display.

### D-57 A capital `¿`

2026-12-02, by the chief agent under D-52 (SW-278; the maintainer
said fix). `case` raised `¡` and left `¿`: `¿QUÉ?` hung 392 units
below `¡HOLA!`, as in Inter. No open reference raises either.

- `questiondown.case` is `¿` raised until its dot's top is on the
  capital height: 372 units in the Roman text masters, 434 in
  Display, 364 to 396 in the Italic; the bowl overshoots the baseline
  by the 16 to 24 the bowl of `?` overshoots the capitals: `¿` is `?`
  turned in the capital band. The measurement had put the lowest
  point on the baseline, which lifts the flat dot above the capitals.
- `¡` in capitals (D-56) follows the same rule and spans 0 to 1490.
- The round twin rises by as much. Both are in no kerning group:
  `¿`'s pairs tuck a capital over a low dot (SW-301).

### D-56 Square forms for the dots D-40 left round

2026-12-02, by the chief agent under D-52, on the maintainer's word
on D-40 (SW-271). The 31 glyphs get square forms; today's drawings
are their `ss04` twins, point for point.

- Evidence: a family is square or round in all of `i . ÷ ¡`: Hanken
  Grotesk and Nimbus Sans square, Roboto, Noto Sans and PT Sans
  round. Geist leaves `÷` round in a square family: the slip we had.
- 20 are drawn: each round dot becomes a rectangle on the same
  centre, its size the round dot's times what the square part it
  stands for is to its round one in that master (a full stop for `÷
  ⁒ ※ ⚠ ͼ ͽ`, a tittle for the marks and `ⁱ ʲ`, a dieresis for
  `ΐ`): `÷` 265 x 264 to 230 x 227 in Regular. In the Italic it leans
  by the italic angle, as the square full stop does. 10 are built on
  those and follow.
- A rectangle keeps the room its round dot had from the rest of the
  glyph, up to 40 units: its corners reach further than a circle. So
  6 are smaller than the rule in the Black masters: `※` 0.73 to 0.75
  of it, `᷀ ᷁` 0.78 to 0.86, the candrabindu and `ͼ ͽ` 0.86 to 0.93.
- `ͼ ͽ` in the Black masters: one size for both, and the dot of `ͽ`
  at the mirror of the place `ͼ`'s has (up to 21 units off its own),
  as D-58 has it for `Ͼ Ͽ`. Each by itself, they had come out 239 x
  224 and 208 x 195.
- `¡` in capitals is not drawn: it is the square `¡` of D-41, raised
  (D-57); its advance follows, 589 to 554 in Regular.
- `top` follows the dot where it sat on it: `ⁱ ʲ ᵢ`, 14 units lower
  in Regular.

### D-55 A floor between a capital and the narrow dots

2026-12-02, by the chief agent under D-52. `ї ϊ` kern as `і ι`
(D-53), and a pair made for the plain letter may pull a capital's arm
into the dots: `Уї` -58, 4 units apart in Display.

- The rule: a capital may not come closer to the dots than 100 units
  in the text masters, 80 in Display, the round twin counted too;
  where it would, the pair is eased to that, as an exception of the
  capital's group with the letter and with its round twin, one value
  for both.
- Applied where an arm reaches over the dots, for the whole group:
  `Y Υ У` with `ї ϊ`, `E Ε` with `ϊ`. The Roman, since #39: `Уї` -57
  / -13 / +3 at Thin / Regular / Black, -34 / +15 / +40 in Display;
  `Υϊ` 0 / +22 / +73, Display 0 / +46 / +92; `Εϊ` +35 at Black, +32
  at Display Black. The Italic within 6 units of these, but `Εϊ`: +18
  at Black, +2 at Display Regular, +38 at Display Black.
- #38 kept it at the masters, and `Уї` sagged to 77 between them;
  #39 keeps it at every weight, 1 to 4 units more (D-64).
- A stem beside the dots needs none: `Її` 109 at Black.
- The floor is our own number: no reference states one. It sits
  above what Roboto (79) and IBM Plex Sans (48) leave between `Y` and
  `ä` at their heaviest. SW-296's step 3 takes it to `Yö Yë Тё`.

### D-54 `ϊ Ϊ` take the narrow dieresis, Latin `ï Ï` keep Inter's

2026-12-02, by the chief agent under D-52; first decided as "narrow
on Latin too", changed the same day on the review of #38.

- Greek `ϊ Ϊ` and the serif `Ї` of `cv02` carry the narrow dieresis
  of D-53; no advance changes. The quote ran 132 units into `ϊ`
  (SW-41); every `προϊόν` moves a little.
- Latin `ï Ï`, the serif `Ï` and their round twins keep the wide
  dieresis, their composition and their kerning groups: nothing of
  them is in the diff against `v0.2`.
- Evidence: PT Sans, Noto Sans, IBM Plex Sans and Source Sans 3 keep
  the wide mark on Latin `ï` (gap 200, 196, 188, 212 at Regular) and
  each gives `ї` a narrow one of its own. Geist narrows both.
- The Latin letter works as Inter drew it: its measured faults are a
  bracket after `ï` at Black and pairs no language sets (SW-302). At
  12 to 14 px a narrow dieresis fuses into a bar in every `naïve`.
  The maintainer's bar: keep Inter where it is fine.

### D-53 `ї Ї`: a narrow dieresis and their own width, no kerning

Its numbers are D-83's now, its 1.15 and "no kerning" D-84's
(2026-12-11).

2026-12-02, by the chief agent under D-52 (SW-20, SW-55). The
maintainer's guess had been closer dots plus kerning; his words on
the gap: "narrow distance between dots just a bit (not too much, as
some fonts)". `ї` carried the dieresis of `ä`, 616 wide on an advance
of 496: the apostrophe of `зʼїзд` 79 units off at Regular and
touching in Display, `ЇЇ` touching from Regular, `її` held apart by a
pair of +340.

- Evidence, weighed (D-51; `notes/reference-fonts.md`, "The dieresis
  of `ї`"): the fonts that solve it change the letter. PT Sans gives
  `ї` its own advance and keeps the dieresis inside it; Noto Sans and
  Geist a narrow dieresis inside `і`'s. The ones that kern `її`
  (Golos Text, PT Root UI) leave the apostrophe touching at Bold.
- A part of its own, `dieresiscomb.narrow`, with a round twin; no
  font holds it by itself. Its dots keep the height of the dieresis;
  dot width / gap, in units (the dieresis of `ä`):

  | Master       | Dot       | Gap       | `ї` (`і`) | `Ї` (`І`) |
  | ------------ | --------- | --------- | --------- | --------- |
  | Thin         | 64 (64)   | 140 (340) | 442 (442) | 510 (510) |
  | Regular      | 168 (196) | 106 (224) | 564 (496) | 564 (550) |
  | Black        | 276 (322) | 90 (140)  | 746 (606) | 746 (596) |
  | DisplayThin  | 54 (54)   | 100 (318) | 328 (314) | 382 (382) |
  | Display      | 156 (182) | 80 (202)  | 484 (422) | 484 (476) |
  | DisplayBlack | 264 (360) | 68 (106)  | 676 (572) | 676 (576) |

  The Italic the same, leaning; its advances 1 more where `і`'s are.
- The gap: about half the wide one. A first round had 90 at Regular,
  0.4 of it: at 14 px that is 0.62 px and the two dots read as a bar.
  106 is 0.72 px, in the range of the fonts made for Ukrainian: Fixel,
  which the maintainer calls great, has 119, Geist 84, Noto Sans 63,
  PT Sans 62. Paid for with a dot 6/7 of the dieresis' (0.86 of the
  tittle at Regular) and with advance. The Thin masters stand 2 dots
  apart as measured and keep that.
- The advance: the dieresis plus 1.15 gaps, never under `і`'s, so in
  `її` and `ЇЇ` the dots stand 1.15 times as far apart across the two
  letters as inside one and each pair stays with its stem (PT Sans
  2.0 at Regular and 1.64 at Bold, Noto Sans 1.5). The measurement's
  mock-up had 1.0, a row of four even dots. `ї` is 68 units wider
  than `і` at Regular and 140 at Black, `Ї` 14 and 150.
- The round twin, in the same advance: dots 94 / 180 / 284 wide,
  Display 80 / 162 / 268, gaps 80 / 90 / 78 and 48 / 68 / 60. Closer
  than the square ones, since a round pair shows more white; the
  pair at most 8 units wider than the square one.
- `ї Ї ϊ Ϊ` leave the kerning groups of the wide dieresis for those
  of `і І ι Ι`: no pair holds `її` apart (`її` +340, `ії` +130).
  What that needs: D-55.
- `ї` is `ı` and the mark, `Ї` is `I` and the mark: they no longer
  follow `ï Ï`, which keep the wide dieresis (D-54).

### D-52 In the dot job the chief agent decides, the maintainer reviews

2026-12-02, his words: "you decide the best from your research. i just
review".

- In the dot job (SW-296), its measurement, its dot geometry and its
  kerning, the chief agent picks the answers from the research and has
  them built: no menu of options for the maintainer on the way.
- He reviews the PRs: each states the choice made and its reason, a
  line each, with the comparison.
- The rule stands: nothing visual merges without his approval of its
  list (D-18).
- 2026-12-02, asked how the dot job's PRs land: "Land, I judge at the
  end". So in the dot job, and only there, a PR lands after an
  independent review; he judges all of it from the final brief, and
  what he rejects is reverted or fixed after.

### D-51 Reference fonts are weighed by how well they are made

2026-12-02, his words: "some fonts just poorly made, weight font
quality/budget when make descisions".

- A reference font is evidence only as far as it is well made; fonts
  are not counted as equal votes. A report names the fonts and says
  how much each counts, never "7 of 11 fonts do X".
- A font earns its weight by what a measurement finds in it: kerning
  coverage, rules that hold across weights, a hard case (`зʼї`)
  handled on purpose, not by accident. Not by its name, and not by its
  origin.
- For Cyrillic, Fixel and the PT family (PT Sans, PT Root) are
  benchmarks. A well-made Russian Cyrillic font counts for Ukrainian
  where it has `ґ є і ї` and `ʼ`.
- Briefs for measuring agents say so.

### D-49 The names of the switches (SW-113)

2026-12-02: as taken, his words: "D-45 D-46 D-47 D-49 The glyph palette
list and the labels - good".

What a font menu shows for each switch (`cvParameters`, `featureNames`).
SW-113 keeps Inter's labels as they were under the old tags: "Lower-case
L without tail" (`cv01`), "Upper-case i with serif" (`cv02`), "Alternate
sharp s" (`cv03`), "Simplified tabular one" (`cv04`), "Single-story a"
(`cv05`, Roman), "Circled characters" (`ss01`), "Squared characters"
(`ss02`), "Round punctuation" (`ss04`); `ss03` is new: "Arrows". The
text moved to other name ids (275 to 283, by tag); no other text in
`name` or `STAT` changed (all 38 fonts, by text; the variable fonts'
`STAT` labels moved up one id). Option: labels of our own, in one voice
("Straight l", "Serif I", "Single-storey a", ...).

The reason: Inter's labels serve until the first release; new labels
are one line each in the style's feature file.

### D-47 What `aalt` does beside a mark, and `¡` (SW-272)

2026-12-02: as taken, with D-45, D-46, D-49.

`aalt` stays first in the lookup order, as in the base and in Inter: a
palette applies it to a glyph alone, and in running text it acts before
`ccmp`. So `і` with `aalt` before a combining mark sets the round `і`
and the mark, where `master` composed the dotless form with it
(`igrave`); Inter's `aalt` does the same to `j`. One consequence of
D-46: `і̀` with `aalt=2` and above gives `igrave` now, as `ccmp`
composes it past the end of `і`'s list; the base gave the round `і` and
the grave there. `¡` offers what its features give, as in the base:
`¡.case` (`case`) at 1, `¡.round` (`ss04`) at 2, nothing at 3; `master`
gave `¡.case` at every number (SW-272). Options: `aalt` after `ccmp`
(every text with a mark after an alternate changes); `¡` without its
round twin.

The reason: the lists say what the features give, the lookup order
is Inter's.

### D-46 Each glyph its own list (SW-190)

2026-12-02: as taken, with D-45, D-47, D-49.

A new choice, SW-190's question "what `ş ţ Ş` offer", HarfBuzz on the
variable fonts:

- Base: `ş` gave `ș` at every number (its `locl` form, packed as a
  single substitution); the build before #28 gave `ș.ss03` at 1. Past
  the end of their lists 360 of the 423 characters with a list (each
  style) gave their last or only alternate again (`A` with `aalt=2`
  gave `ª`). Within the lists every encoded character gave the listed
  glyph.
- Head: each glyph offers what the features `aalt` names give it,
  never an alternate of an alternate, and nothing past the end. `ş ţ
  Ş` offer only their `locl` form, at 1; at 2, nothing.
- Subscript and superscript forms come before the design alternates:
  `a` offers `a.subs`, `a.sups`, `ª`, then the single-storey `a`.
- Size: those 360 characters per style, at the number past their list
  (`aalt` only; default text unchanged).

Option: list the alternates of a glyph's alternates too (`ş`: `ș`,
then the round `ș`).

The reason: what the font says a glyph offers is the glyph's own
list.

### D-45 What `aalt` lists, in which order (SW-113)

2026-12-02: as taken, with D-46, D-47, D-49.

A new choice: SW-113's sketch named the switches first.

- Base: `aalt` named `locl sinf numr dnom case subs sups tnum ordn
  ss03` (the round family), no `cvNN`, `zero`, circled or squared.
- Head: the base's features in its order (`ss03` as `ss04`), then the
  switches it left out: `zero cv01 cv02 cv03 cv04 cv05 ss01 ss02`.
  Every list of the base is the start of the new one, so a number that
  named an alternate still names it. `ss03` gives ligatures only, so
  `aalt` names it not. Kept from the base: what `ordn` offers through
  its context, `A` `ª`, `O` `º`.
- Size: in the Roman 51 lists grow and 123 glyphs get a first one
  (Italic 42 and 86); new entries: `ss01` 66, `ss02` 66, `cv05` 46,
  `cv02` 37, `cv01` 17, `zero` 8, `cv03` 1, `cv04` 1.
- So `1` does not offer the footless tabular `1` (only `one.tf` does).

Option: the sketch's order, switches first (`cv01`-`cv05`,
`ss01`-`ss04`, `zero case tnum sinf numr dnom sups subs ordn locl`):
the first alternate of 64 glyphs changes against head (Italic 54).

The reason: no number changes its glyph.

### D-43 How SW-19 drew and set what Inter's switches did not

2026-12-02: as taken, his words: "D-41 D-42 D-43 - good".

Inter's `ss07` and `ss08` square 220 glyphs per style by rule and leave
the ones built on them (`‼ ĳ Ț Ё`) round; old `ss03` missed `Ḑ ḑ Ț`, the
koronis, Greek `;` and the tabular `, ;`. SW-19 drew 63 square forms in
the Roman, 61 in the Italic, and 7 round ones per style, by rule, from
existing drawings only (`scripts/complete_twins.py`); every part,
advance and anchor is pinned in `tests/refits/`. The rule, checked on
Inter's own twins (`complete_twins.py --check`): it gives the offset of
every mark of 1,946 of 1,946, and every part of 1,293 of 1,500 composite
twins (Roman, all masters); the others differ by 1 to 5 units, Inter's
hand corrections, or are spacing punctuation. One call per kind:

1. A mark sits where Glyphs' automatic alignment puts it: its base's
   anchor less its own `_anchor`; a stacked mark follows. Square marks
   sit lower (`dotaccentcomb` top 1539, square 1490, Regular).
2. A new choice. Inter's `ss07` has no rule for `‼ ⁇ ⁈ ⁉ ǃ`: they
   stay round with it on. SW-19 squares them, the parts side by side
   moving by the change of the advances before them, the advance
   taking the sum: `‼` 0 to -70 units across the 12 masters, `⁈ ⁉ ǃ`
   0 to -35, `⁇` 0 to -2 (the square `!` is up to 35 narrower).
3. A new choice. A part inside the first one keeps its ink centred:
   the circled and squared `!` move 0 to 18 units right, `?` 0 to 1,
   their frames unchanged (D-42); `Ŀ` keeps its dot's centre, not an
   anchor (no anchor holds it). Inter's `ss07` left all of them round.
4. `Ǡ ǡ Ȱ ȱ` move their dot and macron as Inter's square `ǟ`
   (`dieresismacroncomb.lc`) moved its dieresis and macron, scale
   included: in Black the square dieresis is squashed to 0.8 and
   raised, so is the dot. In every master the dot sits at `ǟ`'s
   dots, 110 to 208 units below the macron.
5. The square U+0323 (combining dot below) stays a mark: zero
   advance, attached under its base, as the round one is in
   `master`'s default text. Inter's `dotbelow.ss07` has no `GDEF`
   class: with `ss07` on, `master` sets U+0323 as a 496-unit spacing
   dot after the letter (Regular), in 579 of 52,140 letter + mark
   pairs (HarfBuzz, each of the 38 fonts); the precomposed `ạ ḍ ṣ`
   are composites and do not change. `swinter diff` keeps them open:
   in the Roman variable font 1,396 `GPOS` records (the bases that
   carry it, and the marks stacked over it), 1,224 mark and 5
   shaping records, 3 `GDEF`.

Option for 1 to 4: none drawn, the glyph stays round in the square
family (as Inter's switches have it); or drawn by hand. For 5:
Inter's spacing dot.

### D-42 Circled and squared `! ?` square by default

2026-12-02: as taken, with D-41 and D-43.

A new choice. Inter's `ss07` has no rule for the circled and squared `!
?` (`ss05`, `ss06`): they stay round with it on. SW-19 squares them by
default, 4 new round twins per style (`exclam.circled exclam.squared
question.circled question.squared`). The square `!` is up to 35 units
narrower: it moves 0 to 18 units right to keep its ink centred in the
frame, `?` 0 to 1 (D-43 call 3); frames, advances and baseline
unchanged. Option: round in both families, as Inter's switch has them.

The reason: no mixed families (D-15).

### D-41 `¡` is `!` turned

2026-12-02: as taken, with D-42 and D-43.

A new choice. Inter drew `¡` as contours, and its `ss07` has no rule for
it: it stays round with the switch on. SW-19 builds the square `¡` from
components, the square `!` turned, as `¿` is `?` turned, placed as
today's `¡` fits the round `!` turned (`complete_twins.py --turned
exclamdown=exclam`); today's drawing is the round twin. Today's `¡` is
not exactly `!` turned everywhere (3 of 12 masters), so the square one
differs beyond its dot. Its advance changes as the square `!`'s does:
589 to 554 Regular, 462 to 428 Display (`!` 450 to 416), 0 to -35 across
the masters; in the Display ExtraLight static it tips `xAvgCharWidth`
(1176 to 1174: the advances stated give 1175, `¡` the last unit). In the
Display Regular master `¡` sits 12 units off-centre: advance 428 against
`!`'s 416, side bearings 100 and 112, as today's `¡` is 12 wider than
its `!`; the other Roman masters are symmetric (`ufoLib2`). Option: keep
`¡` round in both families (as D-40) until it is drawn.

The reason: the rule SW-19 names, from drawings only.

### D-40 Round dots that have no square form

2026-12-02: not as taken: the characters left round get square
forms, his words: "d40 should be fixed soon". The work: SW-271,
with SW-278's capital `¿` beside the square capital `¡`; both in
the dot job (SW-296).
Done 2026-12-02: #38, D-56 and D-57.

Round dots drawn as contours, with no square form in Inter, found by a
search of every master's outlines (`_round_dots` in
`tests/test_features.py`: near-circular ink contours of dot size; `⚠`'s
dot, a hole, by eye): `÷` (and its `.case`, `.tf`, circled `⨸` and
squared forms), `⁒ ※ ⚠ ͼ ͽ`, the combining `͒ ᷀ ᷁ ͋ ͥ ᷲ ᷳ ᷴ`, the
tittles of `ⁱ ᵢ ʲ ⱼ` and of the numerator `i`, the candrabindu above,
`¡` in capitals (`exclamdown.case`), the dots of `ΐ ΐ`
(`dieresistonos_narrow`) and of `Ṥ` (`acutedotcomb.cn`). Inter's `ss07`
left all of them round. SW-19 leaves them round in both families: no
rule, no twin (`ROUND_IN_BOTH`; the test fails on any other round dot),
and draws nothing: none can be had by rule from an existing drawing. So
default text mixes the families in 22 characters (`÷ ⨸ ⁒ ※ ⚠ ͼ ͽ ͒ ᷀ ᷁ ͋
ͥ ᷲ ᷳ ᷴ ⁱ ᵢ ʲ ⱼ ΐ ΐ Ṥ`) and 8 private-use ones (the forms of `÷`,
capital `¡`, the dots of `ΐ`, the numerator `i`, the candrabindu),
counted in the sources' `cmap`. Two of the private-use forms come with
standard features, not by code point: `case` sets the round capital `¡`
beside square `! ?` (`¡HOLA!`), and `sups`, `subs` and `numr` give `i`
and `j` a round tittle.

How often a reader meets the mix, most often first (the review's
ranking): Greek `ΐ` (U+0390) beside square `ΰ ϊ ϋ`, in everyday
words; `÷` beside square `. : ;`; `¡` under `case`; `i j` under
`sups subs numr`, and `ⁱ ʲ ᵢ ⱼ`; `⚠ ※ ⁒ ⨸`; `Ṥ`, `ͼ ͽ`, the
combining marks.
Option: square forms drawn by hand (SW-271).

The agent's recommendation was the same: draw them (SW-271).

### D-36 The nine glyphs PR #10's list missed

2026-12-01: option 1, approved, his words: "i approve pr10 nine",
after seeing them pixel-identical before and after. #10 (SW-44)
listed "198 glyphs in 21 static fonts"; the exact diff of its two
static builds has 207 in 18 fonts ("21" was a slip). The nine more
are composites of `s.sups` (ˢ), whose stray speck #10 removed in the
bold Italic fonts: `ₛ` (`s.subs`) in Bold Italic, and `⅍` (U+214D)
and `℁` (U+2101) in Bold Italic, ExtraBold Italic, Display Bold
Italic and Display ExtraBold Italic. Each moves as `ˢ` does in that
font, 0.00 to 1.00 unit.

### D-15 Which features stay (was SW-16)

2026-12-01: his "go" on the final list, after two decision pages and
a discussion. The work: Stage 1 in `issues.md`.

The principle, his words: "It's a hard-fork, not a drop-in".
Standard tags keep their standard meaning; our own switches are
renumbered from 01 (`cvNN` changes one letter, `ssNN` many glyphs);
nothing stays compatible with Inter's numbers. His view that guides
later choices: "all calt and symbols alighment looks to me like a
dirty hack": prefer the design, or an explicit option, over an
automatic context rule.

Default: the alternate becomes the glyph, its feature goes.

- Tailed `l` (old `cv05`), spurred `G` (`cv10`), tailed `a`
  (`cv16`'s drawing, Roman only: the Italic `a` is single-storey;
  its redraw is SW-22), alternate `1` (`cv01`), square dots
  (`ss07`), square quotes (`ss08`).

Automatic: `calt` keeps one rule, the colon between figures
(`12:30`). `ccmp` and `locl` as today; `kern`, `mark`, `mkmk` stay.

Options, renumbered:

| Tag    | Switches to                         | Was           |
| ------ | ----------------------------------- | ------------- |
| `cv01` | straight `l`                        | the default   |
| `cv02` | `I` with serifs; plain `I` default  | `cv08`        |
| `cv03` | alternate `ß`                       | `cv07`        |
| `cv04` | tabular `1` without foot            | `cv15`        |
| `ss01` | circled characters                  | `ss05`        |
| `ss02` | squared characters                  | `ss06`        |
| `ss03` | arrows from `->`, `<=>`, ...        | part of `calt`|

Later one more `cvNN`: Inter's own `R`, once SW-22 draws the Swiss
leg.

Standard tags kept: `zero`, `case`, `cpsp` (finished for Cyrillic
and Greek: SW-33), `tnum`, `frac`, `numr`, `dnom`, `sups`, `subs`,
`sinf`, `ordn`, `aalt` (rebuilt for what stays).

Dropped, by old tag: `cv11` (single-storey `a`), `cv06` (simplified
`u`), `cv12` (compact `f`), `cv13` (compact `t`), `cv14` (alternate
`ẞ`), `cv09` (flat-top `3`), `cv02`, `cv03`, `cv04` (open `4 6 9`),
`ss01` (open digits), `ss02` and `ss04` (disambiguation: the single
options replace them), `ss03` (round quotes and commas), `salt`,
all of `dlig` (`fi`, `ffi`, joined bars, interrobang), `pnum` (never
fired, SW-110). From `calt`: signs raised beside capitals and
figures (still reachable with `case`), and the smiley `:-)` (a lower
hyphen is to line it up by design, SW-155). The compact `f` and `t`
drawings stay in the sources until he has looked at them (SW-152).

Why `calt` shrinks, measured 2026-12-01: HarfBuzz, one upright font
per family, default features against `calt` and `liga` off and
against `case` on, texts `(HH)` `H-H` `3+4` `12:30` `->` `:-)`
`H:H`. Inter does all seven by itself. Nimbus Sans and Roboto: none,
and no `case`. Geist and Hanken Grotesk: `->` only, a ligature.
Golos Text: `->`; `(HH)` through `case`. Fixel: none by itself;
`(HH)` `H-H` `12:30` `H:H` through `case`. Onest: `H-H` `12:30`
`H:H`. Also: Chromium turns `calt` off under non-zero letter-spacing
unless the page asks for it by name, and `text-transform: uppercase`
turns on neither `case` nor `cpsp`.

Agent's readings, to confirm in passing:

- Plain `I` default, serif `I` the option: his note on old `cv08`
  ("keep original as an option") was ambiguous.
- A deleted or merged glyph takes its private-use code point with it
  (Inter gave most alternates one): no PUA code point counts as a
  use. SW-150, SW-18 and SW-19 count them.

The decision page of all alternates (D-28) was built locally for him
and answered there.

Amended 2026-12-02, punctuation, after he saw Inter's styles and the
classic Swiss fonts side by side. His words: "agree with you: full
square and full rounded."

- Two complete families, no third. Default: the full square family
  (old `ss07` + `ss08`): square dots, square-headed commas and
  quotes, as above. One option, one switch: the full round family:
  Inter's round dots with the round commas and quotes of old `ss03`.
  That brings old `ss03`'s glyphs back (no longer "Dropped"); the
  work is SW-19.
- Inter's wedge commas and quotes go with step 1c (SW-19): no third
  style.
- The switch takes the next free `ssNN` after the table above;
  SW-113 assigns it.
- The round commas and quotes do not end in straight terminals: a
  redraw for later, SW-250.
- On purpose, so nobody "fixes" it: the alternate lowercase `ß`
  stays an option (`cv03`) and the alternate capital `ẞ` stays
  dropped. Inter's "Disambiguation" sets (old `ss02`, `ss04`, at
  `inter-baseline`) hold `germandbls.1` next to the tailed `l`, the
  serif `I` and the slashed zero, and no `Germandbls.1`: the
  lowercase is an ambiguity fix (the two-bowl `ß` against `B` and
  Greek `β`), the capital (old `cv14`) a taste alternate.

Amended 2026-12-02, the single-storey `a` (old `cv11`) comes back as
an option, no longer "Dropped". His words: "yes, let's do it as an
option." Geist, Onest and Fixel offer one as an alternate (one
upright file per family checked); it serves learning material and a
more geometric voice, and costs little.

- The switch covers every `a`, Latin and Cyrillic, upright only: the
  Italic `a` is single-storey already.
- It takes the next free `cvNN` after the four of the table above;
  SW-113 assigns it. The work: SW-251.

### D-34 The designer credit

2026-12-01: option 2, now rather than from the first design change.
Name id 9 is `Rasmus Andersson, Nick Levitsky`: Rasmus first, then
the maintainer, by the name he chose. Id 12 stays `https://rsms.me/`.
No other personal data. `tests/test_sources.py` checks every master.

### D-33 Who the fonts name as their maker

2026-12-01: option 2, The Swinter Project Authors. Copyright (id 0)
keeps Inter's line first, untouched, and adds `Copyright 2026 The
Swinter Project Authors (https://github.com/keyclicker/swinter)` as a
second line; `LICENSE.txt` adds the same line after Inter's.
Manufacturer (id 8) `The Swinter Project Authors`, vendor URL (id 11)
the repo. Vendor id stays `NONE` until a registered one is needed
(not before 1.0).

### D-32 Version numbers before the release (was SW-56)

2026-12-01:

- Numbers are `0.1`, `0.2`, ... then `1.0` at the release, so nothing
  looks like Inter 4. SW-56 set `0.1` (#25).
- The number goes up only when a signed git tag `v0.N` is cut: when a
  stage is finished, or when the maintainer wants a build to install.
  Between tags the build stamps the git commit (name ids 3 and 5).
- One place holds it: `version.txt`. `tests/test_sources.py` checks
  that every master's `versionMajor` and `versionMinor` agree.
- The tag `inter-baseline` (on `31f3ead0`) marks Inter 4.2 as ported,
  before any of this.

Inside the fonts, an agent's mapping (`swinter.version`), the UFO
convention by which Inter's 4.2 was `4.002`: `0.N` is `versionMajor`
0 and `versionMinor` N, written with three digits: `head.fontRevision`
0.00N (16.16 fixed: 0.001 is stored as 66/65536), name id 5 `Version
0.00N;git-<commit>`, id 3 `0.00N;git-<commit>;NONE;<name>`. So 0.9 is
0.009, 0.10 is 0.010, 1.0 is 1.000: ordered. `version.txt` refuses a
minor over 999. Rejected: `0.1` as 0.100, the habit of 1.x fonts:
0.10 would be 0.100 too.

### D-31 Family names follow Inter's pattern (was SW-17)

2026-12-01. `Swinter` for the static text fonts, `Swinter Display`
for the static Display fonts, `Swinter Variable` for the variable
fonts, so they never replace a static family installed beside them.
File and PostScript names follow: `SwinterVariable.ttf`,
`SwinterVariable-Italic.ttf`, `Swinter-Bold.ttf`,
`SwinterDisplay-BoldItalic.ttf`; instances `SwinterVariable-Bold`,
`SwinterVariableItalic-Bold`.

With it, by an agent, each with one right answer (SW-17):

- `opsz` is `Optical Size`, the registry's name, in `fvar` and `STAT`.
- `fsSelection` bit 8 (WWS) is set in every font: the names hold
  weight and slope only. The WWS names (ids 21, 22) of 32 static fonts
  only repeated 16 and 17; with the bit set the spec says to leave
  them out, so they are gone.
- Nothing claims to be Inter's: no trademark line, `rsms` neither
  manufacturer nor vendor URL, vendor id `NONE` for `RSMS`. Inter's
  copyright, designer and designer URL, and the OFL text and URL stay.
  What to name instead: D-33, D-34. Long names: D-35.

### D-30 Good documentation, not total documentation

2026-12-01. The maintainer: "what i want is not TOTAL documentation, i
want a GOOD documentation. best practices and reason".

What that means here:

- Document the practice to follow and the reason behind it, at the
  place where a reader needs it.
- A hint where something is not obvious: why a file exists twice, why
  a value is what it is.
- No comment that restates its line, and nothing written just so that
  everything has a comment.
- No general tutorial in the repo: an introduction to font
  development or a glossary of type terms is not about this project.
  Such a guide is a local page for the maintainer, as the proof page
  is (D-21).
- Decided the same day, and it stands: test functions carry no doc
  comment when their name reads as a sentence. The maintainer: "test
  functions leave undocumented". Doc comments on other declarations
  stay.

His words on the guide, earlier that day: "i don't think we need it in
the repo [...] when i told about doccumentation, i ment doccumenting
project stuff in places when it's not obvious. like a real code: you
dont comment: a = b + c; // adding variable b and variable c".

An agent's note on where a hint can live: `designspaceLib` and
`ufoLib2` drop XML comments when they write a file (both tried), so a
comment in a designspace or a UFO is lost with the next scripted
edit. Such a file gets its hint in the code or the test that reads it.

### D-29 Keep the background layers

2026-12-01, option 1. The maintainer: "when editing we may understand
how to redraw it in the right logic": about half the layers show which
glyph a shape was built from.

A background layer is a second drawing behind a glyph: an editor
shows it under the outline, for tracing or comparing; the build never
reads it. In the UFOs it is the layer `public.background`
(`glyphs.public.background/`).

A frozen copy goes stale once its model is redrawn. So, two tasks:
SW-61, `swinter render` draws background layers; SW-62, the relations
they encode are written down as a text list (glyph follows glyph:
`e` follows `o`, `3` follows `8`), so a tool can lay the current model
under a glyph.

Facts:

- The conversion kept them (SW-4): 1,067 in Roman and 1,005 in Italic,
  over 6 masters each; components in them were decomposed (609 / 541
  layers). Glyphs' backup layers were dropped then.
- What they hold, 2026-12-01: all 2,072 matched point by point against
  today's outlines of the same master (`ufoLib2`, components
  followed), each contour looked up among every glyph's contours:
  - 47% another glyph of today's font laid under as a model (`e` over
    `o`, `3` over `8`);
  - 23% the same glyph in an earlier state (no contour matches, the
    point structure is today's: inferred);
  - 14% shapes no longer in the font;
  - 11% a mix of these;
  - 5% the glyph's own outline, 8 of them exact copies in place.
- Cost: 2,072 of 37,910 files and 2.5 of 34.5 MB (`du -sb`) of
  `sources/`. A build without them gives identical tables in both
  variable fonts; `fontc` takes 0.36 s either way.
- None of our tools reads them (`swinter render` does not draw them
  yet, SW-61). Fontra's designspace backend loads them: read in its
  source, not run.

Rejected: dropping them all (recommended by the agent that classified
them: leftovers that go stale as letters are redrawn, and git keeps
them); dropping each one when its glyph is redrawn.

### D-28 Order of work after the port

2026-12-01. After the port landed on `master`, in this order:

1. SW-52: close the blind spot of `swinter diff`, so the list of
   visual changes is complete again.
2. SW-13: Fontra for hand edits.
3. Stage 1: the page of all alternates (D-15), then the rename
   (SW-17), the default alternates (SW-18), the `ss07` fix (SW-19).
4. Stage 2.

Before the 1.0 release, also: a version scheme for the font (SW-56).

Progress is not tracked here: what comes next is "Next" in
`issues.md`, what is done is `completed.md`.

### D-27 The tools stay in Python for now

2026-12-01. Which language the tools are written in is not a question
for now; it comes back in a later stage.

### D-26 `master`'s root commit holds no binary files

2026-12-01. The root commit was rewritten without Inter's 47 binary
files (6,571,725 bytes: 40 WOFF2, 1 TTF, 5 PNG under `docs/` and
`misc/readme/`, and the executable `misc/tools/fontsample/fontsample`).
New root `2ae8af19`; the stack #1 to #11 was rebased onto it and
`master` force-pushed. Asked again, the maintainer chose to remove the
files rather than move them to Git LFS. A clone of `master` is about
10.5 MiB.

`4f5f496`, named in these files as the source of Inter's reference
build, is the old root: the same tree plus those 47 files. It is no
longer in `master`'s history.

### D-25 Linear history, signed commits, one squashed commit per PR

2026-12-01. Every PR lands on `master` as one signed commit; no merge
commits. The way: rewrite the PR branch to a single signed commit on
top of `master`, then fast-forward `master` to exactly that commit.
GitHub then marks the PR merged and the signature is kept. Not used:
GitHub's squash or rebase merge, which write a new commit.

First applied to #1 to #11: `e8fbdc49` (#1) to `dcb17568` (#11).
GitHub shows #3 to #11 as merged, #1 and #2 as closed: replacing the
root commit (D-26) closed them; a comment on each names its commit.

### D-24 Scope: Latin, Cyrillic and Greek, finished

2026-12-01. Finish the coverage of the three scripts Inter has, and
make all of it consistently good. Other scripts may come later, not
now. What is missing, in numbers: SW-33 (marks), SW-53 (letters).

Both halves are meant, the maintainer confirmed the same day: marks
attach (SW-33) and the missing letters are added (SW-53).

### D-23 Raise the Windows line metrics to the extremes (SW-49)

2026-12-01, option 1: `usWinAscent` 2314 and `usWinDescent` 706, the
extremes of all fonts. The maintainer's condition, "if that's
industry standard and what best-practice-fonts do", holds: Google
Fonts' vertical metrics guide asks for win metrics at the family's
extremes, typo metrics for spacing, `USE_TYPO_METRICS` on.

`usWinAscent` 1984 and `usWinDescent` 494 equal `hhea`, as in Inter;
the fonts reach 2314 and -706 (Display Black), so GDI clips stacked
accents and deep marks. `fsSelection` has `USE_TYPO_METRICS`, so
DirectWrite and browsers take line spacing from `sTypo*` (1984, -494,
gap 0) either way. Software that ignores the bit spaces lines wider:
3020 instead of 2478 units, 1.47 instead of 1.21 em.

Rejected: Inter's values (clipping stays); values for the languages in
scope only (rare stacks clip). It is a visual change (line metrics):
its own PR, approved like any other. The work: SW-58.

### D-22 Deepen the Thin zones now, even out the overshoots later

2026-12-01, in two steps. He first asked for the visual implications
of each option, got the facts below, and accepted the recommendation.

1. Now, option 1: deepen the zones of the four Thin and Display Thin
   masters to 24, so the metadata describes the drawing. No outline
   changes; with TTF-only hinting (D-12) no pixel changes. The work:
   SW-60.
2. Later, in the outline cleanup (SW-21): make the overshoot of round
   shapes consistent within each master (Thin has bottoms at -16, -20
   and -24). A visual change, with its own approval.

Rejected: option 2, pulling the Thin outlines in to 16. It bends the
drawing to a number that is probably the mistake: Regular and Black
use 20 and 24 with a zone of 24 (an agent's reading of the table
below).

Replaces the hold "no snapping to the zones in the Thin masters":
snap to the 24-unit zones once SW-60 has landed, never to 16; depths
of overshoots change only in step 2.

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
Regular / Black. Zones are what a snapping script would aim at; they
steer hinting only in a CFF OTF (below).

What reads `postscriptBlueValues`, checked 2026-12-01:

- `otfautohint` and the CFF Private dict of an OTF (D-12, option 2).
- `swinter render`: it draws the zones, and its `near-line` check
  uses them.
- Not `fontc`: a copy with the Thin zone changed from 16 to 24 builds
  every table identical but the `head` timestamp.
- Not `ttfautohint`: it derives its blue zones from glyph outlines
  (its documentation), and Inter's Makefile passes `--reference
  Inter-Regular.ttf`.

So with hinted TTF only (D-12, option 1), option 1 here changes no
pixel in any font: it is housekeeping for our checks and an editor.

Effects, rendered 2026-12-01 with FreeType 2.13 (grayscale, HarfBuzz
shaping, whole-pixel positions):

- In an OTF: Inter's Thin OTF, its hints dropped, given zone 16 or 24
  (`BlueValues` only) and hinted again. With 16, `o` and `e` put ink
  in the pixel row under the baseline at 12, 16 and 24 px while `n`
  and `c` do not; with 24 they do not. Inter's shipped Thin OTF
  renders like the zone-16 one.
- Option 2, emulated on the Thin TTF (points between -27 and -16 moved
  to -16, between 1506 and 1516 to 1506; unhinted): no pixel changes
  by more than 7% at 16 px. Moving only the points outside the zone
  thins the bottom stroke of a bowl from 46 to 38 units.

Options:

1. Deepen the Thin zones to what the glyphs do (24). No outline
   changes; hinting gets zones that hold the overshoots.
2. Keep the zones, pull the Thin overshoots in to 16. About 300
   points move by 4 or 8 units in two masters, each to be looked at:
   a thin stroke may want the larger overshoot.
3. Leave both: hinting flattens only part of the round glyphs.

### D-21 A PR is easy to parse; the proof page stays local

2026-12-01. None of the three options prepared (the CI artifact,
GitHub Pages, a PR comment). The maintainer:

> agent that finishes pr sends the page. PR on github only should
> have a rendered images of changes if changes are small and not a lot
> of images needed. the idea: make prs easy to parse; maintainer
> should understand what does the change do, not a wall of text of
> explanations. don't put anything to heavy in the pr itself.
> Generated confirmation page should be local only

So:

- The PR body is short and says what the change does. It still holds
  the complete list of visual changes (D-18).
- Rendered images only when the change is small and a few show it.
  Where they are stored: SW-59.
- Nothing heavy in the PR.
- The proof page (`swinter proof`) is built locally and stays local;
  the agent that finishes the PR sends it to the maintainer.

### D-20 CI on demand only until the first release

2026-12-01. No required checks on `master`, and no CI on every PR or
push either. The maintainer: "Not now. i would even say stop ci for
now. before release it's all unnesesery."

`ci.yml` runs on `workflow_dispatch` only: one click in the Actions
tab, or `gh workflow run CI --ref BRANCH`. `Proof` needs a pull
request, so a manual run skips it. Until the first release, `pytest`
and `ruff check` before every push are the only gate. The triggers on
PRs and pushes come back before the first release (SW-26).

Rejected: a ruleset on `master` with the three `Check` jobs required.

### D-17 Static fonts kern as the variable font, not as Inter's statics

2026-12-01, option 1: keep. Statics and the variable font agree, by
construction.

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

Rejected: reproducing Inter's static kerning, per-instance kerning
from sparse masters, a second kerning path.

### D-16 Inter's reference fonts go into the repo through Git LFS (was SW-28)

2026-12-01, option 4: under `reference/`, through Git LFS (D-19): 2
variable and 36 static TTFs, 14 MB, Inter's build of `4f5f496`.
Versioned with the code, nothing to publish by hand. Every checkout
that fetches them counts against the account's LFS bandwidth quota,
so only a job that compares should fetch them. The work: SW-57.

`swinter diff` needs them wherever it compares with Inter (about
0.9 MB per variable TTF). Inter's own v4.1 release files do not work:
they are not `353b61b9f`.

Rejected: a GitHub release with the fonts as assets; plain files
(ruled out by D-19); building them in CI from the old `Makefile`
(minutes per run, the old toolchain no longer installs on a current
Python).

### D-14 Keep Italic (was SW-15)

2026-12-01. Italic stays, with its six masters, although it doubles
the drawing work. The maintainer: "Of course keep."

### D-13 Keep the Display optical size (was SW-14)

2026-12-01. Display stays, with its six masters, and every design
change goes to it as to text. The maintainer: "Display version of this
font is not only essential, it's almost primary." It is what makes the
font look like the classic Swiss fonts.

### D-12 Hinted TTF first, OTF later (was SW-7)

2026-12-01, option 1: the static TTFs are hinted with `ttfautohint`
(`ttfautohint-py`). A CFF OTF may come later as one more output step;
it is not ruled out. The maintainer: "ok ttf first, otf - later."
Reasons on record: anything that opens an OTF opens a TTF; `fontc`
writes TrueType only, so an OTF would be converted back from the TTF;
it needs a second hinting toolchain and 36 more fonts to build,
compare and show. Unblocks the rest of SW-6. Rejected: unhinted TTF
only (option 3).

Asked first, with a clearer, visual explanation wanted:

- "What inter already have? TTF only? if yes, than fine." No: Inter
  ships hinted TTFs and hinted OTFs (below, "What Inter ships").
- "your hinted render looks very-very wrong." The picture he saw was
  a 1-bit render: see the note under the FreeType figures below. Show
  hinted fonts again only in the modes a reader sees.

Inter hints its static TTFs with `ttfautohint` and its static OTFs
with `psautohint`; its variable and web fonts ship unhinted. Hinting
mostly matters on Windows at low resolution. `ttfautohint` hints
vertically only (its documentation). #6 builds the 36 static TTFs
unhinted; everything below is one more step on them.

What Inter ships, from its `makezip2.sh` and `help.txt` and the
reference build, checked 2026-12-01:

- Hinted: `Inter.ttc`, `extras/ttf`, `extras/otf` (CFF stem hints),
  `extras/woff-hinted`.
- Unhinted: `InterVariable*.ttf`, `web/*.woff2`.
- Its install guide points at `Inter.ttc` and the variable TTFs.

What hinting changes on screen, 2026-12-01: FreeType 2.13, v40
interpreter, grayscale and horizontal-subpixel modes as a
ClearType-like proxy, 9 to 16 px. Hinted and unhinted differ there:
tops and bars land on whole pixel rows. With FreeType's light
autohinter, and with no hinting at all, the bitmaps of hinted and
unhinted fonts are identical. Real Windows rendering was not tested.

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

  Note, 2026-12-01: these figures say how close our hinting is to
  Inter's, not what a reader sees. The monochrome ones are 1-bit
  renders, a mode the hinted fonts' own `gasp` table switches off at
  every size. The "unhinted" renders were not unhinted: FreeType
  autohints a TrueType font without bytecode (its default and its
  forced-autohint renders came out identical, both unlike no
  hinting).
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

The options were:

1. Hinted TTF only, no OTF: `ttfautohint-py`, a second of build time,
   plus `.ttc` and WOFF2 if wanted. One hinting tool, dormant upstream.
2. Both, as Inter: hinted TTF, and CFF OTF converted from it with
   fontTools, `cffsubr` and `otfautohint`; two more dependencies
   (AFDKO is large), blue zones per instance from the sources, about
   3.5 s per OTF.
3. Unhinted TTF only, as #6 builds now.

### D-19 Binary files go through Git LFS

2026-11-30. Never push a non-text file into the repo itself. Fonts,
images and archives are stored with Git LFS (`.gitattributes`);
`tests/test_repo.py` holds it. The tree had no binary file when this
was set up. Inter's 47 from the snapshot are gone from the root
commit too (D-26): `master`'s history holds no binary file.

### D-18 Every visual change is shown and approved by a human

2026-11-30. A PR contains all its visual changes, not a sample, and
none of them merges without the maintainer's explicit approval.
Agents do not approve visual changes. How the tools hold this: SW-10
(the gate), D-21 (how the PR shows the list).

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

2026-12-01: the maintainer looked at the preview: "looks right". The
port is accepted and merged.

### D-7 Port everything, then drop

2026-11-30. Roman and Italic, text and Display, variable and static
all move to the new stack. What to drop is decided afterwards: D-13,
D-14, D-15.

Outcome, 2026-12-01: Display and Italic stay (D-13, D-14); the
features are still open (D-15).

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

2026-11-30. Base: `rsms/inter@353b61b9f`, one root commit, since
2026-12-01 without its 47 binary files (D-26, root `2ae8af19`). Not the
fork `keyclicker/inter`, and not Inter's 1,955 commits and 76 tags.
Upstream fixes can still be cherry-picked from a temporary remote.
