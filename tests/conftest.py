"""Shared fixtures: a tiny variable font built in memory.

The test font has a `wght` axis (400-700), two masters, a `kern` pair,
an `ss01` alternate, a `cv01` with a UI label, a `cpsp` single
positioning, a mark with an anchor and an unencoded composite: enough
to exercise every check of ``swinter diff`` without the real fonts.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pytest
from fontTools.designspaceLib import (
    AxisDescriptor,
    DesignSpaceDocument,
    InstanceDescriptor,
    SourceDescriptor,
)
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTFont
from fontTools.varLib import build as build_variable

UPEM = 1000
NAMES = {
    "A": "A", "V": "V", "a": "a", "a.ss01": "a.ss01",
    "acutecomb": "acutecomb",
}
COMPOSITES = ["acute.cmp", "aacute"]


@dataclass(frozen=True)
class Options:
    """What a test font varies; the defaults build the base font.

    Attributes:
        kern: Kerning of ``AV``.
        names: Glyph renames, e.g. ``{"a.ss01": "a.alt"}``.
        wide_a: Extra width of the ``a`` box, an outline change.
        wide_alt: Same for ``a.ss01``, a glyph without a code point.
        cpsp: Advance that `cpsp` adds to ``A``.
        cv01_label: The `cv01` UI label.
        nested: Build ``aacute`` from ``acute.cmp``, itself a component
            of ``acutecomb``: same outline, component depth 2.
        dead_lookup: Add a GSUB lookup that no feature uses.
        overlap: Draw ``V`` as two overlapping boxes.
        second_alt: Add ``a.ss02``, an alternate that `ss02` gives.
        drop_alt: With ``second_alt``: delete ``a.ss01``, and `ss01` and
            `cv01` give ``a.ss02`` instead, as `aalt` falls back to the
            next alternate when one is deleted.
        extra: More glyphs, each a box: ``(name, code point or None)``.
        fea: More feature code, after the rest.
    """

    kern: int = -80
    names: tuple[tuple[str, str], ...] = ()
    wide_a: int = 0
    wide_alt: int = 0
    cpsp: int = 10
    cv01_label: str = "Alternate a"
    nested: bool = False
    dead_lookup: bool = False
    overlap: bool = False
    second_alt: bool = False
    drop_alt: bool = False
    extra: tuple[tuple[str, int | None], ...] = ()
    fea: str = ""


def pytest_addoption(parser) -> None:
    """``--write-switches``: rewrite `tests/switches/` from the built
    fonts, for a change to a switch on purpose (`test_switches`);
    ``--write-refits``: rewrite `tests/refits/` from the sources, for a
    refit of a composed glyph on purpose (`test_sources`);
    ``--write-twins``: rewrite `tests/twins/`, for a change to a twin of
    the single-storey `a` on purpose (`test_sources`)."""

    parser.addoption("--write-switches", action="store_true",
                     help="rewrite the switch snapshots of tests/switches")
    parser.addoption("--write-refits", action="store_true",
                     help="rewrite the refit snapshots of tests/refits")
    parser.addoption("--write-twins", action="store_true",
                     help="rewrite the twin snapshots of tests/twins")


def _box(x0: int, y0: int, x1: int, y1: int, *more: tuple[int, ...]):
    """A glyph of one box, or more: each extra 4-tuple is another box."""

    pen = TTGlyphPen(None)
    for bx0, by0, bx1, by1 in ((x0, y0, x1, y1), *more):
        pen.moveTo((bx0, by0))
        pen.lineTo((bx0, by1))
        pen.lineTo((bx1, by1))
        pen.lineTo((bx1, by0))
        pen.closePath()
    return pen.glyph()


def _composite(glyphs: dict, *parts: tuple[str, int, int]):
    pen = TTGlyphPen(glyphs)
    for name, dx, dy in parts:
        pen.addComponent(name, (1, 0, 0, 1, dx, dy))
    return pen.glyph()


def _master(weight: int, opts: Options) -> TTFont:
    """One master: boxes whose stems grow with ``weight``."""

    stem = weight // 5
    renames = dict(opts.names)
    n = {k: renames.get(k, k) for k in NAMES}
    order = [".notdef", "space", n["A"], n["V"], n["a"], n["a.ss01"],
             n["acutecomb"], *COMPOSITES]
    alts = [n["a.ss01"]]
    if opts.second_alt:
        order.insert(order.index(n["acutecomb"]), "a.ss02")
        alts.append("a.ss02")
    if opts.drop_alt:
        order.remove(n["a.ss01"])
        alts.remove(n["a.ss01"])
    alt = alts[0]
    order += [name for name, _ in opts.extra]

    fb = FontBuilder(UPEM, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x20: "space", 0x41: n["A"], 0x56: n["V"],
                          0x61: n["a"], 0x301: n["acutecomb"],
                          **{cp: name for name, cp in opts.extra if cp}})
    glyphs = {
        ".notdef": _box(50, 0, 450, 700),
        "space": TTGlyphPen(None).glyph(),
        n["A"]: _box(20, 0, 20 + stem * 3, 700),
        n["V"]: _box(30, 0, 30 + stem * 3, 700,
                     *[(60, 300, 60 + stem * 4, 400)] * opts.overlap),
        n["a"]: _box(40, 0, 40 + stem * 2 + opts.wide_a, 500),
        n["a.ss01"]: _box(
            40, 0, 60 + stem * 2 + opts.wide_alt, 500,
        ),
        n["acutecomb"]: _box(-150, 550, -50, 650),
    }
    glyphs["a.ss02"] = _box(40, 0, 80 + stem * 2, 500)
    for i, (name, _) in enumerate(opts.extra):
        glyphs[name] = _box(40, 0, 100 + 10 * i + stem, 600)
    glyphs = {g: glyphs[g] for g in order if g in glyphs}
    glyphs["acute.cmp"] = _composite(glyphs, (n["acutecomb"], 0, 0))
    glyphs["aacute"] = _composite(
        glyphs, (n["a"], 0, 0),
        ("acute.cmp" if opts.nested else n["acutecomb"], 300, 0),
    )
    fb.setupGlyf(glyphs)
    advances = {g: 600 for g in order}
    advances[n["acutecomb"]] = 0
    glyf = fb.font["glyf"]
    for name in COMPOSITES:
        glyf[name].recalcBounds(glyf)
    fb.setupHorizontalMetrics({
        g: (advances[g], getattr(glyf[g], "xMin", 0)) for g in order
    })
    fb.setupHorizontalHeader(ascent=800, descent=-200)
    fb.setupNameTable({"familyName": "Test", "styleName": "Regular"})
    fb.setupOS2(sTypoAscender=800, sTypoDescender=-200, usWinAscent=800,
                usWinDescent=200)
    fb.setupPost()
    fb.addOpenTypeFeatures(f"""
        languagesystem DFLT dflt;
        languagesystem latn dflt;
        @MARKS = [{n["acutecomb"]}];
        @BASES = [{n["A"]} {n["V"]} {n["a"]} {" ".join(alts)}];
        table GDEF {{ GlyphClassDef @BASES, , @MARKS, ; }} GDEF;
        feature ss01 {{ sub {n["a"]} by {alt}; }} ss01;
        {"feature ss02 { sub a by a.ss02; } ss02;" if opts.second_alt
         else ""}
        feature cv01 {{
            cvParameters {{
                FeatUILabelNameID {{ name "{opts.cv01_label}"; }};
            }};
            sub {n["a"]} by {alt};
        }} cv01;
        {"lookup dead { sub a by a.ss01; } dead;" if opts.dead_lookup
         else ""}
        feature kern {{ pos {n["A"]} {n["V"]} {opts.kern}; }} kern;
        feature cpsp {{ pos {n["A"]} <0 0 {opts.cpsp} 0>; }} cpsp;
        markClass {n["acutecomb"]} <anchor -100 500> @TOP;
        feature mark {{
            pos base {n["a"]} <anchor {150 + stem} 500> mark @TOP;
        }} mark;
        {opts.fea}
    """)
    return fb.font


def build_test_font(path: Path, **options) -> Path:
    """Build the test variable font into ``path``.

    Args:
        path: Output TTF.
        options: Fields of `Options`; ``names`` may be a dict.
    """

    if isinstance(options.get("names"), dict):
        options["names"] = tuple(sorted(options["names"].items()))
    opts = Options(**options)

    doc = DesignSpaceDocument()
    axis = AxisDescriptor()
    axis.tag, axis.name = "wght", "Weight"
    axis.minimum, axis.default, axis.maximum = 400, 400, 700
    doc.addAxis(axis)
    for weight in (400, 700):
        src = SourceDescriptor()
        src.font = _master(weight, opts)
        src.location = {"Weight": weight}
        src.name = f"w{weight}"
        doc.addSource(src)
    for weight, style in ((400, "Regular"), (700, "Bold")):
        inst = InstanceDescriptor()
        inst.familyName, inst.styleName = "Test", style
        inst.location = {"Weight": weight}
        doc.addInstance(inst)

    font, _, _ = build_variable(doc)
    font.save(path)
    return path


@pytest.fixture(scope="session")
def roman(tmp_path_factory) -> Path:
    """Swinter Roman, compiled from `sources/` once per session (0.5 s)."""

    return compile_target(0, tmp_path_factory)


@pytest.fixture(scope="session")
def italic(tmp_path_factory) -> Path:
    """Swinter Italic, compiled from `sources/` once per session (0.5 s)."""

    return compile_target(1, tmp_path_factory)


def compile_target(index: int, tmp_path_factory) -> Path:
    """Compile the variable font of ``swinter.build.TARGETS[index]``, with
    the build's patches (`swinter.build.patch_fontc`), unstamped."""

    from fontTools.ttLib import TTFont

    from swinter.build import TARGETS, compile_font, patch_fontc
    from swinter.paths import repo_root

    target = TARGETS[index]
    work = tmp_path_factory.mktemp(target.name)
    out = work / f"{target.name}.ttf"
    source = repo_root(Path(__file__).parent) / target.source
    compile_font(source, out, work / "fontc")
    font = TTFont(out)
    patch_fontc(font, source)
    font.save(out)
    return out


