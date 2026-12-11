"""Write the proof site: the page's data, its assets and the fonts.

The site is static and self-contained. `index.html`, `proof.css` and
`proof.js` are copied as they are from `assets/`, the sheet from
`swinter.page`; everything a proof says comes from `data.js`, which
sets ``window.PROOF``.

The page builds its DOM from that data, see `assets/proof.js`.
"""

from __future__ import annotations

import datetime
import shutil
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from swinter.diff.report import describe_tolerances, is_private_use
from swinter.known import KnownCause
from swinter.page import write_assets, write_script

from . import texts
from .fontset import STYLES, FontFile
from .groups import Grouped, group_differences, is_removal
from .partner import PartnerFinder, to_bcp47

SCHEMA = "swinter-proof/1"

ASSETS = ("index.html", "proof.css", "proof.js")
"""Static files of the page, copied from the package."""

STYLE_NAMES = {"roman": "Roman", "italic": "Italic"}

MATCH_ROWS = (
    # label, checks that count as differing, coverage keys of the total
    ("Glyph shapes", ("outline",), ("outlines", "glyphs")),
    ("Widths", ("advance",), ("outlines", "glyphs")),
    ("Character map", ("cmap",), ("cmap", "compared")),
    ("Kerning pairs", ("kerning",), ("kerning", "pairs")),
    ("Features and shaping", ("shaping",), ("shaping", "tests")),
    ("Mark sequences", ("marks",), ("marks", "sequences")),
    ("Positioning values", ("GPOS",), ("GPOS", "compared")),
    ("Line metrics", ("metrics",), None),
)
"""Rows of the verdict table. Checks not listed make the last row,
"Names and tables"."""

LEAD = {"opsz": (("Text", 14), ("Display", 32)),
        "wght": (100, 400, 700, 900)}
"""Where the lead lines are shown: each optical size by each weight,
clamped to the style's axes."""

CHARSET_ORDER = ("Latin", "Cyrillic", "Greek", "Figures", "Punctuation",
                 "Symbols", "Combining marks", "Private use")
"""Sections of the character set, in page order."""


@dataclass
class Proof:
    """What ``swinter proof`` compares.

    Attributes:
        before: The "before" fonts by style.
        after: The "after" fonts by style.
        reports: ``swinter diff`` JSON by style, for styles that have
            one.
        static: The static fonts' reports, reduced to `static_row`;
            None when they were not compared, which the page says.
        title: The page title.
        labels: Names of the two sides, ``{"before": ..., "after": ...}``;
            a missing side is named after its font's version.
        warnings: Filled by `write_site`: what the reader of the
            terminal should know.
        known: How the project names the causes the diff knows
            (`swinter.known`).
        lead: Lines the page shows first, before over after (`LEAD`).
        trimmed: A coverage trim's group ids to their plain names
            (`swinter.trim`), for what each took.
    """

    before: dict[str, FontFile]
    after: dict[str, FontFile]
    reports: dict[str, dict[str, Any]] = field(default_factory=dict)
    static: list[dict[str, Any]] | None = None
    title: str = ""
    labels: dict[str, str] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    known: dict[str, KnownCause] = field(default_factory=dict)
    lead: list[str] = field(default_factory=list)
    trimmed: dict[str, str] = field(default_factory=dict)

    @property
    def styles(self) -> list[str]:
        """Styles both sides have, in page order."""

        return [s for s in STYLES if s in self.before and s in self.after]


# ---------------------------------------------------------------------------
# Writing


def write_site(proof: Proof, out: Path) -> Path:
    """Write the site for ``proof`` into ``out``; return `index.html`.

    Existing files of a previous proof are overwritten; nothing else in
    ``out`` is touched.
    """

    index = write_assets(out, "swinter.proof", ASSETS)
    (out / "fonts").mkdir(exist_ok=True)

    data = page_data(proof)
    for style in data["styles"]:
        for side, fonts in (("before", proof.before), ("after", proof.after)):
            shutil.copyfile(fonts[style["id"]].path, out / style[side]["file"])

    write_script(out / "data.js", "window.PROOF = {};", data)
    return index


