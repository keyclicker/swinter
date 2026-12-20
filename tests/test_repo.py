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


def test_the_trims_were_cut_on_this_history():
    """Each group of `trimmed.toml` was cut at a revision of this
    history: the restore reads its glyphs there. A clone without that
    history (a shallow one) cannot tell, and skips."""

    from swinter import trim

    groups = trim.load(ROOT / trim.RECORD)
    if not groups:
        pytest.skip("no trim recorded")
    for rev in sorted({g.cut_at for g in groups}):
        known = subprocess.run(["git", "cat-file", "-e", f"{rev}^{{commit}}"],
                               cwd=ROOT, capture_output=True)
        if known.returncode != 0:
            pytest.skip(f"{rev} is not in this clone's history")
        done = subprocess.run(["git", "merge-base", "--is-ancestor", rev,
                               "HEAD"], cwd=ROOT, capture_output=True)
        assert done.returncode == 0, f"{rev} is not an ancestor of HEAD"


def test_a_trim_was_cut_at_a_revision_before_it():
    """`cut_at` names a revision that still had the group: its record
    holds no entry of it. So it is never the trim's own commit, which
    a squash at landing rewrites, but one the branch started from: a
    commit of `master` that stays (`c1d93586`, #42)."""

    from swinter import trim

    groups = trim.load(ROOT / trim.RECORD)
    for rev in sorted({g.cut_at for g in groups}):
        known = subprocess.run(["git", "cat-file", "-e", f"{rev}^{{commit}}"],
                               cwd=ROOT, capture_output=True)
        if known.returncode != 0:
            pytest.skip(f"{rev} is not in this clone's history")
        record = subprocess.run(["git", "show", f"{rev}:{trim.RECORD}"],
                                cwd=ROOT, capture_output=True, text=True)
        then = record.stdout if record.returncode == 0 else ""
        cut = [g.id for g in groups if g.cut_at == rev
               and f'id = "{g.id}"' in then]
        assert cut == [], f"{rev} has cut {cut} already"
