"""``swinter proof``: the generator, on small fonts and made-up reports."""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from fontTools.ttLib import TTFont

from swinter.cli import main
from swinter.known import KnownCause
from swinter.proof.fontset import FontSetError, find_fonts
from swinter.proof.groups import NO_PARTNER, group_differences, is_removal
from swinter.proof.partner import PartnerFinder
from swinter.proof.site import charset

GRAVE, DOT_BELOW = 0x300, 0x323
COLUMNS = ["glyph", "cluster", "zeroed", "kern", "dx", "dy"]


# ---------------------------------------------------------------------------
# Helpers


PROOF = ["proof", "--variable-only"]
"""The command for tests about the variable fonts' page: no static
reports, which the page then says."""


def _diff(font: Path, reference: Path, out: Path) -> Path:
    """Run ``swinter diff`` and return the JSON it wrote."""

    main(["diff", str(font), str(reference), "--json", str(out)])
    return out


def _data(site: Path) -> dict:
    """Return ``window.PROOF`` of a written site."""

    text = (site / "data.js").read_text(encoding="ascii")
    prefix = "window.PROOF = "
    assert text.startswith(prefix)
    return json.loads(text[len(prefix):].rstrip().rstrip(";"))


def _italic_copy(font: Path, out: Path) -> Path:
    """Save a copy of ``font`` that says it is italic."""

    tt = TTFont(font)
    tt["post"].italicAngle = -10
    tt.save(out)
    return out


def _mark_diff(text: str, before: list[list], after: list[list],
               kind: str = "positions", delta: int = 500) -> dict:
    """Return a `marks` difference as ``swinter diff`` writes it.

    Rows are ``[glyph, kern, dx, dy]``; marks are told by their name
    ending in ``comb``.
    """

    def rows(side: list[list]) -> list[list]:
        return [[glyph, i, glyph.endswith("comb"), kern, dx, dy]
                for i, (glyph, kern, dx, dy) in enumerate(side)]

    return {
        "check": "marks",
        "id": f"marks:{text}",
        "message": f"{text!r} differs",
        "accepted": {"kind": "converter", "cause": "test"},
        "detail": {"test": "marks", "text": text, "features": {},
                   "language": "dflt", "kind": kind, "max_delta": delta},
        "locations": [{
            "location": "wght=400", "kind": kind, "max_delta": delta,
            "columns": COLUMNS, "font": rows(after),
            "reference": rows(before),
        }],
    }


def _report(*differences: dict) -> dict:
    return {
        "schema": "swinter-diff/1",
        "locations": [{"id": "wght=400", "coords": {"wght": 400}}],
        "differences": list(differences),
    }


def _kinds(report: dict, **options) -> dict[str, list[str]]:
    """Return item ids by group id."""

    grouped = group_differences(report, **options)
    return {g.kind.id: [i.id for i in g.items] for g in grouped.groups}


# ---------------------------------------------------------------------------
# The command


def test_cli_writes_a_self_contained_site(make_font, tmp_path: Path):
    base = make_font("base")
    changed = make_font("changed", kern=-160, wide_a=60)
    report = _diff(changed, base, tmp_path / "diff.json")
    site = tmp_path / "site"

    args = [*PROOF, "--before", str(base), "--after", str(changed),
            "--diff", str(report), "-o", str(site)]
    assert main(args) == 0

    # Everything the page loads is a file next to it.
    html = (site / "index.html").read_text(encoding="utf-8")
    links = re.findall(r'(?:src|href)="([^"]+)"', html)
    assert sorted(links) == ["data.js", "proof.css", "proof.js",
                             "sheet.css", "sheet.js"]
    assert all((site / link).is_file() for link in links)

    data = _data(site)
    for style in data["styles"]:
        for side in ("before", "after"):
            assert (site / style[side]["file"]).is_file()

    # Nothing reaches for the network or another file.
    css, script = (
        "".join((site / f"{name}.{kind}").read_text(encoding="utf-8")
                for name in ("sheet", "proof"))
        for kind in ("css", "js")
    )
    assert "url(" not in css and "@import" not in css
    assert not re.search(r"\bfetch\(|XMLHttpRequest|\bimport\(", script)
    urls = re.findall(r"https?://[^\s\"'`)]+", html + css + script)
    assert set(urls) <= {"http://www.w3.org/2000/svg"}


