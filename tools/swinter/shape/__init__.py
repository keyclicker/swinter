"""``swinter shape``: see how a built font sets a text.

`hb-shape` and `hb-view` in one: prints what HarfBuzz makes of each
text (glyph names, clusters, advances, offsets, the script, language
and direction it used) and writes a PNG of the text as the font sets
it, with a JSON of the same numbers next to it.

Each TEXT is one line; \\uXXXX in it is that code point, for
characters that are hard to type or to tell apart: "з\\u02BCї". -u gives
a whole line as code points: -u 0437,02BC,0457. Put the TEXTs together,
before the options. The font is
build/fonts/var/SwinterVariable.ttf unless --font says otherwise: run
`swinter build` first, the picture shows the build, not the sources.

  --at wght=700      a location on the axes; repeat it and each
                     text gets a strip per location, side by side
  --features LIST    as hb-shape: ss01,-kern,cv05=2
  --script, --language, --direction
                     override what HarfBuzz guesses from the text;
                     the language is a BCP 47 tag such as uk or sr
  --ref FONT         the same texts in a second font: an older build,
                     or a reference font. Each pair gets an overlay
                     strip (blue over orange), and the clusters that
                     differ (glyphs, advance, offset, outline) are
                     listed and underlined in red

The "gap" column is the least horizontal distance between the ink of a
glyph and of the next one, over the heights where both have ink: zero
or less means they touch.

In the picture: marks are purple, a missing glyph (.notdef) is red,
ticks show where each advance starts, glyph names stand below, a red
arrow marks two glyphs whose ink touches.

Exit code: 0 when written, 2 on bad input.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

from swinter.axes import parse_location
from swinter.build import TARGETS
from swinter.paths import build_dir, fonts_dir, repo_root

from .draw import draw_lines
from .shaper import (
    Line,
    ShapeError,
    check_location,
    compare,
    open_font,
    parse_features,
    shape_line,
)

ESCAPE = re.compile(r"\\u([0-9A-Fa-f]{4})|\\U([0-9A-Fa-f]{8})")
"""A code point written out in a TEXT argument."""

DEFAULT_FONTS = {
    italic: f"{target.name}.ttf"
    for italic, target in zip((False, True), TARGETS, strict=True)
}
"""The built variable font of each style, by "is italic"."""


def add_parser(subparsers) -> None:
    """Register ``swinter shape``."""

    p = subparsers.add_parser(
        "shape",
        help="shape text with a built font: glyphs, positions, a PNG",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("texts", nargs="*", metavar="TEXT",
                   help="a line of text, \\uXXXX allowed; several give "
                   "several strips")
    p.add_argument(
        "-u", "--unicodes", action="append", default=[],
        metavar="HEX[,HEX]",
        help="a line of text as code points, e.g. 0437,02BC,0457; "
        "repeatable")
    p.add_argument("--font", type=Path, metavar="FONT",
                   help="the font to shape with (default: the built "
                   "variable font)")
    p.add_argument("--italic", action="store_true",
                   help="the built Italic instead of the Roman")
    p.add_argument(
        "--at", action="append", default=[], metavar="AXIS=N[,AXIS=N]",
        help="a location, e.g. wght=700,opsz=32; repeatable")
    p.add_argument("--features", default="", metavar="LIST",
                   help="features to set: ss01,-kern,cv05=2")
    p.add_argument("--script", metavar="TAG",
                   help="ISO 15924 script, e.g. Cyrl (default: guessed)")
    p.add_argument("--language", metavar="TAG",
                   help="BCP 47 language, e.g. uk (default: none)")
    p.add_argument("--direction", choices=("ltr", "rtl"),
                   help="text direction (default: from the script)")
    p.add_argument("--ref", type=Path, metavar="FONT",
                   help="a second font to set the same texts in")
    p.add_argument(
        "--ref-at", action="append", default=[], metavar="AXIS=N[,AXIS=N]",
        help="location of the second font, one per --at (default: the "
        "same location, for the axes it has)")
    p.add_argument("--size", type=int, default=240, metavar="PX",
                   help="pixels per em (default 240; less when a line "
                   "would not fit)")
    p.add_argument("--width", type=int, default=1560, metavar="PX",
                   help="largest width of the PNG (default 1560)")
    p.add_argument("--json", action="store_true",
                   help="print the JSON instead of the tables")
    p.add_argument(
        "-o", "--out", type=Path, metavar="PNG",
        help="where to write the PNG; the JSON goes next to it "
        "(default: build/shape/<text>.png)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Shape, draw and report; return the exit code."""

    start = time.perf_counter()
    try:
        rows = shape_rows(args)
    except (ShapeError, FileNotFoundError, ValueError) as error:
        print(f"swinter shape: {error}", file=sys.stderr)
        return 2
    shaped = time.perf_counter()

    canvas = draw_lines(rows, max(1, len(args.at)), args.size, args.width)
    png = args.out or default_output(rows[0][0].text)
    canvas.save(png)
    done = time.perf_counter()

    report = {
        "lines": [line.to_json() for row in rows for line in row],
        "png": str(png),
        "size": [canvas.width, canvas.height],
        "seconds": {"shape": round(shaped - start, 3),
                    "draw, write": round(done - shaped, 3),
                    "total": round(done - start, 3)},
    }
    json_path = png.with_suffix(".json")
    text = json.dumps(report, indent=1, ensure_ascii=False)
    json_path.write_text(text + "\n", encoding="utf-8")

    if args.json:
        print(text)
    else:
        for row in rows:
            for line in row:
                print(table(line), end="\n\n")
        print(f"png   {png}  {canvas.width}x{canvas.height}, "
              f"{done - start:.2f}s (shape {shaped - start:.2f}s)")
        print(f"json  {json_path}")
    return 0


