"""The square and the round family, one spacing (SW-296, D-61 to D-63).

The dots, commas and quotes are square; `ss04` gives the round ones, a
twin `X.round` for each glyph `X`. The two differ in their drawing and
in nothing a line of text is spaced by:

- A round glyph has the advance of its square twin, in every master:
  `ss04` never reflows a line.
- It is in the kerning groups of its twin, and a kerning pair that
  names one of the two by its glyph names the other with the same
  value: both families kern alike.
- The square quotes tuck as Inter's default quotes did: after a full
  stop, a closing low-high quote after `A`, an opening one before `J`.
  The round ones with them.
"""

from __future__ import annotations

from itertools import product
from pathlib import Path

import pytest
import ufoLib2

from away import FLOORS
from swinter.paths import repo_root
from swinter.shape.shaper import open_font, shape_line
from swinter.trim import style_of

ROOT = repo_root(Path(__file__).parent)
UFOS = sorted((ROOT / "sources").glob("*.ufo"))
ROUND = ".round"

LOCATIONS = [{"wght": wght, "opsz": opsz}
             for opsz in (14, 32) for wght in (100, 400, 700, 900)]
"""The six masters of a style, and `wght` 700 between them."""

LINES = ("\u201eAal\u201c end.\u201d \u201cAye!\u201d don\u2019t "
         "\u2018Jo\u2019 L\u2019A …\u201d ¡Hola! ¿Qué?",
         "«її» зʼїзд обʼїхати пʼять мʼясо, бʼю; сімʼї: Тё.",
         "Yö Yë Yä Tü Vö Völker Göteborg naïve Zoë l·l ĳ Ṩ ΐ ϋ 1,5 3:4 ‼ ⁈")
"""Text that sets dots, commas and quotes beside what they kern with;
U+2018 to U+201E are the quotes."""

TUCKED = (".\u201d", ",\u2019", "…\u201d", "A\u201c", "L\u201c",
          "\u2018J", "\u2019.")
"""Pairs Inter kerned for its default quotes and not for the square
ones of its old `ss08`: 0 in default text between SW-19 and SW-296."""


def _twins(font: ufoLib2.Font) -> dict[str, str]:
    """Each glyph that has a round twin, to its twin."""

    return {name.removesuffix(ROUND): name
            for name in font.keys()  # noqa: SIM118, a font yields glyphs
            if name.endswith(ROUND) and name.removesuffix(ROUND) in font}


@pytest.fixture(scope="module", params=UFOS, ids=lambda p: p.stem)
def master(request) -> ufoLib2.Font:
    return ufoLib2.Font.open(request.param)


def test_a_round_glyph_has_the_advance_of_its_square_twin(master):
    twins = _twins(master)
    apart = {name: (master[name].width, master[twin].width)
             for name, twin in twins.items()
             if master[name].width != master[twin].width}

    assert len(twins) >= FLOORS["round twins"][style_of(master.path)]
    assert apart == {}


def test_a_round_glyph_is_in_the_groups_of_its_square_twin(master):
    home = {(group[:13], name): group
            for group, members in master.groups.items()
            if group.startswith("public.kern") for name in members}
    apart = [(side, name) for name, twin in _twins(master).items()
             for side in ("public.kern1.", "public.kern2.")
             if home.get((side, name)) != home.get((side, twin))]

    assert apart == []


def test_a_kerning_pair_names_both_twins_or_neither(master):
    """A pair of a glyph, not of its group, holds for the other family
    too: with the same value, whichever side the twin stands on."""

    twins = _twins(master)
    both = twins | {twin: name for name, twin in twins.items()}
    alone = []
    for pair, value in master.kerning.items():
        families = product(*((name, both[name]) if name in both else (name,)
                             for name in pair))
        alone += [(pair, other) for other in families
                  if master.kerning.get(other) != value]

    assert alone == []


def _line(path: Path, text: str, location: dict, features: dict):
    return shape_line(open_font(path), path.stem, text, location, features,
                      None, None, None)


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_the_round_switch_moves_no_glyph(style, request):
    """`ss04` changes drawings: every glyph of a line keeps its advance,
    kerning included, so the line keeps its length and its breaks."""

    path = request.getfixturevalue(style)
    for location in LOCATIONS:
        for text in LINES:
            square = _line(path, text, location, {}).glyphs
            round_ = _line(path, text, location, {"ss04": 1}).glyphs

            assert [g.name for g in square] != [g.name for g in round_]
            assert [g.advance for g in square] == \
                [g.advance for g in round_], (text, location)


@pytest.mark.parametrize("style", ["roman", "italic"])
def test_the_square_quotes_tuck(style, request):
    path = request.getfixturevalue(style)
    for location in LOCATIONS:
        for text in TUCKED:
            first, _ = _line(path, text, location, {}).glyphs
            (alone,) = _line(path, text[0], location, {}).glyphs

            assert first.advance < alone.advance, (text, location)
