"""``swinter build``: compile the variable fonts with `fontc`.

Steps per font: compile, stamp the version, compress to WOFF2. The
fonts build in parallel; `fontc` itself is multi-threaded too.

Everything the font says about itself lives in the sources. The build
adds only what exists at build time: the version from `version.txt`
and the git commit.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import sysconfig
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ttLib import TTFont
from fontTools.varLib.stat import buildVFStatTable

from swinter.paths import build_dir, repo_root

# ---------------------------------------------------------------------------
# What to build


@dataclass(frozen=True)
class Target:
    """One variable font: its source and its output file stem."""

    source: str
    name: str


TARGETS = (
    Target("src/Inter-Roman.glyphspackage", "InterVariable"),
    Target("src/Inter-Italic.glyphspackage", "InterVariable-Italic"),
)

FONTC_ARGS = (
    # Components with a scale, flip or rotation become outlines. Kept as
    # components, a flipped one keeps its reversed winding, and where it
    # overlaps another contour nonzero fill cancels the overlap: holes in
    # `đ`, `₫`, `Ҋ`. Inter's old build decomposed the same set.
    "--decompose-transformed-components",
)


# ---------------------------------------------------------------------------
# Command


def add_parser(subparsers) -> None:
    """Register ``swinter build``."""

    p = subparsers.add_parser(
        "build",
        help="compile the variable fonts",
        description="Compile the variable fonts into build/fonts/var.",
    )
    p.add_argument(
        "fonts", nargs="*", metavar="NAME",
        help="fonts to build, by output name (default: all): "
        + ", ".join(t.name for t in TARGETS),
    )
    p.add_argument("--no-woff2", action="store_true",
                   help="skip the WOFF2 files")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Build the requested fonts; return the exit code."""

    root = repo_root()
    unknown = set(args.fonts) - {t.name for t in TARGETS}
    if unknown:
        print(f"unknown font: {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2
    targets = [t for t in TARGETS if not args.fonts or t.name in args.fonts]
    version = read_version(root)
    commit = git_commit(root)

    start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        jobs = [
            pool.submit(build_one, root, t, version, commit,
                        woff2=not args.no_woff2)
            for t in targets
        ]
        results = [job.result() for job in jobs]

    for path, timings in results:
        steps = ", ".join(f"{k} {v:.2f}s" for k, v in timings.items())
        print(f"{path.relative_to(root)}  ({steps})")
    print(f"built {len(results)} fonts in {time.perf_counter() - start:.2f}s")
    return 0


# ---------------------------------------------------------------------------
# Steps


def build_one(root: Path, target: Target, version: tuple[int, int],
              commit: str, woff2: bool) -> tuple[Path, dict[str, float]]:
    """Compile, stamp and compress one font; return its path and times."""

    out_dir = build_dir(root) / "fonts" / "var"
    out_dir.mkdir(parents=True, exist_ok=True)
    ttf = out_dir / f"{target.name}.ttf"
    timings: dict[str, float] = {}

    t = time.perf_counter()
    compile_font(root / target.source, ttf,
                 build_dir(root) / "fontc" / target.name)
    timings["fontc"] = time.perf_counter() - t

    t = time.perf_counter()
    font = TTFont(ttf)
    stamp_version(font, version, commit)
    if target.source.endswith(".designspace"):
        build_stat(font, root / target.source)
    font.save(ttf)
    timings["stamp"] = time.perf_counter() - t

    if woff2:
        t = time.perf_counter()
        font.flavor = "woff2"
        font.save(ttf.with_suffix(".woff2"))
        timings["woff2"] = time.perf_counter() - t
    return ttf, timings


def fontc_executable() -> str:
    """Return the `fontc` binary installed with this environment."""

    exe = "fontc.exe" if os.name == "nt" else "fontc"
    local = Path(sysconfig.get_path("scripts")) / exe
    if local.is_file():
        return str(local)
    found = shutil.which("fontc")
    if found is None:
        raise FileNotFoundError("fontc not found; run `uv sync`")
    return found


def compile_font(source: Path, output: Path, work_dir: Path) -> None:
    """Run `fontc` on ``source``; raise with its log if it fails."""

    work_dir.mkdir(parents=True, exist_ok=True)
    cmd = [fontc_executable(), *FONTC_ARGS, "--build-dir", str(work_dir),
           "--output-file", str(output), str(source)]
    proc = subprocess.run(cmd, capture_output=True, text=True, check=False)
    log = work_dir / "fontc.log"
    log.write_text(proc.stdout + proc.stderr, encoding="utf-8")
    if proc.returncode != 0:
        sys.stderr.write(proc.stderr)
        raise RuntimeError(f"fontc failed on {source}, log: {log}")


# ---------------------------------------------------------------------------
# STAT


def build_stat(font: TTFont, designspace: Path) -> None:
    """Replace `STAT` with one built from the designspace axis labels.

    A patch of the compiled font: `fontc` 2.0.1 writes `STAT` axes but
    ignores designspace 5 labels, so the axis values (Thin..Black, Text
    and Display, Roman or Italic) would be missing. The labels are in
    the designspace; this only compiles them. Drop it once `fontc` does.
    """

    doc = DesignSpaceDocument.fromfile(designspace)
    vf = doc.getVariableFonts()[0]
    buildVFStatTable(font, doc, vf.name)


# ---------------------------------------------------------------------------
# Version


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
