"""Read glyphs straight from the UFO sources: no font build.

A glyph can come from three places, all behind `GlyphSource`:

- a master on disk, one `.glif` at a time (`open_tree` on a folder);
- the same master at a git revision, read from the object database
  without a checkout (`open_tree` on a revision);
- any location between the masters, interpolated with fontTools'
  `VariationModel`, the model `fontc` compiles into the font.

Only the files a glyph needs are read: `fontinfo.plist`, the layer's
`contents.plist` and the `.glif` of the glyph and of its components.
"""

from __future__ import annotations

import plistlib
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path, PurePosixPath

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ufoLib.glifLib import readGlyphFromString
from fontTools.varLib.models import VariationModel, normalizeLocation
from ufoLib2.objects import Glyph as UfoGlyph

from swinter.axes import Location
from swinter.build import TARGETS
from swinter.geometry import Affine

DESIGNSPACES = {
    italic: PurePosixPath(target.source).name
    for italic, target in zip((False, True), TARGETS, strict=True)
}
"""The designspace of each style in the sources folder, by "is italic"."""

OLD_DESIGNSPACES = {
    False: "Inter-Roman.designspace",
    True: "Inter-Italic.designspace",
}
"""The names before SW-82, for ``--before`` an older revision."""


class SourceError(Exception):
    """The sources cannot give what was asked for; the message says why."""


# ---------------------------------------------------------------------------
# Glyph data


@dataclass(frozen=True)
class Point:
    """One point of a contour, as UFO stores it.

    Attributes:
        x: Horizontal position in font units.
        y: Vertical position.
        type: ``move``, ``line``, ``curve`` or ``qcurve`` for on-curve
            points, None for an off-curve control point.
        smooth: The editor's flag: the curve passes without a corner.
    """

    x: float
    y: float
    type: str | None
    smooth: bool = False


@dataclass(frozen=True)
class Component:
    """A reference to another glyph, placed by a transform."""

    base: str
    transform: Affine


@dataclass(frozen=True)
class Anchor:
    """A named attachment point."""

    name: str
    x: float
    y: float


@dataclass(frozen=True)
class Guide:
    """A guideline: horizontal (``y``), vertical (``x``) or slanted."""

    name: str | None
    x: float | None
    y: float | None
    angle: float | None


@dataclass
class Glyph:
    """One glyph of one source, numbers only."""

    name: str
    unicodes: list[int]
    advance: float
    contours: list[list[Point]] = field(default_factory=list)
    components: list[Component] = field(default_factory=list)
    anchors: list[Anchor] = field(default_factory=list)
    guides: list[Guide] = field(default_factory=list)


@dataclass
class Metrics:
    """The vertical metrics of one source.

    Attributes:
        upm: Units per em.
        lines: Named heights: baseline, xHeight, capHeight, ascender,
            descender.
        zones: Alignment zones, ``(bottom, top)``, from the PostScript
            blue values: where overshoots live.
        italic_angle: Degrees, negative leans right.
        guides: The font's global guidelines.
        stems: The declared standard stems: ``h`` (horizontal strokes),
            ``v`` (vertical strokes).
    """

    upm: float
    lines: dict[str, float]
    zones: list[tuple[float, float]]
    italic_angle: float
    guides: list[Guide]
    stems: dict[str, list[float]]


# ---------------------------------------------------------------------------
# Files: a folder or a git revision

Read = Callable[[str], bytes | None]
"""Return a file of the sources by its POSIX path, None if missing."""


def open_tree(root: Path, sources: Path, revision: str | None) -> Read:
    """Return a reader of the sources folder.

    Args:
        root: Repository root.
        sources: The sources folder, as it is on disk.
        revision: A git revision to read the folder at, None for the
            files on disk.

    Raises:
        SourceError: The revision does not exist.
    """

    if revision is None:
        def read_file(path: str) -> bytes | None:
            file = sources / path
            return file.read_bytes() if file.is_file() else None

        return read_file

    probe = subprocess.run(
        ["git", "-C", str(root), "rev-parse", "--verify", "--quiet",
         f"{revision}^{{commit}}"],
        capture_output=True, check=False,
    )
    if probe.returncode != 0:
        raise SourceError(f"not a folder and not a git revision: {revision}")
    commit = probe.stdout.decode().strip()
    prefix = PurePosixPath(sources.resolve().relative_to(root).as_posix())

    def read_blob(path: str) -> bytes | None:
        blob = subprocess.run(
            ["git", "-C", str(root), "cat-file", "blob",
             f"{commit}:{prefix / path}"],
            capture_output=True, check=False,
        )
        return blob.stdout if blob.returncode == 0 else None

    return read_blob


