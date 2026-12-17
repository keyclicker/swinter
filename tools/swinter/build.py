"""``swinter build``: compile the variable fonts, cut the static ones.

Variable fonts, per font: compile with `fontc`, stamp the version,
compress to WOFF2. Both build in parallel; `fontc` itself is
multi-threaded too. That is all ``swinter build`` does by default.

Static fonts (``--static``, or by name) are cut from a variable font
as soon as it is compiled, in worker processes, while the WOFF2
compression runs (see `swinter.static`).

Everything the font says about itself lives in the sources. The build
adds only what exists at build time: the version from `version.txt`
and the git commit; and it drops a Unicode range or code page the
sources declare that the font holds no character of (`held_ranges`).
"""

from __future__ import annotations

import argparse
import copy
import multiprocessing
import os
import shutil
import subprocess
import sys
import sysconfig
import time
from concurrent.futures import (
    Future,
    ProcessPoolExecutor,
    ThreadPoolExecutor,
    as_completed,
)
from dataclasses import dataclass
from pathlib import Path

from fontTools.designspaceLib import DesignSpaceDocument
from fontTools.ttLib import TTFont
from fontTools.varLib.stat import buildVFStatTable

from swinter import aalt
from swinter.paths import build_dir, fonts_dir, repo_root
from swinter.static import StaticInstance, build_static, read_instances
from swinter.version import git_commit, read_version, stamp_version

# ---------------------------------------------------------------------------
# What to build


@dataclass(frozen=True)
class Target:
    """One variable font: its sources and its output file stem.

    Attributes:
        source: The designspace `fontc` compiles.
        name: Output file stem.
        static: The designspace of the static fonts cut from it.
    """

    source: str
    name: str
    static: str


TARGETS = (
    Target("sources/Swinter-Roman.designspace", "SwinterVariable",
           "sources/Swinter-Roman-Static.designspace"),
    Target("sources/Swinter-Italic.designspace", "SwinterVariable-Italic",
           "sources/Swinter-Italic-Static.designspace"),
)

# Everything else comes from the sources, e.g. the decomposition of
# transformed components is a filter in each UFO's lib. The key there,
# `com.github.googlei18n.ufo2ft.filters`, is no leftover of ufo2ft:
# `fontc` reads it, and without it components stay nested.
FONTC_ARGS: tuple[str, ...] = ()


@dataclass
class Plan:
    """What one run builds: variable fonts and the statics of each."""

    targets: list[Target]
    statics: dict[str, list[StaticInstance]]


def make_plan(root: Path, names: list[str], static: bool) -> Plan:
    """Resolve the command line into a `Plan`.

    Args:
        root: Repository root.
        names: Font names, variable or static; empty means all variable
            fonts.
        static: Also every static font of the chosen variable fonts.

    Raises:
        ValueError: A name is neither a variable nor a static font.
    """

    instances = {t.name: read_instances(root / t.static) for t in TARGETS}
    static_of = {i.stem: t for t, group in instances.items() for i in group}
    by_name = {t.name: t for t in TARGETS}

    unknown = set(names) - by_name.keys() - static_of.keys()
    if unknown:
        raise ValueError(f"unknown font: {', '.join(sorted(unknown))}")

    chosen = {n for n in names if n in by_name} if names else set(by_name)
    picked = {static_of[n] for n in names if n in static_of}
    targets = [t for t in TARGETS if t.name in chosen | picked]
    statics = {
        t.name: [i for i in instances[t.name]
                 if (static and t.name in chosen) or i.stem in names]
        for t in targets
    }
    return Plan(targets, statics)


# ---------------------------------------------------------------------------
# Command


def add_parser(subparsers) -> None:
    """Register ``swinter build``."""

    p = subparsers.add_parser(
        "build",
        help="compile the variable fonts, cut the static ones",
        description="Compile the variable fonts into build/fonts/var; "
        "with --static or by name, cut static fonts into "
        "build/fonts/static. Each run empties build/fonts first: it holds "
        "one build, never fonts of two.",
    )
    p.add_argument(
        "fonts", nargs="*", metavar="NAME",
        help="fonts to build, by output name (default: the variable "
        "fonts): " + ", ".join(t.name for t in TARGETS) + ", or a static "
        "font such as Swinter-Bold; a static font builds its variable font",
    )
    p.add_argument("--static", action="store_true",
                   help="also cut every static font of the variable fonts "
                   "built")
    p.add_argument("--no-woff2", action="store_true",
                   help="skip the WOFF2 files of the variable fonts")
    p.set_defaults(func=run)


def run(args: argparse.Namespace) -> int:
    """Build the requested fonts; return the exit code."""

    root = repo_root()
    try:
        plan = make_plan(root, args.fonts, args.static)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    version, commit = read_version(root), git_commit(root)

    start = time.perf_counter()
    variable, statics = build(root, plan, version, commit,
                              woff2=not args.no_woff2)

    for path, timings in variable:
        steps = ", ".join(f"{k} {v:.2f}s" for k, v in timings.items())
        print(f"{path.relative_to(root)}  ({steps})")
    if statics:
        times = [t for _, t in statics]
        folder = statics[0][0].parent.relative_to(root)
        print(f"{folder}/  {len(statics)} static fonts  "
              f"(each {min(times):.2f}-{max(times):.2f}s)")
    print(f"built {len(variable)} variable and {len(statics)} static fonts "
          f"in {time.perf_counter() - start:.2f}s")
    return 0


