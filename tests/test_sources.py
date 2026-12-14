"""Checks on `sources/`: what scripted edits and the build rely on.

- ufoLib2 load + save changes no byte, so a scripted edit makes a
  minimal git diff.
- Values that must agree across masters do; the lib holds no editor
  state. Glyph notes agree too and name real glyphs.
- Each master declares its own weight, not the default master's.
- Masters are interpolation-compatible, glyph by glyph.
- Each static designspace is its variable one with other instances.
"""

from __future__ import annotations

import filecmp
import xml.etree.ElementTree as ET
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
import ufoLib2
from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ufoLib import fontInfoAttributesVersion3

from swinter.build import TARGETS
from swinter.notes import note_refs
from swinter.paths import repo_root
from swinter.version import read_version

ROOT = repo_root(Path(__file__).parent)
SOURCES = ROOT / "sources"
DESIGNSPACES = [ROOT / t.source for t in TARGETS]
UFOS = sorted(SOURCES.glob("*.ufo"))

# fontinfo that may differ per master; everything else must agree.
PER_MASTER_INFO = {
    "styleName", "styleMapStyleName", "postscriptFontName",
    "postscriptFullName", "openTypeOS2WeightClass", "openTypeOS2Panose",
    "postscriptBlueValues", "postscriptOtherBlues", "postscriptStemSnapH",
    "postscriptStemSnapV", "postscriptUnderlinePosition",
    "postscriptUnderlineThickness", "xHeight", "capHeight", "ascender",
    "descender", "guidelines",
}

# lib keys that must agree across masters.
SHARED_LIB = {
    "public.glyphOrder", "public.postscriptNames",
    "public.openTypeCategories", "public.skipExportGlyphs",
    "com.github.googlei18n.ufo2ft.filters",
}


def _masters(designspace: Path) -> list[ufoLib2.Font]:
    doc = DesignSpaceDocument.fromfile(designspace)
    with ThreadPoolExecutor() as pool:
        return list(pool.map(
            lambda s: ufoLib2.Font.open(s.path, lazy=False), doc.sources
        ))


@pytest.fixture(scope="module", params=DESIGNSPACES,
                ids=[p.stem for p in DESIGNSPACES])
def masters(request) -> list[ufoLib2.Font]:
    """All master UFOs of one designspace, fully loaded."""

    return _masters(request.param)


def test_there_are_twelve_masters():
    assert len(DESIGNSPACES) == 2
    assert len(UFOS) == 12


def test_every_designspace_is_built():
    built = {ROOT / p for t in TARGETS for p in (t.source, t.static)}
    assert set(SOURCES.glob("*.designspace")) == built


@pytest.mark.parametrize("target", TARGETS, ids=[t.name for t in TARGETS])
def test_static_designspace_shares_axes_masters_and_lib(target):
    """Only the instances differ: axes, masters and lib are written twice.

    `fontc` puts every instance of a designspace into `fvar`, so the
    static fonts' 18 instances cannot live next to the 9 of `fvar`.
    """

    variable = ET.parse(ROOT / target.source).getroot()
    static = ET.parse(ROOT / target.static).getroot()
    for tag in ("axes", "sources", "lib"):
        assert ET.tostring(variable.find(tag)) == ET.tostring(
            static.find(tag)), tag
    assert len(variable.find("instances")) == 9


# ---------------------------------------------------------------------------
# Round trip


def _differing_files(a: Path, b: Path) -> list[str]:
    cmp = filecmp.dircmp(a, b)
    out = [*cmp.left_only, *cmp.right_only, *cmp.diff_files]
    for sub in cmp.common_dirs:
        out += [f"{sub}/{f}" for f in _differing_files(a / sub, b / sub)]
    return out


@pytest.mark.parametrize("ufo", UFOS, ids=[p.stem for p in UFOS])
def test_ufolib2_round_trip_is_a_no_op(ufo: Path, tmp_path: Path):
    copy = tmp_path / ufo.name
    ufoLib2.Font.open(ufo).save(copy)

    # filecmp compares sizes first, then bytes; shallow=False below.
    filecmp.clear_cache()
    assert _differing_files(ufo, copy) == []


