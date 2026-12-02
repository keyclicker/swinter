"""Write the compare site: the fonts, what was measured, the page.

The site is static and self-contained, as a proof is (`swinter.page`):

- `fonts/`: every face as the browser loads it, and `missing.ttf`;
- `data.js`: sets ``window.COMPARE``: the families, their faces with
  axes, features, heights and stems and the two grids those and the
  bulk were measured on (`facts`), the sample texts and pairs;
- `facts/<family>.js`: the bulk per family, loaded when the page first
  shows it: which characters each face has, their widths and ink, the
  kerning of the pairs.

The page builds its DOM from that data, see `assets/compare.js`.
"""

from __future__ import annotations

import datetime
import math
import multiprocessing
import os
import shutil
import unicodedata
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from swinter.page import write_assets, write_script
from swinter.proof import texts as proof_texts
from swinter.proof.fontset import STYLES
from swinter.proof.site import STYLE_NAMES, charset

from . import samples
from .facts import FaceFacts, measure
from .family import Face, Family
from .missing import FAMILY as MISSING_FAMILY
from .missing import write_missing_font

SCHEMA = "swinter-compare/1"

ASSETS = ("index.html", "compare.css", "compare.js")
"""Static files of the page, copied from the package."""

OWNED = ("fonts", "facts")
"""Folders of a site that hold nothing but what one build wrote."""

METRICS = ("cap", "x", "asc", "desc", "stem")
"""Order of a face's `metrics` rows on the page."""

READING_SIZES = (20, 14)
"""Sizes of the paragraphs in CSS pixels."""

POOL_FROM = 16
"""Locations to measure from which worker processes pay off: starting
them costs about as much as measuring our font at this many."""


@dataclass
class Comparison:
    """What ``swinter compare`` shows.

    Attributes:
        ours: The font under work.
        references: The fonts it is compared with, in page order.
        title: The page title.
        pairs: Kerning pairs by group, see `samples.all_pairs`.
    """

    ours: Family
    references: list[Family]
    title: str = ""
    pairs: list[dict] = field(default_factory=list)

    @property
    def families(self) -> list[Family]:
        """Every family of the page, ours first."""

        return [self.ours, *self.references]


# ---------------------------------------------------------------------------
# Writing


def open_site(out: Path) -> Path:
    """Make ``out`` ready for a build; return its font folder.

    The folders of `OWNED` are emptied: a reference dropped from the
    command line must not stay behind, least of all a private font.
    Nothing else in ``out`` is touched.
    """

    out.mkdir(parents=True, exist_ok=True)
    for name in OWNED:
        shutil.rmtree(out / name, ignore_errors=True)
        (out / name).mkdir()
    return out / "fonts"


def write_site(comparison: Comparison, out: Path) -> Path:
    """Measure the fonts and write the page; return `index.html`.

    Args:
        comparison: Families already installed in ``out`` by
            `family.read_family`.
        out: The site folder, opened with `open_site`.
    """

    index = write_assets(out, "swinter.compare", ASSETS)
    write_missing_font(out / "fonts" / "missing.ttf")

    faces = [face for family in comparison.families
             for style in family.faces.values() for face in style]
    texts = [pair for group in comparison.pairs for pair in group["pairs"]]
    facts = dict(zip((f.id for f in faces), _measure_all(faces, texts),
                     strict=True))

    write_script(out / "data.js", "window.COMPARE = {};",
                 page_data(comparison, facts))
    for family in comparison.families:
        write_script(out / "facts" / f"{family.id}.js",
                     f'window.COMPARE.loaded("{family.id}", {{}});',
                     family_facts(family, facts))
    return index


