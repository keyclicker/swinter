"""Static fonts: what the sources say, and what a cut font holds."""

from __future__ import annotations

from pathlib import Path

import pytest
from fontTools.designspaceLib import DesignSpaceDocument, InstanceDescriptor
from fontTools.ttLib import TTFont

from swinter.build import TARGETS, make_plan
from swinter.diff.tables import PARAM_NAME_FIELDS
from swinter.paths import repo_root
from swinter.static import (
    StaticInstance,
    build_static,
    cut_instance,
    instance_names,
    read_instances,
    remove_overlaps,
)

ROOT = repo_root(Path(__file__).parent)

BOLD = StaticInstance(
    stem="Test-Bold", family="Test", style="Bold", style_map_family="Test",
    style_map_style="bold", location=(("wght", 700),),
)
HEAVY_ITALIC = StaticInstance(
    stem="TestDisplay-HeavyItalic", family="Test Display",
    style="Heavy Italic", style_map_family="Test Display Heavy",
    style_map_style="italic", location=(("wght", 650),),
    info=(("openTypeNameWWSFamilyName", "Test Display"),
          ("openTypeNameWWSSubfamilyName", "Heavy Italic"),
          ("openTypeOS2Panose", (2, 0, 9, 3, 0, 0, 0, 2, 0, 4))),
)


# ---------------------------------------------------------------------------
# Sources


def test_static_designspaces_hold_text_and_display():
    for target in TARGETS:
        instances = read_instances(ROOT / target.static)
        opsz = sorted(dict(i.location)["opsz"] for i in instances)

        assert len(instances) == 18
        assert opsz == [14] * 9 + [32] * 9
        assert len({i.stem for i in instances}) == 18
        assert all(dict(i.info).get("openTypeOS2Panose") for i in instances)


def test_static_names_follow_four_style_groups():
    by_stem = {i.stem: i for t in TARGETS
               for i in read_instances(ROOT / t.static)}

    assert instance_names(by_stem["InterDisplay-BoldItalic"]) == {
        1: "Inter Display", 2: "Bold Italic", 4: "Inter Display Bold Italic",
        6: "InterDisplay-BoldItalic", 21: "Inter Display",
        22: "Bold Italic",
    }
    assert instance_names(by_stem["Inter-SemiBold"]) == {
        1: "Inter SemiBold", 2: "Regular", 4: "Inter SemiBold",
        6: "Inter-SemiBold", 16: "Inter", 17: "SemiBold", 21: "Inter",
        22: "SemiBold",
    }


def _designspace(tmp_path: Path, **instance) -> Path:
    doc = DesignSpaceDocument.fromfile(ROOT / TARGETS[0].static)
    fields = dict(familyName="Test", styleName="Bold",
                  postScriptFontName="Test-Bold", styleMapFamilyName="Test",
                  styleMapStyleName="bold",
                  location={"Optical size": 14, "Weight": 670, "Italic": 0})
    fields.update(instance.pop("names", {}), **instance)
    doc.instances = [InstanceDescriptor(**fields)]

    # Only axes and instances are read. Drop the masters: their paths
    # cannot be made relative to another drive (Windows).
    doc.sources = []
    path = tmp_path / "test.designspace"
    doc.write(path)
    return path


@pytest.mark.parametrize("instance, error", [
    ({"lib": {"public.fontInfo": {"openTypeOS2WeightClass": 600}}},
     "applies only"),
    ({"names": {"styleMapStyleName": None}}, "needs"),
    ({"location": {"Optical size": 14, "Weight": 670, "Italic": 1}},
     "Italic must be 0"),
])
def test_unknown_or_missing_instance_data_fails(tmp_path, instance, error):
    with pytest.raises(ValueError, match=error):
        read_instances(_designspace(tmp_path, **instance))


def test_user_location_comes_through_the_axis_map(tmp_path):
    (bold,) = read_instances(_designspace(tmp_path))

    # Design 670 is user 700 in Inter's weight map; ital is not in fvar.
    assert bold.location == (("opsz", 14), ("wght", 700))


# ---------------------------------------------------------------------------
# Plan


