"""``swinter render``: look at glyphs of the sources, no build needed.

Writes a PNG to look at and a JSON with the same glyphs as numbers,
and prints a summary. Glyphs are named by glyph name (R, one.ss01), by
character (я) or by code point (U+0457); --chars takes a string of
characters.

The picture, per glyph: the outline with its points (blue square:
corner, green dot: smooth, grey ring: off-curve, with handles), each
point's index, contour starts and directions (orange arrow),
components (teal, named), anchors (crimson), metric lines, alignment
zones (blue bands), guidelines, side bearings, rulers in font units.
Several glyphs or masters share one scale. --sheet draws many glyphs
small and filled instead.

Where to look:
  -m Regular,Black   masters by name; -m all for the six of a style
  --at wght=550      any location between the masters, interpolated
  --italic           the Italic sources
  --focus p14        zoom on point 14 (or --focus 300,1490); --span
                     sets the window width in units. Labels carry
                     coordinates from 1.6 px per unit, every unit has
                     a grid line from 6
  --cut y=745        measure ink along a line: stem widths, counters

What to compare with:
  --ref FONT         a reference font's glyph for the same character,
                     drawn in orange, scaled to the same units per em
                     (--ref-fit caps|xheight: to equal heights)
  --before REV       the same glyph at a git revision, or in another
                     sources folder, dashed red; moved points listed

The numbers (--json prints them, the .json file always has them):
points with type and the metric line they sit on, bounding box,
advance, side bearings, anchors, components, cuts, the commonest ink
width each way ("stems": honest for straight strokes, see
measure.stems), "checks": marks of bad snapping (off-grid, near-line,
almost-straight, missing-extreme, kink, tiny-segment), each ringed red
in the picture, and "view": where font units are in the PNG. Reference
fonts get no point list: they are for looking and measuring, never for
copying outlines.

Exit code: 0 when written, 2 on bad input.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from fontTools.misc.filenames import userNameToFileName

from swinter.axes import parse_location
from swinter.paths import build_dir, repo_root

from .checks import check_glyph
from .draw import Options, Panel, draw_page
from .measure import build_shape, compare, measure
from .overlay import FITS, Reference, before_overlay
from .sources import (
    Designspace,
    GlyphSource,
    Master,
    SourceError,
    open_tree,
)

SHEET_FROM = 13
"""Panels from which the page turns into a sheet by itself."""


def add_parser(subparsers) -> None:
    """Register ``swinter render``."""

    p = subparsers.add_parser(
        "render",
        help="draw glyphs from the sources: points, metrics, overlays",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument("glyphs", nargs="*", metavar="GLYPH",
                   help="glyph name, character or U+XXXX")
    p.add_argument("--chars", default="", metavar="TEXT",
                   help="every character of TEXT, as glyphs")

    where = p.add_argument_group("where to look")
    where.add_argument(
        "-m", "--master", default="", metavar="NAME[,NAME]",
        help="masters: Thin, Regular, Black, DisplayThin, Display, "
        "DisplayBlack, or all (default: Regular)")
    where.add_argument(
        "--at", action="append", default=[], metavar="AXIS=N[,AXIS=N]",
        help="an interpolated location, e.g. wght=550,opsz=20; "
        "repeatable")
    where.add_argument("--italic", action="store_true",
                       help="the Italic sources instead of the Roman")
    where.add_argument(
        "--sources", type=Path, metavar="DIR",
        help="the sources folder (default: sources/ of the checkout)")
    where.add_argument(
        "--focus", metavar="pN|X,Y",
        help="zoom on point N of each glyph, or on a position")
    where.add_argument(
        "--span", type=float, default=160.0, metavar="UNITS",
        help="width of the --focus window in font units (default 160)")
    where.add_argument(
        "--cut", action="append", default=[], metavar="y=N|x=N",
        help="measure ink along a horizontal (y=) or vertical (x=) "
        "line; repeatable")

    other = p.add_argument_group("what to compare with")
    other.add_argument("--ref", type=Path, metavar="FONT",
                       help="a reference font (TTF, OTF) to overlay")
    other.add_argument("--ref-at", default="", metavar="AXIS=N[,AXIS=N]",
                       help="location of a variable reference font")
    other.add_argument(
        "--ref-fit", choices=FITS, default="upm",
        help="scale the reference to the same em, cap height or "
        "x-height (default: upm)")
    other.add_argument(
        "--ref-align", choices=("origin", "left", "center"),
        default="origin",
        help="put glyph origins, left ink edges or advance centres "
        "together (default: origin)")
    other.add_argument(
        "--ref-char", metavar="CHAR",
        help="the reference's character, for a glyph without a code "
        "point (one.ss01)")
    other.add_argument(
        "--before", metavar="REV|DIR",
        help="overlay the glyph from a git revision or from another "
        "sources folder")

    out = p.add_argument_group("output")
    out.add_argument("--sheet", action="store_true",
                     help="small filled glyphs, for many at once "
                     f"(automatic from {SHEET_FROM} panels)")
    out.add_argument("--columns", type=int, metavar="N",
                     help="panels per row (default: what fits best)")
    out.add_argument("--size", type=int, default=1560, metavar="PX",
                     help="largest width and height of the PNG "
                     "(default 1560)")
    out.add_argument("--no-labels", action="store_true",
                     help="leave out the point index labels")
    out.add_argument("--no-checks", action="store_true",
                     help="skip the snapping checks")
    out.add_argument("--points", action="store_true",
                     help="print the point table of every glyph")
    out.add_argument("--json", action="store_true",
                     help="print the JSON instead of the summary")
    out.add_argument(
        "-o", "--out", type=Path, metavar="PNG",
        help="where to write the PNG; the JSON goes next to it "
        "(default: build/render/<glyphs>.png)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Render the requested glyphs; return the exit code."""

    start = time.perf_counter()
    try:
        root = repo_root()
        report, canvas = render(args, root)
    except (SourceError, FileNotFoundError, ValueError) as error:
        print(f"swinter render: {error}", file=sys.stderr)
        return 2
    drawn = time.perf_counter()

    png = args.out or default_output(root, report)
    canvas.save(png)
    report["png"] = str(png)
    report["size"] = [canvas.width, canvas.height]
    done = time.perf_counter()
    report["seconds"] = {
        "read, measure, lay out": round(drawn - start, 3),
        "rasterize, write": round(done - drawn, 3),
        "total": round(done - start, 3),
    }
    json_path = png.with_suffix(".json")
    text = json.dumps(report, indent=1, ensure_ascii=False)
    json_path.write_text(text + "\n", encoding="utf-8")

    if args.json:
        print(text)
    else:
        print(summary(report, args.points))
        print(f"json  {json_path}")
    return 0


