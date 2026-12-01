# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "glyphsLib==6.17.2",
#     "ufoLib2==0.19.1",
#     "fonttools==4.69.1",
# ]
# ///
"""Convert Inter's Glyphs sources to UFO 3 + designspace. Run once.

    uv run scripts/glyphs_to_ufo.py

Reads `src/Inter-{Roman,Italic}.glyphspackage` and `src/features/`,
writes `sources/`: one UFO per master, one designspace per style, and
the feature code in `sources/features/`. `glyphsLib` is used here only;
it is not a dependency of the project.

What Inter's old build did to the sources after conversion now happens
here, once, so the sources say it themselves:

- the variable font family name, `Inter Variable`, and its PostScript
  names, from `gen-var-designspace.py` and `bake-vf.py`;
- the 9 text instances only, as `fvar` holds them;
- STAT labels, from `bake-vf.py`, as designspace 5 axis labels;
- decomposition of transformed components, from
  `postprocess-designspace.py`, as a filter in each UFO's lib;
- kerning rules filled into the masters that lack them, as the old
  build's compiler did (see `densify_kerning`);
- the version, from `version.txt`.

Dropped on purpose (SW-4): backup layers, side-bearing formulas (kept as
numbers), Glyphs editor state, the Display instances (no `fvar` entry),
the WWS names of the Display masters (static Display fonts only).
"""

from __future__ import annotations

import argparse
import shutil
import time
from pathlib import Path

import glyphsLib
import ufoLib2
from fontTools.designspaceLib import (
    AxisDescriptor,
    AxisLabelDescriptor,
    DesignSpaceDocument,
)
from fontTools.ufoLib.kerning import lookupKerningValue

FAMILY = "Inter Variable"
PS_FAMILY = {"Roman": "InterVariable", "Italic": "InterVariableItalic"}
DEFAULT_STYLE = {"Roman": "Regular", "Italic": "Italic"}

TEXT_OPSZ = 14
DISPLAY_OPSZ = 32
WEIGHTS = ["Thin", "ExtraLight", "Light", "Regular", "Medium", "SemiBold",
           "Bold", "ExtraBold", "Black"]

# Lib keys that only the Glyphs app or glyphsLib read.
DROP_LIB_PREFIXES = ("com.schriftgestaltung.", "GS", "UFO", "public.ufo2ft")
FILTERS_KEY = "com.github.googlei18n.ufo2ft.filters"
WRITERS_KEY = "com.github.googlei18n.ufo2ft.featureWriters"

# Components with a scale, flip or rotation become outlines at build
# time. `fontc` reads this filter from the UFO lib.
DECOMPOSE_FILTER = {"name": "decomposeTransformedComponents", "pre": True}

# ---------------------------------------------------------------------------
# Names


def ps_name(style: str, italic_family: str) -> str:
    """PostScript name of a style: ``InterVariableItalic-Bold``.

    ``Regular`` and ``Italic`` are dropped, the way `gen-var-designspace.py`
    named the `fvar` instances.
    """

    family = PS_FAMILY[italic_family]
    rest = style.replace("Italic", "").replace("Regular", "")
    rest = rest.replace(" ", "")
    return f"{family}-{rest}" if rest else family


def full_name(style: str) -> str:
    """Full name: ``Inter Variable Bold``, plain family for Regular."""

    return FAMILY if style == "Regular" else f"{FAMILY} {style}"


# ---------------------------------------------------------------------------
# Libs


def clean_lib(lib) -> None:
    """Drop Glyphs-only keys from a lib, in place."""

    for key in list(lib):
        if key.startswith(DROP_LIB_PREFIXES):
            del lib[key]


def clean_ufo(ufo: ufoLib2.Font) -> None:
    """Drop Glyphs editor state from a UFO and set the build filters."""

    clean_lib(ufo.lib)
    ufo.lib.pop(WRITERS_KEY, None)  # fontc's defaults are the same set
    ufo.lib[FILTERS_KEY] = [DECOMPOSE_FILTER]
    for layer in ufo.layers:
        clean_lib(layer.lib)
        for glyph in layer:
            clean_lib(glyph.lib)


# ---------------------------------------------------------------------------
# Kerning


def densify_kerning(ufos: list[ufoLib2.Font]) -> int:
    """Define every kerning rule in every master.

    Inter's kerning is sparse: ``Ydotaccent @comma`` exists in the Black
    masters only. Inter's old build filled a missing rule from the
    master's own kerning, by `lookupKerningValue` (``Ydotaccent @comma``
    falls back to ``@Y @comma``), so the exception applied at every
    weight. `fontc` 2.0.1 leaves the rule out of the masters that lack
    it, and there ``@Y ellipsis`` wins instead: 53 pairs differ by up to
    151 units. Writing the filled values into the sources makes both
    compilers agree with the shipped fonts.

    Returns:
        How many rules were added, over all masters.
    """

    rules = set().union(*(u.kerning.keys() for u in ufos))
    added = 0
    for ufo in ufos:
        first, second = _group_maps(ufo)
        original = dict(ufo.kerning)  # fill from the master's own rules
        missing = rules - original.keys()
        for pair in missing:
            ufo.kerning[pair] = lookupKerningValue(
                pair, original, ufo.groups,
                glyphToFirstGroup=first, glyphToSecondGroup=second,
            )
        added += len(missing)
    return added


def _group_maps(ufo: ufoLib2.Font) -> tuple[dict, dict]:
    """Glyph -> first-side group, glyph -> second-side group."""

    first, second = {}, {}
    for name, members in ufo.groups.items():
        side = first if name.startswith("public.kern1.") else \
            second if name.startswith("public.kern2.") else None
        if side is not None:
            for glyph in members:
                side[glyph] = name
    return first, second


