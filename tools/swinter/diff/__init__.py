"""``swinter diff``: compare a font with a reference by behaviour.

What it compares, at every master location and named instance of both
`opsz` ends: glyph set and `cmap`; outlines and advances; shaping of
every character and of each feature on and off (`GSUB`, and `GPOS`
single positioning such as `cpsp`); kerning; every mark on every base;
`name`, `fvar`, `avar`, `STAT`, `MVAR`, `GDEF`, FeatureParams, `head`,
`hhea`, `OS/2`, `post`; component depth and USE_MY_METRICS. Every
`GSUB` and `GPOS` lookup of both fonts must be reached by a test. See
the modules for how each check works.

Exit code: 0 when every difference is accepted (or there is none) and
every accept rule accepted exactly its expected number, 1 otherwise, 2
on bad input.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .engine import (
    DEFAULT_COORD_TOLERANCE,
    DEFAULT_POSITION_TOLERANCE,
    run_diff,
)
from .report import load_accept_rules


def add_parser(subparsers) -> None:
    """Register ``swinter diff``."""

    p = subparsers.add_parser(
        "diff",
        help="compare a font with a reference by behaviour",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("font", type=Path, help="the font under test")
    p.add_argument("reference", type=Path, help="the font to match")
    p.add_argument(
        "--json", type=Path, metavar="PATH",
        help="where to write every difference "
        "(default: build/diff/<font name>.json)",
    )
    p.add_argument(
        "--accept", type=Path, metavar="TOML",
        help="known differences: [[accept]] tables with ids, hits, kind, "
        "cause, and optional detail and font (file stem)",
    )
    p.add_argument(
        "--tolerance", type=float, default=DEFAULT_COORD_TOLERANCE,
        metavar="UNITS",
        help="outline point tolerance in font units "
        f"(default {DEFAULT_COORD_TOLERANCE:g})",
    )
    p.add_argument(
        "--position-tolerance", type=float,
        default=DEFAULT_POSITION_TOLERANCE, metavar="UNITS",
        help="advance, kerning and offset tolerance in font units "
        f"(default {DEFAULT_POSITION_TOLERANCE:g})",
    )
    p.add_argument("--examples", type=int, default=5, metavar="N",
                   help="examples per check in the summary (default 5)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Compare, print the summary, write the JSON; return the exit code."""

    for path in (args.font, args.reference, args.accept):
        if path is not None and not path.is_file():
            print(f"not a file: {path}", file=sys.stderr)
            return 2

    try:
        rules = (load_accept_rules(args.accept, args.font.stem)
                 if args.accept else [])
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2

    report = run_diff(args.font, args.reference, args.tolerance,
                      args.position_tolerance)
    report.apply_accept_rules(rules)

    out = args.json or Path("build", "diff", f"{args.font.stem}.json")
    report.write_json(out)
    print(report.summary_text(args.examples))
    print(f"json: {out}")
    return 0 if report.passed else 1