# ---------------------------------------------------------------------------
# Sources


class GlyphSource:
    """Something that has glyphs and metrics at one location.

    Attributes:
        label: Short name for titles: ``Regular``, ``wght=550``.
        location: Where it is on the axes, user coordinates.
        origin: Where the data comes from, for the report.
    """

    label: str
    location: Location
    origin: str

    @property
    def metrics(self) -> Metrics:
        """Return the vertical metrics."""

        raise NotImplementedError

    def glyph(self, name: str) -> Glyph:
        """Return a glyph by name.

        Raises:
            KeyError: No such glyph.
        """

        raise NotImplementedError

    def has(self, name: str) -> bool:
        """True when the source has a glyph of this name."""

        raise NotImplementedError


class Master(GlyphSource):
    """One UFO master.

    Args:
        read: Reader of the sources folder.
        ufo: The UFO's folder name, ``Swinter-Regular.ufo``.
        label: Short name.
        location: Its place on the axes.
        origin: Path or ``revision:path`` for the report.
    """

    def __init__(self, read: Read, ufo: str, label: str, location: Location,
                 origin: str) -> None:
        self.read = read
        self.ufo = ufo
        self.label = label
        self.location = location
        self.origin = origin
        self._glyphs: dict[str, Glyph] = {}

    def _plist(self, path: str) -> dict:
        data = self.read(f"{self.ufo}/{path}")
        if data is None:
            raise SourceError(f"missing {self.origin}/{path}")
        return plistlib.loads(data)

    @cached_property
    def contents(self) -> dict[str, str]:
        """Glyph name to file name, the default layer's index."""

        return self._plist("glyphs/contents.plist")

    @cached_property
    def metrics(self) -> Metrics:
        info = self._plist("fontinfo.plist")
        blues = [*info.get("postscriptBlueValues", ()),
                 *info.get("postscriptOtherBlues", ())]
        zones = sorted(zip(blues[::2], blues[1::2], strict=False))
        lines = {"baseline": 0.0}
        for key in ("xHeight", "capHeight", "ascender", "descender"):
            if key in info:
                lines[key] = float(info[key])
        return Metrics(
            upm=float(info.get("unitsPerEm", 1000)),
            lines=lines,
            zones=[(float(a), float(b)) for a, b in zones],
            italic_angle=float(info.get("italicAngle", 0)),
            guides=[_guide(g) for g in info.get("guidelines", ())],
            stems={"h": list(info.get("postscriptStemSnapH", ())),
                   "v": list(info.get("postscriptStemSnapV", ()))},
        )

    def has(self, name: str) -> bool:
        return name in self.contents

    def glyph(self, name: str) -> Glyph:
        if name not in self._glyphs:
            data = self.read(f"{self.ufo}/glyphs/{self.contents[name]}")
            if data is None:
                raise KeyError(name)
            self._glyphs[name] = parse_glif(name, data)
        return self._glyphs[name]

    def unicodes(self) -> dict[int, str]:
        """Return code point to glyph name, from every `.glif`.

        Reads the whole layer (30 ms for Inter's 3,018 glyphs), so it
        is asked only when a glyph is named by its character.
        """

        out: dict[int, str] = {}
        for name, filename in self.contents.items():
            data = self.read(f"{self.ufo}/glyphs/{filename}") or b""
            head = data[:data.find(b"<outline")]
            at = 0
            while (at := head.find(b'<unicode hex="', at)) >= 0:
                end = head.find(b'"', at + 14)
                out.setdefault(int(head[at + 14:end], 16), name)
                at = end
        return out


def _guide(raw) -> Guide:
    """Return a guideline from a UFO dict or a ufoLib2 object."""

    get = raw.get if isinstance(raw, dict) else (
        lambda key: getattr(raw, key, None))
    return Guide(get("name"), get("x"), get("y"), get("angle"))