def test_the_copied_fonts_are_the_given_bytes(make_font, tmp_path: Path):
    base, changed = make_font("base"), make_font("changed", kern=-160)
    site = tmp_path / "site"
    main([*PROOF, "--before", str(base), "--after", str(changed),
          "-o", str(site)])

    style = _data(site)["styles"][0]
    assert (site / style["before"]["file"]).read_bytes() == base.read_bytes()
    assert (site / style["after"]["file"]).read_bytes() == changed.read_bytes()
    assert style["diff"] is None
    assert [a["tag"] for a in style["axes"]] == ["wght"]
    assert {"ss01", "kern", "mark"} <= {f["tag"] for f in style["features"]}


def test_every_difference_lands_in_one_group(make_font, tmp_path: Path):
    base = make_font("base")
    changed = make_font("changed", kern=-160, wide_a=60, wide_alt=90,
                        names={"V": "vee"})
    report = json.loads(_diff(changed, base, tmp_path / "d.json").read_text())
    site = tmp_path / "site"
    main([*PROOF, "--before", str(base), "--after", str(changed),
          "--diff", str(tmp_path / "d.json"), "-o", str(site)])

    diff = _data(site)["styles"][0]["diff"]
    grouped = sorted(i["id"] for g in diff["groups"] for i in g["items"])
    assert grouped == sorted(d["id"] for d in report["differences"])
    assert diff["total"] == len(report["differences"])
    assert diff["open"] == report["summary"]["open"]
    assert all(g["count"] == len(g["items"]) for g in diff["groups"])

    kinds = {g["id"]: g for g in diff["groups"]}
    assert set(kinds) == {"outline", "spacing", "glyph-names",
                          "positioning"}
    assert all(g["title"] and g["blurb"] for g in kinds.values())

    # The verdict table counts each of them once, too.
    assert sum(row["differ"] for row in diff["match"]) == diff["total"]


def test_changed_glyphs_are_marked_in_the_charset(make_font, tmp_path: Path):
    base = make_font("base")
    changed = make_font("changed", kern=-160, wide_a=60, wide_alt=90)
    _diff(changed, base, tmp_path / "d.json")
    site = tmp_path / "site"
    main([*PROOF, "--before", str(base), "--after", str(changed),
          "--diff", str(tmp_path / "d.json"), "-o", str(site)])

    style = _data(site)["styles"][0]
    shown = {cp for section in style["chars"] for cp in section["cps"]}
    assert shown == {ord("A"), ord("V"), ord("a"), 0x301}

    # Level 2: the glyph itself; level 1: how it combines.
    assert style["changed"] == {str(ord("a")): 2, str(ord("A")): 1,
                                str(ord("V")): 1}

    # A glyph without a code point is drawn from its outlines.
    outlines = next(g for g in style["diff"]["groups"] if g["id"] == "outline")
    alt = next(i for i in outlines["items"] if i["id"] == "outline:a.ss01")
    assert "t" not in alt
    assert alt["p"]["before"] != alt["p"]["after"]
    x0, y0, x1, y1 = alt["p"]["box"]
    assert x0 < x1 and y0 < y1


def test_roman_and_italic_are_paired_by_the_fonts(make_font, tmp_path: Path):
    before, after = tmp_path / "before", tmp_path / "after"
    before.mkdir()
    after.mkdir()
    for folder, kern in ((before, -80), (after, -160)):
        roman = make_font("roman", kern=kern)
        roman.replace(folder / "Toy.ttf")
        _italic_copy(folder / "Toy.ttf", folder / "Toy-Slanted.ttf")
    site = tmp_path / "site"

    assert main([*PROOF, "--before", str(before), "--after", str(after),
                 "-o", str(site)]) == 0
    styles = _data(site)["styles"]
    assert [s["id"] for s in styles] == ["roman", "italic"]
    assert styles[1]["after"]["source"] == "Toy-Slanted.ttf"
    assert len({s[side]["file"] for s in styles
                for side in ("before", "after")}) == 4


def test_two_fonts_of_one_style_are_refused(make_font, tmp_path: Path):
    folder = tmp_path / "fonts"
    folder.mkdir()
    make_font("one").replace(folder / "One.ttf")
    make_font("two").replace(folder / "Two.ttf")

    with pytest.raises(FontSetError, match="two roman fonts"):
        find_fonts([folder])
    assert main([*PROOF, "--before", str(folder), "--after", str(folder),
                 "-o", str(tmp_path / "site")]) == 2


