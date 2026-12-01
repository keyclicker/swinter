"""``swinter proof``: a page to judge a font change by eye.

Takes the fonts before and after a change, and optionally the JSON of
``swinter diff`` for them, and writes a static site: the same text in
both fonts side by side, overlaid in two colours or flipped; the
differences of the diff grouped by kind, each with examples; reading
text in English and Ukrainian, a size waterfall and the character set
with the changed glyphs marked.

The site is self-contained: open `index.html` from the file system or
serve the folder with any static server. No network, no build step.

A side is one or more font files or folders; Roman and Italic are
told apart by the fonts themselves. A diff JSON belongs to the style
whose "after" file it hashed. One made for other bytes is refused:
run ``swinter diff`` again after each build. So is one made with
tolerances (``--other-compiler``): the page lists every visual change,
and a tolerance hides some.

The static fonts' reports are required too, one for each static font
beside the after side's variable fonts (`fonts/static` next to
`fonts/var`), matched by hash like the others. The page draws no
static glyph yet, but states their counts, so a change to the static
fonts alone cannot pass for "nothing changed". Without them, only
--variable-only builds a page, and it says the static fonts were not
compared: never a page for a PR's list.

Exit code: 0 when the site is written, 2 on bad input.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

from swinter.diff.report import not_a_list
from swinter.paths import build_dir, repo_root

from .fontset import FontFile, FontSetError, find_fonts
from .site import Proof, static_row, write_site


def add_parser(subparsers) -> None:
    """Register ``swinter proof``."""

    p = subparsers.add_parser(
        "proof",
        help="write a page that compares two builds by eye",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--before", type=Path, nargs="+", required=True, metavar="PATH",
        help="the fonts before the change: files or folders",
    )
    p.add_argument(
        "--after", type=Path, nargs="+", metavar="PATH",
        help="the fonts after the change (default: build/fonts/var)",
    )
    p.add_argument(
        "--diff", type=Path, nargs="+", metavar="JSON",
        help="reports of `swinter diff AFTER BEFORE` (default: "
        "build/diff/<after font name>.json, where one fits)",
    )
    statics = p.add_mutually_exclusive_group()
    statics.add_argument(
        "--static-diff", type=Path, nargs="+", metavar="PATH",
        help="reports of `swinter diff` on the static fonts: files or "
        "folders (default: build/diff/static)",
    )
    statics.add_argument(
        "--variable-only", action="store_true",
        help="no static reports: the page says the static fonts were not "
        "compared; never for a PR's list",
    )
    p.add_argument(
        "-o", "--out", type=Path, metavar="DIR",
        help="where to write the site (default: build/proof)",
    )
    p.add_argument("--title", default="", help="page title")
    p.add_argument("--before-label", default="", metavar="TEXT",
                   help="name of the before side (default: its version)")
    p.add_argument("--after-label", default="", metavar="TEXT",
                   help="name of the after side (default: its version)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Write the proof site; return the exit code."""

    try:
        # Defaults live in the checkout; explicit paths work anywhere.
        build = None if args.after and args.out else build_dir(repo_root())
        out = args.out or build / "proof"
        before = find_fonts(args.before)
        after = find_fonts(args.after or [build / "fonts" / "var"])
        proof = Proof(before, after, title=args.title, labels={
            "before": args.before_label, "after": args.after_label,
        })
        if not proof.styles:
            raise FontSetError(
                f"no style on both sides: before has {sorted(before)}, "
                f"after has {sorted(after)}"
            )
        proof.reports = load_reports(args.diff, proof)
        if not args.variable_only:
            proof.static = load_static(args.static_diff, proof)
    except (FontSetError, FileNotFoundError) as error:
        print(error, file=sys.stderr)
        return 2

    for side, fonts in (("before", before), ("after", after)):
        for style in set(fonts) - set(proof.styles):
            proof.warnings.append(
                f"{style} is only in {side}, left out: {fonts[style].path}"
            )

    index = write_site(proof, out)

    for style in proof.styles:
        report = proof.reports.get(style)
        differences = "no diff data" if report is None else (
            f"{report['summary']['differences']} differences, "
            f"{report['summary']['open']} open"
        )
        print(f"{style:<7} {before[style].path} -> {after[style].path}: "
              f"{differences}")
    if proof.static is None:
        print("static  not compared (--variable-only): no PR's list")
    else:
        changed = [row for row in proof.static if row["open"]]
        print(f"static  {len(proof.static)} reports, "
              f"{sum(r['open'] for r in changed)} open differences in "
              f"{len(changed)} fonts; listed in the reports, not drawn")
    for warning in proof.warnings:
        print(f"warning: {warning}")
    print(f"proof: {index}")
    return 0


