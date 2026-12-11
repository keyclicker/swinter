"""``swinter diff``: compare a font with a reference by behaviour.

What it compares, at every named instance and every place a variation
of either font bends (`locations`): glyph set and `cmap`, variation
sequences included; outlines and advances; shaping of every character
and of each feature on and off, alternates at each number (`GSUB`,
and `GPOS` single positioning such as `cpsp`); kerning; every mark on
every base; every positioning value of `GPOS` glyph by glyph, the
table gate; `name`, `fvar`, `avar`, `STAT`, `MVAR`, `GDEF`,
FeatureParams, `head`, `hhea`, `OS/2`, `post`; component depth and the
rendering flags of `glyf`; hinting: glyph programs, `fpgm`, `prep`,
`cvt `, `cvar`, `gasp` and the limits in `maxp`; any other table byte
for byte. Every `GSUB` and `GPOS` lookup of both fonts must be reached
by a test, and every kerning and mark test sets the glyphs it was made
for or is counted not reachable by text. See the modules for how each
check works.

Exact by default: a moved point, a dropped contour, a unit of kerning
is a difference, however small. A PR's list of visual changes is this
default diff against the base.

--other-compiler is for a reference built by another compiler, Inter's
own build: points, positions and the shapes of two static fonts may
differ by what the compilers' own rounding explains
(`engine.OTHER_COMPILER`). An outline of other points then matches when
its shape does, within --shape-tolerance (static fonts only: in a
variable font the points interpolate, so they are behaviour too).

Given two folders, it compares every TTF of the first with the file of
the same name in the second, in parallel, and prints one line per font
and the full summary of each that fails. A font of either folder
without a partner fails the run and gets a report of its own: a whole
font added or dropped. After a rename of the family, --rename pairs
the old names with the new ones: --rename Inter=Swinter pairs
Inter-Bold.ttf of the reference with Swinter-Bold.ttf.

--promoted is for a change that makes some of the reference's switches
its default glyphs (SW-18: --promoted cv01,cv05,cv10,cv16): a test
follows from the promotion when the font sets it as the reference less
its removals sets it with those features on; one the font still has
switches back, so a test that turns it on is set as the reference with
it off. Glyphs pair through the promotion: the font's `a` is the
reference's tailed `a.2`, not its old `a`. --switch-back names tags of
the font that switch the whole promotion back (SW-19: ss03 brings back
the round punctuation of --promoted ss07,ss08): a test that turns one
on is set as the reference with the promoted features off. See
`promotions`. What they bring back that the reference no longer has
(old ss03's round commas, where the reference has wedges) is checked
against --back-reference, a font that has it (94749118): see `back`.

--retag is for a change that moves switches to other tags, rules
unchanged (SW-113: --retag cv05=cv01,ss03=ss04): the reference's
features are renamed in memory before anything is compared, so a test
of the new tag sets the old one there (`retag`).

--cut is for a change that cuts rules from a feature that stays
(SW-113: calt keeps only the colon between figures), --aalt for one
that rewrites aalt from the features it names, in that order: a test
the font sets as the reference does with the cut features off and its
aalt lists rebuilt so gets the cause ``cut`` or ``aalt_relisted``. The
records stay open; see `rebuilt`.

--trimmed is for a change that cuts groups of characters (a coverage
trim): the record of the cut, `trimmed.toml` (`swinter.trim`), names
them. Its code points, glyphs and switches count as removals, as
private-use ones do; its glyphs go though kept text reached them
(`ccmp` made `Ǎ` of `A` and a caron). A test follows from them only
where a trimmed character is in it or beside it, or a removed switch
is set in it, and the font sets it as the reference less the removals
does (`removals`). A test of kept text alone that the cut changes is
a change a reader sees: it gets the cause ``cut_glyphs`` and stays
open, counted. A trimmed item the font still has, or the reference
never had, is a difference. A restore needs no --trimmed: what comes
back is new in the font, open.

Exit code: 0 when every difference is accepted (or there is none) and
every accept rule accepted exactly its expected number, 1 otherwise, 2
on bad input.
"""