def page_data(proof: Proof) -> dict[str, Any]:
    """Return everything the page shows, as JSON data."""

    styles = [_style_data(proof, style) for style in proof.styles]
    first = proof.after[proof.styles[0]]

    names: dict[str, str] = {}
    for fonts in (proof.before, proof.after):
        for font in fonts.values():
            for cp in font.cmap:
                name = unicodedata.name(chr(cp), "")
                if name:
                    names[str(cp)] = name

    missing = sorted(set(texts.all_text() + "".join(proof.lead))
                     - {chr(cp) for cp in first.cmap}
                     - {" "})
    if missing:
        more = f" and {len(missing) - 12} more" if len(missing) > 12 else ""
        proof.warnings.append(
            f"the font lacks {len(missing)} characters of the sample text, "
            f"a fallback font will show them: {' '.join(missing[:12])}{more}"
        )

    return {
        "schema": SCHEMA,
        "title": proof.title or f"{first.family} proof",
        "generated": datetime.date.today().isoformat(),
        "sides": {
            side: {"label": proof.labels.get(side) or fonts[
                proof.styles[0]].label}
            for side, fonts in (("before", proof.before),
                                ("after", proof.after))
        },
        "styles": styles,
        "static": proof.static,
        "lead": {"lines": proof.lead, "opsz": LEAD["opsz"],
                 "wght": LEAD["wght"]},
        "names": names,
        "texts": {
            "hero": texts.HERO,
            "waterfall": texts.WATERFALL,
            "sizes": texts.SIZES,
            "reading": texts.READING_SIZES,
            "paragraphs": texts.PARAGRAPHS,
            "lines": texts.LINES,
        },
    }


def static_row(report: dict[str, Any], path: Path) -> dict[str, Any]:
    """Reduce a static font's report to what the page lists of it.

    The page draws no static glyph (SW-73): it says how many
    differences each report holds and where they are listed, and names
    a font one side lacks (``only``: the side that has it).
    """

    total, open_ = report["summary"]["differences"], report["summary"][
        "open"]
    only = ("before" if report["font"]["sha256"] is None else
            "after" if report["reference"]["sha256"] is None else None)
    diffs = report.get("differences", [])
    removals = sum(1 for d in diffs if not d.get("accepted")
                   and is_removal(d))
    known = sum(1 for d in diffs if not d.get("accepted")
                and not is_removal(d) and d.get("detail", {}).get("cause"))
    return {"font": Path(report["font"]["path"]).name, "report": str(path),
            "differences": total, "open": open_, "accepted": total - open_,
            "removals": removals, "known": known,
            "unexplained": report["summary"]["unexplained"], "only": only}


# ---------------------------------------------------------------------------
# One style


def _style_data(proof: Proof, style: str) -> dict[str, Any]:
    """Return the data of one style: fonts, controls, charset, diff."""

    before, after = proof.before[style], proof.after[style]
    report = proof.reports.get(style)
    grouped = None
    if report is not None:
        reverse = {name: cp for cp, name in sorted(after.cmap.items(),
                                                   reverse=True)}
        grouped = group_differences(
            report,
            upem=after.upem,
            codepoint_of=reverse.get,
            partner=PartnerFinder(before.path, after.path,
                                  set(before.cmap) & set(after.cmap)),
            to_bcp47=to_bcp47,
            feature_names={f.tag: f.name for f in before.features},
            known=proof.known,
            trimmed=proof.trimmed,
        )

    features = {f.tag: f for f in before.features}
    features.update({f.tag: f for f in after.features})

    return {
        "id": style,
        "name": STYLE_NAMES[style],
        "before": _font_data(before, "before"),
        "after": _font_data(after, "after"),
        "upem": after.upem,
        "axes": [
            {"tag": a.tag, "name": a.name, "min": a.minimum,
             "default": a.default, "max": a.maximum, "stops": a.stops}
            for a in after.axes
        ],
        "features": [
            {"tag": f.tag, "name": f.name, "default": f.default}
            for _, f in sorted(features.items())
        ],
        "chars": charset(set(before.cmap) | set(after.cmap)),
        "changed": {str(cp): level for cp, level in sorted(
            grouped.changed.items())} if grouped else {},
        "diff": _diff_data(report, grouped, proof.trimmed)
        if grouped else None,
    }


def _font_data(font: FontFile, side: str) -> dict[str, Any]:
    """Return what the page says about one font, and where its copy is."""

    return {
        "file": f"fonts/{side}-{font.style}{font.path.suffix.lower()}",
        "source": font.path.name,
        "family": font.family,
        "version": font.version,
        "sha256": font.sha256,
        "glyphs": font.glyphs,
    }


TRIM_SAMPLE = 40
"""Characters a trim group's row shows."""


def trimmed_rows(report: dict[str, Any],
                 names: dict[str, str]) -> list[dict[str, Any]]:
    """What a coverage trim took, by group: its characters and glyphs as
    `swinter diff --trimmed` names them (``trimmed``), the first
    `TRIM_SAMPLE` characters shown."""

    rows: dict[str, dict[str, Any]] = {}
    for diff in report.get("differences", []):
        detail = diff.get("detail", {})
        gid = detail.get("trimmed")
        if not gid or detail.get("side") != "reference" \
                or detail.get("lost"):
            continue
        row = rows.setdefault(gid, {"id": gid, "name": names.get(gid, ""),
                                    "chars": [], "glyphs": 0})
        if diff["check"] == "cmap":
            row["chars"].append(detail.get("char") or "")
        elif diff["check"] == "glyphset":
            row["glyphs"] += 1
    out = []
    for gid in [*names, *sorted(rows.keys() - names.keys())]:
        if gid in rows:
            row = rows[gid]
            chars = sorted(row["chars"])
            shown = [c for c in chars if not is_private_use(ord(c))]
            out.append({**row, "chars": len(chars),
                        "sample": "".join(shown[:TRIM_SAMPLE]),
                        "private": len(chars) - len(shown)})
    return out


