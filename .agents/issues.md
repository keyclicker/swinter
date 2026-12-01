# Issues

Open work: tasks, open decisions, found bugs. Ordered by stage, see
`general-plan.md`. Finished ones move to `completed.md`.

Kinds: `task`, `decision` (the maintainer's call), `bug`.

## Stage 0: port and tools

### SW-3 Build with `uv` and `fontc` (task)

Replace the `Makefile` + `fontmake` build. Start from the Glyphs
source, so compiler differences show up apart from format differences.

What the old pipeline does besides compiling, and the new one must
reproduce:

- `postprocess-designspace.py`: `opsz` range from the instances
  (14-32), `wght` 100-900; decomposes glyphs whose components are
  scaled or flipped; version from `version.txt` plus the git hash;
  WWS names for Display.
- `gen-var-designspace.py`: keeps only the 9 text instances in `fvar`,
  names them `InterVariable-<Style>` / `InterVariableItalic-<Style>`.
- `fontmake` flags: `--flatten-components`, `--production-names`,
  `--overlaps-backend pathops`, `--no-autohint`.
- `bake-vf.py`: family `Inter Variable`, drops "Display" from style
  names, sets name ID 25, builds `STAT` with format 1 and 3 records
  only (Adobe apps break on others, `rsms/inter#577`).

Seen when `fontc` 2.0.1 compiled `Inter-Roman.glyphspackage` directly,
against the old pipeline's `InterVariable.ttf`:

- Same: 2,987 glyphs, the mapped code points, `avar`, vertical
  metrics, the 41 `GSUB` and 4 `GPOS` feature tags, `MVAR` tags.
- Kerning: 18,496 letter pairs at `wght` 100, 400, 900 (`opsz` 14)
  shape to the same advances.
- Glyph images match at 5 weights, except `Ҋ`, `₫`, `đ` at Bold and
  heavier. Cause unknown.
- Names differ: `Inter` / `Version 3.000` instead of `Inter Variable` /
  `Version 4.002;git-<hash>`.
- 18 named instances instead of 9; no instance PostScript names.
- Glyph names differ: `uni0189`, `u1F130` instead of `Dbar1`,
  `A.squared`. Positions in the glyph order may differ too.
- Not compared: Italic, `opsz` above 14, `GDEF`, `STAT`.

### SW-4 Convert the sources to UFO + designspace (task)

One script, run once, then the `.glyphspackage` files go. All 12
masters: Thin, Regular, Black, each as text and Display, Roman and
Italic.

- Neither source has brace layers, bracket layers, or smart or corner
  components: nothing UFO cannot hold.
- Dropped on purpose: backup layers (Roman 1,826 in 319 glyphs, Italic
  403 in 90) and side-bearing formulas (Roman 928 glyphs, Italic 911).
  The formulas become numbers; only the Glyphs app evaluated them.
- Automatic Glyphs features and classes (17 per source) become
  explicit `.fea`.
- First try: `fontc` on the old pipeline's master UFOs built in
  0.38 s, but 103 glyphs and the glyph names differed from the direct
  build. Explain before switching.
- Family-level values repeat in each master's `fontinfo.plist`: SW-10
  must check they agree.

### SW-5 Match report and preview for the port (task)

The port is done when the converted source builds fonts that match
Inter from the old pipeline, by the "sane match" rule.

- Reference: build `4f5f496` with its own `Makefile` (`make var`,
  `make static`).
- Compare by behaviour, not bytes: glyph set, character map, outlines
  and advances at every master and instance, shaping with each
  feature, kerning pairs, names, `fvar`, `avar`, `STAT`, metrics.
- List every accepted difference with its cause.
- Ship a preview page: Inter and the port side by side, with the
  differing glyphs called out.

### SW-6 Static fonts (task)

Needed for software without variable font support. Inter builds
static TTF and OTF for 9 weights x upright/italic x text/Display.

- Old way: interpolated instance UFOs through `fontmake`; OTF hinted
  with `psautohint`; TTF hinted with `ttfautohint
  --stem-width-mode=qqq --no-info`, Regular as `--reference`;
  `Inter.ttc` and `Inter.otc` collections; WOFF2.
- New way to try: cut instances from the variable font with
  `fontTools.varLib.instancer`, then remove overlaps.
- Depends on SW-7.

### SW-7 Decide: hinting for static TTFs (decision)

Inter hints its static TTFs with `ttfautohint` and its OTFs with
`psautohint`. Hinting mostly matters on Windows at low resolution.
Options: keep both, hint TTF only, ship unhinted. Check first whether
the two tools are still maintained.

### SW-8 CI (task)

GitHub Actions on every PR: build, tests, lint, and the fonts plus the
proof page as artifacts. Inter's workflows (`build-fonts.yml`,
`pages.yml`) go.

### SW-9 Strip the repo (task)

