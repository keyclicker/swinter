"""The letter rules of the letters stage: what a later change must keep
true (`scripts/letter_rules.py`, the maintainer's picks L1, L3 to L7).

On the sources, every master, both styles:

- In the Black masters of the Roman, `a` and `a.sups` stand on the
  whole stem: the foot on the baseline is as wide as the stem beside
  the counter, and the notch between bowl and foot stays low (L1).
  The notch is a corner: the outline laps over itself nowhere. The
  ogonek of `ą` hangs from the tip of the foot and laps into it.
- No form of `a` kerns on the right as the tailed `l`: the foot holds
  no closing quote off `l д ц щ` (SW-393).
- `Я я` are drawings of their own, not `R` and the small capital `R`
  in a mirror: a new leg of `R` leaves them as they are (L3).
- The tail of `Q` is a straight bar at 43 degrees, cut square, as
  thick as a share of the stem of `O`, and it stands well inside the
  counter (L4).
- The top of `t` is cut: 28 degrees, 20 or 21 at Black; the middle of
  the cut stands where Inter's flat top stood, and the marks above
  sit on the new top (L5).
- The bars of `f t` start a set distance off the left edge, and no
  kerning pulls `ff ft tf tt` together (L6, L7).
- Every bar of `f t` and of their superiors crosses its stem: an arm
  on each side, the right one the longer, a superior's shorter than
  its letter's. The Italic superior `t` is as wide as the Roman's.
- A form of `f t` follows its letter wherever it sets it: `ŧ` and the
  subscripts have its advance, and the stroke of `ŧ` ends where the
  bar ends, in both styles.
- What Inter drew of `t` and `Q` is kept: `cv07` and `cv08` have a
  rule for every glyph built on them, to a copy built the same way on
  the copies, with the anchors of its default's kind and no code
  point. The kept `t` has Inter's flat top, and the compact `t.1`,
  in no font, stand on it too (D-120).

A leaning master is measured with the lean taken out about half the
x-height, where the Italic was sheared from the Roman.
"""

from __future__ import annotations

import math
import re
from pathlib import Path

import pytest
import ufoLib2

from swinter.geometry import OpsPen, flatten
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)
UFOS = sorted((ROOT / "sources").glob("*.ufo"))

FOOT = .97
"""The foot of `a` on the baseline, as a share of the stem, at least."""

NOTCH = 150
"""How high the notch of the Black `a` may go, `a.sups` scaled."""

TAIL = {"Thin": (.90, 300), "Regular": (.80, 285), "Black": (.63, 255)}
"""The tail of `Q`: thickness as a share of the stem of `O`, and how
far its middle stands inside the counter, text and Display alike."""

TAIL_ANGLE = 43

CUT = {"Thin": 28, "Regular": 28, "Black": 20, "DisplayThin": 28,
       "Display": 28, "DisplayBlack": 21}

FLAT = {"text": 1384, "Display": 1344}
"""The height of Inter's flat top of `t`: the middle of the cut."""

ROOM = {
    "f": {"Thin": 30, "Regular": 40, "Black": 30, "DisplayThin": 20,
          "Display": 28, "DisplayBlack": 24},
    "t": {"Thin": 30, "Regular": 40, "Black": 30, "DisplayThin": 20,
          "Display": 28, "DisplayBlack": 24},
}
"""The left side bearing of the bars of `f t`."""

BARS = [(f"public.kern1.{a}", f"public.kern2.{b}") for a in "ft"
        for b in "ft"]

FORMS = [("tbar", "t"), ("t.subs", "t.sups"), ("f.subs", "f.sups")]
"""A form with no mark that stands out of it, and its letter."""

SHEAR = 2
"""What the stroke of `ŧ` may miss the bar by: the Italic's, sheared
and rounded."""

TAILED = "public.kern1.ltail"
"""The right side of the tailed `l`."""

UNDER = 20
"""How far under its bar a stem is measured: no hook is there."""

