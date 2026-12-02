# /// script
# requires-python = ">=3.13"
# dependencies = [
#     "glyphsLib==6.7.1",
#     "ufoLib2==0.19.1",
#     "fonttools==4.69.1",
# ]
# [tool.uv]
# exclude-newer = "2026-11-30T00:00:00Z"
# ///
"""Convert Inter's Glyphs sources to UFO 3 + designspace. Run once.

    uv run scripts/glyphs_to_ufo.py

Reads `src/Inter-{Roman,Italic}.glyphspackage` and `src/features/`,
writes `sources/`: one UFO per master, one designspace per style, and
the feature code in `sources/features/`. `glyphsLib` is used here only;
it is not a dependency of the project. The files it writes are named
`Inter-*`, as they were; SW-82 renamed them to `Swinter-*` since.

`glyphsLib` is pinned to 6.7.1, the version in Inter's own pipeline
(`fontmake` 3.9, `Pipfile.lock` at `4f5f496`). Its output is the
reference: anchor propagation, the widths of nonspacing marks and the
GDEF categories all changed in later versions (6.17 moved three marks
to the wrong anchor and zeroed the width of `dotbelow`). With 6.7.1 the
masters have exactly the anchors, widths and `openTypeCategories` of
the UFOs that `make var` wrote to `build/ufo/`.

What Inter's old build did to the sources after conversion now happens
here, once, so the sources say it themselves:

- the variable font family name, `Inter Variable`, and its PostScript
  names, from `gen-var-designspace.py` and `bake-vf.py`;
- the 9 text instances only, as `fvar` holds them;
- the 18 static instances (text and Display), with the names and
  `OS/2` values Inter's static fonts had, in a second designspace per
  style, `Inter-{Roman,Italic}-Static.designspace`: `fontc` writes
  every instance of a designspace into `fvar` (SW-30);
- STAT labels, from `bake-vf.py`, as designspace 5 axis labels;
- decomposition of transformed components, from
  `postprocess-designspace.py`, and flattening of nested components,
  from the `Makefile`'s `--flatten-components`, as filters in each
  UFO's lib;
- kerning rules filled into the masters that lack them, as the old
  build's compiler did (see `densify_kerning`);
- the version, from `version.txt`.

Kept for editing, with no effect on the binary: glyph notes, mark
colours (`public.markColor`), guidelines, background layers
(`public.background`), and the Glyphs category and subcategory
overrides (glyph lib, read back by `glyphsLib`; the GDEF classes are in
`public.openTypeCategories`). The script checks each count against the
Glyphs source and fails if one is lost.

Dropped on purpose (SW-4): backup layers (with their guidelines and
backgrounds), side-bearing formulas (kept as numbers), other Glyphs lib
keys and user data, the WWS names of the masters (the static
instances carry their own).
"""

from __future__ import annotations

import argparse
import copy
import logging
import shutil
import time
from collections import Counter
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

# Lib keys that survive: UFO's own, the compiler's, and the category
# overrides. Everything else is Glyphs app or plugin state.
KEEP_LIB_PREFIXES = ("public.", "com.github.googlei18n.ufo2ft.")
CATEGORY_KEY = "com.schriftgestaltung.Glyphs.category"
SUBCATEGORY_KEY = "com.schriftgestaltung.Glyphs.subCategory"
KEEP_LIB_KEYS = {CATEGORY_KEY, SUBCATEGORY_KEY}
FILTERS_KEY = "com.github.googlei18n.ufo2ft.filters"
WRITERS_KEY = "com.github.googlei18n.ufo2ft.featureWriters"
BACKGROUND_LAYER = "public.background"

# Inter's compile step, as UFO lib filters that `fontc` reads: components
# with a scale, flip or rotation become outlines; nested components are
# flattened to one level, as `--flatten-components` did.
BUILD_FILTERS = [
    {"name": "decomposeTransformedComponents", "pre": True},
    {"name": "flattenComponents", "pre": True},
]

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


def static_ps_name(family: str, style: str) -> str:
    """PostScript name of a static font: ``InterDisplay-BoldItalic``.

    The default name of Inter's static build: family and style without
    spaces.
    """

    return f"{family}-{style}".replace(" ", "")


# ---------------------------------------------------------------------------
# Static instances