# ---------------------------------------------------------------------------
# Diff reports


def load_reports(paths: list[Path] | None,
                 proof: Proof) -> dict[str, dict[str, Any]]:
    """Return the diff report of each style that has one.

    Args:
        paths: Reports given on the command line. None looks for the
            default output of ``swinter diff``, `build/diff` under the
            working directory, and skips, with a warning, those that
            do not fit.
        proof: The fonts; warnings are added to it.

    Raises:
        FontSetError: A given report is unreadable or was made for
            other font files.
    """

    explicit = paths is not None
    if paths is None:
        folder = Path("build", "diff")
        paths = [folder / f"{font.path.stem}.json"
                 for font in proof.after.values()]
        paths = [path for path in paths if path.is_file()]

    reports: dict[str, dict[str, Any]] = {}
    for path in paths:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            style = _style_of(report, proof)
        except (OSError, ValueError, KeyError) as error:
            if explicit:
                raise FontSetError(f"{path}: {error}") from error
            proof.warnings.append(f"skipped {path}: {error}")
            continue
        reports[style] = report
    return reports


def _style_of(report: dict[str, Any], proof: Proof) -> str:
    """Return the style whose fonts ``report`` compared.

    Raises:
        ValueError: The report compared other files, or not exactly.
    """

    def match(fonts: dict[str, FontFile], key: str) -> str | None:
        sha = report[key]["sha256"]
        return next((s for s, f in fonts.items() if f.sha256 == sha), None)

    problem = not_a_list(report)
    if problem:
        raise ValueError(problem)
    style = match(proof.after, "font")
    if style is None:
        raise ValueError(
            f"made for other font bytes than the after side "
            f"({report['font']['path']}); run `swinter diff` again"
        )
    if match(proof.before, "reference") != style:
        raise ValueError(
            f"its reference ({report['reference']['path']}) is not the "
            f"{style} font of the before side"
        )
    return style


def load_static(paths: list[Path] | None,
                proof: Proof) -> list[dict[str, Any]]:
    """Return the rows of the static fonts' reports, for the page.

    A report belongs to the proof as a variable font's does, by the
    bytes it hashed: its font among the static fonts beside the after
    side's variable fonts (`fonts/static` next to `fonts/var`), its
    reference among those beside the before side's. Every static font
    of the after side needs one.

    Args:
        paths: Reports or folders of them; None is `build/diff/static`
            under the working directory.
        proof: The variable fonts, which say where the static ones are.

    Raises:
        FontSetError: A static font has no report, or a report is
            unreadable, no list of visual changes, or made for other
            fonts.
    """

    after, before = _static_fonts(proof.after), _static_fonts(proof.before)
    if not after:
        raise FontSetError(
            "no static fonts beside the after side's variable fonts: "
            "build with --static, or pass --variable-only for a page "
            "that is no PR's list"
        )

    paths = paths or [Path("build", "diff", "static")]
    files = [f for path in paths
             for f in (sorted(path.glob("*.json")) if path.is_dir()
                       else [path] if path.is_file() else [])]
    rows, reported = [], set()
    for path in files:
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            problem = not_a_list(report) or (
                None if report["font"]["sha256"] in after
                and report["reference"]["sha256"] in before
                else "made for other fonts than the static fonts beside "
                     "the two sides; run `swinter diff` again")
        except (OSError, ValueError, KeyError) as error:
            raise FontSetError(f"{path}: {error}") from error
        if problem:
            raise FontSetError(f"{path}: {problem}")
        reported.add(report["font"]["sha256"])
        rows.append(static_row(report, path))

    missing = sorted(p.name for sha, p in after.items() if sha not in reported)
    if missing:
        raise FontSetError(
            f"no static report for {len(missing)} fonts ({missing[0]}, "
            f"...) in {', '.join(map(str, paths))}: diff build/fonts/static "
            "against the base (README), or pass --variable-only for a page "
            "that is no PR's list"
        )
    return rows


def _static_fonts(fonts: dict[str, FontFile]) -> dict[str, Path]:
    """SHA-256 to file, of the static fonts beside a side's variable
    fonts."""

    folders = {f.path.parent.parent / "static" for f in fonts.values()}
    return {hashlib.sha256(p.read_bytes()).hexdigest(): p
            for folder in sorted(folders) if folder.is_dir()
            for p in sorted(folder.glob("*.ttf"))}
