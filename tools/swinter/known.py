"""Known causes: open differences whose cause the tools can name.

`swinter diff` writes a cause into a record that no removal explains
but whose mechanism it can derive (``detail.cause``, keyed by mechanism,
e.g. ``alternates_order``). Which issue tracks it and how to say it to
the maintainer is the project's, not the tool's: `known-causes.toml`
holds one table per mechanism,

    [alternates_order]
    issue = "SW-190"                 # the issue that tracks it
    title = "Alternates by number"   # the proof page's group title
    text = "what happened and what comes next, in plain words"

A known cause is no acceptance: the record stays open, and the page
says why next to it. The file goes down as the issues get fixed.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path

FILE = "known-causes.toml"
"""The known causes, at the repository root."""


@dataclass(frozen=True)
class KnownCause:
    """How the project names one mechanism.

    Attributes:
        issue: The issue that tracks it, e.g. ``SW-190``.
        title: The title of its group on the proof page.
        text: What happened, for the maintainer, in a paragraph.
    """

    issue: str
    title: str
    text: str


def load_known_causes(path: Path) -> dict[str, KnownCause]:
    """Read a known-causes file: mechanism to `KnownCause`.

    Raises:
        ValueError: A table lacks a field, has another, or one is not a
            non-empty string.
    """

    data = tomllib.loads(path.read_text(encoding="utf-8"))
    fields = set(KnownCause.__dataclass_fields__)
    out: dict[str, KnownCause] = {}
    for mechanism, table in data.items():
        if not isinstance(table, dict) or set(table) != fields or not all(
                isinstance(v, str) and v.strip() for v in table.values()):
            raise ValueError(f"{path}: [{mechanism}] needs exactly "
                             f"{', '.join(sorted(fields))}, as text")
        out[mechanism] = KnownCause(**table)
    return out