KEPT = {
    "cv07": ("_part.t_base", "t", "t.sups"),
    "cv08": ("Q",),
}
"""What each switch back holds of Inter: the drawings its copies are
built on."""

FLAT_STEM = "_part.t_base.2"
"""Inter's stem of `t`: of the kept `t` and of the compact ones."""

TWINS = 3
"""How far the advance of the Italic `t.sups` may be from the Roman's,
as Inter's were."""


def _font(path: Path) -> ufoLib2.Font:
    return ufoLib2.Font.open(path)


def _weight(path: Path) -> str:
    name = path.stem.removeprefix("Swinter-")
    return name.removesuffix("Italic") or "Regular"


def _frame(font: ufoLib2.Font) -> tuple[float, float]:
    """The lean of a master, and the height it leans about."""

    return (math.tan(math.radians(-(font.info.italicAngle or 0))),
            font.info.xHeight / 2)


def _upright(font: ufoLib2.Font, points) -> list[tuple[float, float]]:
    lean, middle = _frame(font)
    return [(x - (y - middle) * lean, y) for x, y in points]


def _polygons(font: ufoLib2.Font, name: str) -> list[list[tuple]]:
    """A glyph flattened, parts included, the lean taken out."""

    pen = OpsPen(font)
    font[name].draw(pen)
    return [_upright(font, poly) for poly in flatten(pen.ops, 0.5)]


def _runs(polys: list[list[tuple]], y: float) -> list[tuple[float, float]]:
    """The ink along the line at height ``y``, by nonzero winding."""

    hits = []
    for poly in polys:
        for a, b in zip(poly, poly[1:] + poly[:1], strict=True):
            if (a[1] <= y) != (b[1] <= y):
                x = a[0] + (y - a[1]) / (b[1] - a[1]) * (b[0] - a[0])
                hits.append((x, 1 if b[1] > a[1] else -1))
    out, winding, start = [], 0, 0.0
    for x, turn in sorted(hits):
        if winding == 0:
            start = x
        winding += turn
        if winding == 0:
            out.append((start, x))
    return out


def _inked(polys: list[list[tuple]], x: float, y: float) -> bool:
    return any(a <= x <= b for a, b in _runs(polys, y))


# ---------------------------------------------------------------------------
# L1 `a`


HEAVY = [u for u in UFOS if _weight(u).endswith("Black")
         and "Italic" not in u.stem]
"""The masters whose `a` stands on a foot: the Roman's Black ones."""


@pytest.mark.parametrize("name", ["a", "a.sups"])
@pytest.mark.parametrize("path", HEAVY, ids=lambda p: p.stem)
def test_the_heavy_a_stands_on_its_stem(path: Path, name: str) -> None:
    font = _font(path)
    polys = _polygons(font, name)
    low = min(y for poly in polys for _, y in poly)
    high = max(y for poly in polys for _, y in poly)
    scale = (high - low) / (font.info.xHeight + 40)
    base = 0 if name == "a" else low + 30 * scale

    # The stem: the last run at its thinnest, beside the counter
    beside = [_runs(polys, base + (high - base) * k / 20)
              for k in range(4, 16)]
    left, right = min((r[-1] for r in beside if len(r) > 1),
                      key=lambda r: r[1] - r[0])
    stem = right - left

    foot = _runs(polys, base + 6 * scale)[-1]
    assert foot[1] - foot[0] >= FOOT * stem, (name, foot, stem)
    assert foot[0] - left <= .15 * stem, (name, foot, left)

    # The notch closes low: above it the stem and the bowl are one
    closed = base + NOTCH * scale
    assert len(_runs(polys, closed)) == len(_runs(polys, closed + 40)) \
        or _runs(polys, closed)[-1][0] < left, name