# ---------------------------------------------------------------------------
# Agreement across masters


def test_family_fontinfo_agrees(masters):
    def shared(font):
        return {k: getattr(font.info, k)
                for k in fontInfoAttributesVersion3 - PER_MASTER_INFO}

    first = shared(masters[0])
    for font in masters[1:]:
        assert shared(font) == first, font.path


def test_version_matches_version_txt(masters):
    version = read_version(ROOT)
    for font in masters:
        assert (font.info.versionMajor, font.info.versionMinor) == version


def test_credits_keep_inter_first_then_name_swinter(masters):
    """D-33, D-34: Inter's copyright and designer stay, Swinter's follow;
    no vendor id is claimed."""

    repo = "https://github.com/keyclicker/swinter"
    for font in masters:
        info = font.info
        assert info.copyright.splitlines() == [
            "Copyright 2016 The Inter Project Authors",
            f"Copyright 2026 The Swinter Project Authors ({repo})",
        ], font.path
        assert info.openTypeNameManufacturer == "The Swinter Project Authors"
        assert info.openTypeNameManufacturerURL == repo
        assert info.openTypeNameDesigner == "Rasmus Andersson, Nick Levitsky"
        assert info.openTypeNameDesignerURL == "https://rsms.me/"
        assert info.openTypeOS2VendorID == "NONE"


@pytest.mark.parametrize("target", TARGETS, ids=[t.name for t in TARGETS])
def test_style_names_are_weight_and_slope_only(target):
    # What the WWS bit (fsSelection 8) of every master claims; with it
    # set, name ids 21/22 would only repeat 16/17, so none sets them.
    doc = DesignSpaceDocument.fromfile(ROOT / target.static)
    (weight,) = [a for a in doc.axes if a.tag == "wght"]
    words = {label.name for label in weight.axisLabels} | {"Italic"}

    for font in _masters(ROOT / target.source):
        assert 8 in font.info.openTypeOS2Selection, font.path
    for inst in [*doc.instances,
                 *DesignSpaceDocument.fromfile(ROOT / target.source)
                 .instances]:
        assert set(inst.styleName.split()) <= words, inst.styleName
        info = inst.lib.get("public.fontInfo", {})
        assert not {"openTypeNameWWSFamilyName",
                    "openTypeNameWWSSubfamilyName"} & set(info)


def test_shared_lib_groups_and_features_agree(masters):
    first = masters[0]
    for font in masters[1:]:
        for key in SHARED_LIB:
            assert font.lib.get(key) == first.lib.get(key), (font.path, key)
        assert font.groups == first.groups, font.path
        assert font.features.text == first.features.text, font.path


def test_build_filters_are_inters(masters):
    """Inter's compile step: decompose transformed, flatten nested."""

    filters = [f["name"] for f in
               masters[0].lib["com.github.googlei18n.ufo2ft.filters"]]
    assert filters == ["decomposeTransformedComponents",
                       "flattenComponents"]


def test_lib_holds_shared_keys_only(masters):
    """Only the build's keys: an editor's own would agree across masters
    and pass the check above (Fontra adds `xyz.fontra.*` to all six)."""

    for font in masters:
        assert set(font.lib) == SHARED_LIB, font.path


def test_kerning_is_dense(masters):
    """Every rule in every master: no compiler-specific sparse filling."""

    rules = set(masters[0].kerning)
    for font in masters[1:]:
        assert set(font.kerning) == rules, font.path


def test_features_live_in_one_file(masters):
    text = masters[0].features.text.strip()
    assert text.startswith("include(features/") and text.endswith(");")
    included = SOURCES / text[len("include("):-len(");")]
    assert included.is_file()


def test_glyph_notes_agree(masters):
    """A note holds design intent: the same in every master, or in none."""

    notes = {glyph.name: glyph.note for glyph in masters[0]}
    for font in masters[1:]:
        differ = sorted(n for n, note in notes.items()
                        if font[n].note != note)
        assert differ == [], font.path


def test_glyph_notes_name_real_glyphs(masters):
    """Every `/name` in a note is a glyph of the style, not a stale one."""

    missing = set()
    for font in masters:
        for glyph in font:
            missing |= {(glyph.name, "/" + ref)
                        for ref in note_refs(glyph.note) if ref not in font}
    assert sorted(missing) == []