# What a Glyphs instance holds beyond its names and location, and where
# it goes. Two parameters repeat what the masters say, so they need no
# record: `Has WWS Names`, false on every Display instance, keeps
# fsSelection bit 8 off, the default; `italicAngle` is the masters'
# angle (Glyphs counts it positive to the right, UFO negative).
INSTANCE_PARAMETERS = {"panose": "openTypeOS2Panose"}
INSTANCE_PROPERTIES = {
    "WWSFamilyName": "openTypeNameWWSFamilyName",
    "WWSSubfamilyName": "openTypeNameWWSSubfamilyName",
}
INSTANCE_DEFAULTS = {"Has WWS Names": False}
PARAMETERS_KEY = "com.schriftgestaltung.customParameters"
PROPERTIES_KEY = "com.schriftgestaltung.properties"


def static_instance(inst, ital: AxisDescriptor, italic_angle: float):
    """Turn a Glyphs instance into a static font's designspace instance.

    Names and location stay as `glyphsLib` made them; the instance's
    panose and WWS names move into ``public.fontInfo`` of its lib, the
    designspace 5 place for per-instance font info. Raises on any other
    Glyphs parameter, or one that disagrees with the masters, so nothing
    is dropped unseen.
    """

    lib = dict(inst.lib)
    parameters = dict(lib.pop(PARAMETERS_KEY, []))
    properties = dict(lib.pop(PROPERTIES_KEY, []))
    info = {}
    for key, value in parameters.items():
        if key in INSTANCE_PARAMETERS:
            info[INSTANCE_PARAMETERS[key]] = value
        elif key == "italicAngle":
            if -float(value) != italic_angle:
                raise SystemExit(f"{inst.styleName}: italic angle {value}")
        elif INSTANCE_DEFAULTS.get(key, not value) != value:
            raise SystemExit(f"{inst.styleName}: unknown parameter {key}")
    for key, value in properties.items():
        if key not in INSTANCE_PROPERTIES:
            raise SystemExit(f"{inst.styleName}: unknown property {key}")
        info[INSTANCE_PROPERTIES[key]] = value
    if lib:
        raise SystemExit(f"{inst.styleName}: unknown lib keys {sorted(lib)}")

    inst.name = None
    inst.filename = None
    inst.postScriptFontName = static_ps_name(inst.familyName,
                                             inst.styleName)
    inst.location[ital.name] = ital.default
    inst.lib = {"public.fontInfo": dict(sorted(info.items()))}
    return inst


# ---------------------------------------------------------------------------
# Libs


def clean_lib(lib) -> None:
    """Drop Glyphs app and plugin keys from a lib, in place."""

    for key in list(lib):
        if not key.startswith(KEEP_LIB_PREFIXES) and key not in KEEP_LIB_KEYS:
            del lib[key]


def clean_ufo(ufo: ufoLib2.Font) -> None:
    """Drop Glyphs editor state from a UFO and set the build filters."""

    clean_lib(ufo.lib)
    ufo.lib.pop(WRITERS_KEY, None)  # fontc's defaults are the same set
    ufo.lib[FILTERS_KEY] = list(BUILD_FILTERS)
    for layer in ufo.layers:
        clean_lib(layer.lib)
        for glyph in layer:
            clean_lib(glyph.lib)
            if glyph.note:
                glyph.note = normal_note(glyph.note)


def normal_note(note: str) -> str:
    """A glyph note as `ufoLib` reads it back: lines stripped, no blanks.

    Stored this way, loading and saving a UFO changes no byte.
    """

    return "\n".join(line.strip() for line in note.splitlines()
                     if line.strip())


# ---------------------------------------------------------------------------
# Editing data


def drop_backup_layers(font: glyphsLib.GSFont) -> int:
    """Delete every layer that is not a master, brace or bracket layer.

    Backup layers are the Glyphs app's undo history; they are dropped on
    purpose. glyphsLib also cannot convert Inter's: two backups of `P`
    share a name. Returns how many layers were deleted.
    """

    masters = {m.id for m in font.masters}
    dropped = 0
    for glyph in font.glyphs:
        for layer in list(glyph.layers):
            if (layer.layerId in masters or layer._is_brace_layer()
                    or layer._is_bracket_layer()):
                continue
            del glyph.layers[layer.layerId]
            dropped += 1
    return dropped


