"""``swinter lint``: `fontspector` on the built fonts, against a baseline.

Runs `fontspector` (profile ``universal``) on every built font: the
variable fonts and, when built, the static ones, each family on its
own. Every FAIL and WARN is a finding (and ERROR, FATAL); see
`swinter.lint.findings` for their ids. The pinned `fontspector` is
downloaded on first use and cached (`swinter.lint.fontspector`).

The baseline, `accepted-lint.toml`, holds accept rules as `swinter
diff --accept` does: exact ids, per font, a kind, a cause, an exact
count. A finding no rule accepts fails the run; so does a rule that
accepted more or fewer than its count, so a fixed finding fails until
its id leaves the baseline: the baseline only goes down.

Kinds: ``defect`` (a real defect of the fonts; the cause names its
issue), ``inherited`` (Inter's, on purpose), ``naming`` (a choice of
names still open, D-35), ``check`` (the check is wrong or does not
apply).

Exit code: 0 when every finding is accepted and every rule exact, 1
otherwise, 2 when it cannot run (no fonts, no `fontspector`, a bad
baseline).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from collections import Counter
from pathlib import Path

from swinter.accept import (
    AcceptRule,
    apply_rules,
    load_accept_rules,
    rule_problems,
)
from swinter.paths import build_dir, fonts_dir, repo_root

from .findings import (
    FAMILY_PREFIX,
    PROFILE,
    Finding,
    group_families,
    lint_families,
)
from .fontspector import VERSION, FontspectorError, ensure_fontspector

SCHEMA = "swinter-lint/1"

KINDS = ("defect", "inherited", "naming", "check")
"""What a baseline rule may say a finding is."""

BASELINE = "accepted-lint.toml"


def add_parser(subparsers) -> None:
    """Register ``swinter lint``."""

    p = subparsers.add_parser(
        "lint",
        help="run fontspector on the built fonts against the baseline",
        description=__doc__.split("\n\n", 1)[1],
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "fonts", nargs="*", type=Path, metavar="FONT",
        help="fonts or folders to lint (default: build/fonts/var and, "
        "if built, build/fonts/static)",
    )
    p.add_argument(
        "--baseline", type=Path, metavar="TOML",
        help=f"accepted findings (default: {BASELINE} in the repo)",
    )
    p.add_argument(
        "--json", type=Path, metavar="DIR",
        help="where the reports go (default: build/lint)",
    )
    p.add_argument(
        "--fontspector", type=Path, metavar="PATH",
        help=f"use this executable, not the pinned {VERSION} (no "
        "release binary for this machine, or offline)",
    )
    p.add_argument("--examples", type=int, default=10, metavar="N",
                   help="open findings shown per check and font "
                   "(default 10)")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Lint, compare with the baseline, print; return the exit code."""

    root = repo_root()
    baseline = args.baseline or root / BASELINE
    out_dir = args.json or build_dir(root) / "lint"
    try:
        fonts = find_fonts(args.fonts, fonts_dir(root))
        load_accept_rules(baseline, kinds=KINDS)
        exe = args.fontspector or ensure_fontspector()
        families = group_families(fonts)
    except (FileNotFoundError, ValueError, FontspectorError) as e:
        print(e, file=sys.stderr)
        return 2

    start = time.perf_counter()
    try:
        findings = lint_families(exe, families, out_dir)
    except (OSError, RuntimeError) as e:
        print(e, file=sys.stderr)
        return 2
    seconds = time.perf_counter() - start

    subjects = [p.stem for p in fonts] + [FAMILY_PREFIX + f
                                          for f in families]
    problems = judge(findings, subjects, baseline)
    write_report(out_dir / "report.json", findings, problems, fonts,
                 args.fontspector)

    pinned = "" if args.fontspector else f" {VERSION}"
    print(f"fontspector{pinned}, profile {PROFILE}: {len(fonts)} fonts "
          f"in {len(families)} families, {seconds:.1f}s")
    print(summary(findings, problems, baseline, args.examples))
    print(f"json: {out_dir}/")
    open_ = [f for f in findings if not f.accepted]
    return 0 if not open_ and not problems else 1


# ---------------------------------------------------------------------------
# Steps