# ---------------------------------------------------------------------------
# What each master declares

# Index of the weight digit (bWeight) in `openTypeOS2Panose`.
PANOSE_WEIGHT = 2


@pytest.mark.parametrize("target", TARGETS, ids=[t.name for t in TARGETS])
def test_masters_declare_their_own_weight(target):
    """`OS/2` weight class and panose weight follow the master's `wght`.

    Fontra's Font Info copies the default master's values into every
    master (Black 900 to 400), and no font shows it today: the variable
    font reads the default master, the static fonts their instances.
    The weight class is the master's user `wght`; the panose weight is
    that of the static instance at the master's location. The other
    panose digits are left alone: Thin's are open (SW-35).
    """

    doc = DesignSpaceDocument.fromfile(ROOT / target.source)
    wght = doc.getAxisByTag("wght")
    panose = {
        tuple(sorted(i.location.items())):
            i.lib["public.fontInfo"]["openTypeOS2Panose"]
        for i in DesignSpaceDocument.fromfile(ROOT / target.static).instances
    }

    for source in doc.sources:
        info = ufoLib2.Font.open(source.path).info
        weight = wght.map_backward(source.location[wght.name])
        assert info.openTypeOS2WeightClass == weight, source.filename

        static = panose[tuple(sorted(source.location.items()))]
        assert (info.openTypeOS2Panose[PANOSE_WEIGHT]
                == static[PANOSE_WEIGHT]), source.filename


# ---------------------------------------------------------------------------
# Interpolation compatibility


def _structure(glyph) -> tuple:
    """What must match across masters for a glyph to interpolate."""

    contours = tuple(
        tuple((p.type or "offcurve") for p in contour)
        for contour in glyph.contours
    )
    components = tuple(c.baseGlyph for c in glyph.components)
    anchors = tuple(sorted(a.name for a in glyph.anchors))
    return contours, components, anchors


def test_masters_are_compatible(masters):
    names = masters[0].keys()
    for font in masters[1:]:
        assert font.keys() == names, font.path

    broken = []
    for name in sorted(names):
        shapes = {_structure(font[name]) for font in masters}
        if len(shapes) > 1:
            broken.append(name)
    assert broken == []


def test_glyph_order_names_glyphs(masters):
    """`public.glyphOrder` names glyphs of the master only."""

    for font in masters:
        assert [n for n in font.lib["public.glyphOrder"]
                if n not in font] == [], font.path


FRACTIONS = ("onehalf", "onequarter", "onethird", "oneeighth", "onefifth",
             "onesixth", "oneseventh", "oneninth", "onetenth",
             "onefraction")
"""Built of a numerator, `fraction` and a denominator, side by side."""


def _gaps(font: ufoLib2.Font, name: str) -> list[float]:
    """Space before each component of ``name``, after the previous one's
    advance, then after the last one's: 0 where parts touch."""

    glyph, edge, out = font[name], 0.0, []
    for comp in glyph.components:
        out.append(comp.transformation.dx - edge)
        edge = comp.transformation.dx + font[comp.baseGlyph].width
    return [*out, glyph.width - edge]


SQUARED = (
    "Adieresiscyrillic", "Adotmacron", "Dcedilla", "Iotadieresis", "Ldot",
    "adieresiscyrillic.1", "adotmacron.1",
    "Lj", "Nj", "Odieresiscyrillic", "Upsilondieresis", "adieresiscyrillic",
    "adotmacron", "bullseye", "dcedilla", "dotmacron.lc",
    "dotmacroncomb.uc", "eightroman", "elevenroman", "exclam.circled",
    "exclam.squared", "exclam1", "exclamdbl", "exclamdown", "fourroman",
    "hyphendot", "ibar", "icyrillic", "ij", "interrobang",
    "invertedinterrobang", "iocyrillic", "itildebelow", "jecyrillic",
    "koroniscmb", "lj", "nineroman", "nj", "odieresiscyrillic", "oneroman",
    "period.dnom", "period.numr", "question.circled", "question.squared",
    "questiondown", "questiongreek", "ratio", "sevenroman", "sixroman",
    "threeroman", "twelveroman", "tworoman", "udieresiscyrillic", "uni021A",
    "uni0230", "uni0231", "uni03FE", "uni03FF", "uni2047", "uni2048",
    "uni2049", "yi-cy", "yotgreek",
    "Dcedilla.round", "dcedilla.round", "koroniscmb.round", "uni021A.round",
    "comma.tf.round", "questiongreek.round", "semicolon.tf.round",
)
"""Forms SW-19 drew by rule, where Inter's switches drew none
(`scripts/complete_twins.py`): the square default of each glyph built
on a dot, comma or quote without a twin (`‼ ĳ Ț Ё…`, `¡` as `!`
turned), and the round twins old `ss03` missed (`Ḑ ḑ Ț`, the koronis,
Greek `;`, tabular `,` and `;`)."""

