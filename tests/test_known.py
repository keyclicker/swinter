"""Known causes (`swinter.known`): the file and its use by the tools."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from swinter.known import FILE, KnownCause, load_known_causes
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)


def test_the_repo_file_names_open_issues_only():
    """Each mechanism names an issue that is still open: a fixed one
    takes its table with it."""

    known = load_known_causes(ROOT / FILE)
    issues = (ROOT / ".agents" / "issues.md").read_text(encoding="utf-8")
    open_ids = set(re.findall(r"^### (SW-\d+)", issues, re.M))
    for mechanism, cause in known.items():
        assert cause.issue in open_ids, mechanism


def test_tool_code_names_no_known_issue():
    """How a known cause is tracked and said is data: the code of the
    diff and the proof page names none of their issues."""

    issues = {c.issue for c in load_known_causes(ROOT / FILE).values()}
    tools = ROOT / "tools" / "swinter"
    for folder in ("diff", "proof"):
        for path in sorted((tools / folder).rglob("*")):
            if path.suffix in {".py", ".js", ".css", ".html"}:
                text = path.read_text(encoding="utf-8")
                assert not {i for i in issues
                            if re.search(rf"\b{i}\b", text)}, path.name


def test_a_malformed_table_is_refused(tmp_path: Path):
    path = tmp_path / FILE
    path.write_text('[x]\nissue = "SW-1"\ntitle = "t"\n')
    with pytest.raises(ValueError, match=r"\[x\] needs exactly"):
        load_known_causes(path)

    path.write_text('[x]\nissue = "SW-1"\ntitle = "t"\ntext = "w"\n')
    assert load_known_causes(path) == {"x": KnownCause("SW-1", "t", "w")}


def test_proof_finds_the_file_from_anywhere_in_the_checkout(
        tmp_path: Path, monkeypatch):
    from swinter.proof import load_known

    monkeypatch.chdir(ROOT / "tools")
    assert load_known(None) == load_known_causes(ROOT / FILE)
    with pytest.raises(FileNotFoundError, match="no known-causes file"):
        load_known(tmp_path / "missing.toml")