def parse_glif(name: str, data: bytes) -> Glyph:
    """Parse one `.glif` into a `Glyph`."""

    ufo = UfoGlyph(name)
    readGlyphFromString(data, ufo, ufo.getPointPen())
    return Glyph(
        name=name,
        unicodes=list(ufo.unicodes),
        advance=ufo.width,
        contours=[
            [Point(p.x, p.y, p.type, p.smooth) for p in contour.points]
            for contour in ufo.contours
        ],
        components=[
            Component(c.baseGlyph, tuple(c.transformation))
            for c in ufo.components
        ],
        anchors=[Anchor(a.name or "", a.x, a.y) for a in ufo.anchors],
        guides=[_guide(g) for g in ufo.guidelines],
    )


# ---------------------------------------------------------------------------
# Designspace


class Designspace:
    """The masters of one style and the space between them.

    Args:
        read: Reader of the sources folder.
        italic: The Italic designspace instead of the Roman.
        origin: Folder or ``revision:folder`` for the report.
    """

    def __init__(self, read: Read, italic: bool, origin: str) -> None:
        self.read = read
        self.origin = origin
        filename = DESIGNSPACES[italic]
        data = read(filename)
        if data is None:
            data = read(OLD_DESIGNSPACES[italic])
        if data is None:
            raise SourceError(f"missing {origin}/{filename}")
        self.doc = DesignSpaceDocument.fromstring(data)

        # Axes that span a range; `ital` is a point and never varies.
        self.axes = [a for a in self.doc.axes if a.minimum != a.maximum]
        self.masters: list[Master] = []
        for source in self.doc.sources:
            location = {
                a.tag: a.map_backward(source.location[a.name])
                for a in self.axes
            }
            label = master_label(source.styleName or source.filename)
            self.masters.append(Master(
                read, source.filename, label, location,
                f"{origin}/{source.filename}",
            ))

    @property
    def default(self) -> Master:
        """Return the master at the default location."""

        where = {a.tag: a.default for a in self.axes}
        return next(m for m in self.masters if m.location == where)

    def master(self, name: str) -> Master:
        """Return a master by its label, spaces and case ignored.

        Raises:
            SourceError: No master of that name; the message lists them.
        """

        key = _fold(name)
        for master in self.masters:
            if _fold(master.label) == key:
                return master
        names = ", ".join(m.label.replace(" ", "") for m in self.masters)
        raise SourceError(f"no master {name!r}; there are: {names}, all")

    def at(self, location: Location) -> Interpolated:
        """Return the glyph source at any location of the space.

        Raises:
            SourceError: An unknown axis or a value outside its range.
        """

        full = {a.tag: a.default for a in self.axes}
        for tag, value in location.items():
            axis = next((a for a in self.axes if a.tag == tag), None)
            if axis is None:
                tags = ", ".join(a.tag for a in self.axes)
                raise SourceError(f"no axis {tag!r}; there are: {tags}")
            if not axis.minimum <= value <= axis.maximum:
                raise SourceError(
                    f"{tag}={value:g} is outside {axis.minimum:g}.."
                    f"{axis.maximum:g}"
                )
            full[tag] = value
        return Interpolated(self, full)

    def normalize(self, location: Location) -> dict[str, float]:
        """Map user coordinates to the -1..1 the variation model uses.

        The designspace's axis maps apply first (`wght` 500 is 490 in
        design coordinates), as `fontc` does when it writes `avar`.
        """

        design = {a.tag: a.map_forward(location[a.tag]) for a in self.axes}
        triples = {
            a.tag: (a.map_forward(a.minimum), a.map_forward(a.default),
                    a.map_forward(a.maximum))
            for a in self.axes
        }
        return normalizeLocation(design, triples)


def master_label(style: str) -> str:
    """Return a master's short name, the same for Roman and Italic.

    ``Display Thin Italic`` is ``Display Thin``, ``Italic`` is
    ``Regular``, ``Display`` stays: the six names of a style.
    """

    words = [w for w in style.split() if w != "Italic"]
    return " ".join(words) or "Regular"


def _fold(name: str) -> str:
    return name.replace(" ", "").replace("-", "").lower()


# ---------------------------------------------------------------------------
# Interpolation