def test_a_diff_of_other_bytes_is_refused(make_font, tmp_path: Path, capsys):
    base = make_font("base")
    changed = make_font("changed", kern=-160)
    rebuilt = make_font("rebuilt", kern=-200)
    report = _diff(changed, base, tmp_path / "diff.json")

    assert main([*PROOF, "--before", str(base), "--after", str(rebuilt),
                 "--diff", str(report), "-o", str(tmp_path / "site")]) == 2
    assert "run `swinter diff` again" in capsys.readouterr().err
    assert not (tmp_path / "site").exists()


def test_a_diff_with_tolerances_is_refused(make_font, tmp_path: Path,
                                          capsys):
    base = make_font("base")
    changed = make_font("changed", kern=-81)
    report = tmp_path / "diff.json"
    main(["diff", str(changed), str(base), "--json", str(report),
          "--other-compiler"])

    assert main([*PROOF, "--before", str(base), "--after", str(changed),
                 "--diff", str(report), "-o", str(tmp_path / "site")]) == 2
    assert "not a list of visual changes" in capsys.readouterr().err


def test_the_page_states_the_mode(make_font, tmp_path: Path):
    base = make_font("base")
    changed = make_font("changed", kern=-81)
    report = _diff(changed, base, tmp_path / "diff.json")
    site = tmp_path / "site"

    assert main([*PROOF, "--before", str(base),
                 "--after", str(changed), "--diff", str(report), "-o",
                 str(site)]) == 0
    (style,) = _data(site)["styles"]
    assert style["diff"]["mode"] == "exact: every difference counts"
    assert _data(site)["static"] is None


def test_exact_is_read_from_the_tolerances(make_font, tmp_path: Path,
                                           capsys):
    base = make_font("base")
    changed = make_font("changed", kern=-81)
    report = tmp_path / "diff.json"
    main(["diff", str(changed), str(base), "--json", str(report),
          "--other-compiler"])
    data = json.loads(report.read_text())
    args = [*PROOF, "--before", str(base), "--after",
            str(changed), "--diff", str(report), "-o", str(tmp_path / "s")]

    # A report that claims to be exact, with tolerances of 1.
    report.write_text(json.dumps({**data, "exact": True}))
    assert main(args) == 2
    assert "with tolerances (coordinate 1" in capsys.readouterr().err

    # A report from before tolerances were recorded.
    del data["tolerances"]
    report.write_text(json.dumps(data))
    assert main(args) == 2
    assert "records no tolerances" in capsys.readouterr().err


def _builds(make_font, tmp_path: Path, stamps: dict[str, tuple[str, str]],
            statics: dict[str, tuple[str, ...]]) -> dict[str, Path]:
    """Two builds as `swinter build --static` lays them out.

    Args:
        stamps: Per side, the name id 5 of its variable and its static
            fonts.
        statics: Per side, the names of its static fonts.
    """

    from fontTools.ttLib import TTFont

    def stamped(path: Path, out: Path, stamp: str) -> None:
        font = TTFont(path)
        font["name"].setName(stamp, 5, 3, 1, 0x409)
        font.save(out)

    sides = {}
    for side, kern in (("before", -80), ("after", -81)):
        fonts = tmp_path / side / "fonts"
        for kind in ("var", "static"):
            (fonts / kind).mkdir(parents=True)
        var_stamp, static_stamp = stamps[side]
        stamped(make_font(side, kern=kern), fonts / "var" / "T.ttf",
                var_stamp)
        for alt, name in enumerate(statics[side]):
            stamped(make_font(f"{side}-{name}", kern=kern, wide_alt=alt),
                    fonts / "static" / f"{name}.ttf", static_stamp)
        sides[side] = fonts
    return sides


def _proof_args(sides: dict[str, Path], report: Path, statics: Path,
                site: Path) -> list[str]:
    return ["proof", "--before", str(sides["before"] / "var"), "--after",
            str(sides["after"] / "var"), "--diff", str(report), "-o",
            str(site), "--static-diff", str(statics)]