def default_output(root: Path, report: dict) -> Path:
    """Return ``build/render/<glyphs>[@<sources>].png``.

    Glyph names become file names the UFO way (``A`` is ``A_``), so
    ``a`` and ``A`` stay apart on file systems that ignore case.
    """

    names = list(dict.fromkeys(g["glyph"] for g in report["glyphs"]))
    stem = "-".join(userNameToFileName(n) for n in names[:6])
    if len(names) > 6:
        stem += f"-and-{len(names) - 6}-more"
    labels = list(dict.fromkeys(g["master"] for g in report["glyphs"]))
    if labels != ["Regular"]:
        stem += "@" + "+".join(
            label.replace(" ", "").replace("=", "") for label in labels[:6])
    return build_dir(root) / "render" / f"{stem}.png"


# ---------------------------------------------------------------------------
# From arguments to panels


def parse_cuts(specs: list[str]) -> list[tuple[str, float]]:
    """Parse ``y=745`` and ``x=300`` into ``(axis, at)``.

    Raises:
        ValueError: Anything else.
    """

    cuts = []
    for spec in specs:
        axis, _, value = spec.partition("=")
        try:
            if axis not in ("x", "y"):
                raise ValueError
            cuts.append((axis, float(value)))
        except ValueError:
            raise ValueError(
                f"not a cut: {spec!r}, write y=745 or x=300") from None
    return cuts