def _measure_all(faces: list[Face], pairs: list[str]) -> list[FaceFacts]:
    """Measure every face, in worker processes when there is much."""

    paths = [face.font.path for face in faces]
    workers = min(len(faces), os.cpu_count() or 1)

    # Named instances tell roughly how large each grid will be.
    locations = sum(
        math.prod(len(axis.stops) + 1 for axis in face.font.axes)
        for face in faces
    )
    if locations < POOL_FROM or workers < 2:
        return [measure(path, pairs) for path in paths]

    with ProcessPoolExecutor(
        max_workers=workers, mp_context=multiprocessing.get_context("spawn"),
    ) as pool:
        return list(pool.map(measure, paths, [pairs] * len(paths)))


# ---------------------------------------------------------------------------
# The page's data


def page_data(comparison: Comparison,
              facts: dict[str, FaceFacts]) -> dict[str, Any]:
    """Return what the page needs before it shows anything."""

    ours = comparison.ours
    first = next(iter(ours.faces.values()))[0].font
    return {
        "schema": SCHEMA,
        "title": comparison.title or f"{ours.name} compared",
        "generated": datetime.date.today().isoformat(),
        "styles": [{"id": s, "name": STYLE_NAMES[s]}
                   for s in STYLES if s in ours.faces],
        "families": [
            {
                "id": family.id,
                "name": family.name,
                "facts": f"facts/{family.id}.js",
                "styles": {
                    style: [_face_data(face, facts[face.id])
                            for face in by_stem(faces, facts)]
                    for style, faces in family.faces.items()
                },
            }
            for family in comparison.families
        ],
        "version": first.label,
        "missing": {"family": MISSING_FAMILY, "file": "fonts/missing.ttf"},
        "texts": {
            "hero": proof_texts.HERO,
            "sets": samples.TEXTS,
            "reading": READING_SIZES,
        },
        "pairs": comparison.pairs,
    }


def by_stem(faces: list[Face], facts: dict[str, FaceFacts]) -> list[Face]:
    """Return static faces from light to heavy: by their measured stem
    in cap heights, which a weight class only claims to say."""

    def heaviness(face: Face) -> tuple[float, int]:
        row = facts[face.id].metrics[0]
        ratio = row["stem"] / row["cap"] if row["stem"] and row["cap"] else 0
        return (ratio, face.weight)

    return sorted(faces, key=heaviness)


def _face_data(face: Face, facts: FaceFacts) -> dict[str, Any]:
    """Return what the page says about one face, and where its file is."""

    font = face.font
    return {
        "id": face.id,
        "file": f"fonts/{font.path.name}",
        "source": face.source,
        "sub": face.subfamily,
        "weight": face.weight,
        "upem": font.upem,
        "glyphs": font.glyphs,
        "axes": [
            {"tag": a.tag, "name": a.name, "min": a.minimum,
             "default": a.default, "max": a.maximum}
            for a in font.axes
        ],
        "features": [
            {"tag": f.tag, "name": f.name, "default": f.default}
            for f in font.features
        ],
        "grid": facts.grid.values,
        "metrics": [[row[key] for key in METRICS] for row in facts.metrics],
        "bulk": facts.bulk.values,
    }


def family_facts(family: Family,
                 facts: dict[str, FaceFacts]) -> dict[str, Any]:
    """Return the bulk of one family: characters, boxes, kerning."""

    faces = [face for style in family.faces.values() for face in style]
    covered = {cp for face in faces for cp in facts[face.id].chars}
    return {
        "names": {str(cp): unicodedata.name(chr(cp))
                  for cp in sorted(covered)
                  if unicodedata.name(chr(cp), "")},
        "sections": [{"name": section["name"],
                      "cps": ranges(section["cps"])}
                     for section in charset(covered)],
        "faces": {
            face.id: {
                "chars": ranges(facts[face.id].chars),
                "boxes": facts[face.id].boxes,
                "pairs": facts[face.id].pairs,
            }
            for face in faces
        },
    }


def ranges(codepoints: list[int]) -> list[int]:
    """Pack sorted code points as runs: ``[start, count, start, ...]``."""

    out: list[int] = []
    for cp in codepoints:
        if out and cp == out[-2] + out[-1]:
            out[-1] += 1
        else:
            out += [cp, 1]
    return out