# ---------------------------------------------------------------------------
# Pipeline


def build(root: Path, plan: Plan, version: tuple[int, int], commit: str,
          woff2: bool):
    """Run the plan; return the variable and static results.

    Threads compile and compress the variable fonts (`fontc` runs in a
    subprocess, Brotli releases the GIL). The static fonts are pure
    Python, so they get processes, started only when there is one to
    cut. Spawned, not forked: the same on every OS, and safe next to
    the running threads.
    """

    # A fresh tree: what is there afterwards is this run, all of it.
    shutil.rmtree(fonts_dir(root), ignore_errors=True)
    out_var = fonts_dir(root) / "var"
    out_static = fonts_dir(root) / "static"
    out_var.mkdir(parents=True)
    n_static = sum(len(v) for v in plan.statics.values())
    if n_static:
        out_static.mkdir(parents=True, exist_ok=True)

    variable: list[tuple[Path, dict[str, float]]] = []
    static_jobs: list[Future] = []
    woff2_jobs: dict[Future, int] = {}
    processes = None
    if n_static:
        processes = ProcessPoolExecutor(
            max_workers=min(n_static, os.cpu_count() or 1),
            mp_context=multiprocessing.get_context("spawn"),
        )

    try:
        with ThreadPoolExecutor(max_workers=len(plan.targets)) as threads:
            compiled = {
                threads.submit(compile_variable, root, t, version, commit): t
                for t in plan.targets
            }
            for job in as_completed(compiled):
                target = compiled[job]
                ttf, timings = job.result()
                variable.append((ttf, timings))
                for instance in plan.statics[target.name]:
                    static_jobs.append(processes.submit(
                        build_static, ttf, instance, out_static, version,
                        commit,
                    ))
                if woff2:
                    woff2_jobs[threads.submit(write_woff2, ttf)] = (
                        len(variable) - 1
                    )

            for job, index in woff2_jobs.items():
                variable[index][1]["woff2"] = job.result()
        statics = [job.result() for job in static_jobs]
    finally:
        if processes is not None:
            processes.shutdown(cancel_futures=True)

    order = {t.name: i for i, t in enumerate(TARGETS)}
    variable.sort(key=lambda r: order[r[0].stem])
    return variable, statics


# ---------------------------------------------------------------------------
# Steps


def compile_variable(root: Path, target: Target, version: tuple[int, int],
                     commit: str) -> tuple[Path, dict[str, float]]:
    """Compile and stamp one variable font; return its path and times."""

    ttf = fonts_dir(root) / "var" / f"{target.name}.ttf"
    timings: dict[str, float] = {}

    t = time.perf_counter()
    compile_font(root / target.source, ttf,
                 build_dir(root) / "fontc" / target.name)
    timings["fontc"] = time.perf_counter() - t

    t = time.perf_counter()
    font = TTFont(ttf)
    stamp_version(font, version, commit)
    patch_fontc(font, root / target.source)
    held_ranges(font)
    font.save(ttf)
    timings["stamp"] = time.perf_counter() - t
    return ttf, timings


def write_woff2(ttf: Path) -> float:
    """Write the WOFF2 next to ``ttf``; return the time it took."""

    t = time.perf_counter()
    font = TTFont(ttf)
    font.flavor = "woff2"
    font.save(ttf.with_suffix(".woff2"))
    return time.perf_counter() - t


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
# OS/2 ranges


def held_ranges(font: TTFont) -> None:
    """Keep the Unicode ranges and code pages of `OS/2` the sources
    declare only where the font holds characters of them, as fontTools
    computes them from `cmap`: a font claims no script it lacks, and a
    group a trim brings back sets its bits again (D-108)."""

    os2 = font["OS/2"]
    held = copy.deepcopy(os2)
    held.recalcUnicodeRanges(font)
    held.recalcCodePageRanges(font)
    for key in RANGE_FIELDS:
        setattr(os2, key, getattr(os2, key) & getattr(held, key))


RANGE_FIELDS = ("ulUnicodeRange1", "ulUnicodeRange2", "ulUnicodeRange3",
                "ulUnicodeRange4", "ulCodePageRange1", "ulCodePageRange2")
"""The `OS/2` bit fields of Unicode ranges and code pages."""


# ---------------------------------------------------------------------------
# What `fontc` does not do yet (SW-29)


def patch_fontc(font: TTFont, designspace: Path) -> None:
    """Apply every patch the compiled font needs: `build_stat`,
    `join_aalt`. Each says why, and when to drop it."""

    build_stat(font, designspace)
    join_aalt(font)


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
# aalt


def join_aalt(font: TTFont) -> None:
    """Put every `aalt` list into one alternate substitution.

    A patch of the compiled font: `fontc` 2.0.1 writes a glyph with one
    alternate as a single substitution, in a lookup before the alternate
    substitution of the others. HarfBuzz applies a single substitution
    at every number, past the end of the list too, and its output can
    feed the next lookup: `aalt=2` on `ş` gave an alternate of `ș`
    (SW-190). One alternate substitution gives each glyph its own list
    and nothing past its end (`swinter.aalt`). `fontc` takes no lookup
    in `aalt` and makes no one-entry alternate there, so the build joins
    them. Drop it once `fontc` keeps one-entry lists.
    """

    if aalt.lookups_of(font):
        aalt.write_lists(font, aalt.read_lists(font))