def resolve_glyphs(space: Designspace, names: list[str], chars: str
                   ) -> list[str]:
    """Turn glyph names, characters and code points into glyph names.

    Raises:
        SourceError: A glyph or character the sources do not have.
    """

    master = space.default
    by_codepoint: dict[int, str] | None = None

    def lookup(codepoint: int, shown: str) -> str:
        nonlocal by_codepoint
        if by_codepoint is None:
            by_codepoint = master.unicodes()
        if codepoint not in by_codepoint:
            raise SourceError(
                f"no glyph for {shown} (U+{codepoint:04X}) in the sources")
        return by_codepoint[codepoint]

    out = []
    for name in names:
        upper = name.upper()
        if master.has(name):
            out.append(name)
        elif upper.startswith("U+") and _is_hex(name[2:]):
            out.append(lookup(int(name[2:], 16), name))
        elif len(name) == 1:
            out.append(lookup(ord(name), repr(name)))
        else:
            raise SourceError(
                f"no glyph {name!r} in the sources; a string of "
                "characters goes into --chars")
    out += [lookup(ord(c), repr(c)) for c in chars if not c.isspace()]
    if not out:
        raise SourceError("name at least one glyph, or give --chars")
    return out


def _is_hex(text: str) -> bool:
    try:
        int(text, 16)
    except ValueError:
        return False
    return True


def pick_sources(space: Designspace, masters: str, at: list[str]
                 ) -> list[GlyphSource]:
    """Return the masters and locations asked for, masters first."""

    names = [n for n in masters.split(",") if n]
    if not names and not at:
        names = ["Regular"]
    out: list[GlyphSource] = []
    for name in names:
        if name.lower() == "all":
            out += sorted(space.masters,
                          key=lambda m: sorted(m.location.items()))
        else:
            out.append(space.master(name))
    out += [space.at(parse_location(text)) for text in at]
    return out


def render(args: argparse.Namespace, root: Path):
    """Build the report and the canvas for one command line.

    Returns:
        ``(report, canvas)``: the JSON-ready numbers and the drawn,
        not yet rasterized page.

    Raises:
        SourceError: The sources cannot give what was asked for.
        ValueError: A malformed option.
    """

    folder = args.sources or root / "sources"
    if not folder.is_dir():
        raise SourceError(f"no sources folder at {folder}")
    space = Designspace(open_tree(root, folder, None), args.italic,
                        _shown(folder, root))
    names = resolve_glyphs(space, args.glyphs, args.chars)
    sources = pick_sources(space, args.master, args.at)
    cuts = parse_cuts(args.cut)

    reference = None
    if args.ref:
        reference = Reference(args.ref, parse_location(args.ref_at),
                              args.ref_fit, args.ref_align)
    before = None
    if args.before:
        other = Path(args.before)
        if other.is_dir():
            read, origin = open_tree(root, other, None), str(other)
        else:
            read = open_tree(root, folder, args.before)
            origin = f"{args.before}:{_shown(folder, root)}"
        before = Designspace(read, args.italic, origin)

    count = len(names) * len(sources)
    sheet = args.sheet or (count >= SHEET_FROM and not args.focus)
    panels = [
        _panel(args, name, source, cuts, reference, before,
               show_source=not sheet or len(sources) > 1)
        for name in names for source in sources
    ]
    columns = args.columns
    if columns is None and len(names) > 1 and len(sources) > 1:
        columns = len(sources)
    elif columns is None and len(names) == 1:
        columns = _master_columns(sources)
    canvas = draw_page(panels, Options(
        sheet=sheet, size=args.size, span=args.span, columns=columns,
        labels=not args.no_labels,
    ))
    report = {
        "look": "sheet" if sheet else "detail",
        "glyphs": [panel.data for panel in panels],
    }
    return report, canvas


def _shown(path: Path, root: Path) -> str:
    """Return ``path`` relative to the checkout when it is inside."""

    resolved = path.resolve()
    if resolved.is_relative_to(root):
        return resolved.relative_to(root).as_posix()
    return str(path)


