# Reference fonts

The open fonts Swinter is compared with, and what each is good for.
Facts were read from the font files (fontTools, HarfBuzz) and every
font was rendered beside Inter `4f5f496`, 2026-12-01. "Judgement"
marks an agent's eye, not a measurement.

| Font            | Lic.  | Weights | Scr.  | Outl. | Look at it for           |
| --------------- | ----- | ------- | ----- | ----- | ------------------------ |
| Nimbus Sans     | AGPL+ | 400 700 | L C G | no    | `R a Q`, `i` dot, `Я`    |
| TeX Gyre Heros  | GFL   | 400 700 | L     | no    | a second look at Nimbus  |
| FreeSans        | GPL+  | 400 600 | L C G | no    | rare letters, `її`       |
| Liberation Sans | OFL   | 400 700 | L C G | yes   | missing letters, Greek   |
| Roboto          | OFL   | 100-900 | L C G | yes   | Thin, Black, mark setup  |
| Geist           | OFL   | 100-900 | L C   | yes   | `R a`, dot, `ї`: Swiss   |
| Hanken Grotesk  | OFL   | 100-900 | L     | yes   | `i` dot at every weight  |
| Onest           | OFL   | 100-900 | L C   | yes   | Cyrillic shapes          |
| Golos Text      | OFL   | 400-900 | L C   | yes   | text Cyrillic, `її` kern |
| Fixel           | OFL   | 100-900 | L C   | yes   | Cyrillic: Stages 5 and 6 |
| Liter           | OFL   | 400     | L C   | yes   | square dots in Cyrillic  |

Scr.: Latin, Cyrillic with `ґ є і ї`, Greek. Outl.: whether outlines
may be taken.

## The rule, and where the fonts are

- Reference fonts are for looking and measuring. Outlines may be
  taken only from a font with an OFL-compatible licence (`AGENTS.md`,
  "Rules"): here the OFL-1.1 ones. OFL keeps the source's copyright
  notice with every copy, so a taken glyph adds a line to
  `LICENSE.txt`.
- "no": AGPL-3.0 and GPL-3.0, each with an exception for embedding in
  documents only, and the GUST Font License (LPPL 1.3c). Judgement:
  the last may allow it on conditions; "no" until the maintainer
  rules.
- The fonts are not in the repo and the tools do not fetch them
  (SW-54). Keep them outside, a folder per family with its licence
  text, and pass a file by path: `swinter render R --ref FONT
  --ref-fit caps`, `swinter shape TEXT --font FONT`; a variable one
  takes `--ref-at wght=900`. For the eye: `swinter compare --ref
  FILES --ref FOLDER` lays each family over ours on one page.
- Versions and upstreams: Nimbus Sans 1.00,
  `ArtifexSoftware/urw-base35-fonts` tag `20200910`; TeX Gyre Heros
  2.609, `tg_heros-otf-2_609-31_03_2026.zip` from gust.org.pl; FreeSans
  0412.2268, `freefont-otf-20120503.tar.gz` from ftp.gnu.org;
  Liberation Sans 2.1.5, `liberationfonts/liberation-fonts`; Roboto
  3.015, Geist 1.800, Hanken Grotesk 3.013, Onest 2.001, Golos Text
  2.005 and Liter 1.004, `google/fonts` at `3be84ec`, `ofl/`; Fixel
  1.211, `FixelAll.zip` from fonts.macpaw.com (no licence file in the
  zip; its name table states OFL-1.1).

## Measured

Every font scaled so that `H` is 1490 high, Inter's cap height;
lightest / Regular / heaviest. "Dot": the `i` dot's width in stems,
"Top": its top above the cap height.

| Font            | H stem     | x    | Dot    | Width in stems | Top          |
| --------------- | ---------- | ---- | ------ | -------------- | ------------ |
| Inter           | 46 190 404 | 1117 | round  | 2.04 1.39 0.99 | -25 +48 +109 |
| Inter Display   | 46 180 416 | 1057 | round  | 2.04 1.36 1.06 | -67 +5 +21   |
| Nimbus Sans     | 190 307    | 1071 | square | 1.01 1.01      | 0 0          |
| TeX Gyre Heros  | 190 307    | 1071 | square | 1.26 1.00      | -45 +33      |
| Liberation Sans | 202 312    | 1145 | square | 1.01 1.00      | +80 +80      |
| Roboto          | 55 197 359 | 1108 | round  | 2.09 1.18 1.11 | +21 +21 +71  |
| Geist           | 68 181 411 | 1113 | square | 1.13 1.05 1.03 | -24 +3 +43   |
| Hanken Grotesk  | 43 188 336 | 1054 | square | 1.35 1.18 1.02 | +1 0 +1      |
| Onest           | 89 184 381 | 1110 | round  | 1.88 1.35 1.21 | -6 +23 +137  |
| Golos Text      | 200 562    | 1129 | round  | 1.36 1.09      | +44 +85      |
| Fixel           | 43 170 441 | 1107 | round  | 2.23 1.34 1.12 | -44 +7 +124  |
| Liter           | 187        | 1108 | square | 1.17           | +73          |

