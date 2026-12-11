"""Differences, the report that collects them, and its two renderings.

The JSON file is the contract with other tools (the preview page reads
it), so every record carries what it needs to stand alone: code points,
glyph names in both fonts, feature tags, locations and magnitudes.
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from swinter.accept import AcceptRule, apply_rules, rule_problems

SCHEMA = "swinter-diff/1"

TOLERANCE_KEYS = ("coordinate_units", "position_units", "shape_units")
"""The tolerances of a report; ``shape_grid_units`` is a resolution."""


def describe_tolerances(tolerances: dict[str, float]) -> str:
    """Say how a report compared: exactly, or with which tolerances."""

    loose = [f"{key.removesuffix('_units')} {tolerances[key]:g}"
             for key in TOLERANCE_KEYS if tolerances.get(key)]
    if not loose:
        return "exact: every difference counts"
    return (f"with tolerances ({', '.join(loose)} units): not a list of "
            "visual changes")


def is_exact(tolerances: dict[str, float]) -> bool:
    """True when no tolerance can have hidden a difference."""

    return not any(tolerances.get(k) for k in TOLERANCE_KEYS)


def not_a_list(report: dict[str, Any]) -> str | None:
    """Why a report's JSON is no list of visual changes; None if it is.

    Read from the tolerances it records, never from its ``exact``
    field: a list is what an exact diff found.
    """

    tolerances = report.get("tolerances")
    if not isinstance(tolerances, dict) or not {
            "coordinate_units", "position_units"} <= tolerances.keys():
        return ("it records no tolerances, so nothing says it is exact; "
                "run `swinter diff` again")
    if not is_exact(tolerances):
        return (f"made {describe_tolerances(tolerances)}; run `swinter "
                "diff` without `--other-compiler` or tolerances")
    return None


# ---------------------------------------------------------------------------
# Records


@dataclass
class Difference:
    """One difference between the font and the reference.

    Attributes:
        check: The check that found it: ``glyphset``, ``cmap``,
            ``outline``, ``advance``, ``shaping``, ``kerning``, ``marks``,
            ``metrics`` or a table tag such as ``name`` or ``fvar``.
        id: Stable key, ``<check>:<subject>``. Accept rules match it.
        message: One line for humans.
        detail: Check-specific data, JSON-serializable.
        locations: Per-location data, for checks that run at several
            design-space locations. Each entry has a ``location`` key.
    """

    check: str
    id: str
    message: str
    detail: dict[str, Any] = field(default_factory=dict)
    locations: list[dict[str, Any]] = field(default_factory=list)
    accepted: dict[str, str] | None = None

    def to_json(self) -> dict[str, Any]:
        """Return the record as plain JSON data."""

        out: dict[str, Any] = {
            "check": self.check,
            "id": self.id,
            "message": self.message,
        }
        if self.accepted:
            out["accepted"] = self.accepted
        if self.detail:
            out["detail"] = self.detail
        if self.locations:
            out["locations"] = self.locations
        return out


@dataclass
class CheckStats:
    """How much one check covered, for the coverage section."""

    compared: int = 0
    unit: str = "items"
    note: str = ""
    extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------
# Report


@dataclass
class Report:
    """Everything one ``swinter diff`` run found."""

    font: dict[str, Any]
    reference: dict[str, Any]
    tolerances: dict[str, float]
    locations: list[dict[str, Any]] = field(default_factory=list)
    coverage: dict[str, CheckStats] = field(default_factory=dict)
    differences: list[Difference] = field(default_factory=list)
    timings: dict[str, float] = field(default_factory=dict)
    rules: list[AcceptRule] = field(default_factory=list)
    removed: dict[str, Any] = field(default_factory=dict)

    @property
    def exact(self) -> bool:
        """True when no tolerance hid a difference: a PR's list."""

        return is_exact(self.tolerances)

    def add(self, diff: Difference) -> None:
        """Record one difference."""

        self.differences.append(diff)

    def cover(self, check: str, compared: int, unit: str, **extra: Any):
        """Record how much a check compared."""

        stats = self.coverage.setdefault(check, CheckStats(unit=unit))
        stats.compared += compared
        stats.extra.update(extra)

    def apply_accept_rules(self, rules: list[AcceptRule]) -> None:
        """Mark differences matched by a rule as accepted."""

        self.rules = rules
        apply_rules(self.differences, rules)

    @property
    def explained(self) -> list[Difference]:
        """Records that follow from what the font dropped
        (`shaping.ShapingComparison`, `removals.Removals.explain_tables`).
        """

        return [d for d in self.differences if d.detail.get("follows_from")]

    @property
    def open_differences(self) -> list[Difference]:
        """Differences no accept rule explains."""

        return [d for d in self.differences if not d.accepted]

    @property
    def unexplained(self) -> list[Difference]:
        """Open differences nothing explains: no removal follows to them,
        no cause names them, and they are not a removal themselves (a
        glyph nothing kept reached, a private-use or trimmed character).
        """

        return [d for d in self.open_differences
                if not is_explained(d.check, d.detail)]

    @property
    def rule_problems(self) -> list[str]:
        """One line per accept rule that accepted more or fewer."""

        return rule_problems(self.rules)

    @property
    def passed(self) -> bool:
        """True if every difference is accepted and every rule holds."""

        return not self.open_differences and not self.rule_problems

    # -- Rendering -----------------------------------------------------------

    def _reach_lines(self, examples: int) -> list[str]:
        """Whether the kerning and mark tests set the glyphs the
        reference's tables position, and why some cannot."""

        lines = []
        for check, what in (("kerning", "pairs"), ("marks", "attachments")):
            stats = self.coverage.get(check)
            reach = stats.extra.get("reach", {}).get("reference") \
                if stats else None
            if not reach:
                continue
            set_ = reach["merged"] + reach["isolated"] + reach["respelled"]
            lines.append(
                f"  {check} tests set {set_} of {reach['targets']} {what} "
                f"in the tables ({reach['isolated']} isolated, "
                f"{reach['respelled']} respelled); {reach['unreachable']} "
                "not reachable by text")
            for reason, found in reach["unreachable_by_reason"].items():
                shown = ", ".join(" ".join(e["glyphs"]) for e in
                                  found["examples"][:examples])
                lines.append(f"    {reason}: {found['count']} ({shown})")
        return ["", "reach (reference):", *lines] if lines else []

    def to_json(self) -> dict[str, Any]:
        """Return the whole report as plain JSON data."""

        by_check: dict[str, dict[str, int]] = {}
        for d in self.differences:
            entry = by_check.setdefault(
                d.check, {"total": 0, "open": 0, "follow_from_removals": 0})
            entry["total"] += 1
            entry["open"] += 0 if d.accepted else 1
            entry["follow_from_removals"] += bool(
                d.detail.get("follows_from"))

        return {
            "schema": SCHEMA,
            "font": self.font,
            "reference": self.reference,
            "tolerances": self.tolerances,
            "exact": self.exact,
            "locations": self.locations,
            "coverage": {
                name: {
                    "compared": s.compared,
                    "unit": s.unit,
                    **({"note": s.note} if s.note else {}),
                    **s.extra,
                }
                for name, s in self.coverage.items()
            },
            "summary": {
                "differences": len(self.differences),
                "open": len(self.open_differences),
                "unexplained": len(self.unexplained),
                "by_check": by_check,
                "removed": self.removed,
            },
            "accepted": [
                {"ids": list(r.ids), "detail": r.detail, "kind": r.kind,
                 "cause": r.cause, "expected_hits": r.hits,
                 "hits": len(r.matched), "problems": r.problems()}
                for r in self.rules
            ],
            "rule_problems": self.rule_problems,
            "timings_s": {k: round(v, 3) for k, v in self.timings.items()},
            "differences": [d.to_json() for d in self.differences],
        }

    def write_json(self, path: Path) -> None:
        """Write the JSON report, creating parent directories. It is
        streamed: a report of many records runs to a gigabyte."""

        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8") as out:
            json.dump(self.to_json(), out, ensure_ascii=False, indent=1)
            out.write("\n")

    def summary_text(self, examples: int = 5) -> str:
        """Return the short human summary printed to the terminal."""

        lines = [
            f"font:      {self.font['path']}",
            f"reference: {self.reference['path']}",
            f"mode:      {describe_tolerances(self.tolerances)}",
            f"locations: {len(self.locations)} "
            f"({', '.join(loc['id'] for loc in self.locations)})",
            "",
            "coverage:",
        ]
        for name, s in self.coverage.items():
            lines.append(f"  {name:<10} {s.compared:>8} {s.unit}")
        lines += self._reach_lines(examples)

        lines += ["", "differences:"]
        checks = sorted({d.check for d in self.differences})
        if not checks:
            lines.append("  none")
        for check in checks:
            group = [d for d in self.differences if d.check == check]
            open_ = [d for d in group if not d.accepted]
            follow = sum(bool(d.detail.get("follows_from")) for d in group)
            known = sum(bool(d.detail.get("cause")) for d in group)
            lines.append(
                f"  {check:<10} {len(group):>6} total, {len(open_)} open"
                + (f", {follow} follow from removals" if follow else "")
                + (f", {known} with a known cause" if known else "")
            )
            # What nothing explains first: that needs the eyes.
            open_.sort(key=lambda d: (bool(d.detail.get("follows_from")),
                                      bool(d.detail.get("cause"))))
            for d in (open_ or group)[:examples]:
                mark = " " if d.accepted else "!"
                lines.append(f"    {mark} {d.message}")
            if len(open_ or group) > examples:
                lines.append(f"      ... {len(open_ or group) - examples} more")

        removed = self.removed
        if removed.get("glyphs") or removed.get("codepoints") or \
                removed.get("features"):
            lines += [
                "",
                "removed (in the reference only):",
                f"  glyphs      {removed['glyphs']:>6}, "
                f"{removed['glyphs_lost']} of them reached by what stays",
                f"  code points {removed['codepoints']:>6}, "
                f"{removed['private_use_codepoints']} of them private use"
                + (f", {removed['trimmed_codepoints']} trimmed"
                   if removed.get("trimmed_codepoints") else ""),
                f"  features    {len(removed['features']):>6}"
                + (f": {' '.join(removed['features'])}"
                   if removed["features"] else ""),
            ]
            for tag, lists in removed.get("alternates", {}).items():
                lines.append(
                    f"  {tag} lists walked otherwise: "
                    f"{len(lists['chained'])} chained, "
                    f"{len(lists['past_end'])} past the end")

        if self.rules:
            lines += ["", "accepted, by rule (hits/expected):"]
            for r in self.rules:
                first = r.ids[0] + (f" +{len(r.ids) - 1}" if len(r.ids) > 1
                                    else "")
                lines.append(f"  {len(r.matched):>4}/{r.hits:<4} "
                             f"{r.kind:<13} {first}  {r.cause}")
        for problem in self.rule_problems:
            lines.append(f"  ! {problem}")

        total = len(self.differences)
        lines += [
            "",
            f"{total} differences, {len(self.open_differences)} open, "
            f"{total - len(self.open_differences)} accepted",
        ]
        if self.timings:
            lines.append(
                "time: "
                + ", ".join(f"{k} {v:.2f}s" for k, v in self.timings.items())
            )
        return "\n".join(lines)


def is_private_use(cp: int) -> bool:
    """True for a code point of a private-use area."""

    return unicodedata.category(chr(cp)) == "Co"


def is_removal(check: str, detail: dict[str, Any]) -> bool:
    """True for a removal, or what follows from one: explained.

    A glyph that something kept reached (``lost``), or a character
    outside the private-use areas that no trim declares, is a loss a
    reader sees: never explained so.
    """

    if detail.get("follows_from"):
        return True
    if detail.get("side") != "reference":
        return False
    if detail.get("trimmed") and not detail.get("lost"):
        return True  # cut on purpose: `swinter diff --trimmed`
    if check == "glyphset":
        return detail.get("lost") is False
    return check == "cmap" and is_private_use(
        ord(detail.get("char") or "\0"))


def is_explained(check: str, detail: dict[str, Any]) -> bool:
    """True for a removal, what follows from one, or a record a cause
    names (`Report.unexplained`)."""

    return bool(detail.get("cause")) or is_removal(check, detail)