def _master_columns(sources: list[GlyphSource]) -> int | None:
    """Return the columns that put weights side by side, sizes below.

    Only when the sources form a full weight by optical size grid, as
    ``-m all`` does; None otherwise.
    """

    weights = sorted({s.location.get("wght") for s in sources})
    sizes = sorted({s.location.get("opsz") for s in sources})
    full = [(o, w) for o in sizes for w in weights]
    have = [(s.location.get("opsz"), s.location.get("wght"))
            for s in sources]
    return len(weights) if have == full and len(sizes) > 1 else None


def _panel(args, name: str, source: GlyphSource, cuts, reference, before,
           show_source: bool) -> Panel:
    """Measure one glyph at one source and gather its overlays.

    ``show_source`` puts the master's name into the title; a sheet of
    one master has no room to repeat it under every glyph.
    """

    if not source.has(name):
        raise SourceError(f"{source.label} has no glyph {name!r}")
    glyph = source.glyph(name)
    shape = build_shape(source, name)
    data = measure(source, shape, cuts)
    if shape.missing:
        data["missingComponents"] = shape.missing
    if not args.no_checks:
        data["checks"] = check_glyph(glyph, source.metrics,
                                     grid=isinstance(source, Master))

    overlays = []
    if reference is not None:
        char = args.ref_char or (
            chr(glyph.unicodes[0]) if glyph.unicodes else None)
        overlay = char and reference.overlay(
            ord(char), source.metrics, glyph.advance, shape.box, cuts)
        if overlay:
            overlay.data["difference"] = compare(data, overlay.data,
                                                 points=False)
            data["reference"] = overlay.data
            overlays.append(overlay)
        else:
            data["reference"] = {
                "font": reference.name,
                "missing": "no character to look up, give --ref-char"
                if not char else f"the font has no {char!r}",
            }
    if before is not None:
        twin = (before.master(source.label) if isinstance(source, Master)
                else before.at(source.location))
        overlay = before_overlay(twin, name, args.before, cuts)
        if overlay:
            data["before"] = {
                "source": overlay.data["source"],
                "advance": overlay.data["advance"],
                "bbox": overlay.data["bbox"],
                "cuts": overlay.data["cuts"],
                "difference": compare(data, overlay.data),
            }
            overlays.append(overlay)
        else:
            data["before"] = {"missing": f"{args.before} has no {name}"}

    focus = None
    if args.focus:
        focus = _focus_point(args.focus, glyph)
    codes = " ".join(data["unicodes"])
    title = "  ".join(filter(None, [name, codes, show_source
                                    and source.label]))
    return Panel(glyph, shape, source.metrics, data, title, overlays, focus)


def _focus_point(spec: str, glyph) -> tuple[float, float]:
    """Resolve ``p14`` or ``300,1490`` to a position.

    Raises:
        ValueError: Not a point of this glyph, or not two numbers.
    """

    points = [p for contour in glyph.contours for p in contour]
    if spec[:1] in "pP" and spec[1:].isdigit():
        index = int(spec[1:])
        if index >= len(points):
            raise ValueError(
                f"{glyph.name} has points 0..{len(points) - 1}, no {spec}")
        return (points[index].x, points[index].y)
    try:
        x, y = (float(v) for v in spec.split(","))
    except ValueError:
        raise ValueError(
            f"not a focus: {spec!r}, write p14 or 300,1490") from None
    return (x, y)


# ---------------------------------------------------------------------------
# The summary