FreeSans' Latin measures as Nimbus Sans'. Our H stem at `wght` 100 to
900: 46, 94, 142, 190, 228, 267, 305, 353, 404. So Nimbus Sans Bold is
our 700, not our Black; Roboto's 900 our 800; Onest's 100 our 200.

Least ink gap in a 2048 em, as in SW-20, kerning included; "lig." is
one glyph; `’` where a font has no U+02BC:

| Font            | `ʼї`        | `її`           | `ЇЇ`         |
| --------------- | ----------- | -------------- | ------------ |
| Inter           | 76 15 -5    | 286 179 102    | 12 -107 -218 |
| Nimbus Sans     | 143 141 `’` | 25 -31         | 25 -41       |
| FreeSans        | 113 117     | lig.           | 35 8         |
| Liberation Sans | 128 101     | 12 -75         | 12 -86       |
| Roboto          | 34 14 -18   | -150 -143 -237 | -19 -92 -202 |
| Geist           | 184 116 110 | 168 57 53      | 197 80 59    |
| Onest           | 105 109 -52 | -88 -61 -317   | -5 25 -229   |
| Golos Text      | 90 -51      | 99 42          | 111 71       |
| Fixel           | 140 101 -50 | lig.           | lig.         |
| Liter           | 156         | 416            | no dieresis  |

No font kerns the quote against `ї`. What keeps them apart: a
dieresis inside the advance (Geist: 442 wide on 500; ours 658 on
496), or an `ї` wider than `і` (Nimbus Sans, Liberation Sans: 569
against 455). For `її`: a ligature (Fixel, FreeSans) or kerning
(Golos Text +205; ours +340, lowercase only: SW-55).

## The fonts

**Nimbus Sans.** Four styles, and Narrow. Cyrillic 144 of
U+0400-04FF, Greek with tonos. No U+02BC, no combining mark, none of
SW-53's letters.

- The reference of SW-22 and SW-23, at our `wght` 400 and 700. `R`:
  the leg turns vertical, its right edge moves 10 units between 15%
  and 30% of the cap height (ours 122). `a`: a tail 128 past the
  stem, 56 in Bold. `Q`: a short tail through the bowl. Dot: a square
  one stem wide, top on the cap height. `G` has a spur (SW-18).
- Its x-height and widths (`n` 1136) are near our Display masters
  (1121), not the text ones (1209).
- `Я` carries the leg of `R`. Judgement: not a model beyond that
  (`Ґ ґ` with a slanted wedge, narrow `к ж`). Its Greek has an
  upright tonos, ours a slanted one.

**TeX Gyre Heros.** Four styles, and Cn. Latin only for text: its
Greek is 54 loose letters for mathematics, no tonos. 133 of Latin
Extended Additional; U+0331 and U+0330 exist, no mark attaches.

- `R a Q` have Nimbus Sans' boxes; its dot differs by weight (table),
  so SW-23 follows Nimbus Sans. Look at its Vietnamese accents.

**FreeSans.** Four styles; Bold is `usWeightClass` 600. Cyrillic 254
of 256, polytonic Greek, all 112 marks of U+0300-036F, U+02BC as its
own glyph, `mark` for `cyrl`, `grek`, `latn`.

- SW-53, to look at: `Ԛ Ԝ Ҟ Ԥ Ԓ Ԑ` (no `Ԥ` in Bold), `ᶤ Ɦ Ꞌ ꞌ`. `її` is
  a ligature of four even dots; `locl` has the Serbian `б`.
- Judgement: beyond Latin it is uneven (`Ђ ђ`, `Ж`): for coverage,
  not design.
- Defect: browsers refuse `FreeSans.otf`, the Regular. The OpenType
  Sanitizer 9.3.0 says `CFF: Failed validating CharStrings INDEX`;
  fontTools and HarfBuzz read it. On a `swinter compare` page it shows
  only as a copy with the charstrings redrawn (SW-92).

**Liberation Sans.** Four styles. Cyrillic 256 of 256 and 24 of
U+0500-052F, polytonic Greek 233 of 233, 112 marks, U+02BC as its own
glyph, `mark` and `mkmk` for `cyrl`, `grek`, `latn`.