def glyphs_counts(font: glyphsLib.GSFont) -> Counter:
    """Editing data in a Glyphs font, per master layer.

    Glyph-level data (notes, colours, categories) counts once per master,
    as each master UFO holds its own copy.
    """

    masters = {m.id for m in font.masters}
    counts: Counter = Counter()
    for glyph in font.glyphs:
        layers = [la for la in glyph.layers if la.layerId in masters]
        n = len(layers)
        counts["notes"] += n * bool(glyph.note)
        counts["colours"] += n * (glyph.color is not None)
        counts["categories"] += n * bool(glyph.category)
        counts["subcategories"] += n * bool(glyph.subCategory)
        counts["guidelines"] += sum(len(la.guides) for la in layers)
        counts["backgrounds"] += sum(bool(la.hasBackground) for la in layers)
    return counts


def ufo_counts(ufos: list[ufoLib2.Font]) -> Counter:
    """The same counts as `glyphs_counts`, in converted master UFOs."""

    counts: Counter = Counter()
    for ufo in ufos:
        for glyph in ufo:
            counts["notes"] += bool(glyph.note)
            counts["colours"] += glyph.markColor is not None
            counts["categories"] += CATEGORY_KEY in glyph.lib
            counts["subcategories"] += SUBCATEGORY_KEY in glyph.lib
            counts["guidelines"] += len(glyph.guidelines)
        if BACKGROUND_LAYER in ufo.layers:
            counts["backgrounds"] += len(ufo.layers[BACKGROUND_LAYER])
    return counts


class BackgroundComponents(logging.Filter):
    """Count glyphsLib's per-glyph note on decomposed background components.

    A UFO background layer holds no component glyphs, so glyphsLib
    decomposes components there and says so once per glyph layer: 1,150
    lines for Inter. The script prints the count instead.
    """

    def __init__(self) -> None:
        super().__init__()
        self.count = 0

    def filter(self, record: logging.LogRecord) -> bool:
        if "components of the background layer" in record.getMessage():
            self.count += 1
            return False
        return True


def check_editing_data(style: str, expected: Counter, ufos) -> None:
    """Print the kept editing data; fail if any of it was lost."""

    found = ufo_counts(ufos)
    print(f"  kept for editing, {len(ufos)} masters: " + ", ".join(
        f"{key} {found[key]}" for key in sorted(expected)))
    lost = {k: (expected[k], found[k]) for k in expected
            if expected[k] != found[k]}
    if lost:
        raise SystemExit(f"{style}: editing data lost, (Glyphs, UFO): {lost}")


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
    quiet = BackgroundComponents()
    components_log = logging.getLogger("glyphsLib.builder.components")
    components_log.addFilter(quiet)
    dropped = drop_backup_layers(font)
    print(f"  {dropped} backup layers dropped")
    expected = glyphs_counts(font)

    # Not minimal: that would drop notes, colours, guidelines and
    # backgrounds. The Glyphs-only keys it adds are cleaned below.
    doc: DesignSpaceDocument = glyphsLib.to_designspace(
        font,
        ufo_module=ufoLib2,
        minimal=False,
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

    # -- Instances: all for the static fonts, the text ones for fvar ---------
    angle = doc.findDefault().font.info.italicAngle or 0
    statics = [static_instance(copy.deepcopy(i), ital, angle)
               for i in doc.instances]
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
            # postscriptFullName; Inter's is the family alone. Still
            # needed: without it, Roman's is `Inter Variable Regular`.
            {"nameID": 4, "platformID": 3, "encodingID": 1,
             "languageID": 0x409, "string": full_name(DEFAULT_STYLE[style])},
            {"nameID": 25, "platformID": 3, "encodingID": 1,
             "languageID": 0x409, "string": PS_FAMILY[style]},
        ]
        if is_default:
            info.styleMapStyleName = DEFAULT_STYLE[style].lower()

    added = densify_kerning([src.font for src in doc.sources])
    print(f"  {added} sparse kerning rules filled in")
    check_editing_data(style, expected, [src.font for src in doc.sources])
    components_log.removeFilter(quiet)
    print(f"  {quiet.count} background layers had components, decomposed")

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
    variable = len(doc.instances)
    doc.instances = statics
    doc.write(out / f"Inter-{style}-Static.designspace")
    print(f"{style}: {len(doc.sources)} masters, {variable} variable and "
          f"{len(statics)} static instances, "
          f"{time.perf_counter() - t:.1f}s")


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
