"""Run `fontspector` on fonts and turn its report into findings.

A finding is one thing one check found in one font: one glyph, one
code point, or the whole check when it names no subject. Its id is

    <check id>:<code>[:<subject>]

e.g. ``case_mapping:missing-case-counterparts:uni01C6``. The subject
is, in this order: each glyph of the subresult's structured metadata
(``GlyphProblem``); else each item of the bulleted list in its message
(``* uni0488 (...)``: the first word); else nothing. So accept rules
name glyphs, and a new glyph in a known check is a new finding.

Family checks report on a group of fonts, not on one; their findings
belong to ``family:<typographic family name>``. `fontspector` groups
fonts into families by folder, so each family runs on its own.
"""

from __future__ import annotations

import json
import re
import subprocess
from collections.abc import Iterable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fontTools.ttLib import TTFont

PROFILE = "universal"
"""`fontspector`'s default profile: the OpenType spec plus checks that
hold for any font. ``googlefonts`` adds that catalogue's own rules
(licence URLs, vendor id, naming), which do not apply to Swinter."""

SEVERITIES = ("FATAL", "ERROR", "FAIL", "WARN")
"""Results that are findings. ERROR is a check that crashed; INFO,
SKIP and PASS are not findings."""

CONFIGURATION: dict[str, dict[str, Any]] = {
    # Without a configuration the check fails with `invalid-config`.
    # The values are those of upstream's `microsoft` and `monotype`
    # profiles: names that must differ between the fonts of a family.
    "opentype/family/unique_names": {
        "unique_name_ids": [3, 4, 6, 25],
        "unique_name_id_pairs": [[1, 2], [16, 17], [21, 22]],
    },
}
"""Per-check settings, passed with ``--configuration``."""

FAMILY_PREFIX = "family:"

_BULLET = re.compile(r"^\s*\* (\S+)", re.MULTILINE)


@dataclass
class Finding:
    """One finding of one check in one font.

    Attributes:
        font: The font's file stem, or ``family:<name>`` for a family
            check.
        id: ``<check>:<code>[:<subject>]``; accept rules match it.
        severity: ``FAIL``, ``WARN``, ``ERROR`` or ``FATAL``.
        message: The subresult's message, for humans.
        detail: Values a rule may pin: ``severity``.
        accepted: Set by the accept rule that matched it.
    """

    font: str
    id: str
    severity: str
    message: str
    detail: dict[str, Any] = field(default_factory=dict)
    accepted: dict[str, str] | None = None

    def to_json(self) -> dict[str, Any]:
        """Return the finding as plain JSON data."""

        out: dict[str, Any] = {
            "font": self.font, "id": self.id, "severity": self.severity,
            "message": self.message,
        }
        if self.accepted:
            out["accepted"] = self.accepted
        return out


# ---------------------------------------------------------------------------
# Families


def family_name(path: Path) -> str:
    """Return the typographic family of a font file (name 16, else 1)."""

    with TTFont(path, lazy=True) as font:
        names = font["name"]
        record = names.getName(16, 3, 1, 0x409) \
            or names.getName(1, 3, 1, 0x409)
        if record is None:
            raise ValueError(f"{path}: no family name")
        return record.toUnicode()


def group_families(fonts: Iterable[Path]) -> dict[str, list[Path]]:
    """Group fonts by typographic family, sorted by name."""

    out: dict[str, list[Path]] = {}
    for path in sorted(fonts):
        out.setdefault(family_name(path), []).append(path)
    return dict(sorted(out.items()))


# ---------------------------------------------------------------------------
# Running


def run_family(exe: Path, fonts: list[Path], out: Path) -> dict[str, Any]:
    """Run `fontspector` on the fonts of one family; return its report.

    Args:
        exe: The `fontspector` executable.
        fonts: The fonts, all of one family.
        out: Where to write its JSON report; the configuration goes
            beside it.

    Raises:
        RuntimeError: It crashed or wrote no report.
    """

    out.parent.mkdir(parents=True, exist_ok=True)
    config = out.with_suffix(".config.json")
    config.write_text(json.dumps(CONFIGURATION, indent=1) + "\n",
                      encoding="utf-8")
    out.unlink(missing_ok=True)
    command = [
        str(exe), "--profile", PROFILE, "--configuration", str(config),
        "--skip-network", "--full-lists", "--quiet", "--json", str(out),
        *map(str, fonts),
    ]
    # Exit code 1 means a FAIL somewhere: that is for the baseline to
    # judge. Anything higher is a crash.
    done = subprocess.run(command, capture_output=True, text=True,
                          encoding="utf-8", errors="replace")
    if done.returncode > 1 or not out.is_file():
        raise RuntimeError(
            f"fontspector exited with {done.returncode} on "
            f"{', '.join(p.name for p in fonts)}:\n{done.stderr.strip()}"
        )
    return json.loads(out.read_text(encoding="utf-8"))


def lint_families(exe: Path, families: dict[str, list[Path]],
                  out_dir: Path) -> list[Finding]:
    """Run every family in parallel; return all findings, sorted.

    Each family's raw report lands in ``out_dir/<family>.json``.
    """

    def one(item: tuple[str, list[Path]]) -> list[Finding]:
        name, fonts = item
        out = out_dir / f"{name.replace(' ', '')}.json"
        return parse_report(run_family(exe, fonts, out), name, fonts)

    with ThreadPoolExecutor(max_workers=len(families) or 1) as pool:
        found = [f for part in pool.map(one, families.items())
                 for f in part]
    return sorted(found, key=lambda f: (f.font, f.id))


# ---------------------------------------------------------------------------
# Parsing


def parse_report(report: dict[str, Any], family: str,
                 fonts: list[Path]) -> list[Finding]:
    """Turn one `fontspector` JSON report into findings.

    Args:
        report: The parsed ``--json`` output.
        family: The family's name, for family checks.
        fonts: The font paths given to `fontspector`; messages that
            name them get their file stems instead, so ids do not
            depend on where the build is.
    """

    by_path = {str(p): p.stem for p in fonts}
    out = []
    for source, sections in report.get("results", {}).items():
        font = by_path.get(source, FAMILY_PREFIX + family)
        for checks in sections.values():
            for check in checks:
                for sub in check.get("subresults", []):
                    if sub.get("severity") in SEVERITIES:
                        out += findings_of(font, check["check_id"], sub,
                                           by_path)
    return out


def findings_of(font: str, check: str, sub: dict[str, Any],
                paths: dict[str, str]) -> list[Finding]:
    """Split one subresult into one finding per subject."""

    message = sub.get("message") or ""
    # Longest first: no path is then cut short by a shorter one.
    for path in sorted(paths, key=len, reverse=True):
        message = message.replace(path, paths[path])
    base = f"{check}:{sub.get('code') or sub['severity'].lower()}"
    subjects = subjects_of(sub.get("metadata") or [], message)
    ids = [f"{base}:{s}" for s in subjects] or [base]
    return [Finding(font, i, sub["severity"], message,
                    {"severity": sub["severity"]}) for i in ids]


def subjects_of(metadata: list[dict[str, Any]], message: str) -> list[str]:
    """Return the subjects of a subresult, each once, in order.

    Glyphs of ``GlyphProblem`` metadata; else the first word of each
    bullet of the message, without a trailing colon or quotes; else
    none.
    """

    glyphs = [m["GlyphProblem"]["glyph_name"] for m in metadata
              if "glyph_name" in m.get("GlyphProblem", {})]
    items = glyphs or [w.rstrip(":").strip("'\"")
                       for w in _BULLET.findall(message)]
    return list(dict.fromkeys(items))
