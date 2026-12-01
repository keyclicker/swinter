# Notes from Inter

Kept from Inter's repository (`rsms/inter@353b61b9f`) when SW-9
stripped its old build and website: knowledge and data the new stack
does not use yet but later stages will want. Nothing here is read by
the build or the tests. The units are Inter's at the time each file
was written; check them against `sources/` before trusting a number.

## `design/`, how Inter drew things

From `misc/`. For Stage 3 (outlines) and Stage 4 (redraws, SW-22,
SW-23), which must carry changes into the dependent glyphs.

| File | What |
| ---- | ---- |
| `stems.txt` | stem widths, horizontal and vertical, by glyph |
| `fractions.txt` | how each fraction glyph is composed |
| `gen-sups-rmx-scaler-values.txt` | how superscripts and subscripts were generated, with the scaler values |
| `gen-dnom.txt` | the same for numerators and denominators |
| `gen-sups-glyph-mapping.txt` | base glyph to `.sups` glyph |
| `superscript-codepoint-mapping.txt`, `subscript-codepoint-mapping.txt` | digits to their super- and subscript code points |
| `rmx-scaler-smallcaps.txt` | scaler values for small caps |
| `rmx-scaler-values-display-x-height-shrink.txt` | scaler values that made the Display x-height |
| `historical-metrics.md` | why Inter once had 2816 units per em |

The scaler is a plugin of a proprietary editor. The numbers (width,
weight, height per master) are what matters: a FOSS script can apply
them to the UFOs.

## `texts/`, test text

From `docs/`. For proof pages (SW-12) and the feature page of D-15.

| File | What |
| ---- | ---- |
| `lab-samples.js` | the sample texts of Inter's lab page: UI words, kerning, features, marks, symbols, a few languages (Russian the only Cyrillic) |
| `feature-samples.yml` | per OpenType feature: a title, a description, sample strings |
| `languages.yml` | the languages Inter claims to support, by script |

## `dist/`, for end users

From `misc/dist/`, shipped in Inter's release zip. For the first
release (SW-26), to rewrite for Swinter's file names.

| File | What |
| ---- | ---- |
| `help.txt` | install notes for macOS, Windows, Linux and the web |
| `inter.css` | `@font-face` rules for the web fonts |
