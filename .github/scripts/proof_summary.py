"""Write the CI proof job's verdict as Markdown for the job summary.

Reads the JSON reports of `swinter diff PR_FONT BASE_FONT`, appends a
table per font and the open differences to the summary file, and
prints a GitHub warning annotation when something is open. The job
reports; a person judges on the proof page. So open differences never
make this script fail; a report made with tolerances does, since it is
no list of visual changes (exit code 2).

Usage:
    proof_summary.py --summary FILE --base REF [--artifact URL]
                     [--skip REASON] [REPORT.json ...]
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from swinter.diff.report import not_a_list

EXAMPLES = 5
"""Open differences listed per check; the proof page has the rest."""


def main() -> int:
    """Append the verdict to the summary file; return the exit code."""

    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--summary", type=Path, required=True,
                   help="the job summary file ($GITHUB_STEP_SUMMARY)")
    p.add_argument("--base", required=True, help="the base branch")
    p.add_argument("--artifact", default="", help="proof artifact URL")
    p.add_argument("--skip", default="",
                   help="why there is no comparison; reports are ignored")
    p.add_argument("reports", type=Path, nargs="*")
    args = p.parse_args()

    lines = [f"## Proof against `{args.base}`", ""]
    code = 0

    if args.skip:
        lines += [f"No comparison: {args.skip}", ""]
        print(f"::notice title=Proof skipped::{args.skip}")
    else:
        reports = [json.loads(r.read_text(encoding="utf-8"))
                   for r in args.reports]
        problems = {Path(r["font"]["path"]).name: not_a_list(r)
                    for r in reports}
        problems = {k: v for k, v in problems.items() if v}
        if problems:
            lines += refused(problems)
            code = 2
        else:
            lines += verdict(reports, args.artifact)

    with args.summary.open("a", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    return code


def refused(problems: dict[str, str]) -> list[str]:
    """Return the Markdown lines for reports that are no list."""

    print(f"::error title=Proof::{len(problems)} reports are no list of "
          "visual changes; see the job summary")
    lines = ["**Refused**: these reports are no list of visual changes.",
             ""]
    lines += [f"- `{name}`: {why}" for name, why in problems.items()]
    return [*lines, ""]


def verdict(reports: list[dict], artifact: str) -> list[str]:
    """Return the Markdown lines for a comparison, print annotations."""

    open_total = sum(r["summary"]["open"] for r in reports)

    if open_total:
        lines = [f"**{open_total} open differences.** Intended ones are "
                 "the point of a design PR: judge them on the proof page."]
        print(f"::warning title=Proof::{open_total} open differences "
              "against the base branch; see the job summary")
    else:
        lines = ["**No open differences**: `swinter diff`, exact, finds "
                 "no change in what the fonts render or shape."]
    lines.append("")
    if artifact:
        lines += [f"Proof page and diff reports: [artifact]({artifact})", ""]

    # -- Counts per font --------------------------------------------------

    lines += ["| Font | Differences | Open | Accepted |",
              "| ---- | ----------: | ---: | -------: |"]
    for r in reports:
        total, open_ = r["summary"]["differences"], r["summary"]["open"]
        name = Path(r["font"]["path"]).name
        lines.append(f"| `{name}` | {total} | {open_} | {total - open_} |")
    lines.append("")

    # -- Open differences, by check --------------------------------------

    for r in reports:
        if not r["summary"]["open"] and not r["rule_problems"]:
            continue

        lines += [f"### `{Path(r['font']['path']).name}`", ""]
        for check, counts in sorted(r["summary"]["by_check"].items()):
            if not counts["open"]:
                continue
            lines.append(f"- **{check}**: {counts['open']} open")
            found = [d for d in r["differences"]
                     if d["check"] == check and not d.get("accepted")]
            for d in found[:EXAMPLES]:
                lines.append(f"  - `{d['message']}`")
            if len(found) > EXAMPLES:
                lines.append(f"  - ... {len(found) - EXAMPLES} more")
        for problem in r["rule_problems"]:
            lines.append(f"- accept rule: {problem}")
        lines.append("")

    return lines


if __name__ == "__main__":
    raise SystemExit(main())
