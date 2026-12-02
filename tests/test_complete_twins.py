"""`scripts/complete_twins.py` on a small master built in memory."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import ufoLib2
from ufoLib2.objects import Anchor, Component

from swinter.paths import repo_root

SCRIPTS = repo_root(Path(__file__).parent) / "scripts"
sys.path.insert(0, str(SCRIPTS))  # it imports promote_alternates
_spec = importlib.util.spec_from_file_location(
    "complete_twins", SCRIPTS / "complete_twins.py")
complete_twins = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = complete_twins  # for its dataclasses
_spec.loader.exec_module(complete_twins)

SUBS = {"ss07": [("exclam", "exclam.ss07"),
                 ("dotaccentcomb", "dotaccentcomb.ss07")]}
"""`ss07` squares `!` and the dot; nothing built on them has a rule."""


def _box(font: ufoLib2.Font, name: str, width: int,
         box: tuple[int, int, int, int]) -> None:
    glyph = font.newGlyph(name)
    glyph.width = width
    x0, y0, x1, y1 = box
    pen = glyph.getPen()
    pen.moveTo((x0, y0))
    pen.lineTo((x0, y1))
    pen.lineTo((x1, y1))
    pen.lineTo((x1, y0))
    pen.closePath()


def _master() -> ufoLib2.Font:
    """`!` and its square form, 20 units narrower; the dot and its
    square form, whose `_top` sits 10 lower; `dotlessi` with a `top`
    anchor; `i` built on it and the dot; `‼` of two `!`; `¡`, `!` turned."""

    font = ufoLib2.Font()
    _box(font, "exclam", 300, (100, 0, 200, 700))
    _box(font, "exclam.ss07", 280, (90, 0, 190, 700))
    _box(font, "dotaccentcomb", 0, (-60, 600, 60, 720))
    _box(font, "dotaccentcomb.ss07", 0, (-50, 590, 50, 690))
    _box(font, "dotlessi", 260, (80, 0, 180, 500))
    font["dotaccentcomb"].anchors.append(Anchor(0, 500, "_top"))
    font["dotaccentcomb"].anchors.append(Anchor(0, 720, "top"))
    font["dotaccentcomb.ss07"].anchors.append(Anchor(0, 490, "_top"))
    font["dotaccentcomb.ss07"].anchors.append(Anchor(0, 690, "top"))
    font["dotlessi"].anchors.append(Anchor(130, 500, "top"))

    i = font.newGlyph("i")
    i.width = 260
    i.components += [Component("dotlessi"),
                     Component("dotaccentcomb", (1, 0, 0, 1, 130, 0))]
    i.anchors.append(Anchor(130, 720, "top"))
    dbl = font.newGlyph("exclamdbl")
    dbl.width = 600
    dbl.components += [Component("exclam"),
                       Component("exclam", (1, 0, 0, 1, 300, 0))]
    down = font.newGlyph("exclamdown")
    down.width = 300
    down.components.append(Component("exclam", (-1, 0, 0, -1, 300, 500)))

    font.lib["public.glyphOrder"] = list(font.keys())
    font.lib["public.openTypeCategories"] = {
        "dotaccentcomb": "mark", "dotaccentcomb.ss07": "mark",
        "dotlessi": "base", "i": "base"}
    font.lib["public.postscriptNames"] = {"exclamdbl": "uni203C"}
    font.groups["public.kern1.exclam"] = ["exclam", "exclamdbl"]
    font.kerning[("exclamdbl", "T")] = -12
    return font


def _rules(font: ufoLib2.Font) -> complete_twins.Rules:
    return complete_twins.Rules(complete_twins.twin_map(font, SUBS,
                                                        ["ss07"]))


def _parts(glyph) -> list[tuple[str, float, float]]:
    return [(c.baseGlyph, c.transformation.dx, c.transformation.dy)
            for c in glyph.components]


def test_carriers_are_the_glyphs_built_on_a_swapped_one():
    font = _master()
    assert complete_twins.carriers(font, _rules(font).twins) == [
        "exclamdbl", "exclamdown", "i"]


def test_a_mark_moves_as_its_attaching_anchor_moved():
    """The square dot's `_top` is 10 lower: on `dotlessi`'s unchanged `top` it
    sits 10 higher, so the dot stays attached; the written-out `top`
    anchor follows the dot's own `top`."""

    font = _master()
    twin = complete_twins.follow(font, "i", _rules(font), "i.ss07")

    assert _parts(twin) == [("dotlessi", 0, 0),
                            ("dotaccentcomb.ss07", 130, 10)]
    assert [(a.name, a.x, a.y) for a in twin.anchors] == [("top", 130, 700)]
    assert twin.width == 260


def test_parts_side_by_side_move_and_the_advance_takes_the_sum():
    font = _master()
    twin = complete_twins.follow(font, "exclamdbl", _rules(font),
                                 "exclamdbl.ss07")

    assert _parts(twin) == [("exclam.ss07", 0, 0), ("exclam.ss07", 280, 0)]
    assert twin.width == 560


def test_a_turned_glyph_turns_the_twin_of_its_base():
    """`¡` fits `!` turned with its right edge at 300 and its top at
    500; the square `!` is 20 narrower, so is its `¡`."""

    font = _master()
    twin = complete_twins.turned(font, "exclamdown", "exclam",
                                 "exclam.ss07", "exclamdown.ss07")

    assert _parts(twin) == [("exclam.ss07", 280, 500)]
    assert twin.components[0].transformation[:4] == (-1, 0, 0, -1)
    assert twin.width == 280


def test_a_twin_takes_the_groups_pairs_and_names_of_its_glyph():
    font = _master()
    twin = complete_twins.follow(font, "exclamdbl", _rules(font),
                                 "exclamdbl.ss07")
    complete_twins.add(font, "exclamdbl", twin, ".ss07")

    assert font.groups["public.kern1.exclam"] == [
        "exclam", "exclamdbl", "exclamdbl.ss07"]
    assert font.kerning[("exclamdbl.ss07", "T")] == -12
    assert font.lib["public.postscriptNames"]["exclamdbl.ss07"] == \
        "uni203C.ss07"
    order = font.lib["public.glyphOrder"]
    assert order[order.index("exclamdbl") + 1] == "exclamdbl.ss07"


def test_check_draws_an_existing_twin_by_the_rule():
    """A twin drawn as the rule draws it counts as the same."""

    font = _master()
    rules = _rules(font)
    drawn = complete_twins.follow(font, "i", rules, "i.ss07")
    complete_twins.add(font, "i", drawn, ".ss07")
    rules.twins["i"] = "i.ss07"

    counts = complete_twins.check(font, rules)
    assert counts["parts same"] == 1 and counts["anchors same"] == 1
