"""Where things are in the repository."""

from __future__ import annotations

from pathlib import Path

MARKER = "version.txt"
"""A file only the repository root has, next to `pyproject.toml`."""


def repo_root(start: Path | None = None) -> Path:
    """Return the repository root: the nearest parent with `MARKER`.

    Raises:
        FileNotFoundError: Not inside the repository.
    """

    here = (start or Path.cwd()).resolve()
    for folder in (here, *here.parents):
        if all((folder / f).is_file() for f in (MARKER, "pyproject.toml")):
            return folder
    raise FileNotFoundError(f"no Swinter checkout above {here}")


def build_dir(root: Path) -> Path:
    """Return the build output folder."""

    return root / "build"


def fonts_dir(root: Path) -> Path:
    """Return the fonts of the last build: `var/` and `static/`.

    One build, never a mix: `swinter build` empties it before it writes,
    so a static font left from an earlier run cannot sit beside newer
    variable fonts.
    """

    return build_dir(root) / "fonts"