def test_static_reports_are_required_and_counted(make_font, tmp_path: Path,
                                                 capsys):
    stamps = {"before": ("v;git-a", "v;git-a"),
              "after": ("v;git-b", "v;git-b")}
    sides = _builds(make_font, tmp_path, stamps, {
        "before": ("T-Bold", "T-Thin"), "after": ("T-Bold", "T-Thin")})
    before, after = sides["before"], sides["after"]
    report = _diff(after / "var/T.ttf", before / "var/T.ttf",
                   tmp_path / "diff.json")
    statics = tmp_path / "static"
    site = tmp_path / "site"
    args = _proof_args(sides, report, statics, site)

    _diff(after / "static/T-Bold.ttf", before / "static/T-Bold.ttf",
          statics / "T-Bold.json")
    assert main(args) == 2
    assert "no static report for 2 fonts (T-Thin.ttf" in (
        capsys.readouterr().err)

    _diff(after / "static/T-Thin.ttf", before / "static/T-Thin.ttf",
          statics / "T-Thin.json")
    assert main(args) == 0
    # Each: the kerning, as text and as table value, and the build stamp.
    rows = {r["font"]: r for r in _data(site)["static"]}
    assert (rows["T-Bold.ttf"]["open"], rows["T-Thin.ttf"]["open"]) == (
        3, 3)

    # A report of other fonts, such as a stale one left in the folder.
    _diff(before / "static/T-Thin.ttf", after / "static/T-Thin.ttf",
          statics / "T-Thin.json")
    assert main(args) == 2
    assert "made for other fonts" in capsys.readouterr().err


def test_static_fonts_of_another_build_are_refused(make_font,
                                                   tmp_path: Path, capsys):
    # The reviewer's case: `swinter build` without --static left the
    # static fonts of the change's base beside its new variable fonts.
    # Diffed, they match the base: "nothing changed".
    stamps = {"before": ("v;git-f3491fbc", "v;git-f3491fbc"),
              "after": ("v;git-381a040c", "v;git-f3491fbc")}
    sides = _builds(make_font, tmp_path, stamps, {
        "before": ("T-Bold",), "after": ("T-Bold",)})
    report = _diff(sides["after"] / "var/T.ttf",
                   sides["before"] / "var/T.ttf", tmp_path / "diff.json")
    statics = tmp_path / "static"
    main(["diff", str(sides["after"] / "static"),
          str(sides["before"] / "static"), "--json", str(statics)])

    assert main(_proof_args(sides, report, statics,
                            tmp_path / "site")) == 2
    assert "the after side mixes builds" in capsys.readouterr().err


def test_a_static_font_on_one_side_is_named(make_font, tmp_path: Path):
    stamps = {"before": ("v;git-a", "v;git-a"),
              "after": ("v;git-b", "v;git-b")}
    sides = _builds(make_font, tmp_path, stamps, {
        "before": ("T-Bold", "T-Thin"), "after": ("T-Bold", "T-Black")})
    report = _diff(sides["after"] / "var/T.ttf",
                   sides["before"] / "var/T.ttf", tmp_path / "diff.json")
    statics = tmp_path / "static"

    # The folder diff writes a report for each lonely font.
    assert main(["diff", str(sides["after"] / "static"),
                 str(sides["before"] / "static"), "--json",
                 str(statics)]) == 1
    site = tmp_path / "site"
    assert main(_proof_args(sides, report, statics, site)) == 0

    only = {r["font"]: r["only"] for r in _data(site)["static"]}
    assert only == {"T-Bold.ttf": None, "T-Black.ttf": "after",
                    "T-Thin.ttf": "before"}
    dropped = json.loads((statics / "T-Thin.json").read_text())
    assert [d["id"] for d in dropped["differences"]] == [
        "font:only-in-reference"]


# ---------------------------------------------------------------------------
# Kinds of mark and kerning differences


def test_marks_are_named_by_what_happened():
    report = _report(
        # Loose before, on an anchor now.
        _mark_diff("j\u0300", [["j", 0, 0, 0], ["gravecomb", 0, 0, 0]],
                   [["j", 0, 0, 0], ["gravecomb", 0, -300, 100]]),
        # On an anchor in both, another one now.
        _mark_diff("u\u0300", [["u", 0, 0, 0], ["gravecomb", 0, -300, 0]],
                   [["u", 0, 0, 0], ["gravecomb", 0, -300, 400]]),
        # On an anchor before, loose now.
        _mark_diff("o\u0300", [["o", 0, 0, 0], ["gravecomb", 0, -300, 90]],
                   [["o", 0, 0, 0], ["gravecomb", 0, 0, 0]]),
    )

    assert _kinds(report) == {
        "mark-attach": ["marks:j\u0300"],
        "mark-move": ["marks:u\u0300"],
        "mark-detach": ["marks:o\u0300"],
    }