def default_output(text: str) -> Path:
    """Return ``build/shape/<text>.png``, the text as a safe file name.

    ASCII letters and digits stay, every other character becomes its
    code point: ``зʼї`` is ``u0437-u02BC-u0457``.
    """

    parts = []
    for char in text[:12]:
        if char.isascii() and char.isalnum():
            if parts and not parts[-1].startswith("u"):
                parts[-1] += char
            else:
                parts.append(char)
        else:
            parts.append(f"u{ord(char):04X}")
    stem = "-".join(parts) or "empty"
    return build_dir(repo_root()) / "shape" / f"{stem}.png"


def unescape(text: str) -> str:
    """Replace ``\\uXXXX`` and ``\\UXXXXXXXX`` by their characters."""

    return ESCAPE.sub(lambda m: chr(int(m[1] or m[2], 16)), text)


def parse_unicodes(spec: str) -> str:
    """Turn ``0437,02BC,0457`` (``U+`` allowed) into text.

    Raises:
        ShapeError: Not hexadecimal code points.
    """

    try:
        return "".join(
            chr(int(part.strip().upper().removeprefix("U+"), 16))
            for part in spec.replace(" ", ",").split(",") if part.strip()
        )
    except (ValueError, OverflowError):
        raise ShapeError(
            f"not code points: {spec!r}, write 0437,02BC,0457") from None


def shape_rows(args: argparse.Namespace) -> list[list[Line]]:
    """Shape every text at every location, in one or two fonts.

    Returns:
        One row per text and location: the line, and with --ref the
        same text in the second font, already compared.

    Raises:
        ShapeError: Bad input; the message says what.
    """

    texts = [*(unescape(t) for t in args.texts),
             *(parse_unicodes(u) for u in args.unicodes)]
    if not any(texts):
        raise ShapeError("give a text, or code points with -u")
    path = args.font or (fonts_dir(repo_root()) / "var"
                         / DEFAULT_FONTS[args.italic])
    font = open_font(path)
    ref = open_font(args.ref) if args.ref else None
    features = parse_features(args.features)
    locations = [parse_location(text) for text in args.at] or [{}]
    ref_locations = [parse_location(text) for text in args.ref_at]
    if ref_locations and ref is None:
        raise ShapeError("--ref-at needs --ref")
    if ref_locations and len(ref_locations) != len(locations):
        raise ShapeError("give one --ref-at per --at, or none")
    label, ref_label = path.stem, args.ref.stem if args.ref else ""
    if label == ref_label:
        label, ref_label = f"{label} (font)", f"{ref_label} (ref)"

    rows = []
    for text in filter(None, texts):
        for number, location in enumerate(locations):
            line = shape_line(
                font, label, text, check_location(font, location),
                features, args.script, args.language, args.direction)
            row = [line]
            if ref is not None:
                where = (ref_locations[number] if ref_locations
                         else location)
                other = shape_line(
                    ref, ref_label, text, check_location(ref, where),
                    features, args.script, args.language, args.direction)
                compare(line, other)
                row.append(other)
            rows.append(row)
    return rows


def table(line: Line) -> str:
    """Return one shaped line as a table, a glyph per row."""

    where = " ".join(f"{t}={v:g}" for t, v in line.location.items())
    codes = " ".join(f"U+{ord(c):04X}" for c in line.text)
    features = ",".join(
        f"{t}={v}" for t, v in line.features.items()) or "default"
    out = [
        "  ".join(filter(None, [line.label, where, repr(line.text)])),
        f"  {codes}",
        f"  script {line.script}  language {line.language or '-'}  "
        f"direction {line.direction}  features {features}  "
        f"upem {line.upem}  advance {line.advance}",
        "    #  cl  char      glyph                      gid  advance"
        "     dx     dy      x    gap",
    ]
    for g in line.glyphs:
        char = line.text[g.cluster]
        shown = char if char.isprintable() and not g.mark else " "
        notes = [n for n, on in (("mark", g.mark), ("NOTDEF", g.notdef))
                 if on]
        if g.gap is not None and g.gap <= 0:
            notes.append("touches the next glyph")
        gap = "" if g.gap is None else f"{g.gap:.0f}"
        if g.cluster in line.differs:
            notes.append("differs: " + ", ".join(line.differs[g.cluster]))
        out.append(
            f"  {g.index:>3} {g.cluster:>3}  {shown} U+{ord(char):04X}  "
            f"{g.name:<24} {g.gid:>5}  {g.advance:>7} {g.dx:>6} {g.dy:>6} "
            f"{g.x:>6} {gap:>6}  {'; '.join(notes)}".rstrip())
    return "\n".join(out)
