"""Accept rules: known findings, named one by one, counted exactly.

`swinter diff` (differences from a reference) and `swinter lint`
(`fontspector` findings) share them. A TOML file holds ``[[accept]]``
tables:

    [[accept]]
    font = ["Swinter-Bold"]                # optional: file stems
    ids = ["kerning:AV", "kerning:To"]     # exact ids, never patterns
    hits = 2                               # per font, exactly
    kind = "compiler"                      # class of the cause
    cause = "why it is known and accepted, one line"
    detail = { font = 0 }                  # optional: pinned values

A rule that accepts more or fewer items than ``hits``, or lists an id
that did not occur, fails the run. So a new item of a known kind is
never accepted silently, and a fixed one makes its rule stale until
the rule goes: the list only goes down.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol


class Acceptable(Protocol):
    """What a rule matches: a difference, a lint finding.

    Attributes:
        id: Stable key; rules name it exactly.
        detail: Values a rule may pin.
        accepted: ``{"kind", "cause"}`` of the rule that accepted it,
            set by `apply_rules`; None while open.
    """

    id: str
    detail: dict[str, Any]
    accepted: dict[str, str] | None


@dataclass
class AcceptRule:
    """A known item: the listed ids are accepted, no others.

    Attributes:
        ids: Exact item ids.
        hits: How many items the rule must accept, in each font.
        kind: Class of the cause, e.g. ``compiler``.
        cause: Why it is accepted, one line.
        detail: Optional values the item's ``detail`` must have, e.g.
            ``{font = 0, reference = 1517}``.
        fonts: File stems of the fonts the rule is for, e.g.
            ``("SwinterVariable-Italic",)``; empty, the rule is for all.
            In TOML, ``font``: one stem or a list of them.
        index: Position of the rule in its file, from 1; 0 if made in
            code.
        matched: Ids the rule accepted in this run.
    """

    ids: tuple[str, ...]
    hits: int
    kind: str
    cause: str
    detail: dict[str, Any] = field(default_factory=dict)
    fonts: tuple[str, ...] = ()
    index: int = 0
    matched: list[str] = field(default_factory=list)

    def matches(self, item: Acceptable) -> bool:
        """True if ``item`` is one this rule accepts."""

        return item.id in self.ids and all(
            item.detail.get(k) == v for k, v in self.detail.items()
        )

    def problems(self) -> list[str]:
        """What is wrong with this rule after a run; empty if nothing."""

        out = []
        if len(self.matched) != self.hits:
            out.append(f"accepted {len(self.matched)}, expected {self.hits}")
        missing = [i for i in self.ids if i not in self.matched]
        if missing:
            out.append("not found: " + ", ".join(missing))
        return out

    @property
    def label(self) -> str:
        """``rule N (first id...)``, to point at the rule in its file."""

        more = "..." if len(self.ids) > 1 else ""
        return f"rule {self.index} ({self.ids[0]}{more})"


RULE_KEYS = {"ids", "hits", "kind", "cause", "detail", "font"}


def load_accept_rules(path: Path, font: str | None = None,
                      kinds: Iterable[str] | None = None
                      ) -> list[AcceptRule]:
    """Read accept rules from a TOML file with ``[[accept]]`` tables.

    Args:
        path: The TOML file.
        font: File stem of the font under test. Rules for other fonts
            are left out; rules without ``font`` are always kept. None
            keeps every rule (to validate the file).
        kinds: The kinds a rule may have; None allows any.

    Raises:
        ValueError: A rule misses a key, has an unknown one or an
            unknown kind, or lists no ids.
    """

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    allowed = set(kinds) if kinds is not None else None
    rules = []
    for i, r in enumerate(data.get("accept", []), 1):
        where = f"{path}: rule {i}"
        if set(r) - RULE_KEYS or not {"ids", "hits", "kind",
                                      "cause"} <= set(r):
            raise ValueError(f"{where}: keys must be {sorted(RULE_KEYS)} "
                             f"(detail, font optional), got {sorted(r)}")
        if not r["ids"] or not all(isinstance(x, str) for x in r["ids"]):
            raise ValueError(f"{where}: ids must be a non-empty list")
        if allowed is not None and r["kind"] not in allowed:
            raise ValueError(f"{where}: kind must be one of "
                             f"{sorted(allowed)}, got {r['kind']!r}")
        fonts = r.get("font", [])
        fonts = (fonts,) if isinstance(fonts, str) else tuple(fonts)
        if not all(isinstance(x, str) for x in fonts):
            raise ValueError(f"{where}: font must be a stem or a list")
        if font is not None and fonts and font not in fonts:
            continue
        rules.append(AcceptRule(
            ids=tuple(r["ids"]), hits=r["hits"], kind=r["kind"],
            cause=r["cause"], detail=r.get("detail", {}), fonts=fonts,
            index=i,
        ))
    return rules


def apply_rules(items: Iterable[Acceptable],
                rules: list[AcceptRule]) -> None:
    """Mark each item the first matching rule accepts as accepted."""

    for item in items:
        for rule in rules:
            if rule.matches(item):
                item.accepted = {"kind": rule.kind, "cause": rule.cause}
                rule.matched.append(item.id)
                break


def rule_problems(rules: Iterable[AcceptRule]) -> list[str]:
    """One line per problem of a rule after `apply_rules`."""

    return [f"{rule.label}: {problem}"
            for rule in rules for problem in rule.problems()]