def test_a_mark_moving_against_its_class_is_flagged():
    # U+0300 is drawn above: 600 of 1000 units down is the wrong way,
    # the same distance up is an ordinary stack.
    down = _mark_diff("A\u0300", [["A", 0, 0, 0], ["gravecomb", 0, 0, 0]],
                      [["A", 0, 0, 0], ["gravecomb", 0, -200, -600]])
    up = _mark_diff("E\u0300", [["E", 0, 0, 0], ["gravecomb", 0, 0, 0]],
                    [["E", 0, 0, 0], ["gravecomb", 0, -200, 600]])
    # U+0323 is drawn below: for it, up is the wrong way.
    below_up = _mark_diff(
        "O\u0323", [["O", 0, 0, 0], ["dotbelowcomb", 0, 0, 0]],
        [["O", 0, 0, 0], ["dotbelowcomb", 0, -200, 600]])

    grouped = group_differences(_report(down, up, below_up), upem=1000)
    kinds = {g.kind.id: [i.id for i in g.items] for g in grouped.groups}
    assert kinds == {
        "mark-side": ["marks:A\u0300", "marks:O\u0323"],
        "mark-attach": ["marks:E\u0300"],
    }

    # The flagged group comes first and shows all its items large.
    first = grouped.groups[0]
    assert first.kind.tone == "check"
    assert first.examples == [0, 1]
    assert grouped.changed == {ord("A"): 1, ord("E"): 1, ord("O"): 1}


def test_kerning_across_a_mark_is_named_after_the_mark():
    trailing = _mark_diff(
        "f\u0323", [["f", 0, 0, 0], ["dotbelowcomb", 0, -500, 0]],
        [["f", -30, 0, 0], ["dotbelowcomb", 0, -470, 0]],
        kind="trailing", delta=30)
    # An unattached mark moves with the kerned pair: reported as a
    # position, but it is the same thing.
    loose = _mark_diff(
        "\u0410\u0323", [["A-cy", 0, 0, 0], ["dotbelowcomb", 0, 0, 0]],
        [["A-cy", 40, 0, 0], ["dotbelowcomb", 0, 0, 0]], delta=40)
    asked = []

    def partner(cps, features, location):
        asked.append((cps, location))
        return ord("j") if cps[0] == ord("f") else None

    grouped = group_differences(_report(trailing, loose), partner=partner)
    (group,) = grouped.groups
    assert group.title == "Kerning across a dot below"
    assert asked == [([ord("f"), DOT_BELOW], {"wght": 400}),
                     ([0x410, DOT_BELOW], {"wght": 400})]

    by_id = {item.id: item for item in group.items}
    with_partner = by_id["marks:f\u0323"]
    assert with_partner.text == "f\u0323j"
    assert with_partner.caption == "f U+0323, then j"
    assert by_id["marks:\u0410\u0323"].note == NO_PARTNER

    # Samples that cannot show the difference are not picked as examples.
    assert [group.items[i].id for i in group.examples] == ["marks:f\u0323"]


def test_a_removed_switch_gets_its_own_group(make_font, tmp_path: Path):
    """SW-150: the tests of a dropped feature show what it did, first;
    other tests that touch a removal are one record; no character of
    default text is marked as changed."""

    before = make_font("before", second_alt=True)
    after = make_font("after")
    report = json.loads(_diff(after, before, tmp_path / "d.json")
                        .read_text(encoding="utf-8"))

    grouped = group_differences(report,
                                feature_names={"ss02": "Other a"})
    first = grouped.groups[0]
    assert first.kind.id == "switch-removed-ss02"
    assert first.title == "Switch ss02 removed: Other a"
    (item,) = first.items
    assert item.features == {"ss02": 1}
    assert item.rows["before"][0][0] == "a.ss02"
    assert item.rows["after"][0][0] == "a"
    # Other glyphs at every location: the tile is never "the same".
    assert item.to_json()["G"] == [1] * len(report["locations"])
    assert grouped.changed == {}