def _substitutions(file: str) -> dict[str, str]:
    """Read single substitutions of the form `sub X by Y;`."""

    import re

    from swinter.paths import repo_root

    path = repo_root(Path(__file__).parent) / "sources" / "features" / file
    rule = re.compile(r"^sub (\S+) by (\S+);$")
    return dict(m.groups() for line in path.read_text().splitlines()
                if (m := rule.match(line.split("#")[0].strip())))


@pytest.fixture(scope="session")
def single_storey_rules() -> dict[str, str]:
    """Each `a` to its single-storey twin, Roman only (SW-251)."""

    return _substitutions("cv05-single-storey-a.fea")


@pytest.fixture(scope="session")
def straight_r_rules() -> dict[str, str]:
    """Every form of `R` to its straight-legged twin (SW-22)."""

    return _substitutions("cv06-straight-r.fea")


@pytest.fixture(scope="session")
def swinter_bold(roman: Path, tmp_path_factory) -> Path:
    """Swinter Bold, cut from `roman` by the static build (1.3 s)."""

    from swinter.build import TARGETS
    from swinter.paths import repo_root
    from swinter.static import build_static, read_instances

    static = repo_root(Path(__file__).parent) / TARGETS[0].static
    (bold,) = [i for i in read_instances(static) if i.stem == "Swinter-Bold"]
    path, _ = build_static(roman, bold, tmp_path_factory.mktemp("static"),
                           (4, 2), "abc")
    return path


@pytest.fixture
def make_font(tmp_path: Path) -> Callable[..., Path]:
    """Return a factory: ``make_font("name", **options)`` -> path."""

    def factory(name: str = "base", **options) -> Path:
        return build_test_font(tmp_path / f"{name}.ttf", **options)

    return factory
