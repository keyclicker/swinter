"""Differences, the report that collects them, and its two renderings.

The JSON file is the contract with other tools (the preview page reads
it), so every record carries what it needs to stand alone: code points,
glyph names in both fonts, feature tags, locations and magnitudes.
"""

from __future__ import annotations

import fnmatch
import json
import tomllib
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SCHEMA = "swinter-diff/1"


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
# Accept rules


@dataclass
class AcceptRule:
    """A known difference: ids matching ``match`` are accepted.

    Attributes:
        match: Glob over difference ids (``fnmatch`` syntax).
        kind: Class of the difference, e.g. ``compiler``.
        cause: Why it differs, one line.
        detail: Optional values the difference's ``detail`` must have,
            e.g. ``{kind = "trailing"}``.
        hits: How many differences the rule accepted.
    """

    match: str
    kind: str
    cause: str
    detail: dict[str, Any] = field(default_factory=dict)
    hits: int = 0

    def matches(self, diff: Difference) -> bool:
        """True if ``diff`` is one this rule accepts."""

        return fnmatch.fnmatchcase(diff.id, self.match) and all(
            diff.detail.get(k) == v for k, v in self.detail.items()
        )


def load_accept_rules(path: Path) -> list[AcceptRule]:
    """Read accept rules from a TOML file with ``[[accept]]`` tables."""

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return [
        AcceptRule(match=r["match"], kind=r["kind"], cause=r["cause"],
                   detail=r.get("detail", {}))
        for r in data.get("accept", [])
    ]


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
        for diff in self.differences:
            for rule in rules:
                if rule.matches(diff):
                    diff.accepted = {"kind": rule.kind, "cause": rule.cause}
                    rule.hits += 1
                    break

    @property
    def open_differences(self) -> list[Difference]:
        """Differences no accept rule explains."""

        return [d for d in self.differences if not d.accepted]

    # -- Rendering -----------------------------------------------------------

    def to_json(self) -> dict[str, Any]:
        """Return the whole report as plain JSON data."""

        by_check: dict[str, dict[str, int]] = {}
        for d in self.differences:
            entry = by_check.setdefault(d.check, {"total": 0, "open": 0})
            entry["total"] += 1
            entry["open"] += 0 if d.accepted else 1

        return {
            "schema": SCHEMA,
            "font": self.font,
            "reference": self.reference,
            "tolerances": self.tolerances,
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
                "by_check": by_check,
            },
            "accepted": [
                {"match": r.match, "detail": r.detail, "kind": r.kind,
                 "cause": r.cause, "hits": r.hits}
                for r in self.rules
            ],
            "timings_s": {k: round(v, 3) for k, v in self.timings.items()},
            "differences": [d.to_json() for d in self.differences],
        }

    def write_json(self, path: Path) -> None:
        """Write the JSON report, creating parent directories."""

        path.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(self.to_json(), ensure_ascii=False, indent=1)
        path.write_text(text + "\n", encoding="utf-8")

    def summary_text(self, examples: int = 5) -> str:
        """Return the short human summary printed to the terminal."""

        lines = [
            f"font:      {self.font['path']}",
            f"reference: {self.reference['path']}",
            f"locations: {len(self.locations)} "
            f"({', '.join(loc['id'] for loc in self.locations)})",
            "",
            "coverage:",
        ]
        for name, s in self.coverage.items():
            lines.append(f"  {name:<10} {s.compared:>8} {s.unit}")

        lines += ["", "differences:"]
        checks = sorted({d.check for d in self.differences})
        if not checks:
            lines.append("  none")
        for check in checks:
            group = [d for d in self.differences if d.check == check]
            open_ = [d for d in group if not d.accepted]
            lines.append(
                f"  {check:<10} {len(group):>6} total, {len(open_)} open"
            )
            for d in (open_ or group)[:examples]:
                mark = " " if d.accepted else "!"
                lines.append(f"    {mark} {d.message}")
            if len(open_ or group) > examples:
                lines.append(f"      ... {len(open_ or group) - examples} more")

        if self.rules:
            lines += ["", "accepted, by rule:"]
            for r in self.rules:
                lines.append(f"  {r.hits:>5}  {r.kind:<13} {r.match}  "
                             f"{r.cause}")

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