def test_plan_builds_variable_fonts_only_by_default():
    plan = make_plan(ROOT, [], static=False)

    assert [t.name for t in plan.targets] == [t.name for t in TARGETS]
    assert all(not v for v in plan.statics.values())


def test_plan_with_static_builds_all_36():
    plan = make_plan(ROOT, [], static=True)

    assert sum(len(v) for v in plan.statics.values()) == 36


def test_plan_builds_a_named_static_with_its_variable_font():
    plan = make_plan(ROOT, ["InterDisplay-LightItalic"], static=False)

    assert [t.name for t in plan.targets] == ["InterVariable-Italic"]
    assert [i.stem for i in plan.statics["InterVariable-Italic"]] == [
        "InterDisplay-LightItalic"]


def test_plan_rejects_unknown_names():
    with pytest.raises(ValueError, match="unknown font: Nope"):
        make_plan(ROOT, ["Nope"], static=True)


# ---------------------------------------------------------------------------
# Cut, on the small test font


def test_cut_pins_every_axis_and_names_the_font(make_font):
    font = cut_instance(TTFont(make_font()), HEAVY_ITALIC)
    name, os2 = font["name"], font["OS/2"]

    for tag in ("fvar", "gvar", "HVAR", "STAT"):
        assert tag not in font
    assert name.getDebugName(1) == "Test Display Heavy"
    assert name.getDebugName(2) == "Italic"
    assert name.getDebugName(16) == "Test Display"
    assert name.getDebugName(17) == "Heavy Italic"
    assert name.getDebugName(22) == "Heavy Italic"
    assert name.getDebugName(25) is None
    assert os2.usWeightClass == 650
    assert os2.panose.bWeight == 9
    assert os2.fsSelection & 0b1100001 == 0b0000001
    assert font["head"].macStyle & 0b11 == 0b10


def test_cut_sets_bold_bits(make_font):
    font = cut_instance(TTFont(make_font()), BOLD)

    assert font["OS/2"].fsSelection & 0b1100001 == 0b0100000
    assert font["head"].macStyle & 0b11 == 0b01
    assert font["name"].getDebugName(16) is None


def test_overlaps_are_merged_and_composites_kept(make_font):
    font = cut_instance(TTFont(make_font(overlap=True)), BOLD)
    glyf = font["glyf"]

    assert glyf["V"].numberOfContours == 1
    assert glyf["aacute"].isComposite()


def test_every_lsb_is_the_glyph_xmin_again(make_font):
    font = cut_instance(TTFont(make_font()), BOLD)
    width, _ = font["hmtx"]["aacute"]
    font["hmtx"]["aacute"] = (width, -999)

    remove_overlaps(font)

    glyf, hmtx = font["glyf"], font["hmtx"]
    for name in font.getGlyphOrder():
        if glyf[name].numberOfContours:
            assert hmtx[name][1] == glyf[name].xMin, name


def test_build_static_stamps_the_version(make_font, tmp_path):
    path, seconds = build_static(make_font(), BOLD, tmp_path, (4, 2), "abc")

    font = TTFont(path)
    vendor = font["OS/2"].achVendID.strip()
    assert path.name == "Test-Bold.ttf"
    assert font["name"].getDebugName(3) == f"4.002;git-abc;{vendor};Test-Bold"
    assert seconds > 0


# ---------------------------------------------------------------------------
# Cut, on Inter


def test_inter_bold_is_a_plain_static_font(inter_bold: Path, roman: Path):
    font = TTFont(inter_bold)
    variable = TTFont(roman)

    assert font.getGlyphOrder() == variable.getGlyphOrder()
    assert font["OS/2"].usWeightClass == 700
    assert font["head"].flags & 0b10, "lsb is xMin for every glyph"
    assert font["maxp"].maxComponentDepth == 1
    assert font["name"].getDebugName(4) == "Inter Bold"


def test_inter_bold_keeps_only_names_in_use(inter_bold: Path):
    font = TTFont(inter_bold)
    used = {
        getattr(rec.Feature.FeatureParams, attr, None)
        for rec in font["GSUB"].table.FeatureList.FeatureRecord
        for attr in PARAM_NAME_FIELDS
    }

    high = {r.nameID for r in font["name"].names if r.nameID >= 256}
    assert high and high <= used