def summary(report: dict, points: bool) -> str:
    """Return the report as text: the numbers an agent reads first."""

    lines = []
    for g in report["glyphs"]:
        lines.append("  ".join(filter(None, [
            g["glyph"], " ".join(g["unicodes"]), g["master"], g["source"],
        ])))
        lines.append(
            f"  advance {g['advance']}  lsb {g['lsb']}  rsb {g['rsb']}  "
            f"bbox {_box(g['bbox'])}")
        contours = ", ".join(
            f"{len(c['points'])} points {c['direction']} "
            f"[{_box(c['bbox'])}]" for c in g["contours"])
        if contours:
            lines.append(f"  contours {len(g['contours'])}: {contours}")
        for c in g["components"]:
            offset = c["transform"][4:]
            lines.append(f"  component {c['base']}  offset {offset[0]},"
                         f"{offset[1]}  bbox {_box(c['bbox'])}")
        if g["anchors"]:
            lines.append("  anchors  " + "  ".join(
                f"{a['name']} {a['x']},{a['y']}" for a in g["anchors"]))
        lines.append(f"  stems  {_stems(g['stems'])}")
        lines += [f"  {_cut(c)}" for c in g["cuts"]]

        ref = g.get("reference")
        if ref and "missing" in ref:
            lines.append(f"  reference {ref['font']}: {ref['missing']}")
        elif ref:
            lines.append(
                f"  reference {ref['font']} {ref['glyph']} (x{ref['scale']}"
                f", {ref['fit']}): advance {ref['advance']}  lsb "
                f"{ref['lsb']}  rsb {ref['rsb']}  bbox {_box(ref['bbox'])}")
            lines.append("    contours  " + "  ".join(
                f"[{_box(c['bbox'])}]" for c in ref["contours"]))
            lines.append(f"    stems  {_stems(ref['stems'])}")
            lines += [f"    {_cut(c)}" for c in ref["cuts"]]
            lines.append(f"    ours minus reference: "
                         f"{_difference(ref['difference'])}")
        old = g.get("before")
        if old and "missing" in old:
            lines.append(f"  before: {old['missing']}")
        elif old:
            lines.append(f"  before {old['source']}: "
                         f"{_difference(old['difference'])}")
            for move in old["difference"].get("moved", ())[:12]:
                lines.append(
                    f"    p{move['i']} {move['from'][0]},{move['from'][1]}"
                    f" -> {move['to'][0]},{move['to'][1]}")

        found = g.get("checks", [])
        if found:
            lines.append(f"  findings {len(found)}:")
            for f in found:
                where = f"p{f['i']} " if "i" in f else ""
                lines.append(f"    {f['kind']:<16}{where}{f['message']}")
        if points:
            lines += _point_table(g)

    w, h = report["size"]
    t = report["seconds"]
    lines.append(f"png   {report['png']}  {w}x{h}, {report['look']}, "
                 f"{t['total']:.2f}s (rasterize and write "
                 f"{t['rasterize, write']:.2f}s)")
    return "\n".join(lines)


def _box(box: list | None) -> str:
    return "none" if box is None else " ".join(str(v) for v in box)


def _stems(stems: dict) -> str:
    parts = []
    for key, name in (("v", "vertical"), ("h", "horizontal")):
        s = stems.get(key)
        parts.append(f"{name} none" if s is None else
                     f"{name} {s['width']} ({round(s['share'] * 100)}% "
                     "of ink runs)")
    return "  ".join(parts)


def _cut(cut: dict) -> str:
    runs = "  ".join(
        f"{a}..{b} ({w})"
        for (a, b), w in zip(cut["ink"], cut["widths"], strict=True))
    return f"cut {cut['axis']}={cut['at']}: ink {runs or 'none'}"


def _difference(diff: dict) -> str:
    parts = [f"{key} {diff[key]:+}" for key in ("advance", "lsb", "rsb")
             if key in diff]
    if "bbox" in diff:
        parts.append("bbox " + " ".join(f"{v:+}" for v in diff["bbox"]))
    if "moved" in diff:
        far = max(m["distance"] for m in diff["moved"])
        parts.append(f"{len(diff['moved'])} points moved, up to {far}")
    if "structure" in diff:
        parts.append(diff["structure"])
    if "anchors" in diff:
        parts.append("anchors " + ", ".join(diff["anchors"]))
    return "  ".join(parts) or "no difference"


def _point_table(g: dict) -> list[str]:
    lines = ["     i  contour.point       x        y  type      on"]
    for c in g["contours"]:
        for k, p in enumerate(c["points"]):
            kind = p["type"] + (" smooth" if p.get("smooth") else "")
            lines.append(
                f"  {p['i']:>4}  {c['contour']:>4}.{k:<8} {p['x']:>8} "
                f"{p['y']:>8}  {kind:<14}{p.get('on', '')}".rstrip())
    return lines