After the port. Remove `docs/` (Inter's website), the Pages workflow,
`FUNDING.yml`, `misc/glyphs-scripts`, `misc/rf-scripts`, docker and vm
files, the Google Fonts and dist targets, and every script the new
build does not use. New `README.md`; rewrite `AGENTS.md` "State".

### SW-10 Safety net (task)

- Shaping tests: text in, expected glyphs and positions out.
- Master compatibility check on every build.
- `fontspector` lint with a baseline that may only go down. On the raw
  `fontc` build of Roman: 83 pass, 7 fail, 11 warn, 25 skip. Not
  triaged.
- Merge gate: our own HarfBuzz comparison against `master`. The
  changed glyphs must match what the PR claims.
- Agreement of family-level values across masters (SW-4).

### SW-11 Agent tools (task)

- `render`: one glyph from source, with nodes, metrics and a reference
  font overlaid.
- `shape`: text to a PNG and a glyph list, from a built font.
- Timing budget: a build plus a check in seconds.

### SW-12 Proof pages (task)

One HTML page per PR: before and after, reference overlays, a size
waterfall, English and Ukrainian text, a weight slider. Attached to
the PR by CI.

### SW-13 Fontra for hand edits (task)

Set it up for the maintainer on the UFO sources. Not tried yet.
Fontra's PyPI package is stale (0.5.2, 2024-09): install from git or
use Fontra Pak.

## Stage 1: make it Swinter

### SW-14 Decide: drop the Display optical size? (decision)

Dropping it halves the masters (12 to 6) and all later drawing work.
The maintainer built static `InterDisplay` fonts in the fork, so it
may be in use.

### SW-15 Decide: drop Italic? (decision)

It doubles the drawing work. Proposed: keep.

### SW-16 Decide: which features stay (decision)

Inter has `cv01`-`cv16` and `ss01`-`ss08`, plus `calt`, `case`,
`dlig`, `frac`, `zero`, `tnum`, `sups`, `subs` and more. Prepare a
page showing every alternate for the maintainer to tick.

### SW-17 Rename the family to Swinter (task)

In the sources, not as a build option. The licence declares no
Reserved Font Name. The fork used `Swinter Variable` for the variable
fonts, so they never replace a stock Inter installed beside them.

### SW-18 Make the fork's default alternates the default glyphs (task)

`cv01` (alternate one), `cv05` (l with tail), `cv10` (G with spur),
`ss07` (square punctuation), `ss08` (square quotes).

The fork added those features' lookups to `ccmp` at build time
(`misc/tools/default-features.py`). Do not port that: swap the glyphs
in the source. Check: default text renders like the fork's build.

`rsms/inter#797` (bad kerning between the `G` spur and round letters)
then hits the default `G`.

### SW-19 Redo the `ss07` coverage fix (task)

In Inter, 50 glyphs keep round dots with `ss07` on, e.g. `Ёёіїј¡¿`.
Causes, from `keyclicker/inter@c567373f1`:

- 31 `.ss07` glyphs are named after a glyph that does not exist
  (`Io-cy.ss07`, but the base is `afii10023`), so nothing maps to them.
- 16 alias glyphs have no twin (`icyrillic` is `i`).
- `questiondown`, `exclamdown`, `exclamdown.case` have none.

Still without a twin in the fork: composites of several parts (`ij`,
`‼`, `Ldot`, roman numerals). Moot for every glyph whose `ss07` form
becomes the default in SW-18.

## Stage 2: `зʼї`

### SW-20 `зʼї` renders wrong (bug)

Reported by the maintainer; not investigated. Find which apostrophe
is involved (U+02BC, U+2019, U+0027), write the failing shaping test,
then fix.

## Stage 3: outlines

### SW-21 Badly snapped outlines (bug)

Agents reported points that miss the grid or the alignment zones. Not
verified. Start with a lint report by class (off-zone points, missing
extremes, kinks, near-duplicates), then fix class by class. Skip
glyphs that Stage 4 redraws or Stage 1 drops.

## Stage 4: Latin

### SW-22 Redraw `R`, `a`, `Q` (task)

References: Nimbus Sans, TeX Gyre Heros (both installed on the build
machine), for looking only. Dependents to carry along: `Я`, `æ`,
accented forms, `ª`, superscripts, small caps, the `cv11` and `cv16`
forms of `a` if they survive SW-16.

### SW-23 Lower the dot of `i` (task)

Scope to settle with the maintainer on a proof page: `j`, Cyrillic
`і ї ј`, dieresis and dot accents, and whether `! ? : ;` follow.

## Stage 5: Cyrillic

### SW-24 Cyrillic research report (task)

Compare Inter's Cyrillic with other Swiss-style ones; Nimbus Sans
has Cyrillic. Upstream threads to read: `rsms/inter#314` (type.today's
review), `#696`, `#221`, `#233`, `#369`, `#136` (`ц`, `К`), `#562`
(Bulgarian, Macedonian, Serbian forms), `#879` (Serbian `љ`), `#844`
(`Гд` kerning), `#871` (accent marks on Cyrillic).

## Stage 6: upstream issues and release

### SW-25 Triage the upstream issues (task)

`rsms/inter` had 136 open issues and 14 open PRs on 2026-11-30, last
push 2024-11. Candidates beyond the Cyrillic ones: `#788` and `#826`
(vertical alignment), `#781` (`@` before a digit), `#782` (space
around apostrophes and quotes), `#820` (U+0313), `#831` (composite
`Ю`), `#880`, `#833`, `#355` (hinting).

### SW-26 First release (task)

Own version line (Inter's `version.txt` says 4.2), release artifacts,
install instructions for Linux, macOS and Windows.