@pytest.mark.parametrize("name", ["a", "a.sups"])
@pytest.mark.parametrize("path", HEAVY, ids=lambda p: p.stem)
def test_the_notch_is_a_corner(path: Path, name: str) -> None:
    """The underside of the bowl ends on the edge of the foot: the
    outer contour covers no place twice."""

    import pathops

    font = _font(path)
    outer = pathops.Path()
    font[name].contours[0].draw(outer.getPen(glyphSet=font))
    union = pathops.simplify(outer, fix_winding=False,
                             keep_starting_points=False)

    assert abs(outer.area) == pytest.approx(abs(union.area), abs=1)


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_no_form_of_a_kerns_as_the_tailed_l(path: Path) -> None:
    font = _font(path)
    tailed = font.groups[TAILED]

    assert "l" in tailed
    assert not [name for name in tailed if "a" in _parts(font, name)]


@pytest.mark.parametrize("path", HEAVY, ids=lambda p: p.stem)
def test_the_ogonek_hangs_from_the_foot(path: Path) -> None:
    """At the tip of the foot, and lapping into it: an ogonek that
    only touched the baseline would leave a seam."""

    font = _font(path)
    (anchor,) = [a for a in font["a"].anchors if a.name == "ogonek"]
    tip = _runs(_polygons(font, "a"), 1)[-1][1]
    assert anchor.x == pytest.approx(tip, abs=1)

    (mark,) = [c for c in font["aogonek"].components
               if c.baseGlyph.startswith("ogonek")]
    top = mark.transformation.dy + max(
        p.y for contour in font[mark.baseGlyph].contours
        for p in contour.points if p.type)
    assert 0 < top <= NOTCH


# ---------------------------------------------------------------------------
# L3 `Я я`


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_ya_is_drawn_not_mirrored(path: Path) -> None:
    font = _font(path)
    for name in ("afii10049", "iacyrillic"):
        glyph = font[name]
        assert not glyph.components, name
        assert len(glyph.contours) == 2, name


# ---------------------------------------------------------------------------
# L4 `Q`


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_tail_of_q_crosses_the_bowl(path: Path) -> None:
    font = _font(path)
    share, inside = TAIL[_weight(path).removeprefix("Display") or "Regular"]
    (tail,) = font["Q"].contours
    assert len(tail.points) == 8
    assert all(p.type == "line" for p in tail.points)
    points = _upright(font, [(p.x, p.y) for p in tail.points])

    # Two long edges at the angle, two short ends square to them
    inner_lower, lower, upper, inner_upper = (points[i] for i in (0, 3, 4, 7))
    for a, b in ((inner_lower, lower), (inner_upper, upper)):
        angle = math.degrees(math.atan2(b[0] - a[0], a[1] - b[1]))
        assert angle == pytest.approx(TAIL_ANGLE, abs=.5)
    way = (math.sin(math.radians(TAIL_ANGLE)),
           -math.cos(math.radians(TAIL_ANGLE)))
    for a, b in ((lower, upper), (inner_lower, inner_upper)):
        across = (b[0] - a[0], b[1] - a[1])
        assert abs(across[0] * way[0] + across[1] * way[1]) <= 2

    # As thick as its share of the stem of `O`
    bowl = _polygons(font, "O")
    height = max(y for poly in bowl for _, y in poly)
    stroke = _runs(bowl, height / 2)[0]
    thick = math.dist(lower, upper)
    assert thick == pytest.approx(share * (stroke[1] - stroke[0]), abs=2)

    # Inside the counter: along its middle, from its inner end
    start = ((inner_lower[0] + inner_upper[0]) / 2,
             (inner_lower[1] + inner_upper[1]) / 2)
    white = 0
    while not _inked(bowl, start[0] + way[0] * white,
                     start[1] + way[1] * white):
        white += 2
    assert white >= inside - 8, white


