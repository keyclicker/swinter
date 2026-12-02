"""What the pages of ``swinter`` share: the sheet and how a site is laid.

A page is a static, self-contained folder: `index.html`, its own CSS
and JS, the sheet (`sheet.css`, `sheet.js`: tokens, controls and DOM
helpers every page uses), and its data as a script. A script, not a
JSON file: a page opened from the file system may not fetch one.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from importlib import resources
from pathlib import Path
from typing import Any

SHEET = ("sheet.css", "sheet.js")
"""Shared files of every page, copied from this package."""


def write_assets(out: Path, package: str, names: Iterable[str],
                 sheet: bool = True) -> Path:
    """Copy the sheet and a page's own static files into ``out``.

    Args:
        out: The site folder; created if missing.
        package: The page's package; its files are in `assets/` there.
        names: The page's files; `index.html` is one of them.
        sheet: Copy the sheet too; False for a page with its own, as
            Inter's lab (`swinter.lab`).

    Returns:
        `index.html` of the site.
    """

    out.mkdir(parents=True, exist_ok=True)
    sources = [("swinter.page", SHEET)] if sheet else []
    for owner, files in [*sources, (package, names)]:
        folder = resources.files(owner) / "assets"
        for name in files:
            (out / name).write_bytes((folder / name).read_bytes())
    return out / "index.html"


def write_script(path: Path, statement: str, data: Any) -> None:
    """Write ``data`` as a script: ``statement`` with ``{}`` as the JSON.

    ASCII only: a static server without a charset header cannot garble
    it.

    Args:
        path: The script to write.
        statement: The line of JavaScript, ``window.PROOF = {};``.
        data: Anything `json` can write.
    """

    text = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    path.write_text(statement.replace("{}", text, 1) + "\n", encoding="ascii")