def find_fonts(given: list[Path], fonts_dir: Path) -> list[Path]:
    """Return the TTFs to lint: the given files and folders' TTFs, or
    the built variable and static fonts.

    Raises:
        FileNotFoundError: Nothing to lint.
    """

    if not given:
        var, static = fonts_dir / "var", fonts_dir / "static"
        if not list(var.glob("*.ttf")):
            raise FileNotFoundError(
                f"no fonts in {var}: run `swinter build --static` first")
        given = [var]
        if list(static.glob("*.ttf")):
            given.append(static)
        else:
            print(f"no static fonts in {static}: linting the variable "
                  "ones only (`swinter build --static` for all)",
                  file=sys.stderr)

    out = []
    for path in given:
        if path.is_dir():
            out += sorted(path.glob("*.ttf"))
        elif path.is_file():
            out.append(path)
        else:
            raise FileNotFoundError(f"not a font or folder: {path}")
    if not out:
        raise FileNotFoundError("no TTF to lint")
    return [p.resolve() for p in out]


def judge(findings: list[Finding], subjects: list[str],
          baseline: Path) -> list[str]:
    """Apply the baseline per font; return the rule problems.

    Every linted font and family gets its own rules, so a rule expected
    to hit in a font that has no findings at all still fails there. A
    problem shared by several fonts is one line that names them.
    """

    by_font: dict[str, list[Finding]] = {s: [] for s in subjects}
    for f in findings:
        by_font.setdefault(f.font, []).append(f)

    fonts_of: dict[str, list[str]] = {}
    for font, items in by_font.items():
        rules: list[AcceptRule] = load_accept_rules(baseline, font, KINDS)
        apply_rules(items, rules)
        for problem in rule_problems(rules):
            fonts_of.setdefault(problem, []).append(font)

    return [f"{problem} [{_fonts(fonts)}]"
            for problem, fonts in fonts_of.items()]


def _fonts(fonts: list[str], shown: int = 3) -> str:
    """``a, b`` or ``a, b, c and 5 more``."""

    more = len(fonts) - shown
    return ", ".join(fonts[:shown]) + (f" and {more} more" if more > 0
                                       else "")


def summary(findings: list[Finding], problems: list[str], baseline: Path,
            examples: int) -> str:
    """Return what the terminal shows: counts, then what fails."""

    open_ = [f for f in findings if not f.accepted]
    kinds = Counter(f.accepted["kind"] for f in findings if f.accepted)
    lines = [
        f"{len(findings)} findings, {len(open_)} open, "
        f"{len(findings) - len(open_)} accepted ("
        + ", ".join(f"{n} {k}" for k, n in sorted(kinds.items()))
        + f"); {len(problems)} rule problems",
    ]

    if open_:
        lines += ["", f"open: not in {baseline.name}"]
        for check, ids, fonts, first in _open_groups(open_):
            lines.append(f"  {first.severity}  {check}  ({len(ids)}) "
                         f"[{_fonts(fonts)}]")
            lines += [f"    ! {i}" for i in ids[:examples]]
            if len(ids) > examples:
                lines.append(f"      ... {len(ids) - examples} more")
            message = first.message.strip().splitlines()
            if message:
                lines.append(f"      {message[0][:72]}")

    if problems:
        lines += ["", f"rule problems in {baseline.name}:"]
        lines += [f"  ! {p}" for p in problems]
    return "\n".join(lines)


def _open_groups(open_: list[Finding]
                 ) -> list[tuple[str, list[str], list[str], Finding]]:
    """Group open findings: one entry per check and set of ids, with
    every font that has exactly those, and one finding as a sample."""

    per_font: dict[tuple[str, str], list[Finding]] = {}
    for f in open_:
        check = ":".join(f.id.split(":")[:2])
        per_font.setdefault((check, f.font), []).append(f)

    groups: dict[tuple[str, tuple[str, ...]], list[str]] = {}
    samples: dict[tuple[str, tuple[str, ...]], Finding] = {}
    for (check, font), items in per_font.items():
        key = (check, tuple(f.id for f in items))
        groups.setdefault(key, []).append(font)
        samples.setdefault(key, items[0])
    return [(check, list(ids), fonts, samples[check, ids])
            for (check, ids), fonts in groups.items()]


def write_report(path: Path, findings: list[Finding],
                 problems: list[str], fonts: list[Path],
                 custom: Path | None) -> None:
    """Write every finding and problem as JSON."""

    path.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "schema": SCHEMA,
        "fontspector": str(custom) if custom else VERSION,
        "profile": PROFILE,
        "fonts": [p.name for p in fonts],
        "summary": {
            "findings": len(findings),
            "open": sum(1 for f in findings if not f.accepted),
            "rule_problems": len(problems),
        },
        "rule_problems": problems,
        "findings": [f.to_json() for f in findings],
    }
    path.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n",
                    encoding="utf-8")
