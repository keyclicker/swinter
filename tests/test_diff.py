"""``swinter diff`` on small fonts with known differences."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from swinter.accept import AcceptRule, load_accept_rules
from swinter.cli import main
from swinter.diff import paired_name
from swinter.diff.engine import OTHER_COMPILER, run_diff
from swinter.diff.outlines import compare_outlines
from swinter.diff.promotions import _twins
from swinter.diff.report import Difference
from swinter.diff.spacing import Rule, SpacingError, load_rules
from swinter.trim import Declared


def _checks(report) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for d in report.differences:
        out.setdefault(d.check, []).append(d.id)
    return out


def _by_id(report) -> dict[str, Difference]:
    return {d.id: d for d in report.differences}


def _by_id_json(data: dict) -> dict[str, dict]:
    return {d["id"]: d for d in data["differences"]}


def test_same_font_has_no_differences(make_font):
    font = make_font()
    report = run_diff(font, font)

    assert report.differences == []
    assert report.coverage["kerning"].compared > 0
    assert report.coverage["marks"].compared > 0
    lookups = report.coverage["lookups"].extra
    assert lookups["font"]["reached"] == lookups["font"]["lookups"] > 0
    assert len(report.locations) == 2


def test_renamed_glyphs_only_change_names(make_font):
    base = make_font("base")
    renamed = make_font("renamed", names={"a.ss01": "a.alt", "V": "vee"})
    report = run_diff(renamed, base)

    assert _checks(report) == {"glyphset": ["glyphset:names"]}
    pairs = report.differences[0].detail["pairs"]
    assert sorted(pairs) == [["a.alt", "a.ss01"], ["vee", "V"]]


def test_dropped_glyph_is_reported_dropped_not_changed(make_font):
    """A feature that falls back to another alternate does not pair the
    fallback with the dropped glyph: the drop and the new output show,
    no outline of a glyph that exists on both sides (SW-150)."""

    base = make_font("base", second_alt=True)
    dropped = make_font("dropped", second_alt=True, drop_alt=True)
    report = run_diff(dropped, base)

    checks = _checks(report)
    assert checks["glyphset"] == ["glyphset:reference-only:a.ss01"]
    assert not {"outline", "advance"} & checks.keys()
    shaped = [d for d in report.differences if d.check == "shaping"]
    assert {d.detail["feature"] for d in shaped} == {"ss01", "cv01"}
    assert {d.locations[0]["font"][0][0] for d in shaped} == {"a.ss02"}

    # ss01 and cv01 now point at another glyph: no removal derives that
    # (the shortened lists would give `a` itself), so it stays open.
    assert report.explained == []
    # `ss01` and `cv01` stay and gave it: a loss, not a removal.
    assert report.removed == {
        "glyphs": 1, "glyphs_lost": 1, "codepoints": 0,
        "private_use_codepoints": 0, "trimmed_codepoints": 0,
        "features": [], "alternates": {},
    }
    (gone,) = [d for d in report.differences if d.check == "glyphset"]
    assert gone.detail["lost"] is True


def test_dropped_feature_explains_its_tests(make_font):
    report = run_diff(make_font("base", second_alt=True),
                      make_font("ss02", second_alt=True, drop_alt=True))

    # Seen from the other side, the font has an a.ss01 the reference
    # lacks: an addition, so nothing is dropped and nothing follows.
    assert report.removed["features"] == []
    assert report.explained == []

    report = run_diff(make_font("base"), make_font("ss02", second_alt=True))
    assert report.removed["features"] == ["ss02"]
    assert report.removed["glyphs"] == 1
    tests = [d for d in report.differences if d.check == "shaping"]
    assert tests and all(d.detail["follows_from"]["features"] == ["ss02"]
                         for d in tests)
    # The feature lists too; only the removed glyph is the removal itself.
    assert [d.id for d in report.differences
            if not d.detail.get("follows_from")] == [
        "glyphset:reference-only:a.ss02"]


def test_a_neighbour_follows_only_where_the_expected_font_agrees(
        make_font):
    """`calt` keeps `A` plain before `V` and a private-use character;
    with that character gone the font sets `A.alt`. The reference less
    its removals does too: that follows. A kerning change of the same
    pair does not."""

    calt = """
        feature calt { ignore sub A' V pua; sub A' V by A.alt; } calt;
        feature kern { pos pua A -40; pos A.alt V -20; } kern;"""
    ref = make_font("ref", extra=(("A.alt", None), ("pua", 0xE000)),
                    fea=calt)
    kept = calt.replace("ignore sub A' V pua; ", "").replace(
        "pos pua A -40; ", "")
    report = run_diff(make_font("ok", extra=(("A.alt", None),),
                                fea=kept), ref)
    assert _by_id(report)["kerning:AV"].detail["follows_from"] == {
        "neighbours": ["U+E000"]}

    report = run_diff(make_font("bad", extra=(("A.alt", None),),
                                fea=kept.replace("-20", "-90")), ref)
    assert "follows_from" not in _by_id(report)["kerning:AV"].detail


def test_aalt_follows_only_from_the_glyphs_own_list(make_font):
    """`aalt` lists `A.pn` (from `pnum`), `A.alt`, `A.p`. With `pnum`
    gone, `aalt=1` gives `A.alt`: that follows. A font whose list lost
    `A.alt` as well gives `A.p`: open, though `A.p` is in the list and
    an entry did leave it."""

    glyphs = (("A.alt", None), ("A.p", None), ("A.pn", None))
    switches = """
        feature ss09 { sub A by A.alt; } ss09;
        feature tnum { sub A by A.p; } tnum;"""
    ref = make_font("ref", extra=glyphs, fea="""
        feature aalt { feature pnum; feature ss09; feature tnum; } aalt;
        feature pnum { sub A by A.pn; } pnum;""" + switches)

    def font(name, aalt):
        return make_font(name, extra=glyphs[:2], fea=f"""
            feature aalt {{ {aalt} }} aalt;""" + switches)

    test = "shaping:aalt=on:A"
    report = run_diff(font("ok", "feature ss09; feature tnum;"), ref)
    assert _by_id(report)[test].detail["follows_from"] == {
        "alternates": ["aalt A: A.pn (removed) left its list"],
        "glyphs": ["A.pn"]}

    report = run_diff(font("bad", "feature tnum;"), ref)
    detail = _by_id(report)[test].detail
    assert "follows_from" not in detail and "cause" not in detail


def test_a_list_walked_otherwise_is_a_cause_for_glyphs_only(make_font):
    """`aalt` lists the same alternates per glyph in both fonts, but the
    reference walks `A` on to `A.alt`'s list through a second lookup:
    the glyph test gets the cause. A kerning test of the same unit
    moves too, and positions are not derived: open, no cause."""

    glyphs = (("A.alt", None), ("A.x", None), ("A.y", None))
    rest = """
        feature ss09 { sub A by A.alt; } ss09;
        feature ss10 { sub A.alt from [A.x A.y]; } ss10;
        feature kern { pos A.alt V -30; pos A.x V -20; } kern;"""
    ref = make_font("ref", extra=glyphs, fea="""
        lookup one { sub A by A.alt; } one;
        lookup many { sub A.alt from [A.x A.y]; } many;
        feature aalt { lookup one; lookup many; } aalt;""" + rest)
    font = make_font("font", extra=glyphs, fea="""
        lookup both { sub A from [A.alt]; sub A.alt from [A.x A.y]; } both;
        feature aalt { lookup both; } aalt;""" + rest)
    report = _by_id(run_diff(font, ref))

    assert report["shaping:aalt=on:A"].detail["cause"] == {
        "alternates_order": ["A"], "features": ["aalt"]}
    kerning = report["kerning:AV:aalt=1"].detail
    assert "cause" not in kerning and "follows_from" not in kerning


def test_removals_name_what_a_unit_touches():
    """The names only: whether a unit follows is the expected font's
    call (`ShapingComparison`)."""

    from types import SimpleNamespace

    from swinter.diff.corpus import Run
    from swinter.diff.removals import Removals

    class Ref:
        glyph_order = ("notdef", "G", "asterisk", "four.alt")

    # A kerning chain: "G*" then "*" and the gone U+E000, whose glyph
    # went too; "*" lost its code point, not private use: no removal.
    run = Run("kerning", None, None, {}, None, "dflt")
    run.segments = [(0x47,), (0x2A,), (0xE000,)]
    run.units = [(0, 2), (1, 3)]
    removals = Removals(frozenset({3}), frozenset({3}),
                        frozenset({0x2A, 0xE000}), frozenset({"ss01"}))
    out = SimpleNamespace(gids=[1, 2, 3], clusters=[0, 1, 2])

    assert removals.touched(Ref, run, 1, 3, out) == {
        "codepoints": ["U+E000"], "glyphs": ["four.alt"]}
    assert removals.touched(Ref, run, 0, 2, out) == {
        "neighbours": ["U+E000"]}
    run.features = {"ss01": 1}
    assert removals.touched(Ref, run, 0, 2, out)["features"] == ["ss01"]


# -- Faults a removal must not explain (the review of PR #28) ----------------


def test_kept_switch_that_lost_a_mapping_stays_open(make_font):
    """`salt` went, and `cv02` lost `A`, which `salt` offered too. Only
    `aalt` holds other features' entries: `cv02`'s are its own."""

    glyphs = (("A.alt", None), ("V.alt", None))
    ref = make_font("ref", extra=glyphs, fea="""
        feature cv02 { sub A by A.alt; sub V by V.alt; } cv02;
        feature salt { sub A by A.alt; } salt;""")
    font = make_font("font", extra=glyphs, fea="""
        feature cv02 { sub V by V.alt; } cv02;""")
    report = run_diff(font, ref)

    assert report.removed["features"] == ["salt"]
    cv02 = _by_id(report)["shaping:cv02=on:A"]
    assert "follows_from" not in cv02.detail
    assert _by_id(report)["shaping:salt=on:A"].detail[
        "follows_from"] == {"features": ["salt"]}


def test_removed_glyph_that_a_kept_feature_reached_is_lost(make_font):
    """`numr` stays, so `V.numr`, which it gave, is a loss, not a
    removal: the glyph and the `numr` test stay open."""

    ref = make_font("ref", extra=(("A.numr", None), ("V.numr", None)),
                    fea="feature numr { sub A by A.numr; sub V by V.numr; }"
                        " numr;")
    font = make_font("font", extra=(("A.numr", None),),
                     fea="feature numr { sub A by A.numr; } numr;")
    report = run_diff(font, ref)

    assert report.removed["glyphs_lost"] == 1
    gone = _by_id(report)["glyphset:reference-only:V.numr"]
    assert gone.detail["lost"] is True
    assert "reached by what stays" in gone.message
    assert report.explained == []


def test_kerning_change_beside_a_removed_code_point_stays_open(make_font):
    """The chain sets "AV" before a removed private-use character: the
    neighbour is no excuse, as "AV" alone kerns otherwise too."""

    ref = make_font("ref", extra=(("pua", 0xE000),),
                    fea="feature kern { pos pua A -40; } kern;")
    report = run_diff(make_font("font", kern=-150), ref)

    av = _by_id(report)["kerning:AV"]
    assert "follows_from" not in av.detail
    beside = [d for d in report.differences
              if d.detail.get("follows_from") and d.check != "OS/2"]
    assert beside and all(d.detail["follows_from"]["codepoints"] == [
        "U+E000"] for d in beside)
    # The character's Unicode range bit and the last character index
    # follow from `cmap` (`removals._cmap_field_cause`).
    assert {d.id for d in report.differences if d.check == "OS/2"
            and "cmap_fields" in d.detail.get("follows_from", {})} == {
        "OS/2:ulUnicodeRange2", "OS/2:usLastCharIndex"}

    # Kerning kept: only the tests with the removed character differ.
    report = run_diff(make_font("same"), ref)
    assert "kerning:AV" not in _by_id(report)


# -- A coverage trim: declared characters, nothing else ---------------------

TRIM_KERN = ("feature kern { pos A B -30; pos A beta -30; pos beta V -12; }"
             " kern;")
"""The reference's extra kerning: `beta`, which a trim cuts, with `A`
and `V`, and `B`, which stays."""


def _trimmed(make_font, name: str = "font", fea: str = "", **options):
    """The font less `beta` and U+03B2: what the trim declares."""

    return make_font(name, extra=(("B", 0x42),),
                     fea="feature kern { pos A B -30; } kern;\n" + fea,
                     **options)


def _reference(make_font, fea: str = ""):
    return make_font("ref", extra=(("B", 0x42), ("beta", 0x3B2)),
                     fea=TRIM_KERN + "\n" + fea)


def _unexplained(report) -> list[Difference]:
    """Open records that are neither a removal itself (the glyph, the
    code point) nor follow from one, and name no cause."""

    return report.unexplained


def _cut_glyphs(report) -> list[str]:
    """The ids of records of kept text the cut changed: named, open."""

    return [d.id for d in report.differences
            if "cut_glyphs" in d.detail.get("cause", {})]


def test_trimmed_characters_are_removals(make_font):
    """Declared, U+03B2 and the glyph only it reached are removals: the
    tests that set them follow; without the declaration they are
    lost."""

    font, ref = _trimmed(make_font), _reference(make_font)
    report = run_diff(font, ref, trimmed=Declared({0x3B2: "greek"}))

    assert report.removed["trimmed_codepoints"] == 1
    assert report.removed["glyphs_lost"] == 0
    assert _by_id(report)["cmap:U+03B2"].detail["trimmed"] == "greek"
    assert _unexplained(report) == []
    follows = [d.detail["follows_from"] for d in report.differences
               if d.detail.get("follows_from")]
    assert follows and all(f.keys() & {"trimmed", "neighbours",
                                       "cmap_fields"} for f in follows)

    report = run_diff(font, ref)
    assert report.removed["glyphs_lost"] == 1
    assert report.explained == []


@pytest.mark.parametrize(("options", "ref_fea", "fea", "check"), [
    ({"kern": -150}, "", "", "kerning"),
    ({"wide_a": 6}, "", "", "outline"),
    ({}, "feature salt { sub A by B; } salt;",
     "feature salt { sub A by V; } salt;", "shaping"),
    ({}, "feature mark { pos base B <anchor 300 600> mark @TOP; } mark;",
     "feature mark { pos base B <anchor 320 600> mark @TOP; } mark;",
     "marks"),
])
def test_a_change_among_what_stays_stays_open_under_a_trim(
        make_font, options, ref_fea, fea, check):
    """A trim excuses its own characters only: kerning, an outline, a
    substitution and a mark position of glyphs that stay stay open."""

    report = run_diff(_trimmed(make_font, fea=fea, **options),
                      _reference(make_font, ref_fea),
                      trimmed=Declared({0x3B2: "greek"}))

    assert {d.check for d in _unexplained(report)} >= {check}
    assert any("trimmed" in d.detail.get("follows_from", {})
               for d in report.differences)


def test_a_trimmed_character_the_font_keeps_is_a_difference(make_font):
    """Declaring `B` cut does not excuse a font that still has it."""

    report = run_diff(_trimmed(make_font), _reference(make_font),
                      trimmed=Declared({0x3B2: "greek", 0x42: "latin"}))

    assert _by_id(report)["trimmed:U+0042"].detail["group"] == "latin"
    assert _by_id(report)["trimmed:U+0042"] in _unexplained(report)


def test_a_declared_character_the_font_keeps_still_reaches(make_font):
    """`B` is declared but kept: `B.alt`, which `salt` gives it, is a
    loss when it goes, not a removal."""

    salt = "feature salt { sub B by B.alt; } salt;"
    ref = make_font("ref", extra=(("B", 0x42), ("beta", 0x3B2),
                                  ("B.alt", None)),
                    fea=TRIM_KERN + "\n" + salt)
    font = _trimmed(make_font,
                    fea="feature salt { sub A by A; } salt;")
    report = run_diff(font, ref,
                      trimmed=Declared({0x3B2: "greek", 0x42: "latin"}))

    assert _by_id(report)["glyphset:reference-only:B.alt"].detail["lost"]
    assert "follows_from" not in _by_id(report)["shaping:salt=on:B"].detail


def test_a_trimmed_glyph_a_kept_feature_reaches_is_lost(make_font):
    """`salt` stays and gave `beta` for `A`: the glyph is a loss, though
    its character is declared."""

    report = run_diff(
        _trimmed(make_font, fea="feature salt { sub V by B; } salt;"),
        _reference(make_font,
                   "feature salt { sub A by beta; sub V by B; } salt;"),
        trimmed=Declared({0x3B2: "greek"}))

    assert _by_id(report)["glyphset:reference-only:beta"].detail["lost"]
    assert "follows_from" not in _by_id(report)["shaping:salt=on:A"].detail


def test_a_trimmed_glyph_kept_text_reached_goes_with_its_rules(make_font):
    """`ccmp` made `Ḃ` of `B` and an acute; the record names the glyph:
    it is a removal with its rule, and the reader sees `B` + acute set
    otherwise: the cause ``cut_glyphs``, open. Not named, it is a
    loss."""

    kept = "sub V acutecomb by aacute;"
    ref = make_font("ref", extra=(("B", 0x42), ("beta", 0x3B2),
                                  ("Bdot", 0x1E02)),
                    fea=TRIM_KERN + f"\nfeature ccmp {{ {kept} "
                    "sub B acutecomb by Bdot; } ccmp;")
    font = _trimmed(make_font, fea=f"feature ccmp {{ {kept} }} ccmp;")
    cut = {0x3B2: "greek", 0x1E02: "latin"}
    report = run_diff(font, ref, trimmed=Declared(
        cut, {"Roman": {"beta": "greek", "Bdot": "latin"}}))

    assert report.removed["glyphs_lost"] == 0
    assert _unexplained(report) == []
    assert "shaping:ccmp=on:B\u0301" in _cut_glyphs(report)
    assert all(not d.accepted for d in report.differences
               if d.id in _cut_glyphs(report))

    report = run_diff(font, ref, trimmed=Declared(cut))
    assert _by_id(report)["glyphset:reference-only:Bdot"].detail["lost"]


@pytest.mark.parametrize(("ref_fea", "fea", "unit"), [
    # A chain through the named glyph, both ends kept: A to beta to B
    ("feature calt { lookup one { sub A by beta; } one; "
     "lookup two { sub beta by B; } two; sub V' V by a; } calt;",
     "feature calt { sub V' V by a; } calt;", "shaping:calt=on:A"),
    # A ligature of kept glyphs, the ligature named
    ("feature liga { sub A V by beta; sub V A by B; } liga;",
     "feature liga { sub V A by B; } liga;", "kerning:AV"),
])
def test_kept_text_a_named_glyph_took_is_named_not_followed(
        make_font, ref_fea, fea, unit):
    """Kept text that set a named glyph sets otherwise: the record
    names the cut and stays open; nothing of it follows."""

    report = run_diff(_trimmed(make_font, fea=fea),
                      _reference(make_font, ref_fea),
                      trimmed=Declared({0x3B2: "greek"},
                                       {"Roman": {"beta": "greek"}}))

    assert unit in _cut_glyphs(report)
    assert "follows_from" not in _by_id(report)[unit].detail
    assert _unexplained(report) == []


def test_a_cut_neighbour_excuses_no_glyph_a_unit_set(make_font):
    """#42's second review: `ccmp` made `á` of `a` and U+0301, and the
    test run set a cut mark (U+0300) beside it. The neighbour excuses
    nothing the unit set through a removed glyph of its own."""

    def mark(tt):
        tt["GDEF"].table.GlyphClassDef.classDefs["dg"] = 3

    ref = make_font(
        "ref", extra=(("aac", 0xE1), ("dg", 0x300)),
        fea="feature ccmp { sub a acutecomb by aac; } ccmp;\n"
        "markClass dg <anchor -100 500> @TOP2;\n"
        "feature mark { pos base a <anchor 200 500> mark @TOP2; } mark;")
    _edited(ref, ref, mark)
    report = run_diff(make_font("font"), ref, trimmed=Declared(
        {0xE1: "pinyin", 0x300: "marks"},
        {"Roman": {"aac": "pinyin", "dg": "marks"}}))

    unit = _by_id(report)["marks:a\u0301"]
    assert "follows_from" not in unit.detail
    assert unit.detail["cause"] == {"cut_glyphs": ["aac"]}


def _wider_v(tt):
    a, lsb = tt["hmtx"].metrics["V"]
    tt["hmtx"].metrics["V"] = (a + 7, lsb)


def _taller(tt):
    tt["hhea"].ascent += 10


def _range_bit(tt):
    tt["OS/2"].ulUnicodeRange1 ^= 1


def _wider_bounds(tt):
    tt["head"].xMax += 5


def _ligature_class(tt):
    tt["GDEF"].table.GlyphClassDef.classDefs["V"] = 2


def _beta_capital(tt):
    for table in tt["cmap"].tables:
        if table.isUnicode():
            table.cmap[0x392] = "B"


MARK_SET = ("@MS = [{}]; feature liga {{ lookup s {{ lookupflag "
            "UseMarkFilteringSet @MS; sub A V by B; }} s; }} liga;")


@pytest.mark.parametrize(("font_fea", "ref_fea", "ref_edit", "font_edit",
                          "unit"), [
    ("", "", None, _wider_v, "advance:V"),
    ("feature kern { pos B V -55; } kern;",
     "feature kern { pos [B beta] V -40; } kern;", None, None, "kerning:BV"),
    ("", "feature kern { pos [B beta] V -40; } kern;", None, None,
     "kerning:BV"),
    ("feature mark { pos base B <anchor 312 600> mark @TOP; } mark;",
     "feature mark { pos base [B beta] <anchor 300 600> mark @TOP; } mark;",
     None, None, "marks:B\u0301"),
    ("", "", _beta_capital, None, "cmap:U+0392"),
    ("", "", None, _taller, "hhea:ascent"),
    ("", "", None, _range_bit, "OS/2:ulUnicodeRange1"),
    ("", "", None, _ligature_class, "GDEF:class:V"),
    (MARK_SET.format("acutecomb"), MARK_SET.format("acutecomb a beta"),
     None, None, "GDEF:markset:reference:a"),
])
def test_a_trim_hides_no_change_among_what_stays(
        make_font, font_fea, ref_fea, ref_edit, font_edit, unit):
    """The attacks of #42's review that a trim must not hide: a kept
    advance, a class kerning or anchor that lost the cut member and
    changed, a second code point of a kept glyph, a line metric, a range
    bit, a glyph class, a mark set that lost a kept glyph."""

    font = _trimmed(make_font, fea=font_fea)
    ref = _reference(make_font, ref_fea)
    for path, edit in ((font, font_edit), (ref, ref_edit)):
        if edit is not None:
            _edited(path, path, edit)
    report = run_diff(font, ref, trimmed=Declared(
        {0x3B2: "greek"}, {"Roman": {"beta": "greek"}}))

    assert unit in {d.id for d in _unexplained(report)}


def test_a_bound_moves_with_the_trim_only(make_font):
    """`beta` is the widest: `head` follows when it moves as the removal
    moves it, and stays open when it moves besides."""

    fill = tuple((f"x{i}", None) for i in range(8))
    declared = Declared({0x3B2: "greek"}, {"Roman": {"beta": "greek"}})
    ref = make_font("ref", extra=(("B", 0x42), *fill, ("beta", 0x3B2)),
                    fea=TRIM_KERN)
    font = make_font("font", extra=(("B", 0x42), *fill),
                     fea="feature kern { pos A B -30; } kern;")

    assert _unexplained(run_diff(font, ref, trimmed=declared)) == []
    _edited(font, font, _wider_bounds)
    assert "head:xMax" in {d.id for d in _unexplained(
        run_diff(font, ref, trimmed=declared))}


def test_a_trim_removes_the_switches_it_declares_only(make_font):
    """`calt` held one rule, and it named `beta`: the feature went with
    it. Undeclared, that is a loss; declared, a removal."""

    font = _trimmed(make_font)
    ref = _reference(make_font, "feature calt { sub a' [V beta] by "
                     "a.ss01; } calt;")
    cut = {0x3B2: "greek"}

    report = run_diff(font, ref, trimmed=Declared(cut))
    assert report.removed["features"] == []
    assert any("calt" in d.id for d in _unexplained(report))

    report = run_diff(font, ref, trimmed=Declared(
        cut, features={"calt": "greek"}))
    assert report.removed["features"] == ["calt"]
    assert _unexplained(report) == []


def test_a_declaration_the_reference_never_had_is_a_difference(make_font):
    """`gamma` and U+03B3 were never there, in a group the reference
    holds `beta` of; a group the reference holds nothing of was cut
    before it."""

    report = run_diff(_trimmed(make_font), _reference(make_font),
                      trimmed=Declared(
                          {0x3B2: "greek", 0x3B3: "greek", 0x3C9: "old"},
                          {"Roman": {"beta": "greek", "gamma": "greek"}},
                          {"ss09": "greek"}))

    assert {d.id for d in _unexplained(report)} == {
        "trimmed:never:U+03B3", "trimmed:never:glyph:gamma",
        "trimmed:never:feature:ss09"}
    assert report.removed["trimmed_before"] == ["old"]

    # Unless the record says the style never mapped it
    report = run_diff(_trimmed(make_font), _reference(make_font),
                      trimmed=Declared({0x3B2: "greek", 0x3B3: "greek"},
                                       unmapped={"Roman": {0x3B3}}))
    assert _unexplained(report) == []


def test_a_trimmed_glyph_the_font_keeps_is_a_difference(make_font):
    report = run_diff(_trimmed(make_font), _reference(make_font),
                      trimmed=Declared({0x3B2: "greek"},
                                       {"Roman": {"B": "latin"}}))

    assert _by_id(report)["trimmed:glyph:B"] in _unexplained(report)


def test_cli_reads_the_trim_record(make_font, tmp_path: Path):
    from swinter import trim

    # The record names the built fonts' glyphs by production name where
    # the source name differs; no history is read.
    record = tmp_path / "trimmed.toml"
    trim.dump([trim.Group("greek", "Greek", "0" * 40, [0x3B2],
                          {"Roman": ["beta.src"]},
                          skipped={"Roman": ["lam"]},
                          production={"Roman": {"beta.src": "beta"}})],
              record)
    assert trim.declared(record).styles == {
        "Roman": {"beta": "greek", "lam": "greek"}}

    trim.dump([trim.Group("greek", "Greek", "0" * 40, [0x3B2],
                          {"Roman": ["beta.src"]},
                          production={"Roman": {"beta.src": "beta"}})],
              record)
    font, ref = _trimmed(make_font), _reference(make_font)
    out = tmp_path / "out.json"
    assert main(["diff", str(font), str(ref), "--trimmed", str(record),
                 "--json", str(out)]) == 1
    data = json.loads(out.read_text())
    assert data["summary"]["removed"]["trimmed_codepoints"] == 1
    assert data["summary"]["removed"]["glyphs_lost"] == 0

    record.write_text("[[group]]\nid = 1\n")
    assert main(["diff", str(font), str(ref), "--trimmed",
                 str(record)]) == 2


def test_kerning_change_is_found_at_every_location(make_font):
    report = run_diff(make_font("tight", kern=-120), make_font("base"))

    kerning = [d for d in report.differences if d.check == "kerning"]
    assert [d.id for d in kerning] == ["kerning:AV"]
    assert {loc["max_delta"] for loc in kerning[0].locations} == {40}
    assert len(kerning[0].locations) == 2


def test_outline_change_is_found_with_glyph_info(make_font):
    report = run_diff(make_font("wide", wide_a=30), make_font("base"))

    ids = _checks(report)
    assert ids["outline"] == ["outline:a", "outline:aacute"]
    diff = next(d for d in report.differences if d.id == "outline:a")
    assert diff.detail["glyph"]["codepoints"] == ["U+0061"]
    assert diff.locations[0]["ink_difference_units2"] > 0
    # The mark anchor did not move, the base did not change its anchor:
    # nothing else differs.
    assert set(ids) == {"outline"}


# ---------------------------------------------------------------------------
# Tests that set their glyphs, and the table gate


FIGURES = (("comma", 0x2C), ("seven", 0x37), ("comma.numr", None),
           ("seven.numr", None), ("comma.numr.ss07", None),
           ("seven.numr.ss07", None))
NUMR_SS07 = """
    feature numr { sub comma by comma.numr; sub seven by seven.numr; } numr;
    feature ss07 {
        sub comma.numr by comma.numr.ss07;
        sub seven.numr by seven.numr.ss07;
    } ss07;
    feature kern { pos comma.numr.ss07 seven.numr %d; } kern;"""


def _figures(make_font, name: str, kern: int):
    return make_font(name, extra=FIGURES, fea=NUMR_SS07 % kern)


def test_a_pair_its_merged_recipes_miss_is_set_isolated(make_font):
    """The reviewers' planted fault: `comma.numr.ss07` kerned against
    `seven.numr`. Their recipes merged, `numr` and `ss07`, turn the
    seven into `seven.numr.ss07`: the merged text tests another pair.
    The test is laid out again, each recipe's features on its own span,
    and finds the change; the table gate finds it by glyph."""

    report = run_diff(_figures(make_font, "font", -300),
                      _figures(make_font, "ref", -10))
    kerning = [d for d in report.differences if d.check == "kerning"]
    assert [(d.detail["text"], d.detail["spans"], d.detail["max_delta"])
            for d in kerning] == [
        (",7", [{"numr": 1, "ss07": 1}, {"numr": 1}], 290)]
    assert kerning[0].id == "kerning:,7:spans=numr=1+ss07=1|numr=1"

    gate = _by_id(report)["GPOS:kern:comma.numr.ss07"]
    assert gate.detail["seconds"] == ["seven.numr"]
    assert gate.detail["max_delta"] == 290

    reach = report.coverage["kerning"].extra["reach"]
    for side in ("font", "reference"):
        assert (reach[side]["isolated"], reach[side]["unreachable"]) == (
            1, 0)
        assert reach[side]["merged"] == reach[side]["targets"] - 1


def test_a_pair_no_text_sets_is_counted_and_gated(make_font):
    """`A` kerned with Greek Alpha: no text run of one script sets the
    pair, so no shaped test exists; the table gate alone sees the
    change, and the report counts the pair as not reachable by text.
    Its lookup, which nothing else uses, is reached by no test."""

    def font(name, kern):
        return make_font(name, extra=(("Alpha", 0x391),),
                         fea=f"feature kern {{ pos A Alpha {kern}; }} kern;")

    report = run_diff(font("font", -300), font("ref", -10))
    assert _checks(report) == {
        "GPOS": ["GPOS:kern:A"],
        "coverage": ["coverage:font:GPOS:3", "coverage:reference:GPOS:3"]}
    reach = report.coverage["kerning"].extra["reach"]["reference"]
    assert reach["unreachable"] == 1
    (example,) = reach["unreachable_by_reason"]["two scripts"]["examples"]
    assert example == {"glyphs": ["A", "Alpha"], "text": "A\u0391"}


def _composing(path: Path, out: Path, raise_anchor: int = 0) -> Path:
    """Map U+00E1 to `aacute`, so HarfBuzz composes `a` + U+0301; raise
    the anchors of `a` by ``raise_anchor``."""

    tt = TTFont(path)
    for table in tt["cmap"].tables:
        if table.isUnicode():
            table.cmap[0xE1] = "aacute"
    for lookup in tt["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            if lookup.LookupType == 4 and "a" in st.BaseCoverage.glyphs:
                record = st.BaseArray.BaseRecord[
                    st.BaseCoverage.glyphs.index("a")]
                for anchor in record.BaseAnchor:
                    anchor.YCoordinate += raise_anchor
    tt.save(out)
    return out


def test_an_attachment_no_text_sets_is_counted_and_gated(make_font,
                                                         tmp_path: Path):
    """`a` + U+0301 composes to `aacute`: the mark test of `a` sets no
    mark on `a`. It counts as not reachable, composed; its moved anchor
    shows in the table gate only, and the lookup that only test reached
    counts as reached by none, loudly."""

    base = make_font("base")
    report = run_diff(_composing(base, tmp_path / "f.ttf", 40),
                      _composing(base, tmp_path / "r.ttf"))
    assert _checks(report) == {
        "GPOS": ["GPOS:mark:a"],
        "coverage": ["coverage:font:GPOS:2", "coverage:reference:GPOS:2"]}
    assert _by_id(report)["GPOS:mark:a"].detail["seconds"] == [
        "acutecomb"]
    reach = report.coverage["marks"].extra["reach"]["reference"]
    assert (reach["targets"], reach["unreachable"]) == (1, 1)
    assert reach["unreachable_by_reason"]["composed"]["examples"][0][
        "set"] == ["aacute"]


def _second_value_format(path: Path, out: Path) -> Path:
    """Give every pair subtable a second value format of zeros: values
    stay, but HarfBuzz now skips the second glyph of each pair."""

    from fontTools.ttLib.tables.otBase import ValueRecord

    tt = TTFont(path)
    for lookup in tt["GPOS"].table.LookupList.Lookup:
        for st in lookup.SubTable:
            if lookup.LookupType != 2:
                continue
            st.ValueFormat2 = 0x0004
            for pairs in st.PairSet:
                for rec in pairs.PairValueRecord:
                    rec.Value2 = ValueRecord()
                    rec.Value2.XAdvance = 0
    tt.save(out)
    return out


def test_a_pair_that_skips_its_second_glyph_is_gated(make_font,
                                                     tmp_path: Path):
    """Every value equal, yet `V` of `AV` starts no pair of its own: the
    gate says the pair skips its second glyph now."""

    base = make_font("base")
    report = run_diff(_second_value_format(base, tmp_path / "f.ttf"), base)
    gate = _by_id(report)["GPOS:kern:A"]
    assert gate.detail["seconds"] == ["V"]
    (cell,) = gate.locations[0]["cells"]
    assert cell == ["V", {"skips second glyph": [1, 0]}]


def test_what_the_gate_does_not_model_fails(make_font):
    """Contextual kerning, and the pair lookup only it calls, are
    compared by no gate: each font gets a record, so the diff fails,
    though the fonts are the same. (Shaping reaches neither yet: the
    coverage check says so too.)"""

    fea = """
        lookup near { pos A V -20; } near;
        feature kern { pos A' lookup near V; } kern;"""
    font = make_font("ctx", fea=fea)
    report = run_diff(font, font)
    gate = {d.id: d.message for d in report.differences
            if d.check == "GPOS"}
    assert gate == {
        "GPOS:not-compared:font:lookup:3": "font: lookup 3, called from a "
        "contextual one: not compared by the table gate",
        "GPOS:not-compared:font:lookup:4": "font: lookup 4 of type 8: not "
        "compared by the table gate",
        "GPOS:not-compared:reference:lookup:3": "reference: lookup 3, "
        "called from a contextual one: not compared by the table gate",
        "GPOS:not-compared:reference:lookup:4": "reference: lookup 4 of "
        "type 8: not compared by the table gate",
    }
    assert not report.passed


def test_every_number_of_an_alternate_list_is_shaped(make_font):
    """`aalt` lists four alternates of `A`; the font swaps the last two
    (as swapping `sups` and `tnum` in Swinter's `aalt` does to digits).
    `aalt` on alone, the number 1, sees nothing."""

    glyphs = tuple((f"A.a{i}", None) for i in range(1, 5))

    def font(name, order):
        alts = " ".join(f"A.a{i}" for i in order)
        return make_font(name, extra=glyphs,
                         fea=f"feature aalt {{ sub A from [{alts}]; }} aalt;")

    report = run_diff(font("font", (1, 2, 4, 3)), font("ref", (1, 2, 3, 4)))
    assert sorted(d.id for d in report.differences) == [
        "shaping:aalt=3:A", "shaping:aalt=4:A"]
    # Each number up to one past the end of the list.
    states = {d.id: d.detail["state"] for d in report.differences}
    assert states == {"shaping:aalt=3:A": 3, "shaping:aalt=4:A": 4}
    assert report.coverage["shaping"].extra["feature_tests"] >= 5


def _report_with(*diffs):
    from swinter.diff.report import Report

    report = Report(font={}, reference={}, tolerances={})
    for d in diffs:
        report.add(d)
    return report


def test_accept_rules_take_exact_ids():
    report = _report_with(
        Difference("name", "name:3/1/0x409/1", "x"),
        Difference("name", "name:3/1/0x409/2", "y"),
    )
    rule = AcceptRule(("name:3/1/0x409/1",), 1, "old-pipeline", "test")
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["name:3/1/0x409/2"]
    assert rule.matched == ["name:3/1/0x409/1"]
    assert rule.problems() == []


def test_accept_rules_fail_on_another_count():
    report = _report_with(Difference("kerning", "kerning:AV", "x"))
    stale = AcceptRule(("kerning:AV", "kerning:To"), 2, "compiler", "test")
    report.apply_accept_rules([stale])

    assert report.open_differences == []
    assert not report.passed
    assert any("expected 2" in p for p in report.rule_problems)
    assert any("kerning:To" in p for p in report.rule_problems)


def test_accept_rules_can_require_detail_values():
    report = _report_with(
        Difference("glyf", "glyf:use_my_metrics", "x",
                   {"font": 0, "reference": 3}),
    )
    rule = AcceptRule(("glyf:use_my_metrics",), 1, "compiler", "test",
                      {"font": 0, "reference": 2})
    report.apply_accept_rules([rule])

    assert [d.id for d in report.open_differences] == ["glyf:use_my_metrics"]


def test_accept_file_rejects_patterns(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    accept.write_text('[[accept]]\nmatch = "name:*"\nkind = "x"\n'
                      'cause = "y"\n')
    with pytest.raises(ValueError, match="keys must be"):
        load_accept_rules(accept)


def test_accept_file_keeps_rules_of_this_font(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    rule = ('[[accept]]\nids = ["a"]\nhits = 1\nkind = "x"\n'
            'cause = "y"\n')
    accept.write_text(rule + 'font = "Roman"\n' + rule)

    assert len(load_accept_rules(accept, "Roman")) == 2
    assert len(load_accept_rules(accept, "Italic")) == 1


# ---------------------------------------------------------------------------
# What each check sees


def test_single_positioning_change_is_found(make_font):
    report = run_diff(make_font("wide", cpsp=60), make_font("base"))

    diff = next(d for d in report.differences
                if d.id == "shaping:cpsp=on:A")
    assert diff.detail["kind"] == "trailing"
    assert diff.detail["max_delta"] == 50


def test_feature_param_change_is_found(make_font):
    report = run_diff(make_font("label", cv01_label="Other a"),
                      make_font("base"))

    assert _checks(report)["features"] == ["features:GSUB cv01 params"]


def test_component_depth_is_found(make_font):
    report = run_diff(make_font("nested", nested=True), make_font("base"))

    # Same outline, one level deeper: only the glyf check can tell.
    assert _checks(report) == {"glyf": ["glyf:depth:aacute"]}
    assert report.coverage["glyf"].extra["max_component_depth"] == {
        "font": 2, "reference": 1}


def test_unreached_lookup_fails(make_font):
    report = run_diff(make_font("dead", dead_lookup=True),
                      make_font("base"))

    coverage = [d for d in report.differences if d.check == "coverage"]
    assert len(coverage) == 1
    assert coverage[0].detail["dead"] is True
    assert coverage[0].id.startswith("coverage:font:GSUB:")


def test_contour_order_and_start_do_not_matter():
    square = [("M", ((0, 0),)), ("L", ((0, 10),)), ("L", ((10, 10),)),
              ("L", ((10, 0),)), ("Z", ())]
    rotated = [("M", ((10, 10),)), ("L", ((10, 0),)), ("L", ((0, 0),)),
               ("L", ((0, 10),)), ("Z", ())]
    shifted = [(op, tuple((x + 2, y) for x, y in pts))
               for op, pts in square]

    assert compare_outlines(square, rotated, 1.0).equal
    assert compare_outlines(square, rotated, 1.0).reordered
    assert not compare_outlines(square, shifted, 1.0).equal


def test_a_quarter_unit_is_a_difference():
    square = [("M", ((0, 0),)), ("L", ((0, 10),)), ("L", ((10, 10),)),
              ("L", ((10, 0),)), ("Z", ())]
    nudged = [(op, tuple((x + 0.25, y) for x, y in pts))
              for op, pts in square]

    verdict = compare_outlines(nudged, square, 0)
    assert not verdict.equal
    assert verdict.max_delta == 0.25


def test_cli_writes_json_and_sets_exit_code(make_font, tmp_path: Path):
    base = make_font("base")
    tight = make_font("tight", kern=-120)
    out = tmp_path / "diff.json"

    assert main(["diff", str(base), str(base), "--json", str(out)]) == 0
    assert main(["diff", str(tight), str(base), "--json", str(out)]) == 1

    data = json.loads(out.read_text())
    assert data["schema"] == "swinter-diff/1"
    assert data["summary"]["open"] == 2  # the text test and the table
    kern = _by_id_json(data)["kerning:AV"]
    assert kern["detail"]["codepoints"] == ["U+0041", "U+0056"]

    accept = tmp_path / "accept.toml"
    args = ["diff", str(tight), str(base), "--json", str(out),
            "--accept", str(accept)]
    rule = ('[[accept]]\nids = ["kerning:AV", "GPOS:kern:A"]\nhits = {}\n'
            'kind = "compiler"\ncause = "test"\n')
    accept.write_text(rule.format(2))
    assert main(args) == 0
    accept.write_text(rule.format(3))
    assert main(args) == 1


# ---------------------------------------------------------------------------
# Static fonts: shapes, bounding boxes, folders


def _static(make_font, name: str, **options) -> Path:
    """A static copy of the test font, cut at Bold."""

    from fontTools.ttLib import TTFont

    from swinter.static import StaticInstance, cut_instance

    bold = StaticInstance("Test-Bold", "Test", "Bold", "Test", "bold",
                          (("wght", 700),))
    path = make_font(name, **options)
    cut_instance(TTFont(path), bold).save(path)
    return path


def _redraw(path: Path, glyph: str, contours, out: Path) -> Path:
    """Save ``path`` as ``out`` with ``glyph`` drawn from point lists.

    Each contour is a list of on-curve points, joined by lines. The
    bounding box fields of `head` and `hhea` are kept as they were.
    """

    from fontTools.pens.ttGlyphPen import TTGlyphPen
    from fontTools.ttLib import TTFont

    font = TTFont(path, recalcBBoxes=False)
    pen = TTGlyphPen(None)
    for points in contours:
        pen.moveTo(points[0])
        for p in points[1:]:
            pen.lineTo(p)
        pen.closePath()
    glyf = font["glyf"]
    glyf[glyph] = pen.glyph()
    glyf[glyph].recalcBounds(glyf)
    font.save(out)
    return out


# The `A` of the Bold test font: a box, 20..440 x 0..700, drawn as the
# test font draws it, and the same box with a counter.
A_BOX = [(20, 0), (20, 700), (440, 700), (440, 0)]
A_COUNTER = [(100, 100), (300, 100), (300, 600), (100, 600)]


def _outline_diffs(report) -> dict:
    return {d.id: d for d in report.differences if d.check == "outline"}


def test_exact_diff_finds_sub_unit_and_one_unit_changes(make_font,
                                                        tmp_path):
    base = _static(make_font, "base")
    # A speck of 0.5 unit² beside the box, as overlap removal leaves
    # or drops them.
    speck = _redraw(base, "A", [A_BOX, [(500, 300), (500, 301),
                                        (501, 300)]],
                    tmp_path / "speck.ttf")
    moved = _redraw(base, "A", [[(20, 0), (20, 700), (441, 700),
                                 (440, 0)]], tmp_path / "moved.ttf")

    for font, ink in ((speck, 0.5), (moved, 350.0)):
        report = run_diff(font, base)
        outline = _outline_diffs(report)
        assert list(outline) == ["outline:A"]
        assert outline["outline:A"].locations[0][
            "ink_difference_units2"] == pytest.approx(ink)
        assert report.tolerances["shape_units"] == 0


def test_exact_diff_finds_a_unit_in_a_variable_font(make_font):
    report = run_diff(make_font("one", wide_a=1, kern=-81),
                      make_font("base"))

    outline = _outline_diffs(report)
    assert set(outline) == {"outline:a", "outline:aacute"}
    assert {loc["max_point_delta"]
            for loc in outline["outline:a"].locations} == {1.0}
    assert "kerning:AV" in {d.id for d in report.differences}


def test_static_outline_of_other_points_matches_by_shape(make_font,
                                                         tmp_path):
    base = _static(make_font, "base")
    split = [(20, 0), (20, 350), (20, 700), (440, 700), (440, 0)]
    other = _redraw(base, "A", [split], tmp_path / "split.ttf")

    exact = run_diff(other, base)
    loose = run_diff(other, base, OTHER_COMPILER)

    # Exact: a point more is a difference, though the ink is the same.
    (where,) = _outline_diffs(exact)["outline:A"].locations
    assert where["ink_difference_units2"] == 0
    assert loose.differences == []
    assert loose.coverage["outlines"].extra["same_shape"] == 1
    assert loose.tolerances["shape_units"] == 4


def test_static_shape_change_is_found(make_font, tmp_path):
    base = _static(make_font, "base")
    holed = _redraw(base, "A", [A_BOX, A_COUNTER], tmp_path / "holed.ttf")
    # Same contours, the counter drawn the outer box's way: filled.
    filled = _redraw(base, "A", [A_BOX, A_COUNTER[::-1]],
                     tmp_path / "filled.ttf")
    nudged = _redraw(base, "A", [[(20, 0), (20, 700), (450, 700),
                                  (440, 0)]], tmp_path / "nudged.ttf")

    hole = run_diff(holed, filled, OTHER_COMPILER)
    nudge = run_diff(nudged, base, OTHER_COMPILER)

    (diff,) = _outline_diffs(hole).values()
    assert diff.id == "outline:A"
    assert diff.locations[0]["shape_mismatch_units"] >= 64
    assert diff.locations[0]["ink_difference_units2"] == 200 * 500
    (diff,) = _outline_diffs(nudge).values()
    assert 4 < diff.locations[0]["shape_mismatch_units"] <= 10


def test_shape_tolerance_is_for_static_fonts_only(make_font):
    # 3 units wider `a`: other points, within the shape tolerance.
    static = run_diff(_static(make_font, "s3", wide_a=3),
                      _static(make_font, "s0"), OTHER_COMPILER)
    variable = run_diff(make_font("v3", wide_a=3), make_font("v0"),
                        OTHER_COMPILER)

    assert static.differences == []
    assert static.coverage["outlines"].extra["same_shape"] == 2  # a, aacute
    assert "outline:a" in {d.id for d in variable.differences}
    assert "shape_units" not in variable.tolerances


def test_static_bounding_box_may_differ_as_much_as_shapes(make_font,
                                                          tmp_path):
    from fontTools.ttLib import TTFont

    base = _static(make_font, "base")

    def with_xmax(delta: int) -> Path:
        font = TTFont(base, recalcBBoxes=False)
        font["head"].xMax += delta
        out = tmp_path / f"xmax{delta}.ttf"
        font.save(out)
        return out

    near = run_diff(with_xmax(4), base, OTHER_COMPILER)
    far = run_diff(with_xmax(5), base, OTHER_COMPILER)
    exact = run_diff(with_xmax(1), base)

    assert near.differences == []
    assert near.coverage["tables"].extra[
        "bbox_fields_within_shape_tolerance"] == 1
    assert [d.id for d in far.differences] == ["head:xMax"]
    assert [d.id for d in exact.differences] == ["head:xMax"]


def test_cli_tolerances_are_exact_unless_asked(make_font, tmp_path):
    base = _static(make_font, "base")
    moved = _redraw(base, "A", [[(20, 0), (20, 700), (441, 700),
                                 (440, 0)]], tmp_path / "moved.ttf")
    out = tmp_path / "diff.json"

    def diff(*flags: str) -> dict:
        args = ["diff", str(moved), str(base), "--json", str(out), *flags]
        return main(args), json.loads(out.read_text())["tolerances"]

    assert diff() == (1, {"coordinate_units": 0, "position_units": 0,
                          "shape_units": 0})
    code, tolerances = diff("--other-compiler")
    assert code == 0
    assert tolerances["shape_units"] == 4
    code, tolerances = diff("--other-compiler", "--tolerance", "0",
                            "--shape-tolerance", "0")
    assert code == 1
    assert tolerances["position_units"] == 1


def test_accept_rule_may_name_several_fonts(tmp_path: Path):
    accept = tmp_path / "accept.toml"
    accept.write_text('[[accept]]\nids = ["a"]\nhits = 1\nkind = "x"\n'
                      'cause = "y"\nfont = ["Roman", "Bold"]\n')

    assert len(load_accept_rules(accept, "Bold")) == 1
    assert load_accept_rules(accept, "Italic") == []


def test_cli_diffs_folders_by_file_name(make_font, tmp_path: Path):
    import shutil

    fonts, refs = tmp_path / "fonts", tmp_path / "refs"
    fonts.mkdir()
    refs.mkdir()
    for name in ("one", "two"):
        shutil.copy(make_font(name), fonts / f"{name}.ttf")
        shutil.copy(make_font(name), refs / f"{name}.ttf")
    args = ["diff", str(fonts), str(refs), "--json", str(tmp_path / "json")]

    assert main(args) == 0
    assert (tmp_path / "json" / "two.json").is_file()

    shutil.copy(make_font("three"), refs / "three.ttf")
    assert main(args) == 1


def test_cli_pairs_renamed_fonts(make_font, tmp_path: Path):
    import shutil

    fonts, refs = tmp_path / "fonts", tmp_path / "refs"
    fonts.mkdir()
    refs.mkdir()
    for name in ("one", "two"):
        shutil.copy(make_font(name), fonts / f"New-{name}.ttf")
        shutil.copy(make_font(name), refs / f"Old-{name}.ttf")
    out = tmp_path / "json"
    args = ["diff", str(fonts), str(refs), "--json", str(out)]

    assert main(args) == 1
    assert main([*args, "--rename", "Old=New"]) == 0
    assert (out / "New-two.json").is_file()

    shutil.copy(make_font("three"), refs / "Old-three.ttf")
    assert main([*args, "--rename", "Old=New"]) == 1
    assert (out / "Old-three.json").is_file()


@pytest.mark.parametrize("name, rename, paired", [
    ("Inter-Bold.ttf", ("Inter", "Swinter"), "Swinter-Bold.ttf"),
    ("InterDisplay-Bold.ttf", ("Inter", "Swinter"), "SwinterDisplay-Bold.ttf"),
    ("Other-Bold.ttf", ("Inter", "Swinter"), "Other-Bold.ttf"),
    ("Inter-Bold.ttf", None, "Inter-Bold.ttf"),
])
def test_paired_name_swaps_the_prefix_only(name, rename, paired):
    assert paired_name(name, rename) == paired


@pytest.mark.parametrize("text", ["Inter", "=Swinter", "Inter=", "a=b=c"])
def test_rename_needs_old_and_new(text, capsys):
    with pytest.raises(SystemExit):
        main(["diff", "a", "b", "--rename", text])
    assert "OLD=NEW" in capsys.readouterr().err


# ---------------------------------------------------------------------------
# Variations, cmap, hinting and tables the outlines do not show


def _edited(path: Path, out: Path, edit) -> Path:
    """Save ``path`` as ``out`` after ``edit(TTFont)``."""

    from fontTools.ttLib import TTFont

    font = TTFont(path)
    edit(font)
    font.save(out)
    return out


def _add_instance(font, weight: float) -> None:
    """Add a named instance at ``wght`` = ``weight``."""

    from fontTools.ttLib.tables._f_v_a_r import NamedInstance

    instance = NamedInstance()
    instance.coordinates = {"wght": weight}
    instance.subfamilyNameID = font["name"].addName(f"W{weight:g}")
    font["fvar"].instances.append(instance)


def _nudge_bold_a(font) -> None:
    """Move one point of `a` by 1 unit in the Bold master only."""

    (tv,) = font["gvar"].variations["a"]
    i = next(i for i, d in enumerate(tv.coordinates) if d is not None)
    dx, dy = tv.coordinates[i]
    tv.coordinates[i] = (dx + 1, dy)


def test_sub_unit_move_between_masters_is_found(make_font, tmp_path):
    # At `wght` 475, a quarter of the way to Bold: 0.25 units.
    base = _edited(make_font("base"), tmp_path / "b.ttf",
                   lambda f: _add_instance(f, 475))
    moved = _edited(base, tmp_path / "m.ttf", _nudge_bold_a)

    report = run_diff(moved, base)

    deltas = {loc["location"]: loc["max_point_delta"]
              for loc in _outline_diffs(report)["outline:a"].locations}
    assert deltas == {"wght=475": 0.25, "wght=700": 1.0}


def test_every_variation_region_is_sampled(make_font, tmp_path):
    from fontTools.ttLib.tables.TupleVariation import TupleVariation

    def bump(font) -> None:
        # 50 units up, only between `wght` 454 and 508, peak at 481.
        n = len(font["gvar"].variations["a"][0].coordinates)
        font["gvar"].variations["a"].append(TupleVariation(
            {"wght": (0.18, 0.27, 0.36)}, [(0, 50)] * (n - 4)
            + [(0, 0)] * 4))

    base = make_font("base")
    report = run_diff(_edited(base, tmp_path / "bump.ttf", bump), base)

    (where,) = _outline_diffs(report)["outline:a"].locations
    assert (where["location"], where["max_point_delta"]) == ("wght=481",
                                                             50.0)


def test_a_gap_between_feature_variations_is_found(make_font, tmp_path):
    from fontTools.varLib.featureVars import addFeatureVariations

    def swap(*ranges: tuple[float, float]):
        return lambda font: addFeatureVariations(font, [
            ([{"wght": r}], {"a": "a.ss01"}) for r in ranges])

    # One swaps `a` for `wght` 460..550; the other leaves 490..505 out.
    base = make_font("base")
    whole = _edited(base, tmp_path / "whole.ttf", swap((0.2, 0.5)))
    gap = _edited(base, tmp_path / "gap.ttf", swap((0.2, 0.3),
                                                   (0.35, 0.5)))

    report = run_diff(gap, whole)

    # No bound of either font lies inside the gap: only the steps next
    # to 490 and 505 do.
    (shaping,) = [d for d in report.differences if d.id == "shaping:a"]
    where = [float(loc["location"].removeprefix("wght="))
             for loc in shaping.locations]
    assert len(where) == 2
    assert all(490 < w < 505 for w in where)


def test_what_locations_cannot_sample_is_named(make_font):
    from fontTools.ttLib import newTable
    from fontTools.varLib.featureVars import addFeatureVariations

    from swinter.diff.font import Font
    from swinter.diff.locations import unsupported

    font = Font(make_font("base"))
    font.tt["avar"] = newTable("avar")
    font.tt["avar"].majorVersion, font.tt["avar"].segments = 2, {}
    addFeatureVariations(font.tt, [([{"wght": (0.2, 0.5)}],
                                    {"a": "a.ss01"})])
    record = font.tt["GSUB"].table.FeatureVariations.FeatureVariationRecord
    record[0].ConditionSet.ConditionTable[0].Format = 3

    assert unsupported(font) == [
        "avar version 2: its mappings are not read",
        "GSUB FeatureVariations condition format 3: its bounds are not "
        "sampled",
    ]


def test_variation_sequence_target_is_compared(make_font, tmp_path):
    from fontTools.ttLib.tables._c_m_a_p import CmapSubtable

    def sequence(glyph: str):
        def add(font) -> None:
            table = CmapSubtable.newSubtable(14)
            table.platformID, table.platEncID, table.language = 0, 5, 0xFF
            table.cmap, table.uvsDict = {}, {0xFE00: [(0x41, glyph)]}
            font["cmap"].tables.append(table)
        return add

    base = make_font("base")
    to_a = _edited(base, tmp_path / "a.ttf", sequence("A"))
    to_v = _edited(base, tmp_path / "v.ttf", sequence("V"))

    report = run_diff(to_v, to_a)

    assert [d.id for d in report.differences] == ["cmap:U+0041+U+FE00"]
    assert report.differences[0].detail["font"] == "V"


@pytest.mark.parametrize("edit, expected", [
    (lambda f: f["glyf"]["A"].flags.__setitem__(0, f["glyf"]["A"].flags[0]
                                                | 0x40),
     "glyf:overlap_simple"),
    (lambda f: f.__setitem__("prep", _program_table("prep")),
     "hinting:prep"),
    (lambda f: f["maxp"].__setattr__("maxStackElements", 64),
     "hinting:maxp.maxStackElements"),
    (lambda f: f.__setitem__("TEST", _raw_table("TEST")), "table:TEST"),
    (lambda f: _round_xy(f, (True, False)), "glyf:round_xy_to_grid"),
])
def test_what_steers_rasterizing_is_compared(make_font, tmp_path, edit,
                                             expected):
    base = make_font("base")
    report = run_diff(_edited(base, tmp_path / "e.ttf", edit), base)

    assert [d.id for d in report.differences] == [expected]


def _round_xy(font, on: tuple[bool, ...]) -> None:
    """Set ROUND_XY_TO_GRID on the components of `aacute` as ``on``."""

    from fontTools.ttLib.tables._g_l_y_f import ROUND_XY_TO_GRID

    for component, flag in zip(font["glyf"]["aacute"].components, on,
                               strict=True):
        component.flags &= ~ROUND_XY_TO_GRID
        component.flags |= ROUND_XY_TO_GRID if flag else 0


def _program_table(tag: str):
    from fontTools.ttLib import newTable
    from fontTools.ttLib.tables import ttProgram

    table = newTable(tag)
    table.program = ttProgram.Program()
    table.program.fromAssembly(["SVTCA[0]"])
    return table


def _raw_table(tag: str):
    from fontTools.ttLib.tables.DefaultTable import DefaultTable

    table = DefaultTable(tag)
    table.data = b"\x00\x01"
    return table


def test_the_summary_states_the_mode(make_font):
    base = make_font("base")

    exact = run_diff(base, base)
    loose = run_diff(base, base, OTHER_COMPILER)

    assert "mode:      exact: every difference counts" in (
        exact.summary_text())
    assert exact.to_json()["exact"] is True
    assert "not a list of visual changes" in loose.summary_text()
    assert loose.to_json()["exact"] is False


def _gsub_font(features: str,
               glyphs=(".notdef", "a", "a.1", "a.2", "a.3")):
    from fontTools.fontBuilder import FontBuilder

    fb = FontBuilder(1000, isTTF=True)
    fb.setupGlyphOrder(list(glyphs))
    fb.addOpenTypeFeatures(features)
    return fb.font


ALTS = """
    feature ss01 { sub a by a.1; } ss01;
    feature ss02 { sub a by a.2; } ss02;
    feature ss03 { sub a by a.3; } ss03;
"""


def test_a_shortened_alternate_list_names_what_left():
    """`aalt` lists what other features offer; drop one of them and its
    entry leaves the list, unless a kept feature offers it too."""

    from swinter.diff.alternates import Shortened

    aalt = "feature aalt { feature ss01; feature ss02; feature ss03; } aalt;"
    ref = _gsub_font(aalt + ALTS)
    font = _gsub_font(aalt.replace("feature ss01; ", "")
                      + ALTS.split("\n", 2)[2])
    same = {g: g for g in range(len(ref.getGlyphOrder()))}

    shortened = Shortened.build(font, ref, set(), {"ss01"})
    assert shortened.left == {"aalt": {("a", "a.1")}}
    assert shortened.why == {("a", "a.1"): "from ss01, removed"}
    assert shortened.disagree(same) == {}

    # Nothing removed: the font's shorter list disagrees.
    assert Shortened.build(font, ref, set(), set()).disagree(same) == {
        "aalt": {ref.getGlyphOrder().index("a")}}


def test_a_list_walked_otherwise_is_named_not_explained():
    """SW-190, as `ş` in SW-150: `a` offers `a.1` (as `ş` offers `ș`
    through `locl`), and `a.1` offers `.2` and `.3`. Two lookups let
    `a` go on to `a.1`'s alternates. With `.2` removed, `a.1` keeps one
    alternate and joins `a`'s lookup: the lists are right, the walk is
    not. `a.1` itself now repeats its one alternate past the end."""

    from swinter.diff.alternates import Shortened

    ref = _gsub_font("""
        feature locl { sub a by a.1; } locl;
        feature ss03 { sub a.1 by a.2; } ss03;
        feature ss07 { sub a.1 by a.3; } ss07;
        lookup one { sub a by a.1; } one;
        lookup many { sub a.1 from [a.2 a.3]; } many;
        feature aalt { lookup one; lookup many; } aalt;
    """)
    font = _gsub_font("""
        feature locl { sub a by a.1; } locl;
        feature ss07 { sub a.1 by a.3; } ss07;
        lookup one { sub a by a.1; sub a.1 by a.3; } one;
        feature aalt { lookup one; } aalt;
    """, glyphs=(".notdef", "a", "a.1", "a.3"))
    rn, fn = ref.getGlyphOrder(), font.getGlyphOrder()
    f2r = {i: rn.index(n) for i, n in enumerate(fn)}
    r2f = {r: f for f, r in f2r.items()}

    shortened = Shortened.build(font, ref, {rn.index("a.2")}, {"ss03"})
    shortened.classify(f2r, r2f)
    assert {rn[g] for g in shortened.chained["aalt"]} == {"a"}
    assert {rn[g] for g in shortened.past_end["aalt"]} == {"a.1"}

    assert shortened.disagree(f2r) == {}


# ---------------------------------------------------------------------------
# Promotions (SW-18)


def _promoted_font(make_font) -> Path:
    """``a`` drawn as the base's ``a.ss01``, which is kept as ``a.1``,
    drawn as the base's ``a``: `cv01` and `ss01` now give the old ``a``."""

    return make_font("promoted", names={"a.ss01": "a.1"}, wide_a=20,
                     wide_alt=-20)


MARK_ON_A = Rule("a keeps its mark", ("a",), "right", "mark")
"""The new `a` carries its mark as the old one did: the alternate had
no anchor."""


def test_a_promotion_explains_what_follows_from_it(make_font):
    base, promoted = make_font("base"), _promoted_font(make_font)
    report = run_diff(promoted, base, promoted=("cv01",),
                      spacing=[MARK_ON_A])
    diffs = _by_id(report)

    # Glyphs pair through the promotion: no outline of `a` or `a.1`
    # differs, `aacute` on the wider `a` is a refitted composite.
    assert "outline:a" not in diffs and "outline:a.1" not in diffs
    assert diffs["outline:aacute"].detail["cause"] == {
        "promoted_composite": ["aacute"]}

    # Default text, and `cv01` switching back to the old `a`, follow.
    for test in ("shaping:a", "shaping:cv01=on:a", "shaping:cv01=off:a"):
        assert diffs[test].detail["follows_from"] == {"promoted": ["cv01"]}

    # `ss01` gives the old `a` now, where the base gave the alternate
    # with `cv01` on: true, and open.
    assert "follows_from" not in diffs["shaping:ss01=on:a"].detail
    # The mark on the new `a`, which the alternate never had: the rule
    # says so, the gate and the shaping test agree.
    cause = {"promoted_spacing": ["a keeps its mark"]}
    assert diffs["marks:a\u0301"].detail["cause"] == cause
    assert diffs["GPOS:mark:a.ss01"].detail["cause"] == cause

    assert report.removed["promoted"] == {"features": ["cv01"],
                                          "switched_back": ["cv01"]}


def test_without_promotion_the_same_fonts_stay_open(make_font):
    base, promoted = make_font("base"), _promoted_font(make_font)
    report = run_diff(promoted, base)

    assert "outline:a" in _by_id(report)
    assert not any(d.detail.get("follows_from") or d.detail.get("cause")
                   for d in report.differences)
    assert "promoted" not in report.removed


def test_spacing_no_rule_states_stays_open(make_font):
    """The mark rule explains the mark only: a kerning change beside it
    (`AV` kerned otherwise) stays open in the gate and in shaping, and
    so does the mark when no rule states it."""

    base = make_font("base")
    promoted = make_font("promoted", names={"a.ss01": "a.1"}, wide_a=20,
                         wide_alt=-20, kern=-160)
    report = run_diff(promoted, base, promoted=("cv01",),
                      spacing=[MARK_ON_A])
    diffs = _by_id(report)
    assert "cause" not in diffs["GPOS:kern:A"].detail
    assert not any(d.detail.get("cause") or d.detail.get("follows_from")
                   for d in report.differences if d.check == "kerning")

    plain = _by_id(run_diff(promoted, base, promoted=("cv01",)))
    assert "cause" not in plain["marks:a\u0301"].detail
    assert "cause" not in plain["GPOS:mark:a.ss01"].detail


def test_spacing_rules_are_read_and_checked(tmp_path: Path):
    path = tmp_path / "spacing.toml"
    path.write_text('[[rule]]\nname = "G"\nglyphs = ["Gbreve"]\n'
                    'side = "both"\nas = "G"\n', encoding="utf-8")
    assert load_rules(path) == [Rule("G", ("Gbreve",), "both", "kern", "G")]

    path.write_text('[[rule]]\nname = "G"\nglyphs = ["Gbreve"]\n'
                    'side = "both"\nas = "G"\nown = true\n',
                    encoding="utf-8")
    with pytest.raises(SpacingError):
        load_rules(path)


def test_a_character_that_shows_another_drawing_gets_a_record(make_font):
    """SW-18's U+E247: the promoted `a` maps to the alternate's drawing,
    and `a.dot`, the square-dot form `ss07` gives (a private-use
    character, no shaping test), to its twin's: each code point gets a
    record, the twin's with the cause ``promoted_twin``."""

    fea = "feature ss07 { sub a by a.dot; sub a.ss01 by a.ss01.dot; } ss07;"
    base = make_font("base", extra=(("a.dot", 0xE000), ("a.ss01.dot", None)),
                     fea=fea)
    promoted = make_font(
        "promoted", names={"a.ss01": "a.1"}, wide_a=20, wide_alt=-20,
        extra=(("a.1.dot", None), ("a.dot", 0xE000)),
        fea="feature ss07 { sub a by a.dot; sub a.1 by a.1.dot; } ss07;")
    diffs = _by_id(run_diff(promoted, base, promoted=("cv01",)))

    assert diffs["cmap:U+0061"].detail["follows_from"] == {
        "promoted": ["cv01"]}
    twin = diffs["cmap:U+E000"].detail
    assert twin["cause"] == {"promoted_twin": ["\ue000"]}
    assert twin["shows"] == "a.ss01.dot"
    assert "outline:a.ss01.dot" not in diffs


def test_twins_follow_the_promoted_glyph_into_other_features():
    """`cv05`: l -> l.1 (1 -> 2); `ss07`: l -> l.dot, l.1 -> l.1.dot
    (1 -> 3, 2 -> 4), so l.dot's twin is l.1.dot; `aalt` gives none."""

    single, alternate = 1, 3
    lookups = {
        "cv05": [(0, {1: (single, [2])})],
        "ss07": [(1, {1: (single, [3]), 2: (single, [4])})],
        "aalt": [(2, {1: (alternate, [2, 3]), 2: (single, [4])})],
    }

    assert _twins(lookups, frozenset({"cv05"})) == {"cv05": {3: 4}}
    assert _twins(lookups, frozenset({"ss07"})) == {}



def test_isolated_runs_split_before_harfbuzz_runs_out_of_ranges(
        make_font, monkeypatch):
    """HarfBuzz fails a buffer of more than 4,095 feature ranges
    (`corpus.MAX_RANGES`). With room for one pair per run, each of the
    two isolated pairs gets a run of its own, and the diff finds the
    same."""

    from swinter.diff import corpus

    both = NUMR_SS07 + "\nfeature kern { pos seven.numr.ss07 comma.numr " \
        "%d; } kern;"
    font = make_font("font", extra=FIGURES, fea=both % (-300, -300))
    ref = make_font("ref", extra=FIGURES, fea=both % (-10, -10))
    whole = run_diff(font, ref)

    made = []
    new_run = corpus.Corpus._new_run

    def counted(self, kind, feats, script, lang, isolated):
        run = new_run(self, kind, feats, script, lang, isolated)
        made.append(run)
        return run

    monkeypatch.setattr(corpus, "MAX_RANGES", 4)
    monkeypatch.setattr(corpus.Corpus, "_new_run", counted)
    split = run_diff(font, ref)

    isolated = [r for r in made if r.spans is not None and r.segments]
    assert len(isolated) > 1
    assert all(len(r.segments) * max(1, len({t for s in r.spans
                                             for t, _ in s})) <= 4
               for r in isolated)
    assert [d.id for d in split.differences] == [
        d.id for d in whole.differences]


# ---------------------------------------------------------------------------
# A promotion switched back (SW-19)


BACK_REF = dict(
    extra=(("b", 0x62), ("c", 0x63), ("c.ss01", None), ("d", None),
           ("d.ss01", None), ("e", 0x65), ("e.ss01", None)),
    fea="feature ss01 { sub c by c.ss01; sub d by d.ss01; } ss01;")
"""The base: `c` and `d` have an `ss01` form, `d` reached by no text;
`e.ss01` by no rule (an orphan); `b` has none."""

BACK_FONT = dict(
    names={"a.ss01": "a.1"}, wide_a=20, wide_alt=-20,
    extra=(("b.1", None), ("c.round", None), ("c", 0x63),
           ("d.round", None), ("d", None), ("e.round", None), ("e", 0x65),
           ("b", 0x62)),
    fea="feature ss03 { sub a by a.1; sub b by b.1; sub c by c.round; "
        "sub d by d.round; sub e by e.round; } ss03;")
"""`ss01` promoted, `ss03` brings every old drawing back: `X.round`
holds the base's `X`, `X` its alternate's; `b` is drawn new and `b.1`
holds the base's `b` (boxes are drawn by their slot in ``extra``)."""


def test_a_switch_back_pairs_every_old_drawing(make_font):
    from swinter.diff.engine import run_diff as run

    base, font = make_font("base", **BACK_REF), make_font("font", **BACK_FONT)
    report = run(font, base, promoted=("ss01", "cv01"), back=("ss03",))
    diffs = _by_id(report)

    # Every glyph pairs: `d` by the rule no text reaches, `d.round` with
    # the `d` it replaced, `e` with its orphan, `b.1` stands for `b`.
    assert not [d.id for d in report.differences if d.check == "glyphset"
                and d.id != "glyphset:names"]
    for name in ("c", "c.round", "d", "d.round", "e", "e.round", "b.1"):
        assert f"outline:{name}" not in diffs

    # `b` is drawn new: open; set with `ss03`, the stand-in is the base.
    assert "cause" not in diffs["outline:b"].detail
    assert "shaping:ss03=on:b" not in diffs
    for text in ("a", "c"):
        found = diffs.get(f"shaping:ss03=on:{text}")
        assert found is None or found.detail.get("follows_from")

    # The orphan shows a form the base's switch never set.
    assert diffs["cmap:U+0065"].detail["cause"] == {"promoted_twin": ["e"]}


BACK_OLD = dict(
    extra=(*BACK_REF["extra"], ("filler", None), ("c.ss03", None)),
    fea=BACK_REF["fea"] + " feature ss03 { sub c by c.ss03; } ss03;"
    " feature kern { pos A c.ss03 -50; } kern;")
"""The back reference: the base with old `ss03`, whose `c.ss03` is drawn
otherwise than the base's `c` and kerns with `A`."""


def _back_font(make_font, kern_c: int = -50, kern_d: int = 0) -> Path:
    """The font of `BACK_FONT`, with `c.round` drawn as `BACK_OLD`'s
    `c.ss03` (in its slot) and kerned ``kern_c`` with `A`; `d.round`,
    the base's `d`, kerned ``kern_d``."""

    extra = BACK_FONT["extra"]
    fea = BACK_FONT["fea"] + f" feature kern {{ pos A c.round {kern_c};"
    if kern_d:
        fea += f" pos A d.round {kern_d};"
    return make_font("font", **{
        **BACK_FONT,
        "extra": (extra[0], ("filler", None), *extra[2:], ("c.round", None)),
        "fea": fea + " } kern;"})


def _back_diff(make_font, font: Path, old: bool = True):
    from swinter.diff.engine import run_diff as run

    back_ref = make_font("old", **BACK_OLD) if old else None
    return _by_id(run(font, make_font("base", **BACK_REF),
                      promoted=("ss01", "cv01"), back=("ss03",),
                      back_ref=back_ref))


def test_what_the_switch_back_brings_back_is_checked_against_it(make_font):
    """`c.round` is drawn otherwise than the base's `c` (as old `ss03`'s
    round commas differ from Inter's wedges) and kerns with `A`: as the
    back reference has it, its outline and the gate's pair get the
    cause ``switched_back``; without the back reference, both stay
    open."""

    diffs = _back_diff(make_font, _back_font(make_font))
    assert diffs["outline:c"].detail["glyph"]["font"] == "c.round"
    assert diffs["outline:c"].detail["cause"] == {"switched_back": ["c.round"]}
    assert diffs["GPOS:kern:A"].detail["cause"] == {
        "switched_back": ["c.round"]}

    alone = _back_diff(make_font, _back_font(make_font), old=False)
    assert "cause" not in alone["outline:c"].detail
    assert "cause" not in alone["GPOS:kern:A"].detail


def test_a_planted_fault_on_the_brought_back_glyphs_stays_open(make_font):
    """`A` + `c.round` 6 units tighter than the back reference's `A` +
    `c.ss03`, as `L` + U+2019 was planted in review: open, though the
    base kerns the wedge otherwise anyway."""

    diffs = _back_diff(make_font, _back_font(make_font, kern_c=-56))
    assert "cause" not in diffs["GPOS:kern:A"].detail
    assert diffs["outline:c"].detail["cause"] == {"switched_back": ["c.round"]}


def test_a_back_glyph_drawn_as_the_base_has_no_pass(make_font):
    """`d.round` is the base's `d`: kerned with `A` where the base's `d`
    is not, it stays open, whatever the back reference says."""

    diffs = _back_diff(make_font, _back_font(make_font, kern_d=-30))
    assert "cause" not in diffs["GPOS:kern:A"].detail


def _ops(*points: tuple[float, float]) -> list:
    """One closed contour through ``points``, as `font.OutlinePen`
    records it."""

    return [("M", (points[0],)), *[("L", (p,)) for p in points[1:]],
            ("Z", ())]


def test_a_part_is_found_scaled_or_turned_as_its_partner_holds_it():
    """`period.numr` holds `period` at 0.8, `¿` holds `?` turned: the
    map is read off the reference and the font must hold its part by
    the same one, to the unit the build rounds to."""

    from swinter.diff.promotions import _contours, _without

    part = _contours(_ops((0, 0), (0, 100), (60, 110), (100, 0)))
    bar = _contours(_ops((300, 0), (300, 50), (350, 50)))
    scaled = _contours(_ops((10, 650), (10, 730), (58, 738), (90, 650)))
    turned = _contours(_ops((500, 700), (500, 600), (440, 590), (400, 700)))

    rest, linear = _without([*bar, *scaled], part)
    assert rest == bar and linear == (0.8, 0.0, 0.0, 0.8)
    rest, linear = _without([*turned, *bar], part)
    assert rest == bar and linear == (-1.0, 0.0, 0.0, -1.0)

    # The same map, moved as a whole: found; another map: not.
    moved = _contours(_ops((40, 700), (40, 780), (88, 788), (120, 701)))
    assert _without(moved, part, (0.8, 0.0, 0.0, 0.8))[0] == []
    assert _without(moved, part, (-1.0, 0.0, 0.0, -1.0)) is None


def test_a_lookup_is_keyed_by_the_glyphs_it_skips():
    """SW-19: the font exempts its square `dotbelow`, a mark again, from
    the kerning's mark filtering set; the reference's square form was no
    mark at all. Both skip `grave` alone: one group, compared value by
    value, not two tables in one font each."""

    from types import SimpleNamespace as NS

    from swinter.diff.gpos import _signature

    def side(classes: dict[str, int], exempt: list[str]):
        gdef = NS(GlyphClassDef=NS(classDefs=classes),
                  MarkGlyphSetsDef=NS(Coverage=[NS(glyphs=exempt)]))
        names = ["a", "dot", "dot.sq", "grave"]
        return NS(font=NS(tt={"GDEF": NS(table=gdef)}),
                  index={g: (i,) for i, g in enumerate(names)})

    lookup = NS(LookupFlag=0x10, MarkFilteringSet=0)
    font = side({"a": 1, "dot": 3, "dot.sq": 3, "grave": 3},
                ["dot", "dot.sq"])
    ref = side({"a": 1, "dot": 3, "dot.sq": 1, "grave": 3}, ["dot"])
    assert _signature(font, lookup) == _signature(ref, lookup) == (
        0x10, frozenset({3}))
    # a mark it no longer exempts is skipped: another group
    assert _signature(side({"a": 1, "dot": 3, "dot.sq": 3, "grave": 3},
                           ["dot"]), lookup) != _signature(ref, lookup)


def test_the_average_advance_counts_every_glyph_the_font_holds():
    """SW-19: `xAvgCharWidth` follows when every font glyph counts: a
    stand-in (`i.round`, paired one way) at its partner's advance, a
    glyph switched back (`quoteleft.round`, the round quote for Inter's
    wedge) at its own."""

    from types import SimpleNamespace as NS

    from swinter.diff.removals import _average_advance

    def side(widths: dict[str, int]):
        return NS(tt={"hmtx": NS(metrics={n: (w, 0) for n, w in
                                          widths.items()})},
                  glyph_order=list(widths))

    ref = side({"i": 500, "quoteleft": 400, "space": 0})
    font = side({"i": 500, "i.round": 500, "quoteleft.round": 600,
                 "space": 0})
    pairs = [(0, 0), (2, 1), (3, 2), (1, 0)]  # f2r, then the stand-in

    assert _average_advance(font, ref, pairs, frozenset()) == 467
    assert _average_advance(font, ref, pairs, frozenset({2})) == 533


# ---------------------------------------------------------------------------
# SW-113: switches renamed, a feature cut, `aalt` relisted


def test_retag_compares_a_renamed_switch_with_its_old_tag(make_font):
    """`ss02` became `ss03`, rules unchanged: nothing differs once the
    reference's tag is renamed; without it, every test of both does."""

    extra = (("A.alt", None),)
    ref = make_font("ref", extra=extra,
                    fea="feature ss02 { sub A by A.alt; } ss02;")
    font = make_font("font", extra=extra,
                     fea="feature ss03 { sub A by A.alt; } ss03;")

    assert run_diff(font, ref, retag={"ss02": "ss03"}).differences == []
    plain = _checks(run_diff(font, ref))
    assert "features" in plain and "shaping" in plain


def test_retag_skips_tags_the_reference_lacks_but_not_a_kept_one(
        make_font):
    ref = make_font("ref")
    assert run_diff(ref, ref, retag={"cv09": "cv02"}).differences == []
    with pytest.raises(ValueError, match="keeps"):
        run_diff(ref, ref, retag={"ss01": "cv01"})


CUT = (("A.alt", None), ("V.alt", None))
"""Glyphs of the `calt` tests: `A` and `V` each have a contextual
form."""

CALT = "feature calt { sub A' V by A.alt; sub V' A by V.alt; } calt;"
"""The reference's `calt`: two rules, `AV` and `VA`."""


def _cut(make_font, name: str, calt: str, kind: str = "shaping"):
    """The `calt` records of a font with ``calt`` against `CALT`, cut."""

    ref = make_font("ref", extra=CUT, fea=CALT)
    font = make_font(name, extra=CUT, fea=calt)
    report = run_diff(font, ref, cut=("calt",))
    return {d.id: d.detail.get("cause") for d in report.differences
            if d.check == kind}


def test_a_cut_rule_is_set_as_the_reference_with_the_feature_off(
        make_font):
    """The font keeps `AV`, cuts `VA`: each `VA` record is set as the
    reference with `calt` off, cause ``cut``; `AV` is no record."""

    found = _cut(make_font, "kept", "feature calt { sub A' V by A.alt; } "
                 "calt;")
    assert found and all(c == {"cut": ["calt"]} for c in found.values())
    assert all("AV" not in key.split(":")[-1] for key in found)


def test_a_wrong_kept_rule_stays_open(make_font):
    """Planted: the kept rule writes another glyph. Neither the
    reference nor it with `calt` off sets `AV` so: no cause."""

    found = _cut(make_font, "wrong", "feature calt { sub A' V by V.alt; } "
                 "calt;")
    assert {k: c for k, c in found.items() if "AV" in k} and all(
        c is None for k, c in found.items() if "AV" in k)


def test_a_rule_the_reference_never_had_stays_open(make_font):
    """Planted: a rule of the font's own, `VV`."""

    found = _cut(make_font, "added", "feature calt { sub A' V by A.alt; "
                 "sub V' V by V.alt; } calt;")
    assert any(c is None for c in found.values())


def test_a_feature_the_reference_lacks_gets_no_cut_cause(make_font):
    """Planted: the cut rule moved to a new tag and broken there. A test
    of the new tag could look like the reference with `calt` off; it
    stays open: the reference cannot say what the new tag does."""

    ref = make_font("ref", extra=CUT, fea=CALT)
    font = make_font("moved", extra=CUT, fea=(
        "feature calt { sub A' V by A.alt; } calt; "
        "feature ss03 { sub V' V by V.alt; } ss03;"))
    report = run_diff(font, ref, cut=("calt",))
    ss03 = [d for d in report.differences
            if d.detail.get("feature") == "ss03"]
    assert ss03 and all(not d.detail.get("cause") for d in ss03)


def _relisted(make_font, name: str, order: str):
    """`aalt` records of a font whose `aalt` joins ``order`` against a
    reference whose `aalt` names `ss01` only, relisted as ss01, ss02."""

    ref = make_font("ref", second_alt=True,
                    fea="feature aalt { feature ss01; } aalt;")
    font = make_font(name, second_alt=True,
                     fea=f"feature aalt {{ {order} }} aalt;")
    report = run_diff(font, ref, aalt=("ss01", "ss02"))
    return [d for d in report.differences
            if d.detail.get("feature") == "aalt"]


def test_aalt_relisted_from_the_reference_features(make_font):
    """`a` offers `a.ss01`, now `a.ss02` too: `aalt=2` sets it, as the
    reference's own `ss01` and `ss02` list it."""

    found = _relisted(make_font, "relisted",
                      "feature ss01; feature ss02;")
    assert found and all(d.detail["cause"] == {
        "aalt_relisted": ["ss01", "ss02"]} for d in found)


def test_aalt_in_another_order_stays_open(make_font):
    """Planted: the font's list is the other way round. `aalt=1` sets
    `a.ss02`, which neither list puts first: open. Past the end of the
    list both set nothing, as relisted (the reference's single
    substitution set `a.ss01` there)."""

    found = {d.id: d.detail.get("cause") for d in
             _relisted(make_font, "reversed", "feature ss02; feature ss01;")}
    assert found == {"shaping:aalt=on:a": None, "shaping:aalt=3:a": {
        "aalt_relisted": ["ss01", "ss02"]}}
