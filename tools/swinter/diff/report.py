"""Differences, the report that collects them, and its two renderings.

The JSON file is the contract with other tools (the preview page reads
it), so every record carries what it needs to stand alone: code points,
glyph names in both fonts, feature tags, locations and magnitudes.
"""

from __future__ import annotations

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
    """A known difference: the listed ids are accepted, no others.

    A rule names exact difference ids, never a pattern, and says how
    many differences it must accept. When the count is off, or a listed
    id did not occur, the rule fails and so does the diff: a new
    difference of a known kind is never accepted silently, and a fixed
    one makes its rule stale.

    Attributes:
        ids: Exact difference ids.
        hits: How many differences the rule must accept.
        kind: Class of the difference, e.g. ``compiler``.
        cause: Why it differs, one line.
        detail: Optional values the difference's ``detail`` must have,
            e.g. ``{font = 0, reference = 1517}``.
        fonts: File stems of the fonts the rule is for, e.g.
            ``("InterVariable-Italic",)``; empty, the rule is for all.
            In TOML, ``font``: one stem or a list of them.
        matched: Ids the rule accepted in this run.
    """

    ids: tuple[str, ...]
    hits: int
    kind: str
    cause: str
    detail: dict[str, Any] = field(default_factory=dict)
    fonts: tuple[str, ...] = ()
    matched: list[str] = field(default_factory=list)

    def matches(self, diff: Difference) -> bool:
        """True if ``diff`` is one this rule accepts."""

        return diff.id in self.ids and all(
            diff.detail.get(k) == v for k, v in self.detail.items()
        )

    def problems(self) -> list[str]:
        """What is wrong with this rule after a run; empty if nothing."""

        out = []
        if len(self.matched) != self.hits:
            out.append(f"accepted {len(self.matched)} differences, "
                       f"expected {self.hits}")
        missing = [i for i in self.ids if i not in self.matched]
        if missing:
            out.append("no such difference: " + ", ".join(missing))
        return out


RULE_KEYS = {"ids", "hits", "kind", "cause", "detail", "font"}


def load_accept_rules(path: Path, font: str | None = None
                      ) -> list[AcceptRule]:
    """Read accept rules from a TOML file with ``[[accept]]`` tables.

    Args:
        path: The TOML file.
        font: File stem of the font under test. Rules for other fonts
            are left out; rules without ``font`` are always kept.

    Raises:
        ValueError: A rule misses a key, has an unknown one, or lists no
            ids.
    """

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    rules = []
    for i, r in enumerate(data.get("accept", []), 1):
        where = f"{path}: rule {i}"
        if set(r) - RULE_KEYS or not {"ids", "hits", "kind",
                                      "cause"} <= set(r):
            raise ValueError(f"{where}: keys must be {sorted(RULE_KEYS)} "
                             f"(detail, font optional), got {sorted(r)}")
        if not r["ids"] or not all(isinstance(x, str) for x in r["ids"]):
            raise ValueError(f"{where}: ids must be a non-empty list")
        fonts = r.get("font", [])
        fonts = (fonts,) if isinstance(fonts, str) else tuple(fonts)
        if not all(isinstance(x, str) for x in fonts):
            raise ValueError(f"{where}: font must be a stem or a list")
        if fonts and font not in fonts:
            continue
        rules.append(AcceptRule(
            ids=tuple(r["ids"]), hits=r["hits"], kind=r["kind"],
            cause=r["cause"], detail=r.get("detail", {}), fonts=fonts,
        ))
    return rules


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
                    rule.matched.append(diff.id)
                    break

    @property
    def open_differences(self) -> list[Difference]:
        """Differences no accept rule explains."""

        return [d for d in self.differences if not d.accepted]

    @property
    def rule_problems(self) -> list[str]:
        """One line per accept rule that accepted more or fewer."""

        return [f"accept rule {i} ({rule.ids[0]}...): {problem}"
                for i, rule in enumerate(self.rules, 1)
                for problem in rule.problems()]

    @property
    def passed(self) -> bool:
        """True if every difference is accepted and every rule holds."""

        return not self.open_differences and not self.rule_problems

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
