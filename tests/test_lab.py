"""``swinter lab``: Inter's lab page, written for the built fonts."""

from __future__ import annotations

import json
import re
from importlib import resources
from pathlib import Path

from swinter.lab import ASSETS, write_site
from swinter.proof.fontset import read_font


def _data(site: Path) -> dict:
    """Return `window.LAB` of a written site."""

    text = (site / "data.js").read_text(encoding="ascii")
    return json.loads(text.removeprefix("window.LAB = ").rstrip(";\n"))


def test_the_page_lists_its_fonts_and_their_features(make_font,
                                                     tmp_path: Path):
    font = read_font(make_font("var"))
    site = tmp_path / "site"

    # Something of an earlier run that is gone from the build.
    (site / "fonts" / "static").mkdir(parents=True)
    (site / "fonts" / "static" / "Old.ttf").write_bytes(b"")

    index = write_site({"var": [font], "static": []}, site)
    assert index == site / "index.html"
    assert not (site / "fonts" / "static" / "Old.ttf").exists()

    data = _data(site)
    face = data["var"][0]
    assert face["url"] == f"fonts/var/{font.path.name}?{font.sha256[:12]}"
    assert (site / face["url"].split("?")[0]).is_file()
    assert (face["weight"], face["italic"]) == ("400 700", False)
    assert data["static"] == []

    # The features are the font's, named where it names them.
    features = {f["tag"]: f for f in data["features"]}
    assert {"cv01", "ss01", "kern", "cpsp"} <= features.keys()
    assert features["kern"]["default"]
    assert not features["ss01"]["default"]
    assert features["cpsp"]["name"] == "Capital spacing"


def test_every_file_the_page_loads_is_an_asset():
    folder = resources.files("swinter.lab") / "assets"
    assert sorted(p.name for p in folder.iterdir()) == sorted(ASSETS)

    # `data.js` is written; every other file the page names is copied.
    html = (folder / "index.html").read_text(encoding="utf-8")
    css = (folder / "lab.css").read_text(encoding="utf-8")
    named = set(re.findall(r'(?:src|href)="([^"?:]+)"', html))
    named |= set(re.findall(r"url\(([^)]+)\)", css))
    assert named - set(ASSETS) == {"data.js"}
