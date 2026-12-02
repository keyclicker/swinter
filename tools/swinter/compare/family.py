"""The fonts of a comparison: one family per side, a face per file.

A *family* is what the page calls "ours" or one reference: per style
(Roman, Italic) either one variable font or the static files of its
weights. It is given as font files or folders; a collection (`.ttc`)
counts as the fonts in it.

Every face is first installed into the site, as the file the browser
will load, and read from there: the page shows the bytes that were
measured. A collection member and a WOFF are unpacked on the way,
since a browser cannot pick a face of a collection and HarfBuzz reads
no WOFF.
"""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from pathlib import Path

from fontTools.ttLib import TTCollection, TTFont

from swinter.proof.fontset import (
    STYLES,
    SUFFIXES,
    FontFile,
    FontSetError,
    font_files,
    read_font,
)

COLLECTIONS = (".ttc", ".otc")
"""Suffixes of files that hold several fonts."""

PACKED = (".woff", ".woff2")
"""Suffixes of fonts that are unpacked when installed."""

NORMAL_WIDTH = 5
"""`usWidthClass` of a face that is neither condensed nor extended."""


@dataclass
class Face:
    """One font file of a family, installed in the site.

    Attributes:
        id: Its name on the page, ``r2-3``; the installed file's stem.
        font: The installed file and its facts.
        source: What it was installed from: the given file's name,
            with ``#3`` for the fourth font of a collection.
        subfamily: Its style name (name id 17, else 2), ``Bold``; where
            two faces of a family share one, see `_tell_apart`.
        postscript: Its PostScript name (name id 6).
        weight: `usWeightClass`.
        width: `usWidthClass`.
    """

    id: str
    font: FontFile
    source: str
    subfamily: str
    postscript: str
    weight: int
    width: int

    @property
    def variable(self) -> bool:
        """True if the face has variation axes."""

        return bool(self.font.axes)


