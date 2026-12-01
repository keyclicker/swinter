"""The repo itself: it holds text only, binary files go through LFS."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)

pytestmark = pytest.mark.skipif(
    not (ROOT / ".git").exists(), reason="not a git checkout",
)


def _git(*args: str) -> str:
    done = subprocess.run(
        ["git", *args], cwd=ROOT, check=True, capture_output=True,
        text=True, encoding="utf-8",
    )
    return done.stdout


def test_no_binary_file_is_committed_directly():
    # `i/-text` is git's own verdict on the stored content. A file in
    # LFS is stored as a pointer, which is text.
    binary = [
        line.split("\t", 1)[1]
        for line in _git("ls-files", "--eol").splitlines()
        if line.startswith("i/-text")
    ]

    assert not binary, (
        "binary files outside Git LFS; add their pattern to "
        f".gitattributes and re-add them: {binary[:10]}"
    )


@pytest.mark.parametrize("name", [
    "fonts/Some-Regular.ttf", "a.woff2", "notes/shot.PNG.png", "x.pdf",
])
def test_binary_suffixes_go_to_lfs(name):
    assert _git("check-attr", "filter", "--", name).strip().endswith(
        "filter: lfs"
    )