def test_a_trim_shows_what_each_group_took(make_font, tmp_path: Path):
    """What `swinter diff --trimmed` names lands in its group's own
    group and row; nothing of it counts as unexplained."""

    from swinter import trim
    from swinter.proof.site import trimmed_rows

    before = make_font("before", extra=(("B", 0x42), ("beta", 0x3B2)))
    after = make_font("after", extra=(("B", 0x42),))
    record = tmp_path / trim.RECORD
    trim.dump([trim.Group("greek", "Greek", "0" * 40, [0x3B2],
                          {"Roman": ["beta"]})], record)
    out = tmp_path / "d.json"
    main(["diff", str(after), str(before), "--trimmed", str(record),
          "--json", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))

    assert report["summary"]["unexplained"] == 0
    grouped = group_differences(report, trimmed={"greek": "Greek"})
    group = next(g for g in grouped.groups if g.kind.id == "trimmed-greek")
    assert group.title == "Cut with greek: Greek" and group.open == 0
    assert trimmed_rows(report, {"greek": "Greek"}) == [{
        "id": "greek", "name": "Greek", "chars": 1, "glyphs": 1,
        "sample": "β", "private": 0}]


def test_a_promotion_gets_its_group_and_its_causes(make_font,
                                                   tmp_path: Path):
    """SW-18: the tests the promotion explains are one group, first;
    open records with a cause the project knows get its title."""

    before = make_font("before")
    after = make_font("after", names={"a.ss01": "a.1"}, wide_a=20,
                      wide_alt=-20)
    out, rules = tmp_path / "d.json", tmp_path / "spacing.toml"
    rules.write_text('[[rule]]\nname = "mark on a"\nglyphs = ["a"]\n'
                     'side = "right"\nfeature = "mark"\nown = true\n',
                     encoding="utf-8")
    main(["diff", str(after), str(before), "--promoted", "cv01",
          "--spacing", str(rules), "--json", str(out)])
    report = json.loads(out.read_text(encoding="utf-8"))

    known = {"promoted_composite": KnownCause("SW-1", "Refitted", "Why.")}
    grouped = group_differences(report, feature_names={"cv01": "Alt a"},
                                known=known)
    ids = [g.kind.id for g in grouped.groups]
    assert ids[0] == "promoted-cv01"
    assert grouped.groups[0].title.startswith("Now the default: cv01 (Alt a)")
    assert "cause-promoted-composite" in ids
    assert "cause-promoted-spacing" in ids
    composite = ids.index("cause-promoted-composite")
    assert grouped.groups[composite].title.startswith("Refitted")

    # Only `a` changed its own glyph; the characters beside it in tested
    # pairs and marks combine otherwise at most.
    strong = {cp for cp, level in grouped.changed.items() if level == 2}
    assert strong == {ord("a")}


def test_the_lead_lines_reach_the_page(make_font, tmp_path: Path):
    base = make_font("base")
    site = tmp_path / "site"
    assert main([*PROOF, "--before", str(base), "--after", str(base),
                 "--lead", "Aa", "--lead", "VA", "-o", str(site)]) == 0

    lead = _data(site)["lead"]
    assert lead["lines"] == ["Aa", "VA"]
    assert [opsz for _, opsz in lead["opsz"]] == [14, 32]
    assert lead["wght"] == [100, 400, 700, 900]


def test_alternates_walked_otherwise_say_why():
    """SW-190: open, with the cause the diff knows; the lists of one
    are named in the group's note."""

    diff = _mark_diff("\u015f", [["uni0219.ss07", 0, 0, 0]],
                      [["uni0219", 0, 0, 0]], kind="glyphs", delta=0)
    diff.pop("accepted")
    diff["detail"]["features"] = {"aalt": 2}
    diff["detail"]["cause"] = {"alternates_order": ["\u015f"],
                               "features": ["aalt"]}
    report = _report(diff)
    report["summary"] = {"removed": {"alternates": {"aalt": {
        "chained": ["scedilla"], "past_end": ["uni0219"]}}}}

    names = {"scedilla": 0x15F, "uni0219": 0x219}
    grouped = group_differences(report, codepoint_of=names.get)
    (group,) = grouped.groups
    assert group.kind.id == "alternates-order"
    assert group.title == "Alternates walked otherwise: \u015f"
    assert group.note.startswith("1 glyph whose") and "\u0219" in group.note
    data = group.to_json()
    assert (data["open"], data["known"]) == (1, 1)
    assert data["blurb"] == group.kind.blurb
    assert group.items[0].known.startswith("aalt reaches")
    assert grouped.changed == {}

    # The project names it: its title, its text and its issue.
    known = {"alternates_order": KnownCause("SW-1", "Numbers", "Why.")}
    (group,) = group_differences(report, codepoint_of=names.get,
                                 known=known).groups
    assert group.title == "Numbers: \u015f"
    assert group.to_json()["blurb"] == "Why. (SW-1)"
    assert group.open == 1


