"""``swinter compare``: the generator, on small made-up families.

A reference here is a static font of boxes with known heights, stems
and one kerning pair, so every number the page shows can be stated.
The real font is used for what a variable font adds: the grid.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen
from fontTools.ttLib import TTCollection, TTFont

from swinter.cli import main
from swinter.compare.facts import (
    LIGATURE,
    Grid,
    bulk_grid_of,
    grid_of,
    measure,
    thin,
)
from swinter.compare.family import read_family
from swinter.compare.missing import write_missing_font
from swinter.compare.site import ranges
from swinter.diff.font import Font
from swinter.proof.fontset import FontSetError

CAP, XHEIGHT, DESCENT = 700, 500, -200
LETTERS = "HxdpAV"


# ---------------------------------------------------------------------------
# Helpers


def _boxes(*boxes: tuple[int, int, int, int]):
    """A glyph of boxes, each ``(xMin, yMin, xMax, yMax)``."""

    pen = TTGlyphPen(None)
    for x0, y0, x1, y1 in boxes:
        pen.moveTo((x0, y0))
        pen.lineTo((x0, y1))
        pen.lineTo((x1, y1))
        pen.lineTo((x1, y0))
        pen.closePath()
    return pen.glyph()


def _reference(path: Path, **options) -> Path:
    """Build a static font of the letters `LETTERS`.

    Args:
        path: Output TTF.
        options: ``family``, ``style`` (its name, "Bold Italic"),
            ``weight`` and ``width`` (the `OS/2` classes), ``stem``
            (width of the stems of ``H``), ``upem``, ``kern`` (of
            ``AV``), ``italic`` (set the bits, default: by the name),
            ``ligature`` (join ``AV`` into one glyph), ``postscript``
            (its PostScript name).
    """

    style = options.get("style", "Regular")
    upem = options.get("upem", 1000)
    stem = options.get("stem", 80)
    k = upem / 1000

    def box(x0, y0, x1, y1):
        return tuple(round(v * k) for v in (x0, y0, x1, y1))

    glyphs = {
        ".notdef": _boxes(box(50, 0, 450, CAP)),
        "space": TTGlyphPen(None).glyph(),
        "H": _boxes(box(60, 0, 60 + stem, CAP), box(440, 0, 440 + stem, CAP),
                    box(60, 300, 440 + stem, 380)),
        "x": _boxes(box(40, 0, 400, XHEIGHT)),
        "d": _boxes(box(40, 0, 400, CAP + 40)),
        "p": _boxes(box(40, DESCENT, 400, XHEIGHT)),
        "A": _boxes(box(20, 0, 380, CAP)),
        "V": _boxes(box(30, 0, 390, CAP)),
        "A_V": _boxes(box(20, 0, 780, CAP)),
    }
    order = list(glyphs)

    fb = FontBuilder(upem, isTTF=True)
    fb.setupGlyphOrder(order)
    fb.setupCharacterMap({0x20: "space", **{ord(c): c for c in LETTERS}})
    fb.setupGlyf(glyphs)
    glyf = fb.font["glyf"]
    fb.setupHorizontalMetrics({
        name: (round(600 * k), getattr(glyf[name], "xMin", 0))
        for name in order
    })
    fb.setupHorizontalHeader(ascent=round(800 * k), descent=round(-200 * k))
    family = options.get("family", "Ref")
    fb.setupNameTable({
        "familyName": family, "styleName": style, "psName": options.get(
            "postscript", f"{family}-{style}".replace(" ", "")),
    })
    fb.setupOS2(usWeightClass=options.get("weight", 400),
                usWidthClass=options.get("width", 5))
    fb.setupPost()
    if options.get("italic"):
        fb.font["post"].italicAngle = -10
    ligature = ("feature liga { sub A V by A_V; } liga;"
                if options.get("ligature") else "")
    fb.addOpenTypeFeatures(f"""
        languagesystem DFLT dflt;
        languagesystem latn dflt;
        {ligature}
        feature kern {{ pos A V {round(options.get("kern", -60) * k)}; }} kern;
    """)
    fb.font.save(path)
    return path


def _data(site: Path) -> dict:
    """Return ``window.COMPARE`` of a written site."""

    text = (site / "data.js").read_text(encoding="ascii")
    prefix = "window.COMPARE = "
    assert text.startswith(prefix)
    return json.loads(text[len(prefix):].rstrip().rstrip(";"))


def _facts(site: Path, family: str) -> dict:
    """Return what `facts/<family>.js` hands to the page."""

    text = (site / "facts" / f"{family}.js").read_text(encoding="ascii")
    prefix = f'window.COMPARE.loaded("{family}", '
    assert text.startswith(prefix)
    return json.loads(text[len(prefix):].rstrip().removesuffix(");"))


def _family(tmp_path: Path, *files: Path):
    """Read ``files`` as one family into a fresh font folder."""

    fonts = tmp_path / "installed"
    fonts.mkdir(exist_ok=True)
    return read_family("r1", list(files), fonts)


# ---------------------------------------------------------------------------
# The command


def test_cli_writes_a_self_contained_site(make_font, tmp_path: Path):
    ours = make_font("ours")
    ref = _reference(tmp_path / "Ref-Regular.ttf")
    site = tmp_path / "site"

    assert main(["compare", "--font", str(ours), "--ref", str(ref),
                 "-o", str(site)]) == 0

    # Everything the page loads is a file next to it.
    html = (site / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'(?:src|href)="([^"]+)"', html)
    assert sorted(links) == ["compare.css", "compare.js", "data.js",
                             "sheet.css", "sheet.js"]
    assert all((site / link).is_file() for link in links)

    data = _data(site)
    assert [f["id"] for f in data["families"]] == ["ours", "r1"]
    assert (site / data["missing"]["file"]).is_file()
    for family in data["families"]:
        assert (site / family["facts"]).is_file()
        for faces in family["styles"].values():
            assert all((site / face["file"]).is_file() for face in faces)

    # Nothing reaches for the network or another file.
    css, script = (
        "".join((site / f"{name}.{kind}").read_text(encoding="utf-8")
                for name in ("sheet", "compare"))
        for kind in ("css", "js")
    )
    assert "url(" not in css and "@import" not in css
    assert not re.search(r"\bfetch\(|XMLHttpRequest|\bimport\(", script)
    urls = re.findall(r"https?://[^\s\"'`)]+", html + css + script)
    assert not urls


def test_the_installed_fonts_are_the_given_bytes(make_font, tmp_path: Path):
    ours = make_font("ours")
    ref = _reference(tmp_path / "Ref-Regular.ttf")
    site = tmp_path / "site"
    main(["compare", "--font", str(ours), "--ref", str(ref), "-o", str(site)])

    ours_data, ref_data = _data(site)["families"]
    (ours_face,) = ours_data["styles"]["roman"]
    (ref_face,) = ref_data["styles"]["roman"]
    assert (site / ours_face["file"]).read_bytes() == ours.read_bytes()
    assert (site / ref_face["file"]).read_bytes() == ref.read_bytes()
    assert ref_face["source"] == "Ref-Regular.ttf"
    assert [a["tag"] for a in ours_face["axes"]] == ["wght"]
    assert ours_face["grid"] == ours_face["bulk"] == [[400, 700]]
    assert ref_face["axes"] == [] and ref_face["grid"] == []


def test_a_run_leaves_no_font_of_the_run_before(make_font, tmp_path: Path):
    ours = make_font("ours")
    one = _reference(tmp_path / "One.ttf", family="One")
    two = _reference(tmp_path / "Two.ttf", family="Two")
    site = tmp_path / "site"

    main(["compare", "--font", str(ours), "--ref", str(one), "--ref",
          str(two), "-o", str(site)])
    assert {f.name for f in (site / "facts").iterdir()} == {
        "ours.js", "r1.js", "r2.js"}

    # A reference dropped from the command line is gone from the site.
    main(["compare", "--font", str(ours), "--ref", str(two), "-o", str(site)])
    assert {f.name for f in (site / "fonts").iterdir()} == {
        "missing.ttf", "ours-0.ttf", "r1-0.ttf"}
    assert {f.name for f in (site / "facts").iterdir()} == {
        "ours.js", "r1.js"}
    assert _data(site)["families"][1]["name"] == "Two"


def test_bad_input_is_refused(make_font, tmp_path: Path, capsys):
    ours = make_font("ours")
    site = tmp_path / "site"

    assert main(["compare", "--font", str(ours), "--ref",
                 str(tmp_path / "nothing.ttf"), "-o", str(site)]) == 2
    assert "no such font or directory" in capsys.readouterr().err

    # A refused run leaves no copy of a font behind.
    assert not list((site / "fonts").iterdir())
    assert not (site / "index.html").exists()


# ---------------------------------------------------------------------------
# Families


def test_static_weights_are_listed_by_their_stems(make_font, tmp_path: Path):
    # The weight classes lie, as in fonts found in the wild: the Heavy
    # is filed as 500, the Light as 400.
    folder = tmp_path / "ref"
    folder.mkdir()
    _reference(folder / "a.ttf", style="Heavy", weight=500, stem=160)
    _reference(folder / "b.ttf", style="Medium", weight=500, stem=100)
    _reference(folder / "c.ttf", style="Light", weight=400, stem=40)
    site = tmp_path / "site"

    assert main(["compare", "--font", str(make_font("ours")), "--ref",
                 str(folder), "-o", str(site)]) == 0
    faces = _data(site)["families"][1]["styles"]["roman"]
    assert [f["sub"] for f in faces] == ["Light", "Medium", "Heavy"]

    # Rows are cap height, x-height, ascender, descender, stem.
    assert faces[0]["metrics"] == [[CAP, XHEIGHT, CAP + 40, DESCENT, 40]]
    assert [f["metrics"][0][4] for f in faces] == [40, 100, 160]


def test_a_narrow_next_to_the_family_is_left_out(tmp_path: Path):
    regular = _reference(tmp_path / "Ref-Regular.ttf")
    bold = _reference(tmp_path / "Ref-Bold.ttf", style="Bold", weight=700)
    narrow = _reference(tmp_path / "RefNarrow-Black.ttf", style="Black",
                        family="Ref Narrow", weight=900, width=3)

    family = _family(tmp_path, regular, bold, narrow)
    assert family.name == "Ref"
    assert [f.source for f in family.faces["roman"]] == [
        "Ref-Regular.ttf", "Ref-Bold.ttf"]
    assert family.warnings == [
        "RefNarrow-Black.ttf left out: other faces are nearer to the "
        "normal width"]

    # Its file is not in the site either.
    assert len(list((tmp_path / "installed").iterdir())) == 2


def test_two_faces_of_one_name_are_refused(tmp_path: Path):
    one = _reference(tmp_path / "One.ttf", family="One")
    other = _reference(tmp_path / "Other.ttf", family="Other Condensed")

    with pytest.raises(FontSetError, match="two roman fonts named Regular"):
        _family(tmp_path, one, other)


def test_faces_of_one_style_name_go_by_their_postscript_names(
        tmp_path: Path):
    regular = _reference(tmp_path / "a.ttf")
    heavy = _reference(tmp_path / "b.ttf", postscript="Ref-Heavy", stem=150)
    black = _reference(tmp_path / "c.ttf", postscript="Ref-Black", stem=200)

    faces = _family(tmp_path, regular, heavy, black).faces["roman"]
    assert sorted(f.subfamily for f in faces) == ["Black", "Heavy", "Regular"]


def test_italics_are_told_by_bits_or_by_name(tmp_path: Path):
    regular = _reference(tmp_path / "Ref-Regular.ttf")
    by_bits = _reference(tmp_path / "Ref-Slanted.ttf", style="Slanted",
                         italic=True)
    # No angle and no bit: only the name says so.
    by_name = _reference(tmp_path / "Ref-BoldItalic.ttf", style="Bold Italic",
                         weight=700)

    family = _family(tmp_path, regular, by_bits, by_name)
    assert [f.source for f in family.faces["roman"]] == ["Ref-Regular.ttf"]
    assert [f.source for f in family.faces["italic"]] == [
        "Ref-Slanted.ttf", "Ref-BoldItalic.ttf"]


def test_a_collection_counts_as_the_fonts_in_it(tmp_path: Path):
    regular = _reference(tmp_path / "Ref-Regular.ttf")
    bold = _reference(tmp_path / "Ref-Bold.ttf", style="Bold", weight=700,
                      stem=140)
    collection = TTCollection()
    collection.fonts = [TTFont(regular), TTFont(bold)]
    collection.save(tmp_path / "Ref.ttc")

    family = _family(tmp_path, tmp_path / "Ref.ttc")
    faces = family.faces["roman"]
    assert [f.source for f in faces] == ["Ref.ttc#0", "Ref.ttc#1"]
    assert [f.subfamily for f in faces] == ["Regular", "Bold"]

    # Each is a font a browser can load by itself.
    assert [TTFont(f.font.path)["OS/2"].usWeightClass for f in faces] == [
        400, 700]


# ---------------------------------------------------------------------------
# Facts


def test_a_static_font_is_measured_once(tmp_path: Path):
    ref = _reference(tmp_path / "Ref.ttf", upem=2000, stem=90, kern=-60)
    facts = measure(ref, ["AV", "VA", "Ax", "AЖ"])

    assert facts.grid.locations() == [{}]
    assert facts.metrics == [{"cap": 2 * CAP, "x": 2 * XHEIGHT,
                              "asc": 2 * (CAP + 40), "desc": 2 * DESCENT,
                              "stem": 180}]
    assert facts.chars == sorted(ord(c) for c in LETTERS)

    # Advance, then the ink: xMin, yMin, xMax, yMax.
    at = facts.chars.index(ord("p")) * 5
    assert facts.boxes[0][at:at + 5] == [1200, 80, 2 * DESCENT, 800,
                                         2 * XHEIGHT]

    # AV is kerned by -120 of 2000: A ends 440 before its advance, V
    # starts 60 after. The font has no Zhe: the last pair has no numbers.
    assert facts.pairs == [[[-120, 440 - 120 + 60], [0, 460], [0, 520],
                            None]]


def test_a_ligature_is_not_a_kerned_pair(tmp_path: Path):
    ref = _reference(tmp_path / "Ref.ttf", ligature=True)

    assert measure(ref, ["AV", "VA"]).pairs == [[LIGATURE, [0, 230]]]


def test_a_variable_font_is_measured_on_its_grid(roman: Path):
    font = Font(roman)
    grid = grid_of(font)

    # Both ends of `opsz`; every named weight, where `avar` bends too.
    assert grid.tags == ["opsz", "wght"]
    assert grid.values == [[14, 32], [100, 200, 300, 400, 500, 600, 700,
                                      800, 900]]
    assert len(grid.locations()) == 18
    assert grid.locations()[3] == {"opsz": 14, "wght": 400}

    # Few enough for every glyph's box at each of them.
    assert bulk_grid_of(font).values == grid.values


def test_the_bulk_is_measured_at_a_bounded_number_of_locations():
    # Three axes of named values, as a family with widths and optical
    # sizes has them: 3 x 7 x 5 = 105 locations.
    grid = Grid(["opsz", "wght", "wdth"], [
        [8, 14, 32], [100, 200, 300, 400, 500, 700, 900],
        [50, 75, 100, 125, 150]])
    axes = {"opsz": (8, 14, 32), "wght": (100, 400, 900),
            "wdth": (50, 100, 150)}

    assert thin(grid, axes, 105).values == grid.values

    # First every axis but the weight loses its names between the ends.
    assert thin(grid, axes, 64).values == [
        [8, 14, 32], [100, 200, 300, 400, 500, 700, 900], [50, 100, 150]]

    # Then one of them stays at its default, then the next.
    assert thin(grid, axes, 40).values == [
        [14], [100, 200, 300, 400, 500, 700, 900], [50, 100, 150]]
    assert thin(grid, axes, 20).values == [
        [14], [100, 200, 300, 400, 500, 700, 900], [100]]

    # The weight's names go last, every second one at a time.
    assert thin(grid, axes, 6).values == [
        [14], [100, 300, 400, 700, 900], [100]]
    assert thin(grid, axes, 4).values == [[14], [100, 400, 700, 900], [100]]
    assert thin(grid, axes, 1).values == [[14], [100, 400, 900], [100]]
    assert grid.values[2] == [50, 75, 100, 125, 150]


def test_heights_and_stems_follow_the_axes(roman: Path):
    facts = measure(roman, ["AV"])
    by_location = dict(zip(
        (tuple(loc.values()) for loc in facts.grid.locations()),
        facts.metrics, strict=True))
    assert facts.bulk.locations() == facts.grid.locations()

    # Our heights and H stems, still Inter's: Stage 4 moves none.
    assert by_location[14, 400] == {"cap": 1490, "x": 1118, "asc": 1490,
                                    "desc": -418, "stem": 190}
    assert [by_location[14, w]["stem"] for w in (100, 400, 900)] == [
        46, 190, 404]
    assert by_location[32, 400]["x"] < by_location[14, 400]["x"]

    # A pair is kerned at every location, by its own amount.
    kerns = [pairs[0][0] for pairs in facts.pairs]
    assert len(kerns) == 18 and all(k < 0 for k in kerns)
    assert len(set(kerns)) > 1


# ---------------------------------------------------------------------------
# Parts


def test_facts_files_hold_what_each_face_has(make_font, tmp_path: Path):
    ours = make_font("ours")
    ref = _reference(tmp_path / "Ref.ttf")
    site = tmp_path / "site"
    main(["compare", "--font", str(ours), "--ref", str(ref), "--pairs",
          "Hx xH", "-o", str(site)])

    data = _data(site)
    assert data["pairs"][-1] == {"label": "Yours", "pairs": ["Hx", "xH"]}
    count = sum(len(group["pairs"]) for group in data["pairs"])

    facts = _facts(site, "r1")
    assert facts["sections"] == [{"name": "Latin",
                                  "cps": ranges(sorted(map(ord, LETTERS)))}]
    assert facts["names"][str(ord("H"))] == "LATIN CAPITAL LETTER H"
    (face,) = facts["faces"].values()
    assert face["chars"] == facts["sections"][0]["cps"]
    assert len(face["boxes"]) == 1 and len(face["boxes"][0]) == 5 * 6
    assert len(face["pairs"][0]) == count
    assert face["pairs"][0][-2:] == [[0, 120], [0, 260]]


def test_code_points_are_packed_as_runs():
    assert ranges([]) == []
    assert ranges([65, 66, 67, 97, 1025]) == [65, 3, 97, 1, 1025, 1]


def test_the_missing_font_covers_what_a_font_may_lack(tmp_path: Path):
    path = tmp_path / "missing.ttf"
    write_missing_font(path)
    font = Font(path)

    box = font.cmap[ord("R")]
    assert font.glyph_order[box] == "missing"
    assert {font.cmap[cp] for cp in (0x457, 0x3A9, 0x1F600, 0xE000)} == {box}
    assert font.outline(box)

    # A space must not show as a missing glyph.
    blank = font.cmap[0x20]
    assert font.glyph_order[blank] == "blank"
    assert font.cmap[0xA0] == blank and not font.outline(blank)