from __future__ import annotations

import argparse
import multiprocessing
import os
import subprocess
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, replace
from pathlib import Path

from swinter.accept import load_accept_rules
from swinter.trim import Declared, declared

from .engine import (
    EXACT,
    OTHER_COMPILER,
    Tolerances,
    lonely_report,
    run_diff,
)
from .retag import Retag
from .retag import parse as parse_retag
from .spacing import Rule, SpacingError, load_rules


def add_parser(subparsers) -> None:
    """Register ``swinter diff``."""

    p = subparsers.add_parser(
        "diff",
        help="compare a font with a reference by behaviour",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("font", type=Path,
                   help="the font under test, or a folder of them")
    p.add_argument("reference", type=Path,
                   help="the font to match, or a folder of them")
    p.add_argument(
        "--json", type=Path, metavar="PATH",
        help="where to write every difference (default: "
        "build/diff/<font name>.json); with folders, a folder",
    )
    p.add_argument(
        "--accept", type=Path, metavar="TOML",
        help="known differences: [[accept]] tables with ids, hits, kind, "
        "cause, and optional detail and font (file stem, or a list)",
    )
    p.add_argument(
        "--other-compiler", action="store_true",
        help="the reference comes from another compiler (Inter's own "
        "build): default to its tolerances, "
        f"{_flags(OTHER_COMPILER)}; never for a PR's own list",
    )
    p.add_argument(
        "--tolerance", type=float, metavar="UNITS",
        help="outline point tolerance in font units (default 0)",
    )
    p.add_argument(
        "--position-tolerance", type=float, metavar="UNITS",
        help="advance, kerning and offset tolerance in font units "
        "(default 0)",
    )
    p.add_argument(
        "--shape-tolerance", type=float, metavar="UNITS",
        help="static fonts: thickest outline mismatch in font units that "
        "is still the same shape, on a raster; 0 compares by points "
        "(default 0)",
    )
    p.add_argument(
        "--rename", type=_rename, metavar="OLD=NEW",
        help="folders: a reference file name that starts with OLD pairs "
        "with the font whose name starts with NEW instead, e.g. "
        "Inter=Swinter",
    )
    p.add_argument(
        "--promoted", type=_tags, default=(), metavar="TAG,...",
        help="reference features the font made its default glyphs; a tag "
        "the font keeps switches back; tags the reference lacks are "
        "ignored",
    )
    p.add_argument(
        "--switch-back", type=_tags, default=(), metavar="TAG,...",
        help="with --promoted: tags of the font that switch the whole "
        "promotion back",
    )
    p.add_argument(
        "--back-reference", type=Path, metavar="PATH",
        help="with --switch-back: a font, or a folder of fonts named as "
        "the font's, that has what the back tags bring back and the "
        "reference lacks; without it, those glyphs stay open",
    )
    p.add_argument(
        "--spacing", type=Path, metavar="TOML",
        help="with --promoted: the spacing the change makes on purpose, "
        "[[rule]] tables (see swinter.diff.spacing); only differences "
        "they explain get the cause promoted_spacing",
    )
    p.add_argument(
        "--retag", type=_retag, default={}, metavar="OLD=NEW,...",
        help="reference features the font has under another tag, rules "
        "unchanged: renamed in the reference before comparing",
    )
    p.add_argument(
        "--cut", type=_tags, default=(), metavar="TAG,...",
        help="reference features the font keeps fewer rules of: a test "
        "set as the reference with them off gets the cause cut",
    )
    p.add_argument(
        "--aalt", type=_tags, default=(), metavar="TAG,...",
        help="the features the font's aalt joins, in order: a test set as "
        "the reference's own features list it gets the cause "
        "aalt_relisted",
    )
    p.add_argument(
        "--trimmed", type=Path, metavar="TOML",
        help="the record of a coverage trim (swinter.trim): its code "
        "points, glyphs and switches count as removals; kept text it "
        "changes gets the cause cut_glyphs",
    )
    p.add_argument("--examples", type=int, default=5, metavar="N",
                   help="examples per check in the summary (default 5)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Compare, print the summary, write the JSON; return the exit code."""

    if args.accept is not None and not args.accept.is_file():
        print(f"not a file: {args.accept}", file=sys.stderr)
        return 2
    args.rules = ()
    if args.switch_back and not args.promoted:
        print("--switch-back needs --promoted", file=sys.stderr)
        return 2
    if args.back_reference is not None and not args.switch_back:
        print("--back-reference needs --switch-back", file=sys.stderr)
        return 2
    if args.spacing is not None:
        if not args.promoted:
            print("--spacing needs --promoted", file=sys.stderr)
            return 2
        try:
            args.rules = tuple(load_rules(args.spacing))
        except SpacingError as e:
            print(e, file=sys.stderr)
            return 2
    args.declared = Declared()
    if args.trimmed is not None:
        try:
            args.declared = declared(args.trimmed)
        except (OSError, ValueError, KeyError, TypeError,
                subprocess.CalledProcessError) as e:
            print(f"{args.trimmed}: {e}", file=sys.stderr)
            return 2
    if args.font.is_dir() and args.reference.is_dir():
        return run_folders(args)
    for path in (args.font, args.reference, args.back_reference):
        if path is not None and not path.is_file():
            print(f"not a file: {path}", file=sys.stderr)
            return 2

    out = args.json or Path("build", "diff", f"{args.font.stem}.json")
    try:
        outcome = diff_one(args.font, args.reference, args.accept, out,
                           _tolerances(args), args.examples, args.promoted,
                           args.rules, args.switch_back, args.back_reference,
                           args.retag, args.cut, args.aalt,
                           args.declared)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    print(outcome.summary)
    print(f"json: {out}")
    return 0 if outcome.passed else 1


def _tolerances(args: argparse.Namespace) -> Tolerances:
    """The preset of ``--other-compiler`` or `EXACT`, flags on top."""

    preset = OTHER_COMPILER if args.other_compiler else EXACT
    given = {
        "coordinate": args.tolerance,
        "position": args.position_tolerance,
        "shape": args.shape_tolerance,
    }
    return replace(preset, **{k: v for k, v in given.items()
                              if v is not None})


def _tags(text: str) -> tuple[str, ...]:
    """Parse comma-separated feature tags: ``--promoted``, ``--cut``."""

    tags = tuple(t.strip() for t in text.split(",") if t.strip())
    if not tags or any(len(t) != 4 for t in tags):
        raise argparse.ArgumentTypeError(f"not TAG,...: {text!r}")
    return tags


def _retag(text: str) -> Retag:
    """Parse ``OLD=NEW,...`` of ``--retag``."""

    try:
        return parse_retag(text)
    except ValueError as e:
        raise argparse.ArgumentTypeError(str(e)) from e


def _rename(text: str) -> tuple[str, str]:
    """Parse ``OLD=NEW`` of ``--rename``."""

    old, sep, new = text.partition("=")
    if not (sep and old and new) or "=" in new:
        raise argparse.ArgumentTypeError(f"not OLD=NEW: {text!r}")
    return old, new


def _flags(t: Tolerances) -> str:
    """``t`` as the flags that would set it, for ``--help``."""

    return (f"--tolerance {t.coordinate:g}, --position-tolerance "
            f"{t.position:g}, --shape-tolerance {t.shape:g}")


@dataclass(frozen=True)
class Outcome:
    """One diff, reduced to what the terminal shows.

    Attributes:
        passed: Every difference accepted and every rule exact.
        summary: The full summary text.
        line: Counts in one line, for the folder table.
    """

    passed: bool
    summary: str
    line: str


def diff_one(font: Path, reference: Path, accept: Path | None, out: Path,
             tolerances: Tolerances, examples: int,
             promoted: tuple[str, ...] = (),
             spacing: tuple[Rule, ...] = (),
             back: tuple[str, ...] = (),
             back_ref: Path | None = None,
             retag: Retag | None = None,
             cut: tuple[str, ...] = (),
             aalt: tuple[str, ...] = (),
             trimmed: Declared | None = None) -> Outcome:
    """Compare one pair and write its JSON.

    Raises:
        ValueError: The accept file is malformed.
    """

    rules = load_accept_rules(accept, font.stem) if accept else []
    report = run_diff(font, reference, tolerances, promoted, spacing, back,
                      back_ref, retag or {}, cut, aalt, trimmed)
    report.apply_accept_rules(rules)
    report.write_json(out)
    total, open_ = len(report.differences), len(report.open_differences)
    line = (f"{total:>4} differences, {open_} open, "
            f"{len(report.unexplained)} unexplained, "
            f"{len(report.rule_problems)} rule problems, "
            f"{report.timings['total']:.1f}s")
    return Outcome(report.passed, report.summary_text(examples), line)


# ---------------------------------------------------------------------------
# Folders


def paired_name(name: str, rename: tuple[str, str] | None) -> str:
    """The font file name a reference file ``name`` pairs with.

    Args:
        name: A file name in the reference folder, ``Inter-Bold.ttf``.
        rename: ``(OLD, NEW)`` of ``--rename``, or None: same name.
    """

    if rename is None or not name.startswith(rename[0]):
        return name
    return rename[1] + name[len(rename[0]):]


def _back_of(args: argparse.Namespace, font: Path) -> Path | None:
    """The back reference of ``font``: ``--back-reference``, or its file
    of the same name where that is a folder."""

    back = args.back_reference
    return back / font.name if back is not None and back.is_dir() else back


def run_folders(args: argparse.Namespace) -> int:
    """Diff every font of a folder against its partner; exit code."""

    fonts = {p.name: p for p in sorted(args.font.glob("*.ttf"))}
    refs = {paired_name(p.name, args.rename): p
            for p in sorted(args.reference.glob("*.ttf"))}
    if not fonts:
        print(f"no TTF in {args.font}", file=sys.stderr)
        return 2
    try:
        if args.accept:
            load_accept_rules(args.accept)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2

    out_dir = args.json or Path("build", "diff")
    pairs = sorted(fonts.keys() & refs.keys())
    start = time.perf_counter()
    workers = min(len(pairs), os.cpu_count() or 1) or 1
    with ProcessPoolExecutor(
        max_workers=workers, mp_context=multiprocessing.get_context("spawn"),
    ) as pool:
        jobs = {
            name: pool.submit(diff_one, fonts[name], refs[name], args.accept,
                              out_dir / f"{fonts[name].stem}.json",
                              _tolerances(args), args.examples,
                              args.promoted, args.rules, args.switch_back,
                              _back_of(args, fonts[name]), args.retag,
                              args.cut, args.aalt, args.declared)
            for name in pairs
        }
        results = {name: job.result() for name, job in jobs.items()}

    failed = [name for name, o in results.items() if not o.passed]
    for name in failed:
        print(results[name].summary, end="\n\n")
    for name, o in results.items():
        print(f"{'ok  ' if o.passed else 'FAIL'}  {name:<34} {o.line}")
    # A font in one folder only is a whole font added or dropped: a
    # report of its own, so every list names it.
    lonely = sorted(fonts.keys() ^ refs.keys())
    tolerances = _tolerances(args)
    back = args.rename[::-1] if args.rename else None
    for name in lonely:
        if name in fonts:
            side, present, folder = "font", fonts[name], args.font
            missing = args.reference / paired_name(name, back)
        else:
            side, present, folder = "reference", refs[name], args.reference
            missing = args.font / name
        lonely_report(present, missing, side, tolerances).write_json(
            out_dir / f"{present.stem}.json")
        print(f"FAIL  {present.name:<34} only in {folder}")

    print(f"\n{len(pairs) - len(failed)} of {len(pairs) + len(lonely)} fonts "
          f"pass in {time.perf_counter() - start:.1f}s; json: {out_dir}/")
    return 0 if not failed and not lonely else 1
