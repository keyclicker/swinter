"""The ``swinter`` command line: one entry point, one subcommand each.

A subcommand is a module with ``add_parser(subparsers)``; it registers
its arguments and sets ``func``, which takes the parsed arguments and
returns the exit code. To add one, write the module and list it in
`COMMANDS`.
"""

from __future__ import annotations

import argparse

from swinter import build, compare, diff, lab, lint, proof, render, shape

COMMANDS = (build, render, shape, diff, lint, proof, compare, lab)


def main(argv: list[str] | None = None) -> int:
    """Run ``swinter`` with ``argv`` and return its exit code."""

    parser = argparse.ArgumentParser(
        prog="swinter",
        description="Build and check the Swinter fonts.",
    )
    subparsers = parser.add_subparsers(dest="command", required=True,
                                       metavar="<command>")
    for command in COMMANDS:
        command.add_parser(subparsers)

    args = parser.parse_args(argv)
    return args.func(args)
