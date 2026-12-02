"""Static fonts: instances cut from the variable fonts.

For software that cannot use variable fonts (D-9). Each static font is
one instance of a static designspace (`sources/*-Static.designspace`):
it names the font, sets its location and its `OS/2` values. The
designspace has the same axes and masters as the variable one, but its
own instances, because `fontc` writes every instance of a designspace
into `fvar`.

Steps per font, all in fontTools:

1. Pin every `fvar` axis at the instance's location
   (`fontTools.varLib.instancer`). The result is the variable font at
   that location: its outlines, advances, kerning, marks and metrics
   there, rounded to integers.
2. Remove overlaps in the glyphs' own contours (skia-pathops), as
   Inter's static build did, clean on the integer grid
   (`swinter.overlaps`). Composites stay composites.
3. Write the names, style bits and `OS/2` values of the instance, drop
   what only a variable font has (`STAT`, name id 25), stamp the
   version.

Cutting from the variable font, not compiling interpolated UFOs, keeps
one compiler (`fontc`) and one source of truth for every value: a
static font cannot disagree with the variable font at its location.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import OverlapMode, instantiateVariableFont
from fontTools.varLib.instancer.names import pruningUnusedNames

from swinter.overlaps import merge_overlaps
from swinter.version import stamp_version

# ---------------------------------------------------------------------------
# Instances from the sources

# Per-instance font info the static build applies, from the instance's
# ``public.fontInfo`` lib (designspace 5). Anything else fails loudly:
# a value in the sources must never be ignored.
FONT_INFO_KEYS = (
    "openTypeOS2Panose",
    "openTypeNameWWSFamilyName",
    "openTypeNameWWSSubfamilyName",
)


@dataclass(frozen=True)
class StaticInstance:
    """One static font, as its designspace instance describes it.

    Attributes:
        stem: File stem and PostScript name, ``SwinterDisplay-BoldItalic``.
        family: Typographic family, ``Swinter Display``.
        style: Typographic style, ``Bold Italic``.
        style_map_family: Legacy family of the four-style group,
            ``Swinter Display`` or ``Swinter Display Thin``.
        style_map_style: ``regular``, ``bold``, ``italic`` or
            ``bold italic``.
        location: ``(axis tag, user value)`` for every axis that varies,
            the axes of the variable font.
        info: ``(key, value)`` from `FONT_INFO_KEYS`, lists as tuples.
    """

    stem: str
    family: str
    style: str
    style_map_family: str
    style_map_style: str
    location: tuple[tuple[str, float], ...]
    info: tuple[tuple[str, Any], ...] = ()


def read_instances(designspace: Path) -> list[StaticInstance]:
    """Read the static instances of a designspace, in its order.

    Point axes (minimum equals maximum, such as `ital` here) are not in
    `fvar`; an instance must sit on them. `ital` is one because `fontc`
    2.0.1 panics on a discrete axis (SW-29); as a point it still gets
    its `STAT` label.

    Raises:
        ValueError: An instance misses a name, is off a point axis, or
            has font info the build does not apply.
    """

    doc = DesignSpaceDocument.fromfile(designspace)
    points = {a.name: a.default for a in doc.axes if a.minimum == a.maximum}
    tags = {a.name: a.tag for a in doc.axes}

    out = []
    for inst in doc.instances:
        where = f"{designspace.name}: {inst.familyName} {inst.styleName}"
        fields = (inst.postScriptFontName, inst.familyName, inst.styleName,
                  inst.styleMapFamilyName, inst.styleMapStyleName)
        if not all(fields):
            raise ValueError(f"{where}: needs postscriptfontname, "
                             "familyname, stylename, stylemapfamilyname "
                             "and stylemapstylename")

        user = inst.getFullUserLocation(doc)
        for name, value in points.items():
            if user[name] != value:
                raise ValueError(f"{where}: {name} must be {value:g}")

        info = inst.lib.get("public.fontInfo", {})
        unknown = set(info) - set(FONT_INFO_KEYS)
        if unknown or set(inst.lib) - {"public.fontInfo"}:
            raise ValueError(f"{where}: the static build applies only "
                             f"public.fontInfo {list(FONT_INFO_KEYS)}")

        out.append(StaticInstance(
            stem=inst.postScriptFontName,
            family=inst.familyName,
            style=inst.styleName,
            style_map_family=inst.styleMapFamilyName,
            style_map_style=inst.styleMapStyleName,
            location=tuple((tags[n], v) for n, v in user.items()
                           if n not in points),
            info=tuple(sorted(
                (k, tuple(v) if isinstance(v, list) else v)
                for k, v in info.items()
            )),
        ))
    return out


# ---------------------------------------------------------------------------
# Build one


def build_static(variable: Path, instance: StaticInstance, out_dir: Path,
                 version: tuple[int, int], commit: str
                 ) -> tuple[Path, float]:
    """Cut ``instance`` from the variable font; return its path and time.

    Runs in a worker process: arguments and result are plain values.
    """

    start = time.perf_counter()
    font = cut_instance(TTFont(variable), instance)
    stamp_version(font, version, commit)
    out = out_dir / f"{instance.stem}.ttf"
    font.save(out)
    return out, time.perf_counter() - start


def cut_instance(variable: TTFont, instance: StaticInstance) -> TTFont:
    """Turn ``variable`` into the static font of ``instance``, in place.

    Not yet version-stamped.
    """

    font = instantiateVariableFont(
        variable, dict(instance.location), inplace=True,
        overlap=OverlapMode.KEEP_AND_DONT_SET_FLAGS,
    )
    remove_overlaps(font)

    # A static font has no axes to describe; Inter's had no STAT either.
    # Its names go with it, as the instancer drops those of `fvar`.
    with pruningUnusedNames(font):
        if "STAT" in font:
            del font["STAT"]
    set_names(font, instance)
    set_style(font, instance)
    return font


def remove_overlaps(font: TTFont) -> None:
    """Merge overlapping contours of every simple glyph.

    Each glyph through `swinter.overlaps.merge_overlaps`: no twist, and
    no overlap left once rounded to the grid (SW-44). Composites keep
    their components, overlapping or not, as in Inter's static fonts:
    the components render the same filled shape, and the glyph stays
    small.

    A merged glyph has a new xMin, and so may every composite that uses
    it; a stale lsb shifts the glyph in rasterizers that place the
    outline from it. So every lsb is set to its glyph's xMin again,
    which is what a compiler writes (SW-34).
    """

    glyf, hmtx = font["glyf"], font["hmtx"]
    order = font.getGlyphOrder()

    # A simple glyph draws no other glyph: replacing one in turn is safe.
    for name in order:
        if glyf[name].numberOfContours > 0:
            merged = merge_overlaps(name, glyf[name])
            if merged is not None:
                glyf[name] = merged

    for name in order:
        glyph = glyf[name]
        if glyph.numberOfContours == 0:
            continue
        glyph.recalcBounds(glyf)
        advance, lsb = hmtx[name]
        if lsb != glyph.xMin:
            hmtx[name] = (advance, glyph.xMin)


# ---------------------------------------------------------------------------
# Names and style

WINDOWS_ENGLISH = (3, 1, 0x409)

# Name ids the instance sets, and id 25, the PostScript prefix of a
# variable font's instances, which a static font must not have.
INSTANCE_NAME_IDS = (1, 2, 4, 6, 16, 17, 21, 22, 25)


def instance_names(instance: StaticInstance) -> dict[int, str]:
    """Return the name records of a static font, by name id.

    The rules of the UFO spec and `ufo2ft`, which built Inter's static
    fonts: legacy family and style (1, 2) from the style map, the full
    name (4) from family and style, typographic names (16, 17) only
    where they differ from the legacy ones, WWS names (21, 22) only when
    the instance sets them.
    """

    info = dict(instance.info)
    names = {
        1: instance.style_map_family,
        2: instance.style_map_style.title(),
        4: f"{instance.family} {instance.style}",
        6: instance.stem,
        16: instance.family,
        17: instance.style,
        21: info.get("openTypeNameWWSFamilyName"),
        22: info.get("openTypeNameWWSSubfamilyName"),
    }
    if names[16] == names[1]:
        del names[16]
    if names[17] == names[2]:
        del names[17]
    return {k: v for k, v in names.items() if v is not None}


def set_names(font: TTFont, instance: StaticInstance) -> None:
    """Replace the variable font's family and style names."""

    name = font["name"]
    for name_id in INSTANCE_NAME_IDS:
        name.removeNames(nameID=name_id)
    for name_id, text in instance_names(instance).items():
        name.setName(text, name_id, *WINDOWS_ENGLISH)


def set_style(font: TTFont, instance: StaticInstance) -> None:
    """Set style linking bits and the instance's `OS/2` values.

    fsSelection and macStyle follow the style map: bold, italic, or
    regular when neither. ``usWeightClass`` is already the `wght`
    location, set by the instancer.
    """

    style = instance.style_map_style.split()
    bold, italic = "bold" in style, "italic" in style

    os2, head = font["OS/2"], font["head"]
    selection = os2.fsSelection & ~0b1100001
    selection |= (italic << 0) | (bold << 5) | ((not bold and not italic) << 6)
    os2.fsSelection = selection
    head.macStyle = (head.macStyle & ~0b11) | bold | (italic << 1)

    panose = dict(instance.info).get("openTypeOS2Panose")
    if panose is not None:
        for field, value in zip(PANOSE_FIELDS, panose, strict=True):
            setattr(os2.panose, field, value)


# The ten panose digits in UFO order, as fontTools names them.
PANOSE_FIELDS = (
    "bFamilyType", "bSerifStyle", "bWeight", "bProportion", "bContrast",
    "bStrokeVariation", "bArmStyle", "bLetterForm", "bMidline", "bXHeight",
)