def _diff_data(report: dict[str, Any], grouped: Grouped,
               trimmed_names: dict[str, str]) -> dict[str, Any]:
    """Return the differences of one style, grouped, with the verdict."""

    return {
        "mode": describe_tolerances(report.get("tolerances", {})),
        "total": sum(len(g.items) for g in grouped.groups),
        "open": sum(g.open for g in grouped.groups),
        "known": sum(1 for g in grouped.groups for i in g.items
                     if i.open and i.known),
        "check": sum(len(g.items) for g in grouped.groups
                     if g.kind.tone == "check"),
        "removals": sum(map(is_removal, report.get("differences", []))),
        "trimmed": trimmed_rows(report, trimmed_names),
        "locations": [
            {"id": loc["id"], "coords": loc["coords"]}
            for loc in report.get("locations", [])
        ],
        "match": match_rows(report, grouped),
        "unreachable": unreachable(report),
        "causes": grouped.causes,
        "groups": [g.to_json() for g in grouped.groups],
    }


UNREACHABLE_WORDS = {"kerning": "kerning pairs",
                     "marks": "mark attachments"}


def unreachable(report: dict[str, Any]) -> list[dict[str, Any]]:
    """What the tables position but no text sets, in the reference:
    per kind, the count and the reasons, with counts.

    The positioning values row compares those values all the same.
    """

    out = []
    for kind, words in UNREACHABLE_WORDS.items():
        reach = report.get("coverage", {}).get(kind, {}).get(
            "reach", {}).get("reference")
        if not reach or not reach.get("unreachable"):
            continue
        out.append({
            "what": words,
            "count": reach["unreachable"],
            "of": reach["targets"],
            "reasons": {reason: found["count"] for reason, found in
                        reach["unreachable_by_reason"].items()},
        })
    return out


def match_rows(report: dict[str, Any],
               grouped: Grouped) -> list[dict[str, Any]]:
    """Return the verdict table: per subject, how much was compared and
    how much of it differs.

    Each row: ``label``, ``differ``, ``total`` (None if the report has
    no count for it) and ``groups``, the ids of the groups that hold
    the differing ones.
    """

    coverage = dict(report.get("coverage", {}))
    shaping = coverage.get("shaping", {})
    if shaping:
        tests = shaping.get("characters", 0) + shaping.get(
            "feature_tests", 0)
        coverage["shaping"] = {**shaping, "tests": tests}

    rows, listed = [], set()
    for label, checks, total_key in MATCH_ROWS:
        listed.update(checks)
        total = None
        if total_key:
            total = coverage.get(total_key[0], {}).get(total_key[1])
        rows.append(_match_row(label, checks, total, grouped))

    others = tuple(c for c in grouped.by_check if c not in listed)
    rows.append(_match_row("Names and tables", others, None, grouped))
    return rows


def _match_row(label: str, checks: tuple[str, ...], total: int | None,
               grouped: Grouped) -> dict[str, Any]:
    counts: dict[str, int] = {}
    for check in checks:
        for kind_id, n in grouped.by_check.get(check, {}).items():
            counts[kind_id] = counts.get(kind_id, 0) + n
    order = [g.kind.id for g in grouped.groups]
    return {
        "label": label,
        "differ": sum(counts.values()),
        "total": total,
        "groups": sorted(counts, key=order.index),
    }


# ---------------------------------------------------------------------------
# Character set


def charset(codepoints: set[int]) -> list[dict[str, Any]]:
    """Return the code points in sections for the glyph grid.

    Spaces and control characters are left out: they show nothing.
    """

    sections: dict[str, list[int]] = {name: [] for name in CHARSET_ORDER}
    for cp in sorted(codepoints):
        section = _section_of(cp)
        if section:
            sections[section].append(cp)
    return [{"name": name, "cps": cps}
            for name, cps in sections.items() if cps]


def _section_of(cp: int) -> str | None:
    """Return the charset section of a code point, None to leave out."""

    char = chr(cp)
    category = unicodedata.category(char)
    name = unicodedata.name(char, "")

    if category == "Co":
        return "Private use"
    if category[0] in "ZC":
        return None
    if category[0] == "M":
        return "Combining marks"
    if "CYRILLIC" in name:
        return "Cyrillic"
    if name.startswith("GREEK"):
        return "Greek"
    if category[0] == "L":
        return "Latin"
    return {"N": "Figures", "P": "Punctuation"}.get(category[0], "Symbols")
