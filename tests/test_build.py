"""Build helpers that do not need `fontc`."""

from __future__ import annotations

import subprocess

import pytest
from fontTools.ttLib import TTFont

from swinter.paths import repo_root
from swinter.version import read_version, stamp_version, version_string


def test_version_txt_parses():
    major, minor = read_version(repo_root())
    assert version_string((major, minor)).startswith(f"{major}.")


def test_version_string_pads_minor():
    assert version_string((4, 2)) == "4.002"
    assert version_string((4, 120)) == "4.120"


def test_versions_stay_ordered_inside_the_font():
    tags = [(0, 1), (0, 2), (0, 9), (0, 10), (0, 11), (0, 999), (1, 0)]
    revisions = [float(version_string(v)) for v in tags]
    assert revisions == sorted(set(revisions))


@pytest.mark.parametrize("text", ["4", "0.1.2", "v0.1", "0.1000", "0.x"])
def test_version_txt_must_be_major_dot_minor(tmp_path, text):
    (tmp_path / "version.txt").write_text(text + "\n")
    with pytest.raises(ValueError, match=r"MAJOR\.MINOR"):
        read_version(tmp_path)


def test_stamp_version_writes_head_and_names(make_font):
    font = TTFont(make_font())
    stamp_version(font, (4, 2), "abc1234")

    name = font["name"]
    assert font["head"].fontRevision == 4.002
    assert name.getDebugName(5) == "Version 4.002;git-abc1234"
    vendor = font["OS/2"].achVendID.strip()
    assert name.getDebugName(3) == f"4.002;git-abc1234;{vendor};Test-Regular"


def test_git_commit_marks_a_dirty_tree(tmp_path):
    from swinter.version import git_commit

    def git(*args):
        subprocess.run(["git", "-C", str(tmp_path), *args], check=True,
                       capture_output=True)

    assert git_commit(tmp_path) == "src"
    git("init", "-q")
    (tmp_path / "a.txt").write_text("a")
    git("add", "a.txt")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "a")
    clean = git_commit(tmp_path)
    assert len(clean) >= 7 and "-" not in clean

    (tmp_path / "b.txt").write_text("b")
    assert git_commit(tmp_path) == f"{clean}-dirty"


def test_stamp_version_without_git(make_font):
    font = TTFont(make_font())
    stamp_version(font, (4, 2), "src")
    assert font["name"].getDebugName(5) == "Version 4.002;src"


def test_unknown_font_name_is_rejected(capsys):
    from swinter.cli import main

    assert main(["build", "NoSuchFont"]) == 2
    assert "unknown font" in capsys.readouterr().err


def test_stat_comes_from_designspace_labels(make_font, tmp_path):
    from fontTools.designspaceLib import (
        AxisDescriptor,
        AxisLabelDescriptor,
        DesignSpaceDocument,
    )

    from swinter.build import build_stat

    doc = DesignSpaceDocument()
    doc.formatVersion = "5.0"
    wght = AxisDescriptor(tag="wght", name="Weight", minimum=400,
                          default=400, maximum=700, axisOrdering=0)
    wght.axisLabels = [
        AxisLabelDescriptor(name="Regular", userValue=400, elidable=True,
                            linkedUserValue=700),
        AxisLabelDescriptor(name="Bold", userValue=700),
    ]
    ital = AxisDescriptor(tag="ital", name="Italic", minimum=0, default=0,
                          maximum=0, axisOrdering=1)
    ital.axisLabels = [AxisLabelDescriptor(name="Roman", userValue=0,
                                           elidable=True)]
    doc.addAxis(wght)
    doc.addAxis(ital)
    doc.elidedFallbackName = "Regular"
    path = tmp_path / "test.designspace"
    doc.write(path)

    font = TTFont(make_font())
    build_stat(font, path)

    stat, name = font["STAT"].table, font["name"]
    assert [a.AxisTag for a in stat.DesignAxisRecord.Axis] == ["wght", "ital"]
    values = {name.getDebugName(v.ValueNameID): v
              for v in stat.AxisValueArray.AxisValue}
    assert set(values) == {"Regular", "Bold", "Roman"}
    assert values["Regular"].Format == 3
    assert values["Regular"].LinkedValue == 700
    assert values["Regular"].Flags == 2  # elidable