# ---------------------------------------------------------------------------
# Designspace


def axis_labels(axis: AxisDescriptor) -> None:
    """Set the STAT labels `bake-vf.py` used to write, as DS5 labels."""

    if axis.tag == "opsz":
        axis.axisOrdering = 0
        axis.axisLabels = [
            AxisLabelDescriptor(name="Text", userValue=TEXT_OPSZ),
            AxisLabelDescriptor(name="Display", userValue=DISPLAY_OPSZ),
        ]
    elif axis.tag == "wght":
        axis.axisOrdering = 1
        axis.axisLabels = [
            AxisLabelDescriptor(
                name=name, userValue=100 * (i + 1),
                elidable=name == "Regular",
                linkedUserValue=700 if name == "Regular" else None,
            )
            for i, name in enumerate(WEIGHTS)
        ]


def italic_axis(style: str) -> AxisDescriptor:
    """The `ital` axis as a point: STAT only, `fontc` keeps it off `fvar`.

    A discrete axis would say it better, but `fontc` 2.0.1 panics on one.
    """

    value = 1 if style == "Italic" else 0
    axis = AxisDescriptor(
        tag="ital", name="Italic", minimum=value, default=value,
        maximum=value, axisOrdering=2,
    )
    axis.axisLabels = [
        AxisLabelDescriptor(
            name="Italic" if value else "Roman", userValue=value,
            elidable=not value, linkedUserValue=1 - value,
        )
    ]
    return axis


def convert(root: Path, out: Path, style: str, version: tuple[int, int]
            ) -> None:
    """Convert one style and write its UFOs and designspace."""

    t = time.perf_counter()
    source = root / "src" / f"Inter-{style}.glyphspackage"
    font = glyphsLib.GSFont(str(source))
    doc: DesignSpaceDocument = glyphsLib.to_designspace(
        font,
        ufo_module=ufoLib2,
        minimal=True,
        propagate_anchors=True,
        write_skipexportglyphs=True,
        store_editor_state=False,
        generate_GDEF=True,
    )

    # -- Axes ----------------------------------------------------------------
    doc.formatVersion = "5.0"
    for axis in doc.axes:
        axis_labels(axis)
    ital = italic_axis(style)
    doc.addAxis(ital)
    doc.elidedFallbackName = DEFAULT_STYLE[style]

    # -- Instances: the text ones, named as in fvar -------------------------
    opsz = next(a for a in doc.axes if a.tag == "opsz")
    doc.instances = [
        i for i in doc.instances if i.location[opsz.name] == TEXT_OPSZ
    ]
    for inst in doc.instances:
        inst.name = None
        inst.familyName = FAMILY
        inst.postScriptFontName = ps_name(inst.styleName, style)
        inst.styleMapFamilyName = None
        inst.styleMapStyleName = None
        inst.location[ital.name] = ital.default
        inst.lib.clear()

    # -- Sources --------------------------------------------------------------
    clean_lib(doc.lib)
    for src in doc.sources:
        src.location[ital.name] = ital.default
    default = doc.findDefault()
    for src in doc.sources:
        src.familyName = FAMILY
        ufo = src.font
        clean_ufo(ufo)

        info = ufo.info
        is_default = src is default
        info.familyName = FAMILY
        info.styleMapFamilyName = FAMILY
        info.versionMajor, info.versionMinor = version
        info.openTypeNameWWSFamilyName = None
        info.openTypeNameWWSSubfamilyName = None
        info.postscriptFontName = ps_name(info.styleName, style)
        info.postscriptFullName = full_name(info.styleName)
        info.openTypeNameRecords = [
            # fontc 2.0.1 takes name 4 from family + style, not from
            # postscriptFullName; Inter's is the family alone.
            {"nameID": 4, "platformID": 3, "encodingID": 1,
             "languageID": 0x409, "string": full_name(DEFAULT_STYLE[style])},
            {"nameID": 25, "platformID": 3, "encodingID": 1,
             "languageID": 0x409, "string": PS_FAMILY[style]},
        ]
        if is_default:
            info.styleMapStyleName = DEFAULT_STYLE[style].lower()

    added = densify_kerning([src.font for src in doc.sources])
    print(f"  {added} sparse kerning rules filled in")

    # -- Features: one file per style, masters include it ---------------------
    features = out / "features"
    shared = {src.font.features.text for src in doc.sources}
    if len(shared) != 1:
        raise SystemExit(f"{style}: masters have different feature code")
    fea_name = f"Inter-{style}.fea"
    (features / fea_name).write_text(shared.pop(), encoding="utf-8")
    for src in doc.sources:
        src.font.features.text = f"include(features/{fea_name});\n"

    # -- Write ---------------------------------------------------------------
    for src in doc.sources:
        src.path = str(out / src.filename)
        src.font.save(src.path, overwrite=True)
    doc.write(out / f"Inter-{style}.designspace")
    print(f"{style}: {len(doc.sources)} masters, {len(doc.instances)} "
          f"instances, {time.perf_counter() - t:.1f}s")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--root", type=Path, default=Path.cwd(),
                        help="repository root (default: current folder)")
    parser.add_argument("--out", type=Path, default=None,
                        help="output folder (default: <root>/sources)")
    args = parser.parse_args()

    root = args.root.resolve()
    out = (args.out or root / "sources").resolve()
    features = out / "features"
    features.mkdir(parents=True, exist_ok=True)
    for fea in sorted((root / "src" / "features").glob("*.fea")):
        shutil.copy2(fea, features / fea.name)

    text = (root / "version.txt").read_text(encoding="utf-8").strip()
    major, minor = (int(x) for x in text.split("."))
    for style in ("Roman", "Italic"):
        convert(root, out, style, (major, minor))


if __name__ == "__main__":
    main()