- The only OFL font here with polytonic Greek and with SW-53's `Ԛ Ԝ
  Ҟ Ԓ Ԑ`, `ᵋ ᵓ ᶤ ᶶ Ⱳ ⱳ Ɑ ⱥ Ꞌ ꞌ`, U+0331, U+0320, U+0330: Stage 6 may
  start drafts from it. Italic has Serbian `д п т`.
- Not a model for SW-33: 24 of 272 Cyrillic letters and no Greek one
  are mark bases (Latin 417 of 453).
- Judgement: not Swiss. `R` has a diagonal leg, `Q` a hook 410 below
  the baseline, `C e s` end in slanted cuts, `G` has no spur. Not for
  SW-22.

**Roboto.** `wght` 100-900, `wdth` 75-100, upright and italic.
Cyrillic 255 of 256, Greek with tonos, U+02BC, `Ҟ Ԓ Ԑ`; six combining
marks.

- SW-33: `mark` and `mkmk` for `DFLT`, `cyrl`, `grek`, `latn`, with
  165 of 268 Cyrillic and 49 of 72 Greek letters as bases: the setup
  ours lacks (ours has the anchors: 183 of 241, 64 of 99).
- Thin and Black of a grotesque built like Inter, in three scripts.
  It has our SW-20 bug. Not for SW-22 or SW-23.

**Geist.** `wght` 100-900, upright and italic. Cyrillic 134 of 256,
U+02BC, `Ꞌ ꞌ`, no Greek. `mark` for `DFLT` and `latn` only: SW-33's
bug.

- Judgement: the closest OFL font to the Swiss shapes, at every
  weight. `R`: a straight, almost vertical leg (right edge moves 34
  to 40 units over 30% of the cap height; ours 228). `a`: a tail of
  118 / 103 / 90. Square dot a stem wide, `G` with a spur. Open it
  first for the Thin and Black masters of SW-22 and SW-23.
- SW-20: the narrow dieresis; nothing touches at any weight.
- Its `Я` keeps a diagonal leg: the other answer to "does `Я` follow
  `R`".

**Hanken Grotesk.** `wght` 100-900, upright and italic. Latin only,
no U+02BC.

- SW-23: a square dot, top on the cap height at every weight. At 100
  it is a bar of 58 x 201. Judgement: the limit of "one stem wide"
  for our Thin (stem 46).
- `G` with a spur. `R` diagonal, `a` without tail: not for SW-22.

**Onest.** `wght` 100-900, upright only. Cyrillic 162 of 256, U+02BC,
U+0331, no Greek. `mark` for `cyrl` too, 96 letters as bases.

- SW-24. Judgement: a Cyrillic drawn as one, not derived from Latin:
  `Д Л` (the bent left leg and its foot), `у`, `б`, `Ђ ђ`, the
  descenders of `Ц Щ`.
- Not for the Thin master (its 100 is our 200) nor for Latin; `її`
  touches at every weight.

**Golos Text.** By ParaType. `wght` 400-900, upright only. Cyrillic
170 of 256 and `Ԓ`, U+02BC, no Greek. `mark` for `DFLT`, `latn` only.

- SW-24: a wide text Cyrillic (`H` advance 1618, ours 1521).
  Judgement: the calmest `Д Л Ж К` here.
- SW-20: kerns `її` and `ЇЇ` alike. U+02BC is its own, narrower
  glyph: `ʼї` 90, `’ї` 142.
- Our Black is near its 700 (H stem 383), far below its 900.

**Fixel.** By AlfaBravo and MacPaw. `wght` 100-900, `wdth` 75 (named
Text) to 100 (Display) with equal stems, upright and italic. Cyrillic
254 of 256, all 48 of U+0500-052F, 89 extended; U+02BC; no Greek.
`locl` for Bulgarian, Serbian, Macedonian, Bashkir, Chuvash. The
upright file has no `mark` feature, the italic has.

- SW-53: all seven missing Cyrillic pairs, `Ԛ Ԝ Ҟ Ԥ Ԓ Ԩ Ԑ`, at 100 to
  900: the only font here with `Ԩ`, the only OFL one with `Ԥ`.
- SW-24, `rsms/inter#562`: Bulgarian forms (16 lowercase, `Д Л`),
  Serbian `б`, and `б г д п т` in italic.
- SW-20: `її` is a ligature of three dots, `ЇЇ` of four; `ʼї` touches
  at 900.
- Judgement: for Cyrillic only; its Latin is not Swiss (round dot,
  `Q` with a curl 334 below the baseline). Its plain Cyrillic is
  built like ours (bent leg in `Д Л`, straight arms in `К Ж`), so an
  overlay shows the differences cleanly.

**Liter.** Regular only. Cyrillic 104 of 256, U+02BC, no Greek. `mark`
for `DFLT` and `latn` only.

- SW-23, SW-24: square dots on `і ї ј` in a plain, narrow Cyrillic.
- SW-20: `ї` advances 807 against 487 for `і`. Judgement: too wide,
  a hole in the word.
- Defect: `Ї` (U+0407) has no dieresis. Check a glyph before use.
