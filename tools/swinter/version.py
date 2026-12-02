"""The version a build writes into the fonts: `version.txt` + git commit.

What exists only at build time, so no source can hold it.

`version.txt` still holds Inter's 4.2: Swinter has no numbers of its
own yet (SW-56). Change it together with `versionMajor` and
`versionMinor` of all 12 masters: `tests/test_sources.py` fails when
they differ.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from fontTools.ttLib import TTFont


def read_version(root: Path) -> tuple[int, int]:
    """Return ``(major, minor)`` from `version.txt`, e.g. ``4.2``."""

    text = (root / "version.txt").read_text(encoding="utf-8").strip()
    major, minor = text.split(".")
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
    """Format a version the OpenType way: ``(4, 2)`` -> ``4.002``."""

    return f"{version[0]}.{version[1]:03d}"


def stamp_version(font: TTFont, version: tuple[int, int],
                  commit: str) -> None:
    """Write the version and commit into `head` and name ids 3 and 5.

    A patch of the compiled font, the one the build keeps: the commit
    exists only at build time, so no source can hold it. The formats
    are Inter's: ``Version 4.002;git-1a2b3c4`` and
    ``4.002;git-1a2b3c4;RSMS;InterVariable-Regular``.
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