REFITTED = tuple(dict.fromkeys((
    *FRACTIONS, "accountof", "addresssubject", "lj", "guarani",
    "G.circled", "G.squared", "adieresiscyrillic", "aringogonek",
    "insertionsymbol", *SQUARED)))
"""Composed glyphs SW-18 refitted on the new default letters (D-38,
call 5): `½ … ⅟ ℀ ℁ ǉ ₲ Ⓖ 🄶 ӓ ą̊ ⎀`; and SW-19's `SQUARED`."""

REFITS = ROOT / "tests" / "refits"


def _pinned_lines(masters: list[ufoLib2.Font],
                  names: Iterable[str]) -> list[str]:
    """Each named glyph of each master: its advance, every part with its
    offset and, where it is scaled or turned, its matrix; every anchor;
    one line each."""

    out = []
    for font in masters:
        master = Path(font.path).stem
        for name in names:
            if name not in font:
                continue
            glyph = font[name]
            parts = " ".join(
                f"{c.baseGlyph}@{c.transformation.dx:g},"
                f"{c.transformation.dy:g}" + _matrix(c.transformation)
                for c in glyph.components)
            anchors = " ".join(f"{a.name}@{a.x:g},{a.y:g}"
                               for a in glyph.anchors)
            out.append(f"{master} {name} width={glyph.width:g} "
                       f"contours={len(glyph.contours)} {parts} | {anchors}")
    return out


def _matrix(t) -> str:
    """`` x(xx,xy,yx,yy)`` of a scaled or turned part; none plain."""

    m = tuple(t[:4])
    return "" if m == (1, 0, 0, 1) else "x(" + ",".join(
        f"{v:g}" for v in m) + ")"


def _style(masters: list[ufoLib2.Font]) -> str:
    """`Roman` or `Italic`, from the masters' file names."""

    return "Italic" if "Italic" in Path(masters[0].path).name else "Roman"


def _check_snapshot(lines: list[str], folder: Path, style: str,
                    option: str, request) -> None:
    """Fail unless ``lines`` are the snapshot of ``style`` in ``folder``;
    with ``option``, rewrite it and fail once, for a review of its git
    diff."""

    snapshot = folder / f"Swinter-{style}.txt"
    pinned = snapshot.read_text(encoding="utf-8").splitlines() \
        if snapshot.is_file() else []
    if lines == pinned:
        return
    changed = sorted(set(lines) ^ set(pinned))[:20]
    if request.config.getoption(option):
        folder.mkdir(exist_ok=True)
        snapshot.write_text("\n".join(lines) + "\n", encoding="utf-8")
        pytest.fail(f"rewrote {snapshot.name}; review `git diff "
                    f"tests/{folder.name}/`, then run the tests again",
                    pytrace=False)
    pytest.fail(f"{snapshot.name} differs; on purpose: {option}\n"
                + "\n".join(changed), pytrace=False)


def test_refitted_glyphs_are_what_the_snapshot_says(masters, request):
    """Pins every part's offset, the advance and the anchors of the
    refitted glyphs in every master, so no part moves unseen. A refit on
    purpose: ``pytest tests/test_sources.py --write-refits``, then read
    `git diff tests/refits/`."""

    _check_snapshot(_pinned_lines(masters, REFITTED), REFITS,
                    _style(masters), "--write-refits", request)


