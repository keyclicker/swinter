"""The fonts of a proof: find them, pair them by style, read their facts.

A *font set* is one side of the comparison: the Roman and, if there is
one, the Italic. A side is given as font files or as directories that
hold them.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from pathlib import Path

from fontTools.ttLib import TTFont

STYLES = ("roman", "italic")
"""Style ids, in page order."""

SUFFIXES = (".ttf", ".otf", ".woff2", ".woff")
"""Font files a directory is searched for, most preferred first.

TTF and OTF win over their WOFF2 twin: ``swinter diff`` hashes the
uncompressed file, and the proof shows the bytes the diff tested.
"""

ON_BY_DEFAULT = frozenset({
    "abvm", "blwm", "calt", "ccmp", "clig", "curs", "dist", "kern",
    "liga", "locl", "mark", "mkmk", "rclt", "rlig", "rvrn",
})
"""Features a browser applies without being asked."""

FEATURE_NAMES = {
    "aalt": "All alternates",
    "c2sc": "Small caps from capitals",
    "calt": "Contextual alternates",
    "case": "Case-sensitive forms",
    "ccmp": "Composition",
    "cpsp": "Capital spacing",
    "dlig": "Discretionary ligatures",
    "dnom": "Denominators",
    "frac": "Fractions",
    "kern": "Kerning",
    "liga": "Ligatures",
    "locl": "Localized forms",
    "mark": "Mark attachment",
    "mkmk": "Mark on mark",
    "numr": "Numerators",
    "onum": "Old-style figures",
    "ordn": "Ordinals",
    "pnum": "Proportional figures",
    "salt": "Stylistic alternates",
    "sinf": "Scientific inferiors",
    "smcp": "Small caps",
    "subs": "Subscript",
    "sups": "Superscript",
    "tnum": "Tabular figures",
    "zero": "Slashed zero",
}
"""Names for registered features that carry none in the font."""


@dataclass(frozen=True)
class Axis:
    """One variation axis, in user coordinates.

    Attributes:
        tag: The axis tag, ``wght``.
        name: Its name from the font, ``Weight``.
        minimum: Lowest value.
        default: Default value.
        maximum: Highest value.
        stops: Values the named instances use, sorted.
    """

    tag: str
    name: str
    minimum: float
    default: float
    maximum: float
    stops: tuple[float, ...] = ()


@dataclass(frozen=True)
class Feature:
    """One OpenType feature a reader can switch.

    Attributes:
        tag: The feature tag, ``ss01``.
        name: A name for people, from the font where it has one.
        default: True if browsers apply it unasked.
    """

    tag: str
    name: str
    default: bool


@dataclass
class FontFile:
    """One font of a set, with what the page needs to know about it.

    Attributes:
        path: The file.
        style: ``roman`` or ``italic``.
        family: Family name (name id 16, else 1).
        version: Version string (name id 5).
        sha256: Hash of the file, as ``swinter diff`` computes it.
        glyphs: Number of glyphs.
        upem: Units per em.
        axes: Variation axes; empty for a static font.
        features: `GSUB` and `GPOS` features, sorted by tag.
        cmap: Code point to glyph name.
    """

    path: Path
    style: str
    family: str
    version: str
    sha256: str
    glyphs: int
    upem: int
    axes: list[Axis] = field(default_factory=list)
    features: list[Feature] = field(default_factory=list)
    cmap: dict[int, str] = field(default_factory=dict)

    @property
    def label(self) -> str:
        """Short name of this build: the version without its prefix."""

        return self.version.removeprefix("Version ").strip() or self.path.name


class FontSetError(ValueError):
    """The given paths do not make a usable font set."""


# ---------------------------------------------------------------------------
# Reading one font


def read_font(path: Path) -> FontFile:
    """Open ``path`` and collect its facts."""

    tt = TTFont(path, lazy=True)
    name = tt["name"]
    return FontFile(
        path=path,
        style="italic" if _is_italic(tt) else "roman",
        family=name.getDebugName(16) or name.getDebugName(1) or path.stem,
        version=name.getDebugName(5) or "",
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        glyphs=len(tt.getGlyphOrder()),
        upem=tt["head"].unitsPerEm,
        axes=_axes(tt),
        features=_features(tt),
        cmap=dict(tt.getBestCmap() or {}),
    )


def _is_italic(tt: TTFont) -> bool:
    """True if the font says it is italic or oblique.

    By its tables, else by its style name: some fonts set no bit and
    no angle, and say it in the name only.
    """

    name = tt["name"]
    style = name.getDebugName(17) or name.getDebugName(2) or ""
    return bool(
        tt["post"].italicAngle
        or tt["OS/2"].fsSelection & 0x201  # ITALIC, OBLIQUE
        or tt["head"].macStyle & 0x2
        or any(word in style.lower() for word in ("italic", "oblique"))
    )


def _axes(tt: TTFont) -> list[Axis]:
    """Return the `fvar` axes with the stops of the named instances."""

    if "fvar" not in tt:
        return []

    name, fvar = tt["name"], tt["fvar"]
    return [
        Axis(
            tag=a.axisTag,
            name=name.getDebugName(a.axisNameID) or a.axisTag,
            minimum=a.minValue,
            default=a.defaultValue,
            maximum=a.maxValue,
            stops=tuple(sorted({
                i.coordinates[a.axisTag] for i in fvar.instances
                if a.axisTag in i.coordinates
            })),
        )
        for a in fvar.axes
    ]


def _features(tt: TTFont) -> list[Feature]:
    """Return every feature of `GSUB` and `GPOS`, named."""

    names: dict[str, str] = {}
    for table in ("GSUB", "GPOS"):
        if table not in tt or tt[table].table.FeatureList is None:
            continue
        for record in tt[table].table.FeatureList.FeatureRecord:
            tag = record.FeatureTag
            label = _feature_label(tt, record.Feature.FeatureParams)
            if label or tag not in names:
                names[tag] = label or names.get(tag, "")

    return [
        Feature(tag, names[tag] or FEATURE_NAMES.get(tag, ""),
                tag in ON_BY_DEFAULT)
        for tag in sorted(names)
    ]


def _feature_label(tt: TTFont, params) -> str:
    """Return the UI name a stylistic set or character variant carries."""

    name_id = (getattr(params, "UINameID", None)
               or getattr(params, "FeatUILabelNameID", None))
    return (tt["name"].getDebugName(name_id) or "") if name_id else ""


# ---------------------------------------------------------------------------
# Finding a set


def find_fonts(paths: list[Path]) -> dict[str, FontFile]:
    """Return the fonts under ``paths``, by style.

    Args:
        paths: Font files or directories, see `font_files`.

    Raises:
        FontSetError: A path is missing, holds no font, or two fonts
            have the same style.
    """

    fonts: dict[str, FontFile] = {}
    for file in font_files(paths):
        font = read_font(file)
        other = fonts.get(font.style)
        if other is not None:
            raise FontSetError(
                f"two {font.style} fonts: {other.path} and {file}; "
                "pass the files instead of a directory"
            )
        fonts[font.style] = font
    return fonts


def font_files(paths: list[Path],
               suffixes: tuple[str, ...] = SUFFIXES) -> list[Path]:
    """Return the font files under ``paths``, in the order given.

    Args:
        paths: Font files, or directories searched (not recursively)
            for font files. Of two files with one stem, e.g. a TTF and
            its WOFF2, the directory search keeps one: the first in
            the order of ``suffixes``.
        suffixes: What a directory is searched for, most preferred
            first.

    Raises:
        FontSetError: A path is missing or holds no font.
    """

    files: list[Path] = []
    for path in paths:
        if path.is_dir():
            found = _fonts_in(path, suffixes)
            if not found:
                raise FontSetError(f"no font files in {path}")
            files += found
        elif path.is_file():
            files.append(path)
        else:
            raise FontSetError(f"no such font or directory: {path}")
    return files


def _fonts_in(folder: Path, suffixes: tuple[str, ...]) -> list[Path]:
    """Return one font file per stem in ``folder``, sorted by name."""

    by_stem: dict[str, Path] = {}
    for suffix in reversed(suffixes):
        for file in folder.iterdir():
            if file.is_file() and file.suffix.lower() == suffix:
                by_stem[file.stem] = file
    return [by_stem[stem] for stem in sorted(by_stem)]
