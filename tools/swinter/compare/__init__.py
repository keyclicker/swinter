"""``swinter compare``: a page to judge our font against others by eye.

Takes our fonts and one or more reference fonts, and writes a static
site where each reference lies over ours in a second colour: one glyph
large with its metric lines, the whole character set, sample texts
(Latin, Ukrainian and other Cyrillic, Greek), kerning pairs with their
numbers, and the weights against each other. The reader switches the
reference, the weight and the view, marks what he prefers and copies
the marks as text.

Each --ref is one reference, a family: per style, Roman and Italic,
either one variable font or the static files of its weights. A
collection (.ttc) counts as the fonts in it. A Narrow or Condensed next
to the family is left out, with a warning; two files of one style
name are refused: pass the files of one family then, not the folder.
The page opens with the first reference.

Fonts of different designs share no em, so the page scales the
reference: to our cap height (the default), to our x-height, or not at
all. With the weights linked, a reference follows ours to the weight
whose stems are as thick as ours; the page says which file that is.
Heights, stems, widths and kerning are measured here, with HarfBuzz.

The site is self-contained: open `index.html` from the file system or
serve the folder with any static server. No network, no build step.
Its `fonts/` and `facts/` are emptied on every run. It holds copies of
the reference fonts: a page built with fonts that must not be shared
stays on the machine.

Exit code: 0 when the site is written, 2 on bad input.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

from swinter.paths import build_dir, repo_root
from swinter.proof.fontset import FontSetError

from .family import Family, read_family
from .samples import all_pairs
from .site import Comparison, open_site, write_site


def add_parser(subparsers) -> None:
    """Register ``swinter compare``."""

    p = subparsers.add_parser(
        "compare",
        help="write a page that lays reference fonts over ours",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "--ref", type=Path, nargs="+", action="append", required=True,
        metavar="PATH", help="a reference: font files or folders; repeat "
        "it for each reference",
    )
    p.add_argument(
        "--font", type=Path, nargs="+", metavar="PATH",
        help="our fonts: files or folders (default: build/fonts/var)",
    )
    p.add_argument(
        "--pairs", action="append", default=[], metavar="TEXT",
        help='more kerning pairs, between spaces: "AV Ty r."',
    )
    p.add_argument(
        "-o", "--out", type=Path, metavar="DIR",
        help="where to write the site (default: build/compare)",
    )
    p.add_argument("--title", default="", help="page title")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Write the compare site; return the exit code."""

    start = time.perf_counter()
    try:
        # Defaults live in the checkout; explicit paths work anywhere.
        build = None if args.font and args.out else build_dir(repo_root())
    except FileNotFoundError as error:
        print(error, file=sys.stderr)
        return 2

    out = args.out or build / "compare"
    fonts_dir = open_site(out)
    try:
        ours = read_family("ours", args.font or [build / "fonts" / "var"],
                           fonts_dir)
        references = [read_family(f"r{n}", paths, fonts_dir)
                      for n, paths in enumerate(args.ref, start=1)]
    except FontSetError as error:
        # No page, so no copies of the fonts either.
        open_site(out)
        print(error, file=sys.stderr)
        return 2

    _name_apart(references)
    comparison = Comparison(ours, references, title=args.title,
                            pairs=all_pairs(args.pairs))
    index = write_site(comparison, out)

    for family in comparison.families:
        styles = ", ".join(
            f"{style} {_faces_line(faces)}"
            for style, faces in family.faces.items()
        )
        print(f"{family.id:<5} {family.name}: {styles}")
        for warning in family.warnings:
            print(f"      warning: {warning}")
    print(f"compare: {index}  ({time.perf_counter() - start:.1f} s)")
    return 0


def _faces_line(faces) -> str:
    """Say what serves a style: the axes, or the weights of the files."""

    if faces[0].variable:
        return "variable " + " ".join(
            f"{a.tag} {a.minimum:g}-{a.maximum:g}" for a in faces[0].font.axes)
    return " ".join(str(face.weight) for face in faces)


def _name_apart(families: list[Family]) -> None:
    """Number the families that share a name: the page lists names."""

    seen: dict[str, int] = {}
    for family in families:
        seen[family.name] = seen.get(family.name, 0) + 1
        if seen[family.name] > 1:
            family.name = f"{family.name} ({seen[family.name]})"
