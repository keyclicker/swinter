"""``swinter shape``: what HarfBuzz says about a text, and its picture.

The small test font (`conftest`) has a kerning pair, a mark with an
anchor and an alternate, with known numbers. The real font is used
only for what a design change does not move.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from PIL import Image

from swinter.cli import main
from swinter.shape import parse_unicodes, unescape
from swinter.shape.shaper import (
    ShapeError,
    check_location,
    compare,
    open_font,
    parse_features,
    shape_line,
)

WHITE = (255, 255, 255)


def _line(path: Path, text: str, **options):
    font = open_font(path)
    return shape_line(
        font, path.stem, text, options.get("location", {}),
        options.get("features", {}), options.get("script"),
        options.get("language"), options.get("direction"))


def _shape(tmp_path: Path, *argv: str) -> tuple[int, dict, Path]:
    """Run ``swinter shape`` and return its code, report and PNG."""

    png = tmp_path / "out.png"
    code = main(["shape", *argv, "-o", str(png)])
    report = json.loads(png.with_suffix(".json").read_text("utf-8")) \
        if code == 0 else {}
    return code, report, png


# ---------------------------------------------------------------------------
# Input


def test_features_parse_like_hb_shape():
    assert parse_features("ss01,-kern, cv05=2,+liga") == {
        "ss01": 1, "kern": 0, "cv05": 2, "liga": 1}
    assert parse_features("") == {}
    with pytest.raises(ShapeError, match="not a feature"):
        parse_features("kerning")


def test_code_points_make_text():
    assert parse_unicodes("0437,02BC,0457") == "зʼї"
    assert parse_unicodes("U+0041 u+1F600") == "A\U0001F600"
    assert unescape(r"зʼї \U0001F600") == "зʼї \U0001F600"
    with pytest.raises(ShapeError, match="not code points"):
        parse_unicodes("0437,zz")


def test_locations_are_checked_against_the_font(make_font):
    font = open_font(make_font())

    assert check_location(font, {"wght": 700, "opsz": 20}) == {"wght": 700}
    with pytest.raises(ShapeError, match=r"outside 400\.\.700"):
        check_location(font, {"wght": 900})
    with pytest.raises(ShapeError, match="swinter build"):
        open_font(Path("no-such-font.ttf"))


# ---------------------------------------------------------------------------
# Shaping


def test_a_line_reports_names_clusters_and_kerning(make_font):
    line = _line(make_font(), "AV")

    assert [g.name for g in line.glyphs] == ["A", "V"]
    assert [g.cluster for g in line.glyphs] == [0, 1]
    assert [g.advance for g in line.glyphs] == [520, 600]  # AV kerns -80
    assert [g.x for g in line.glyphs] == [0, 520]
    assert (line.script, line.direction, line.advance) == ("Latn", "ltr",
                                                           1120)
    assert _line(make_font("b"), "AV", features={"kern": 0}
                 ).glyphs[0].advance == 600


def test_a_mark_keeps_its_cluster_and_offset(make_font):
    line = _line(make_font(), "á")
    base, mark = line.glyphs

    assert (base.mark, mark.mark) == (False, True)
    assert (mark.cluster, mark.advance) == (1, 0)
    assert (mark.dx, mark.dy) != (0, 0)  # attached, not left at its place
    assert line.to_json()["glyphs"][1]["mark"] is True


def test_a_missing_character_is_flagged(make_font):
    line = _line(make_font(), "Aж")

    assert [g.notdef for g in line.glyphs] == [False, True]
    assert line.glyphs[1].name == ".notdef"


def test_features_and_locations_change_the_result(make_font):
    path = make_font()

    assert _line(path, "a", features={"ss01": 1}).glyphs[0].name == "a.ss01"
    regular = _line(path, "A").glyphs[0].ink
    bold = _line(path, "A", location={"wght": 700}).glyphs[0].ink
    assert bold[2] > regular[2]  # stems grow with weight


def test_the_language_is_the_given_one_or_none(make_font):
    assert _line(make_font(), "AV").language == ""
    assert _line(make_font("b"), "AV", language="uk").language == "uk"


def test_gap_is_the_ink_distance_between_neighbours(make_font):
    # "A" inks 20..260 of its 600, "V" 30..270; the pair kerns by -80.
    first, second = _line(make_font(), "AV").glyphs

    assert first.ink == (20, 0, 260, 700)
    assert second.ink == (550, 0, 790, 700)
    assert first.gap == 290
    assert second.gap is None


def test_right_to_left_is_respected(make_font):
    line = _line(make_font(), "AV", direction="rtl")

    assert line.direction == "rtl"
    assert [g.cluster for g in line.glyphs] == [1, 0]


# ---------------------------------------------------------------------------
# Two fonts


def test_equal_fonts_do_not_differ(make_font):
    a, b = _line(make_font("a"), "AVa"), _line(make_font("b"), "AVa")
    compare(a, b)

    assert a.differs == {} and b.differs == {}


def test_differences_are_named_per_cluster(make_font):
    base = make_font("base")
    cases = {
        "kern": ({"kern": -20}, {0: ["advance"]}),
        "outline": ({"wide_a": 40}, {2: ["outline"]}),
        "glyphs": ({"names": {"V": "V.alt"}}, {1: ["glyphs"]}),
    }
    for name, (options, expected) in cases.items():
        a = _line(make_font(name, **options), "AVa")
        b = _line(base, "AVa")
        compare(a, b)
        assert a.differs == expected, name
        assert b.differs == expected, name


# ---------------------------------------------------------------------------
# The command


def test_cli_writes_a_table_a_picture_and_json(make_font, tmp_path: Path,
                                               capsys):
    code, report, png = _shape(tmp_path, "AVa", "--font", str(make_font()),
                               "--size", "200")
    out = capsys.readouterr().out

    assert code == 0
    assert "U+0041 U+0056 U+0061" in out
    assert "script Latn" in out and "advance 1720" in out
    (line,) = report["lines"]
    assert [g["glyph"] for g in line["glyphs"]] == ["A", "V", "a"]
    assert line["glyphs"][0]["gapToNext"] == 290
    with Image.open(png) as image:
        assert image.size == tuple(report["size"])
        assert image.width <= 1560
        colours = image.convert("RGB").getcolors(1 << 16)
        dark = sum(n for n, (r, g, b) in colours if r < 80 and b < 80)
        assert dark > 2000  # three boxes at 200 pixels per em


def test_cli_sets_each_text_at_each_location(make_font, tmp_path: Path):
    code, report, png = _shape(
        tmp_path, "AV", r"á", "-u", "0061,0056", "--font",
        str(make_font()), "--at", "wght=400", "--at", "wght=700")

    assert code == 0
    assert [(line["text"], line["location"]["wght"])
            for line in report["lines"]] == [
        ("AV", 400), ("AV", 700), ("á", 400), ("á", 700),
        ("aV", 400), ("aV", 700)]
    with Image.open(png) as image:
        assert image.width > image.height / 3  # locations side by side


def test_cli_compares_two_fonts(make_font, tmp_path: Path, capsys):
    code, report, _ = _shape(
        tmp_path, "AVa", "--font", str(make_font("after", kern=-20)),
        "--ref", str(make_font("before")))
    out = capsys.readouterr().out

    assert code == 0
    assert [line["font"].endswith(name) for line, name in zip(
        report["lines"], ("after.ttf", "before.ttf"), strict=True)] == [
        True, True]
    assert report["lines"][0]["differs"] == {"0": ["advance"]}
    assert "differs: advance" in out


def test_cli_shapes_ukrainian_with_the_real_font(roman: Path,
                                                 tmp_path: Path):
    code, report, _ = _shape(tmp_path, "Привіт", r"зʼї", "--font",
                             str(roman), "--language", "uk")
    hello, word = report["lines"]

    assert code == 0
    assert (hello["script"], hello["language"]) == ("Cyrl", "uk")
    assert len(hello["glyphs"]) == 6
    assert not any(g.get("notdef") for g in hello["glyphs"] + word["glyphs"])
    assert [g["codepoint"] for g in word["glyphs"]] == [
        "U+0437", "U+02BC", "U+0457"]


@pytest.mark.parametrize("argv, message", [
    ([], "give a text"),
    (["A", "--features", "kerning"], "not a feature"),
    (["A", "--at", "wght=950"], "outside 400..700"),
    (["A", "--at", "bold"], "not a location"),
    (["A", "--ref-at", "wght=400"], "--ref-at needs --ref"),
])
def test_cli_refuses_bad_input(make_font, tmp_path: Path, capsys, argv,
                               message):
    code, _, png = _shape(tmp_path, *argv, "--font", str(make_font()))

    assert code == 2
    assert message in capsys.readouterr().err
    assert not png.exists()


def test_cli_names_the_build_when_the_font_is_missing(tmp_path: Path, capsys):
    code, _, _ = _shape(tmp_path, "A", "--font", str(tmp_path / "x.ttf"))

    assert code == 2
    assert "swinter build" in capsys.readouterr().err