class Interpolated(GlyphSource):
    """The glyphs at a location between the masters.

    Every number of a glyph (points, advance, anchors, component
    offsets) is a weighted sum over the masters, with the weights of
    fontTools' `VariationModel`. A location on a master gives that
    master's numbers back.
    """

    def __init__(self, space: Designspace, location: Location) -> None:
        self.space = space
        self.location = location
        self.label = ",".join(f"{t}={v:g}" for t, v in location.items())
        self.origin = f"{space.origin} (interpolated)"
        self.model = VariationModel(
            [space.normalize(m.location) for m in space.masters],
            axisOrder=[a.tag for a in space.axes],
        )
        self.where = space.normalize(location)

    def _blend(self, rows: list[list[float]]) -> list[float]:
        """Interpolate parallel lists of numbers, one per master."""

        return list(self.model.interpolateFromMasters(self.where, [
            _Vector(row) for row in rows
        ]).values)

    @cached_property
    def metrics(self) -> Metrics:
        masters = [m.metrics for m in self.space.masters]
        first = masters[0]
        names = list(first.lines)
        rows = [
            [m.upm, m.italic_angle, *(m.lines[n] for n in names),
             *(edge for zone in m.zones for edge in zone)]
            for m in masters
        ]
        if len({len(row) for row in rows}) != 1:
            raise SourceError("the masters disagree on metrics or zones")
        upm, angle, *rest = self._blend(rows)
        lines = dict(zip(names, rest[:len(names)], strict=True))
        edges = rest[len(names):]
        default = self.space.default.metrics
        return Metrics(
            upm=upm, lines=lines,
            zones=list(zip(edges[::2], edges[1::2], strict=True)),
            italic_angle=angle,
            guides=[],  # masters name and place them independently
            stems=default.stems if self._on_default() else {"h": [], "v": []},
        )

    def _on_default(self) -> bool:
        return self.location == self.space.default.location

    def has(self, name: str) -> bool:
        return self.space.default.has(name)

    def glyph(self, name: str) -> Glyph:
        masters = [m.glyph(name) for m in self.space.masters]

        # What does not interpolate (point types, the smooth flags,
        # code points) is the default master's.
        default = self.space.default
        first = default.glyph(name)
        shape = _shape(first)
        for master, glyph in zip(self.space.masters, masters, strict=True):
            if _shape(glyph) != shape:
                raise SourceError(
                    f"{name}: master {master.label} is not compatible "
                    f"with {default.label}, it cannot be interpolated"
                )

        values = iter(self._blend([_numbers(g) for g in masters]))
        return Glyph(
            name=name,
            unicodes=first.unicodes,
            advance=next(values),
            contours=[
                [Point(next(values), next(values), p.type, p.smooth)
                 for p in contour]
                for contour in first.contours
            ],
            components=[
                Component(c.base, tuple(next(values) for _ in range(6)))
                for c in first.components
            ],
            anchors=[Anchor(a.name, next(values), next(values))
                     for a in first.anchors],
            guides=[],
        )


class _Vector:
    """A list of numbers that adds and scales, for `VariationModel`."""

    def __init__(self, values: list[float]) -> None:
        self.values = values

    def __add__(self, other: _Vector) -> _Vector:
        return _Vector([a + b for a, b in
                        zip(self.values, other.values, strict=True)])

    def __sub__(self, other: _Vector) -> _Vector:
        return _Vector([a - b for a, b in
                        zip(self.values, other.values, strict=True)])

    def __mul__(self, factor: float) -> _Vector:
        return _Vector([a * factor for a in self.values])

    __rmul__ = __mul__


def _shape(glyph: Glyph) -> tuple:
    """What must be equal for two masters of a glyph to interpolate.

    The smooth flag is not part of it: it is an editor's hint, and 87
    of Inter's glyphs carry it in some masters only.
    """

    return (
        [[p.type for p in c] for c in glyph.contours],
        [c.base for c in glyph.components],
        [a.name for a in glyph.anchors],
    )


def _numbers(glyph: Glyph) -> list[float]:
    """Every number of a glyph in a fixed order; see `Interpolated`."""

    out = [glyph.advance]
    for contour in glyph.contours:
        for p in contour:
            out += (p.x, p.y)
    for component in glyph.components:
        out += component.transform
    for anchor in glyph.anchors:
        out += (anchor.x, anchor.y)
    return out