def test_a_cause_of_two_mechanisms_groups_by_the_first():
    """SW-18: a twin set on a refitted glyph is the twin's, and its item
    names both, in the order the diff wrote them."""

    diff = _mark_diff("\U0001F136", [["G.squared", 0, 0, 0]],
                      [["G.squared", 0, 0, 0]], kind="glyphs", delta=0)
    diff.pop("accepted")
    diff["detail"]["cause"] = {"promoted_twin": ["\U0001F136"],
                               "promoted_composite": ["G.squared"]}
    known = {"promoted_twin": KnownCause("SW-1", "Twin", "Why."),
             "promoted_composite": KnownCause("SW-2", "Refitted", "Why.")}

    (group,) = group_differences(_report(diff), known=known).groups
    assert group.kind.id == "cause-promoted-twin"
    assert group.items[0].known == ("Twin (SW-1): \U0001F136; "
                                    "Refitted (SW-2): G.squared")


def test_lost_glyph_is_no_removal():
    """A removed glyph that something kept reached stays open."""

    def gone(lost):
        return {"check": "glyphset", "id": "glyphset:reference-only:x",
                "message": "x", "detail": {"glyph": "x",
                                           "side": "reference",
                                           "lost": lost}}

    assert is_removal(gone(False))
    assert not is_removal(gone(True))


def test_unknown_checks_still_get_a_group():
    report = _report(
        {"check": "name", "id": "name:3/1/0x409/5", "message": "x"},
        {"check": "newcheck", "id": "newcheck:thing", "message": "y"},
    )

    grouped = group_differences(report)
    assert [(g.kind.id, g.title, g.open) for g in grouped.groups] == [
        ("table-name", "Names and version strings", 1),
        ("table-newcheck", "newcheck table", 1),
    ]
    assert not any(g.kind.samples for g in grouped.groups)


def test_another_schema_is_refused():
    with pytest.raises(ValueError, match="swinter-diff/1"):
        group_differences({"schema": "swinter-diff/2"})


# ---------------------------------------------------------------------------
# Parts


def test_partner_is_the_character_whose_kerning_changed(make_font):
    base, tight = make_font("base"), make_font("tight", kern=-160)
    finder = PartnerFinder(base, tight, {ord("A"), ord("V"), ord("a")})

    assert finder([ord("A")], {}, {"wght": 400}) == ord("V")
    assert finder([ord("V")], {}, {"wght": 400}) is None


def test_charset_sections_skip_what_shows_nothing():
    cps = {0x20, 0xA0, ord("A"), ord("я"), ord("7"), ord("$"), GRAVE, 0xE000}

    assert charset(cps) == [
        {"name": "Latin", "cps": [ord("A")]},
        {"name": "Cyrillic", "cps": [ord("я")]},
        {"name": "Figures", "cps": [ord("7")]},
        {"name": "Symbols", "cps": [ord("$")]},
        {"name": "Combining marks", "cps": [GRAVE]},
        {"name": "Private use", "cps": [0xE000]},
    ]


def test_other_glyphs_mark_only_the_characters_set_otherwise():
    """`T¡` set with another `¡` (SW-19, `aalt=2`): the charset marks
    `¡`, not `T`, whose glyph is the same."""

    diff = _mark_diff("T¡", [["T", 0, 0, 0], ["exclamdown.case", 0, 0, 0]],
                      [["T", 0, 0, 0], ["exclamdown.round", 0, 0, 0]],
                      kind="glyphs", delta=0)
    diff.pop("accepted")
    grouped = group_differences(_report(diff))
    assert grouped.changed == {0xA1: 2}


def test_a_mark_drawn_otherwise_leaves_its_base_unmarked():
    """`$` + U+0323 with the square dot below for the round one, under
    one name (SW-19): `$` combines otherwise, its glyph is the same."""

    diff = _mark_diff("$̣",
                      [["dollar", 0, 0, 0], ["dotbelow", 0, -843, 0]],
                      [["dollar", 0, 0, 0], ["dotbelow", 0, -841, 0]],
                      kind="glyphs", delta=2)
    diff.pop("accepted")
    assert group_differences(_report(diff)).changed == {}