def test_composed_glyphs_keep_their_parts_side_by_side(masters):
    """The rule of the fractions' refit, besides the snapshot: the
    figures of one number touch, a fraction's numerator is as far from
    its slash in each fraction of a master, and the advance ends at the
    last part's; `ǉ` is `l` then `j`."""

    for font in masters:
        slash = set()
        for name in FRACTIONS:
            gaps = _gaps(font, name)
            comps = [c.baseGlyph for c in font[name].components]
            cut = comps.index("fraction")
            assert gaps[0] == 0 and gaps[-1] == 0, (font.path, name)
            assert gaps[1:cut] == [0] * (cut - 1), (font.path, name)
            assert gaps[cut + 2:-1] == [0] * (len(comps) - cut - 2), (
                font.path, name)
            slash.add(gaps[cut])
        assert len(slash) == 1, (font.path, slash)
        assert _gaps(font, "lj") == [0, 0, 0], font.path


# ---------------------------------------------------------------------------
# Twins of the single-storey `a` (SW-251; `test_features` checks each
# `a` has one)

BUILT_LIKE = {"adieresiscyrillic": "adieresis", "aringogonek": "aogonek"}
"""Composites built as the glyph they follow, the single-storey twins
SW-251 added too: `ӓ` is `ä`; `ą̊` is `å` with the ogonek, the advance
and the anchors of `ą`."""

TWINS = ROOT / "tests" / "twins"


def _placed(font: ufoLib2.Font, name: str) -> list[tuple]:
    """The parts of ``name``, each with its offset."""

    return [(c.baseGlyph, c.transformation.dx, c.transformation.dy)
            for c in font[name].components]


def _anchors(font: ufoLib2.Font, name: str) -> list[tuple]:
    return [(a.name, a.x, a.y) for a in font[name].anchors]


def test_new_twins_are_built_as_the_glyph_they_follow(masters,
                                                      single_storey_rules):
    """`BUILT_LIKE`, the default and its twin alike: the glyph is the
    one it follows at the origin (`ӓ`), or its own first part with the
    other parts of that glyph at their offsets (`ą̊`); the advance and
    every anchor are that glyph's."""

    if _style(masters) == "Italic":
        pytest.skip("no `cv05` in the Italic")
    rules = single_storey_rules
    for font in masters:
        for name, like in BUILT_LIKE.items():
            for x, b in ((name, like), (rules[name], rules[like])):
                parts, model = _placed(font, x), _placed(font, b)
                assert parts == [(b, 0, 0)] or (
                    parts[0][1:] == (0, 0) and parts[1:] == model[1:]), (
                    font.path, x)
                assert font[x].width == font[b].width, (font.path, x)
                assert _anchors(font, x) == _anchors(font, b), (
                    font.path, x)


def test_twins_are_what_the_snapshot_says(masters, single_storey_rules,
                                          request):
    """Pins every part's offset, the advance and the anchors of each
    `cv05` twin in every master: Inter drew most of them, by no one
    rule (`a.1`'s composites carry anchors `a`'s lack). On purpose:
    ``pytest tests/test_sources.py --write-twins``, then read `git diff
    tests/twins/`."""

    style = _style(masters)
    twins = sorted(set(single_storey_rules.values())) \
        if style == "Roman" else []
    _check_snapshot(_pinned_lines(masters, twins), TWINS, style,
                    "--write-twins", request)


def test_the_straight_leg_keeps_the_parts_of_every_r(masters, straight_r_rules):
    """Carry every part of a composite across `cv06` at its offset.
    Check before the compiler flattens the letters with a stroke.
    Cyrillic Я keeps its own leg in both styles.
    """

    rules = straight_r_rules
    for font in masters:
        assert not font["afii10049"].components
        assert set(rules) == {"R"} | {
            g.name for g in font
            if any(c.baseGlyph == "R" for c in g.components)
        }
        for name, alt in rules.items():
            assert font[name].width == font[alt].width
            assert _anchors(font, name) == _anchors(font, alt)
            assert not font[alt].unicodes

            expected = [(rules.get(base, base), x, y)
                        for base, x, y in _placed(font, name)]
            assert _placed(font, alt) == expected
