"""The version a build writes into the fonts: `version.txt` + git commit.

`version.txt` holds the one number, ``0.1``: a release is ``MAJOR.N``,
tagged ``vMAJOR.N`` (D-31). Every master's `versionMajor` and
`versionMinor` repeat it (`tests/test_sources.py` fails when they
differ). Inside the fonts it is written the UFO way, the minor as
three digits: ``0.1`` is ``0.001``, ``0.10`` is ``0.010``, ``1.0`` is
``1.000``, so the numbers stay ordered. The git commit exists only at
build time, so no source can hold it.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from fontTools.ttLib import TTFont


def read_version(root: Path) -> tuple[int, int]:
    """Return ``(major, minor)`` from `version.txt`: ``0.1`` -> ``(0, 1)``.

    Raises:
        ValueError: Not ``MAJOR.MINOR`` in digits, or a minor over 999,
            which three digits cannot keep in order.
    """

    text = (root / "version.txt").read_text(encoding="utf-8").strip()
    major, dot, minor = text.partition(".")
    if not (dot and major.isdigit() and minor.isdigit()
            and int(minor) <= 999):
        raise ValueError(f"version.txt: {text!r} is not MAJOR.MINOR, "
                         "minor 0-999")
    return int(major), int(minor)


def git_commit(root: Path) -> str:
    """Return the short commit hash, or ``src`` outside a git checkout.

    A tree with uncommitted or untracked files gets ``-dirty``, e.g.
    ``1a2b3c4-dirty``: the font was not built from that commit alone.
    """

    def git(*args: str) -> str:
        proc = subprocess.run(["git", "-C", str(root), *args],
                              capture_output=True, text=True, check=True)
        return proc.stdout.strip()

    try:
        commit = git("rev-parse", "--short", "HEAD")
        dirty = git("status", "--porcelain") != ""
    except (OSError, subprocess.CalledProcessError):
        return "src"
    if not commit:
        return "src"
    return f"{commit}-dirty" if dirty else commit


def version_string(version: tuple[int, int]) -> str:
    """Format a version the OpenType way: ``(0, 1)`` -> ``0.001``."""

    return f"{version[0]}.{version[1]:03d}"


def stamp_version(font: TTFont, version: tuple[int, int],
                  commit: str) -> None:
    """Write the version and commit into `head` and name ids 3 and 5.

    A patch of the compiled font, the one the build keeps: the commit
    exists only at build time, so no source can hold it. The formats
    are Inter's: ``Version 0.001;git-1a2b3c4`` and
    ``0.001;git-1a2b3c4;NONE;SwinterVariable-Regular``.
    """

    ver = version_string(version)
    tag = f"git-{commit}" if commit != "src" else commit
    name = font["name"]

    family = (name.getDebugName(16) or name.getDebugName(1) or "")
    style = (name.getDebugName(17) or name.getDebugName(2) or "")
    vendor = font["OS/2"].achVendID.strip()
    unique = (f"{ver};{tag};{vendor};{family.replace(' ', '')}-"
              f"{style.replace(' ', '')}")

    font["head"].fontRevision = float(ver)
    name.removeNames(nameID=3)
    name.removeNames(nameID=5)
    name.setName(unique, 3, 3, 1, 0x409)
    name.setName(f"Version {ver};{tag}", 5, 3, 1, 0x409)
