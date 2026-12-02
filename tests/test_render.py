"""``swinter render``: sources to numbers and to a picture.

The small designspace built here has two masters (Regular, Black) and
glyphs whose numbers are known by construction. Tests on the real
`sources/` assert only what a design change does not move: structure,
not coordinates. Pictures are checked by facts (size, a marker's colour
at a known point), never against stored bitmaps.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest
import ufoLib2
from fontTools.designspaceLib import (
    AxisDescriptor,
    DesignSpaceDocument,
    SourceDescriptor,
)
from PIL import Image, ImageColor

from swinter.cli import main
from swinter.paths import repo_root
from swinter.render import draw
from swinter.render.checks import check_glyph
from swinter.render.measure import build_shape, measure
from swinter.render.sources import (
    Designspace,
    Glyph,
    Metrics,
    Point,
    SourceError,
    master_label,
    open_tree,
)

ROOT = repo_root(Path(__file__).parent)


# ---------------------------------------------------------------------------
# A tiny family


def _contour(glyph, points) -> None:
    pen = glyph.getPointPen()
    pen.beginPath()
    for x, y, kind, *smooth in points:
        pen.addPoint((x, y), kind, smooth=bool(smooth))
    pen.endPath()


def _master(path: Path, style: str, stem: int) -> None:
    """Write one master: stems are ``stem`` wide, the rest is fixed."""

    font = ufoLib2.Font()
    info = font.info
    info.familyName, info.styleName = "Test", style
    info.unitsPerEm, info.ascender, info.descender = 1000, 800, -200
    info.xHeight, info.capHeight = 500, 700
    info.postscriptBlueValues = [-10, 0, 500, 510, 700, 710]
    info.postscriptStemSnapV = [stem]

    h = font.newGlyph("H")
    h.unicodes, h.width = [0x48], 200 + stem
    _contour(h, [(100, 0, "line"), (100 + stem, 0, "line"),
                 (100 + stem, 700, "line"), (100, 700, "line")])
    h.appendAnchor({"name": "top", "x": 100 + stem / 2, "y": 700})
    h.appendAnchor({"name": "bottom", "x": 100 + stem / 2, "y": 0})
    h.appendGuideline({"y": 350, "name": "middle"})

    # A round shape with every extreme on a node, overshooting by 10.
    o = font.newGlyph("o")
    o.unicodes, o.width = [0x6F], 500
    _contour(o, [
        (250, -10, "curve", True), (333, -10, None), (400, 107, None),
        (400, 250, "curve", True), (400, 393, None), (333, 510, None),
        (250, 510, "curve", True), (167, 510, None), (100, 393, None),
        (100, 250, "curve", True), (100, 107, None), (167, -10, None),
    ])

    both = font.newGlyph("Ho")
    both.width = 700 + stem
    pen = both.getPointPen()
    pen.addComponent("H", (1, 0, 0, 1, 0, 0))
    pen.addComponent("o", (1, 0, 0, 1, 200 + stem, 0))

    cyrillic = font.newGlyph("ya-cy")
    cyrillic.unicodes, cyrillic.width = [0x44F], 300
    _contour(cyrillic, [(0, 0, "line"), (stem, 0, "line"),
                        (stem, 500, "line"), (0, 500, "line")])
    font.save(path)


@pytest.fixture
def sources(tmp_path: Path) -> Path:
    """A sources folder with a Regular (400) and a Black (900) master."""

    folder = tmp_path / "sources"
    folder.mkdir()
    doc = DesignSpaceDocument()
    axis = AxisDescriptor()
    axis.tag, axis.name = "wght", "Weight"
    axis.minimum, axis.default, axis.maximum = 400, 400, 900
    doc.addAxis(axis)
    for style, weight, stem in (("Regular", 400, 80), ("Black", 900, 200)):
        _master(folder / f"Swinter-{style}.ufo", style, stem)
        source = SourceDescriptor()
        source.filename = f"Swinter-{style}.ufo"
        source.path = str(folder / source.filename)
        source.styleName, source.location = style, {"Weight": weight}
        doc.addSource(source)
    doc.write(folder / "Swinter-Roman.designspace")
    return folder


def _space(folder: Path) -> Designspace:
    return Designspace(open_tree(folder.parent, folder, None), False,
                       "sources")


def _render(tmp_path: Path, *argv: str) -> tuple[int, dict, Path]:
    """Run ``swinter render`` and return its code, report and PNG."""

    png = tmp_path / "out.png"
    code = main(["render", *argv, "-o", str(png)])
    report = json.loads(png.with_suffix(".json").read_text("utf-8")) \
        if code == 0 else {}
    return code, report, png


def _pixel_of(glyph: dict, x: float, y: float) -> tuple[int, int]:
    """Where a font-unit point of a rendered glyph is in the PNG."""

    view = glyph["view"]
    return (round(view["origin"][0] + x * view["pixelsPerUnit"]),
            round(view["origin"][1] - y * view["pixelsPerUnit"]))


# ---------------------------------------------------------------------------
# Reading sources


def test_masters_are_found_by_name_whatever_the_spelling(sources: Path):
    space = _space(sources)

    assert [m.label for m in space.masters] == ["Regular", "Black"]
    assert space.master("black") is space.masters[1]
    assert space.default.label == "Regular"
    with pytest.raises(SourceError, match="Regular, Black"):
        space.master("Bold")


def test_italic_masters_share_the_roman_names():
    assert master_label("Display Thin Italic") == "Display Thin"
    assert master_label("Italic") == "Regular"
    assert master_label("Display") == "Display"


def test_a_glyph_reads_as_numbers(sources: Path):
    glyph = _space(sources).master("Regular").glyph("H")

    assert glyph.advance == 280 and glyph.unicodes == [0x48]
    assert [(p.x, p.y, p.type) for p in glyph.contours[0]] == [
        (100, 0, "line"), (180, 0, "line"), (180, 700, "line"),
        (100, 700, "line")]
    assert [(a.name, a.x, a.y) for a in glyph.anchors] == [
        ("top", 140, 700), ("bottom", 140, 0)]
    assert glyph.guides[0].y == 350


def test_metrics_carry_lines_and_zones(sources: Path):
    metrics = _space(sources).master("Regular").metrics

    assert metrics.lines == {"baseline": 0, "xHeight": 500, "capHeight": 700,
                             "ascender": 800, "descender": -200}
    assert metrics.zones == [(-10, 0), (500, 510), (700, 710)]
    assert metrics.stems["v"] == [80]


def test_characters_resolve_through_the_sources(sources: Path):
    assert _space(sources).default.unicodes() == {
        0x48: "H", 0x6F: "o", 0x44F: "ya-cy"}


def test_interpolation_meets_the_masters_and_the_middle(sources: Path):
    space = _space(sources)

    at_master = space.at({"wght": 900}).glyph("H")
    assert at_master.advance == 400
    assert at_master.contours[0][1].x == 300

    middle = space.at({"wght": 650}).glyph("H")
    assert middle.advance == 340
    assert middle.contours[0][1].x == 240
    assert middle.anchors[0].x == 170
    assert space.at({"wght": 650}).metrics.lines["capHeight"] == 700


def test_locations_outside_the_space_are_refused(sources: Path):
    space = _space(sources)

    with pytest.raises(SourceError, match=r"outside 400\.\.900"):
        space.at({"wght": 950})
    with pytest.raises(SourceError, match="no axis 'opsz'"):
        space.at({"opsz": 20})


def test_smooth_flags_may_differ_between_masters(sources: Path):
    font = ufoLib2.Font.open(sources / "Swinter-Black.ufo")
    font["o"].contours[0].points[0].smooth = False
    font.save()
    glyph = _space(sources).at({"wght": 650}).glyph("o")

    assert glyph.contours[0][0].smooth  # the default master's flag
    assert glyph.contours[0][3].x == 400


def test_incompatible_masters_do_not_interpolate(sources: Path):
    font = ufoLib2.Font.open(sources / "Swinter-Black.ufo")
    del font["H"].contours[0].points[-1]
    font.save()

    with pytest.raises(SourceError, match="not compatible"):
        _space(sources).at({"wght": 650}).glyph("H")


def test_a_git_revision_reads_like_a_folder(sources: Path):
    repo = sources.parent
    git = ["git", "-C", str(repo), "-c", "user.name=test",
           "-c", "user.email=test@example.com", "-c", "commit.gpgsign=false"]
    subprocess.run([*git, "init", "--quiet"], check=True)
    subprocess.run([*git, "add", "sources"], check=True)
    subprocess.run([*git, "commit", "--quiet", "-m", "sources"], check=True)

    # Edit on disk; the revision must still give the old glyph.
    font = ufoLib2.Font.open(sources / "Swinter-Regular.ufo")
    font["H"].width = 999
    font.save()

    old = Designspace(open_tree(repo, sources, "HEAD"), False, "HEAD")
    assert old.master("Regular").glyph("H").advance == 280
    assert _space(sources).master("Regular").glyph("H").advance == 999
    with pytest.raises(SourceError, match="not a git revision"):
        open_tree(repo, sources, "no-such-revision")


def test_sources_from_before_the_rename_still_read(sources: Path):
    (sources / "Swinter-Roman.designspace").rename(
        sources / "Inter-Roman.designspace")

    assert _space(sources).master("Black").glyph("H").advance == 400


# ---------------------------------------------------------------------------
# Measuring


def test_measure_reports_points_bearings_and_lines(sources: Path):
    master = _space(sources).master("Regular")
    data = measure(master, build_shape(master, "H"), [("y", 350)])

    assert (data["advance"], data["lsb"], data["rsb"]) == (280, 100, 100)
    assert data["bbox"] == [100, 0, 180, 700]
    points = data["contours"][0]["points"]
    assert [p["i"] for p in points] == [0, 1, 2, 3]
    assert [p.get("on") for p in points] == [
        "baseline", "baseline", "capHeight", "capHeight"]
    assert data["contours"][0]["direction"] == "counter-clockwise"
    assert data["cuts"] == [
        {"axis": "y", "at": 350, "ink": [[100, 180]], "widths": [80]}]
    assert data["stems"]["v"] == {"width": 80, "share": 1.0}


def test_overshoots_are_named_after_their_line(sources: Path):
    master = _space(sources).master("Regular")
    data = measure(master, build_shape(master, "o"), [])
    on = {p["i"]: p.get("on") for p in data["contours"][0]["points"]}

    assert on[0] == "baseline overshoot"
    assert on[6] == "xHeight overshoot"
    assert on[3] is None  # the side of the bowl sits on no line


def test_components_are_resolved_and_measured(sources: Path):
    master = _space(sources).master("Regular")
    shape = build_shape(master, "Ho")
    data = measure(master, shape, [("y", 250)])

    assert [c["base"] for c in data["components"]] == ["H", "o"]
    assert data["components"][1]["bbox"] == [380, -10, 680, 510]
    assert data["bbox"] == [100, -10, 680, 700]
    assert data["contours"] == []
    assert data["cuts"][0]["widths"] == [80, 300]


def test_real_sources_keep_their_structure():
    space = Designspace(open_tree(ROOT, ROOT / "sources", None), False,
                        "sources")
    regular = space.master("Regular")
    data = measure(regular, build_shape(regular, "H"), [])

    assert len(space.masters) == 6
    assert data["bbox"][3] == data["metrics"]["capHeight"]
    assert data["lsb"] == data["rsb"]
    assert data["stems"]["v"]["share"] > 0.9
    assert [c.base for c in regular.glyph("i").components] == [
        "idotless", "dotaccentcomb"]
    assert regular.unicodes()[0x44F] in regular.contents

    # A location on a master is that master.
    same = space.at({"wght": 400, "opsz": 14}).glyph("H")
    assert same.contours == regular.glyph("H").contours
    between = space.at({"wght": 650}).glyph("H").advance
    assert between != regular.glyph("H").advance


# ---------------------------------------------------------------------------
# Checks

METRICS = Metrics(
    upm=1000, lines={"baseline": 0, "xHeight": 500, "capHeight": 700},
    zones=[(-10, 0), (500, 510), (700, 710)], italic_angle=0, guides=[],
    stems={"h": [], "v": []},
)


def _kinds(*points: tuple) -> list[str]:
    contour = [Point(x, y, kind, bool(smooth))
               for x, y, kind, *smooth in points]
    glyph = Glyph("test", [], 500, contours=[contour])
    return [f["kind"] for f in check_glyph(glyph, METRICS)]


def test_a_clean_glyph_has_no_findings(sources: Path):
    master = _space(sources).master("Regular")

    assert check_glyph(master.glyph("H"), master.metrics) == []
    assert check_glyph(master.glyph("o"), master.metrics) == []


def test_each_kind_of_bad_snapping_is_found():
    box = [(0, 0, "line"), (100, 0, "line"), (100, 700, "line")]

    assert _kinds(*box, (0, 700, "line")) == []
    assert "off-grid" in _kinds(*box, (0.5, 700, "line"))
    assert "near-line" in _kinds((0, 0, "line"), (100, 0, "line"),
                                 (100, 697, "line"), (0, 697, "line"))
    assert _kinds(*box, (1, 700, "line")) == ["almost-straight"]
    assert _kinds((0, 0, "line"), (100, 0, "line"), (100, 700, "line"),
                  (98, 700, "line"), (0, 700, "line")) == ["tiny-segment"]

    # A curve that bulges 32 units right of both its ends.
    assert _kinds((0, 0, "line"), (100, 0, "line"), (150, 30, None),
                  (150, 70, None), (100, 100, "curve"), (0, 100, "line")
                  ) == ["missing-extreme"]

    # A "smooth" point 5 units off the line through its handles.
    assert "kink" in _kinds(
        (0, 0, "line"), (200, 0, "line"), (200, 100, None),
        (150, 200, None), (100, 205, "curve", True), (50, 200, None),
        (0, 100, None), (0, 0, "curve"))


def test_open_contours_and_fractional_metrics_are_found():
    contour = [Point(0, 0, "move"), Point(100, 0, "line")]
    glyph = Glyph("test", [], 500.5, contours=[contour])
    kinds = [f["kind"] for f in check_glyph(glyph, METRICS)]

    assert kinds == ["open-contour", "off-grid"]
    assert check_glyph(glyph, METRICS, grid=False)[0]["kind"] == (
        "open-contour")


# ---------------------------------------------------------------------------
# The command


def test_cli_writes_a_picture_and_its_numbers(sources: Path, tmp_path: Path,
                                              capsys):
    code, report, png = _render(tmp_path, "H", "--sources", str(sources),
                                "--size", "900")
    out = capsys.readouterr().out

    assert code == 0
    assert "advance 280  lsb 100  rsb 100" in out
    (glyph,) = report["glyphs"]
    assert glyph["glyph"] == "H" and glyph["master"] == "Regular"
    assert report["look"] == "detail"
    with Image.open(png) as image:
        assert image.size == tuple(report["size"])
        assert max(image.size) <= 900
        assert min(image.size) > 300

        # Every corner point carries its marker, and the inside of the
        # stem is filled.
        corner = ImageColor.getrgb(draw.CORNER)
        for point in glyph["contours"][0]["points"]:
            assert image.getpixel(_pixel_of(glyph, point["x"],
                                            point["y"])) == corner
        inside = image.getpixel(_pixel_of(glyph, 140, 350))
        outside = image.getpixel(_pixel_of(glyph, 240, 350))
        assert inside != outside
        # Anchors on the cap height and on the baseline, the edges of
        # what the panel was fitted to.
        for y in (700, 0):
            assert image.getpixel(_pixel_of(glyph, 140, y)) == (
                ImageColor.getrgb(draw.ANCHOR))

        # The arrow at the contour's start, just right of point 0.
        x, y = _pixel_of(glyph, 100, 0)
        start = ImageColor.getrgb(draw.START)
        assert any(image.getpixel((x + dx, y)) == start
                   for dx in range(8, 30))
    assert report["seconds"]["total"] < 5


def test_cli_takes_names_characters_and_code_points(sources: Path,
                                                    tmp_path: Path):
    code, report, _ = _render(tmp_path, "H", "я", "U+006F", "--sources",
                              str(sources))

    assert code == 0
    assert [g["glyph"] for g in report["glyphs"]] == ["H", "ya-cy", "o"]


def test_cli_draws_every_master_at_one_scale(sources: Path, tmp_path: Path):
    code, report, png = _render(tmp_path, "H", "-m", "all", "--at",
                                "wght=650", "--sources", str(sources))

    assert code == 0
    assert [g["master"] for g in report["glyphs"]] == [
        "Regular", "Black", "wght=650"]
    assert [g["advance"] for g in report["glyphs"]] == [280, 400, 340]
    assert len({g["view"]["pixelsPerUnit"] for g in report["glyphs"]}) == 1
    with Image.open(png) as image:
        corner = ImageColor.getrgb(draw.CORNER)
        for glyph in report["glyphs"]:
            assert image.getpixel(_pixel_of(glyph, 100, 0)) == corner


def test_cli_zooms_on_a_point(sources: Path, tmp_path: Path):
    code, report, png = _render(tmp_path, "H", "--focus", "p2", "--span",
                                "40", "--sources", str(sources), "--size",
                                "800")
    (glyph,) = report["glyphs"]

    assert code == 0
    assert glyph["view"]["pixelsPerUnit"] > 15
    with Image.open(png) as image:
        x, y = _pixel_of(glyph, 180, 700)
        assert abs(x - image.width / 2) < 30
        assert image.getpixel((x, y)) == ImageColor.getrgb(draw.CORNER)


def test_cli_overlays_a_reference_font_by_character(
        sources: Path, tmp_path: Path, make_font, capsys):
    reference = make_font()  # 1000 units per em; "A" is a box
    code, report, _ = _render(
        tmp_path, "H", "--sources", str(sources), "--ref", str(reference),
        "--ref-char", "A", "--cut", "y=350")
    ref = report["glyphs"][0]["reference"]

    assert code == 0
    assert ref["glyph"] == "A" and ref["scale"] == 1
    assert ref["bbox"] == [20, 0, 260, 700]
    assert ref["cuts"][0]["widths"] == [240]
    assert ref["difference"] == {"advance": -320, "lsb": 80, "rsb": -240,
                                 "bbox": [80, 0, -80, 0]}
    # Looking and measuring only: a reference gives no points.
    assert "points" not in json.dumps(ref)
    assert "reference base A" in capsys.readouterr().out


def test_cli_says_when_the_reference_lacks_the_character(
        sources: Path, tmp_path: Path, make_font):
    code, report, _ = _render(tmp_path, "o", "--sources", str(sources),
                              "--ref", str(make_font()))

    assert code == 0
    assert "has no 'o'" in report["glyphs"][0]["reference"]["missing"]


def test_cli_compares_with_the_sources_before(sources: Path, tmp_path: Path):
    before = tmp_path / "before"
    shutil.copytree(sources, before)
    font = ufoLib2.Font.open(sources / "Swinter-Regular.ufo")
    font["H"].contours[0].points[2].x += 12
    font["H"].width += 5
    font.save()

    code, report, _ = _render(tmp_path, "H", "--sources", str(sources),
                              "--before", str(before))
    difference = report["glyphs"][0]["before"]["difference"]

    assert code == 0
    assert difference["advance"] == 5
    assert difference["moved"] == [
        {"i": 2, "from": [180, 700], "to": [192, 700], "distance": 12}]


def test_cli_turns_many_glyphs_into_a_sheet(sources: Path, tmp_path: Path):
    glyphs = ["H", "o", "Ho", "ya-cy"] * 4
    code, report, png = _render(tmp_path, *glyphs, "--sources", str(sources),
                                "--size", "1000")

    assert code == 0
    assert report["look"] == "sheet" and len(report["glyphs"]) == 16
    with Image.open(png) as image:
        assert max(image.size) <= 1000
        ink = ImageColor.getrgb(draw.INK)
        first = report["glyphs"][0]
        assert image.getpixel(_pixel_of(first, 140, 350)) == ink


@pytest.mark.parametrize("style", [[], ["--italic"]])
def test_cli_renders_the_real_sources(tmp_path: Path, style):
    code, report, png = _render(tmp_path, "H", "я", "-m", "all", *style)

    assert code == 0
    assert len(report["glyphs"]) == 12
    assert {g["master"] for g in report["glyphs"]} == {
        "Thin", "Regular", "Black", "Display Thin", "Display",
        "Display Black"}
    assert all("Italic" in g["source"] for g in report["glyphs"]) == bool(
        style)
    with Image.open(png) as image:
        assert max(image.size) <= 1560

        # A corner of `H` carries its marker, or the anchor that sits
        # on the same spot.
        markers = {ImageColor.getrgb(draw.CORNER),
                   ImageColor.getrgb(draw.ANCHOR)}
        first = report["glyphs"][0]
        point = first["contours"][0]["points"][0]
        assert image.getpixel(_pixel_of(first, point["x"],
                                        point["y"])) in markers


@pytest.mark.parametrize("argv, message", [
    (["nope"], "no glyph 'nope'"),
    (["H", "-m", "Bold"], "no master 'Bold'"),
    (["H", "--cut", "z=3"], "not a cut"),
    (["H", "--at", "wght"], "not a location"),
    (["H", "--focus", "p99"], "no p99"),
    (["H", "--before", "no-such-revision"], "not a git revision"),
    ([], "name at least one glyph"),
])
def test_cli_refuses_bad_input(sources: Path, tmp_path: Path, capsys, argv,
                               message):
    code, _, png = _render(tmp_path, *argv, "--sources", str(sources))

    assert code == 2
    assert message in capsys.readouterr().err
    assert not png.exists()