@dataclass
class Family:
    """One side of the comparison.

    Attributes:
        id: ``ours`` or ``r1``, ``r2``...: the prefix of its files.
        name: Its family name, as its fonts say it.
        faces: Per style (`STYLES`), one variable font, or the static
            files by weight class and name.
        warnings: What was left out of it, and why.
    """

    id: str
    name: str
    faces: dict[str, list[Face]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Installing and reading


def read_family(family_id: str, paths: list[Path], fonts_dir: Path) -> Family:
    """Install the fonts under ``paths`` and return them as a family.

    Args:
        family_id: `Family.id`.
        paths: Font files or folders; a folder is searched as
            ``swinter proof`` searches one, and for collections.
        fonts_dir: The site's font folder; the faces are written into
            it as ``<family_id>-<n>.<suffix>``.

    Raises:
        FontSetError: No usable font, or two that claim one place in
            the family.
    """

    faces: list[Face] = []
    for file in font_files(paths, (*SUFFIXES, *COLLECTIONS)):
        try:
            faces += _install(file, fonts_dir, family_id, len(faces))
        except FontSetError:
            raise
        except Exception as error:  # fontTools raises many kinds
            raise FontSetError(f"cannot read {file}: {error}") from error

    family = Family(family_id, _family_name(faces))
    for style in STYLES:
        kept = _place(family, [f for f in faces if f.font.style == style])
        if kept:
            family.faces[style] = kept

    # A file the family does not use must not stay in the site.
    used = {id(f) for kept in family.faces.values() for f in kept}
    for face in faces:
        if id(face) not in used:
            face.font.path.unlink()
    return family


def _install(file: Path, fonts_dir: Path, family_id: str,
             start: int) -> list[Face]:
    """Write the fonts of ``file`` into the site and read them back."""

    suffix = file.suffix.lower()
    if suffix in COLLECTIONS:
        members = TTCollection(file, lazy=True).fonts
    elif suffix in PACKED:
        members = [TTFont(file, lazy=True)]
    else:
        members = [None]

    faces = []
    for index, tt in enumerate(members):
        face_id = f"{family_id}-{start + index}"
        source = file.name + (f"#{index}" if len(members) > 1 else "")
        if tt is None:
            path = fonts_dir / f"{face_id}{suffix}"
            shutil.copyfile(file, path)
        else:
            tt.flavor = None
            path = fonts_dir / f"{face_id}{_sfnt_suffix(tt)}"
            tt.save(path)
        faces.append(_read_face(face_id, path, source))
    return faces


def _sfnt_suffix(tt: TTFont) -> str:
    """Return the suffix of an unpacked font: by its outlines."""

    return ".otf" if tt.sfntVersion == "OTTO" else ".ttf"


def _read_face(face_id: str, path: Path, source: str) -> Face:
    """Read an installed font."""

    font = read_font(path)
    tt = TTFont(path, lazy=True)
    name, os2 = tt["name"], tt["OS/2"]
    return Face(
        id=face_id,
        font=font,
        source=source,
        subfamily=name.getDebugName(17) or name.getDebugName(2) or "",
        postscript=name.getDebugName(6) or "",
        weight=os2.usWeightClass,
        width=os2.usWidthClass,
    )


def _family_name(faces: list[Face]) -> str:
    """Return the name of the family: that of its most regular face."""

    def regularity(face: Face) -> tuple:
        return (face.font.style != STYLES[0], abs(face.width - NORMAL_WIDTH),
                abs(face.weight - 400))

    return min(faces, key=regularity).font.family


# ---------------------------------------------------------------------------
# One style of a family


def _place(family: Family, faces: list[Face]) -> list[Face]:
    """Return the faces that serve one style, sorted by weight.

    A variable font serves a style alone. Of static files only those
    of the width nearest to normal are kept: a folder often holds a
    Narrow or a Condensed next to the family.

    Raises:
        FontSetError: Two faces that cannot be told apart: two
            variable fonts, or two static ones of one width and name.
    """

    variable = [f for f in faces if f.variable]
    if len(variable) > 1:
        raise _ambiguous(variable[0], variable[1], "variable fonts")
    if variable:
        _leave_out(family, [f for f in faces if not f.variable],
                   f"{variable[0].source} is variable and serves the style")
        return variable
    if not faces:
        return []

    def off_normal(face: Face) -> int:
        return abs(face.width - NORMAL_WIDTH)

    nearest = min(off_normal(f) for f in faces)
    _leave_out(family, [f for f in faces if off_normal(f) != nearest],
               "other faces are nearer to the normal width")

    # The name is what tells two weights apart: weight classes lie (a
    # Heavy filed as 500). The same name twice is one face twice.
    faces = [f for f in faces if off_normal(f) == nearest]
    _tell_apart(faces)
    kept: dict[str, Face] = {}
    for face in faces:
        other = kept.setdefault(face.subfamily, face)
        if other is not face:
            raise _ambiguous(other, face, f"fonts named {face.subfamily}")
    return sorted(kept.values(), key=lambda f: (f.weight, f.subfamily))


def _tell_apart(faces: list[Face]) -> None:
    """Rename the faces that share a style name after their PostScript
    names: a Heavy and a Black that both call themselves "Regular" are
    ``Family-Heavy`` and ``Family-Black`` there."""

    shared = [f.subfamily for f in faces]
    for face in faces:
        suffix = face.postscript.partition("-")[2]
        if shared.count(face.subfamily) > 1 and suffix:
            face.subfamily = suffix


def _leave_out(family: Family, faces: list[Face], why: str) -> None:
    for face in faces:
        family.warnings.append(f"{face.source} left out: {why}")


def _ambiguous(one: Face, other: Face, what: str) -> FontSetError:
    return FontSetError(
        f"two {one.font.style} {what}: {one.source} and {other.source}; "
        "pass the files of one family instead of a directory"
    )
