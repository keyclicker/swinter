"""``swinter lab``: Inter's lab page, on the fonts of the last build.

A page to try the fonts by hand: any text at any size, weight and
optical size, Roman or Italic, the variable or the static fonts, each
feature of the font switched on or off, a sample text from Inter's
lab or your own. Its settings live in the URL, so a view can be kept
as a bookmark.

The page is Inter's own lab, from Inter's `docs/lab/`: its fonts and
feature list now come from the build, see `assets/font-files.js`.

The site is self-contained, as the other pages are: open `index.html`
from the file system or serve the folder with any static server. No
network, no build step. Its `fonts/` is emptied on every run: build,
run `swinter lab` again and reload the page.

Exit code: 0 when the site is written, 2 on bad input.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path
from typing import Any

from fontTools.ttLib import TTFont

from swinter.page import write_assets, write_script
from swinter.paths import build_dir, fonts_dir, repo_root
from swinter.proof.fontset import FontFile, FontSetError, font_files, read_font

ASSETS = (
    "index.html", "lab.css", "font-files.js", "samples.js",
    "minimize.svg", "minimize-black.svg", "popup.svg", "popup-black.svg",
    "reset.svg", "reset-black.svg", "settings.svg", "settings-black.svg",
)
"""Static files of the page, copied from the package."""

KINDS = ("var", "static")
"""Font folders of a build, in the order the page lists them."""

SUFFIXES = (".woff2", ".ttf")
"""Font files the page loads, most preferred first: smaller is faster."""


def add_parser(subparsers) -> None:
    """Register ``swinter lab``."""

    p = subparsers.add_parser(
        "lab",
        help="write Inter's lab page for the built fonts",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "-o", "--out", type=Path, metavar="DIR",
        help="where to write the site (default: build/lab)",
    )
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Write the lab site; return the exit code."""

    try:
        root = repo_root()
        fonts = {kind: _built(fonts_dir(root) / kind) for kind in KINDS}
    except (FileNotFoundError, FontSetError) as error:
        print(error, file=sys.stderr)
        return 2
    if not fonts["var"]:
        print("no variable fonts: run `swinter build` first",
              file=sys.stderr)
        return 2

    index = write_site(fonts, args.out or build_dir(root) / "lab")
    for kind in KINDS:
        print(f"{kind:<6} {len(fonts[kind])} fonts")
    if not fonts["static"]:
        print("       the static fonts are missing: `swinter build "
              "--static` for them")
    print(f"lab: {index}")
    return 0


def _built(folder: Path) -> list[FontFile]:
    """Return the fonts in a folder of the build; none if it is missing."""

    if not folder.is_dir():
        return []
    return [read_font(file) for file in font_files([folder], SUFFIXES)]


# ---------------------------------------------------------------------------
# Writing


def write_site(fonts: dict[str, list[FontFile]], out: Path) -> Path:
    """Copy the page and the fonts into ``out``; return `index.html`.

    Args:
        fonts: The fonts by kind, see `KINDS`; at least one variable.
        out: The site folder; created if missing. Its `fonts/` is
            emptied, nothing else in it is touched.
    """

    shutil.rmtree(out / "fonts", ignore_errors=True)
    for kind in KINDS:
        (out / "fonts" / kind).mkdir(parents=True)
        for font in fonts[kind]:
            shutil.copyfile(font.path, out / "fonts" / kind / font.path.name)

    index = write_assets(out, "swinter.lab", ASSETS, sheet=False)
    write_script(out / "data.js", "window.LAB = {};", page_data(fonts))
    return index


def page_data(fonts: dict[str, list[FontFile]]) -> dict[str, Any]:
    """Return what the page reads as `window.LAB`.

    The features are the first variable font's: the static fonts are
    cut from the variable ones and keep their features.
    """

    return {
        "var": [_face(font, "var") for font in fonts["var"]],
        "static": [_face(font, "static") for font in fonts["static"]],
        "features": [
            {"tag": f.tag, "name": f.name, "default": f.default}
            for f in fonts["var"][0].features
        ],
    }


def _face(font: FontFile, kind: str) -> dict[str, Any]:
    """Return one `@font-face` of the page: file, style, weight."""

    os2 = TTFont(font.path, lazy=True)["OS/2"]
    wght = {axis.tag: axis for axis in font.axes}.get("wght")
    weight = (f"{wght.minimum:g} {wght.maximum:g}" if wght
              else str(os2.usWeightClass))

    # The hash tells the browser a rebuilt font from the one it cached.
    return {
        "url": f"fonts/{kind}/{font.path.name}?{font.sha256[:12]}",
        "italic": font.style == "italic",
        "display": font.family.endswith(" Display"),
        "weight": weight,
    }