# ---------------------------------------------------------------------------
# L5 `t`


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_top_of_t_is_cut_and_taller(path: Path) -> None:
    font = _font(path)
    weight = _weight(path)
    stem = font["_part.t_base"].contours[0]
    points = _upright(font, [(p.x, p.y) for p in stem.points])
    left, right = points[0], points[15]

    angle = math.degrees(math.atan2(right[1] - left[1], right[0] - left[0]))
    assert angle == pytest.approx(CUT[weight], abs=1)

    flat = FLAT["Display" if weight.startswith("Display") else "text"]
    middle = (left[1] + right[1]) / 2
    assert middle == pytest.approx(flat, abs=1) \
        or right[1] >= font.info.capHeight - 10, (left, right)

    # The marks above `t` sit on the new top
    (top,) = [a for a in font["t"].anchors if a.name == "top"]
    assert top.y == round(right[1])


@pytest.mark.parametrize("name", ["t", "t.sups"])
@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_forms_of_t_have_its_anchors(path: Path, name: str) -> None:
    """A glyph built on `t` writes out the anchors above it where `t`
    has them (SW-31), and sets its mark on them."""

    font = _font(path)
    home = {a.name: (a.x, a.y) for a in font[name].anchors
            if a.name in ("top", "raccent")}
    built = [(glyph, part.transformation) for glyph in font
             for part in glyph.components if part.baseGlyph == name]
    assert built

    for glyph, t in built:
        at = {(a.name.split("_")[0], a.x, a.y) for a in glyph.anchors}
        for anchor, (x, y) in home.items():
            assert (anchor, x + t.dx, y + t.dy) in at, (glyph.name, anchor)

        for part in glyph.components:
            ties = [(a.name[1:], a.x, a.y)
                    for a in font[part.baseGlyph].anchors
                    if a.name[1:] in home and a.name.startswith("_")]
            for anchor, x, y in ties:
                p = part.transformation
                assert (p.dx + x, p.dy + y) == home[anchor], glyph.name


# ---------------------------------------------------------------------------
# L6, L7 `f t`


@pytest.mark.parametrize("name", ["f", "t"])
@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_bars_have_their_room(path: Path, name: str) -> None:
    font = _font(path)
    bar = font[name].contours[0]
    left = min(x for x, _ in _upright(font, [(p.x, p.y) for p in bar.points]))
    assert left == pytest.approx(ROOM[name][_weight(path)], abs=1)


def _arms(font: ufoLib2.Font, name: str) -> tuple[float, float]:
    """How far the bar of ``name`` stands out of its stem, left and
    right. The bar is the first contour of a letter, the second of a
    superior."""

    bar = font[name].contours[1 if name.endswith(".sups") else 0]
    ends = [x for x, _ in _upright(font, [(p.x, p.y) for p in bar.points])]
    under = min(p.y for p in bar.points) - UNDER
    ((left, right),) = _runs(_polygons(font, name), under)

    return left - min(ends), max(ends) - right


@pytest.mark.parametrize("name", ["f", "t"])
@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_a_bar_crosses_its_stem(path: Path, name: str) -> None:
    font = _font(path)
    left, right = _arms(font, name)
    small_left, small_right = _arms(font, f"{name}.sups")

    assert 0 < left < right
    assert 0 < small_left < small_right

    assert small_left < left
    assert small_right < right


@pytest.mark.parametrize("path", [u for u in UFOS if "Italic" not in u.stem],
                         ids=lambda p: p.stem)
def test_the_italic_superior_t_is_as_wide_as_the_roman(path: Path) -> None:
    italic = path.with_name(
        path.name.replace("Regular", "").replace(".ufo", "Italic.ufo"))
    roman, leaning = _font(path)["t.sups"], _font(italic)["t.sups"]

    assert leaning.width == pytest.approx(roman.width, abs=TWINS)


@pytest.mark.parametrize(("form", "name"), FORMS)
@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_a_form_is_as_wide_as_its_letter(path: Path, form: str,
                                         name: str) -> None:
    """And sets it at its own left edge, however it writes that: the
    Italic `ŧ` one unit in, an Italic subscript down the lean."""

    font = _font(path)
    (part,) = [c for c in font[form].components if c.baseGlyph == name]
    lean, _ = _frame(font)
    inset = part.transformation.dx - part.transformation.dy * lean

    assert inset == pytest.approx(0, abs=1)
    assert font[form].width == pytest.approx(font[name].width, abs=1)


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_stroke_of_tbar_ends_with_the_bar(path: Path) -> None:
    font = _font(path)
    (stroke,) = font["tbar"].contours
    (part,) = font["tbar"].components
    bar = font["t"].contours[0]

    def ends(contour, dx: float = 0) -> tuple[float, float]:
        xs = [x + dx for x, _ in _upright(
            font, [(p.x, p.y) for p in contour.points])]
        return min(xs), max(xs)

    assert ends(stroke) == pytest.approx(
        ends(bar, part.transformation.dx), abs=SHEAR)


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_no_kerning_pulls_the_bars_together(path: Path) -> None:
    kerning = _font(path).kerning
    assert not [pair for pair in BARS if pair in kerning]



# ---------------------------------------------------------------------------
# What Inter drew, kept (`cv07`, `cv08`)


def _rules(path: Path, tag: str) -> dict[str, str]:
    """The rules of a switch in the style of a master, its included
    file with them: ``sub X by Y;`` as X to Y."""

    features = ROOT / "sources" / "features"
    style = "Italic" if "Italic" in path.stem else "Roman"
    code = (features / f"Swinter-{style}.fea").read_text(encoding="utf-8")
    block = re.search(rf"^feature {tag} {{\n(.*?)^}} {tag};", code,
                      re.S | re.M)[1]
    for file in re.findall(r"^include\(features/(.*?)\);", block, re.M):
        block += (features / file).read_text(encoding="utf-8")

    return dict(re.findall(r"^sub (\S+) by (\S+);", block, re.M))


def _parts(font: ufoLib2.Font, name: str) -> set[str]:
    """Every glyph ``name`` is built of, at any depth."""

    out: set[str] = set()
    for part in font[name].components:
        out |= {part.baseGlyph, *_parts(font, part.baseGlyph)}
    return out


@pytest.mark.parametrize("tag", sorted(KEPT))
@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_a_switch_brings_back_every_form(path: Path, tag: str) -> None:
    font = _font(path)
    rules = _rules(path, tag)
    held = set(font.lib["public.skipExportGlyphs"])
    drawn = set(KEPT[tag])
    forms = {glyph.name for glyph in font
             if glyph.name not in held
             and ({glyph.name, *_parts(font, glyph.name)} & drawn)}

    assert set(rules) == forms - {name for name in drawn if name in held} \
        - {name for name in drawn if name.startswith("_part.")}
    for name, copy in rules.items():
        assert copy not in held and not font[copy].unicodes, copy
        assert not ({copy, *_parts(font, copy)} & drawn), copy

        # Built of its default's parts, the copies for the drawings
        swapped = {**rules, **{d: _kept(d, rules) for d in drawn}}
        assert [swapped.get(c.baseGlyph, c.baseGlyph)
                for c in font[name].components] \
            == [c.baseGlyph for c in font[copy].components], copy
        assert [a.name for a in font[name].anchors] \
            == [a.name for a in font[copy].anchors], copy


def _kept(name: str, rules: dict[str, str]) -> str:
    """The copy of a drawing no rule names: a part has the number of
    its letter's copy."""

    number = next(copy.removeprefix(default) for default, copy
                  in rules.items() if copy.startswith(default))
    return rules.get(name, name + number)


@pytest.mark.parametrize("path", UFOS, ids=lambda p: p.stem)
def test_the_kept_t_is_flat(path: Path) -> None:
    font = _font(path)
    stem = font[FLAT_STEM].contours[0]
    left, right = stem.points[0], stem.points[15]

    assert left.y == right.y
    assert FLAT_STEM in font.lib["public.skipExportGlyphs"]

    # The compact `t`, in no font, are Inter's too
    assert [c.baseGlyph for c in font["t.1"].components] == [FLAT_STEM]
    assert [c.baseGlyph for c in font["t.2"].components] == [FLAT_STEM]
