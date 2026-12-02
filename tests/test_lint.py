"""``swinter lint``: findings from small fake `fontspector` reports,
the baseline that only goes down, and getting the binary without the
network.
"""

from __future__ import annotations

import hashlib
import io
import re
import tarfile
import urllib.error
import zipfile
from pathlib import Path

import pytest

from swinter.accept import load_accept_rules
from swinter.lint import BASELINE, KINDS, judge, summary
from swinter.lint import fontspector as fs
from swinter.lint.findings import group_families, parse_report
from swinter.paths import repo_root

ROOT = repo_root(Path(__file__).parent)

BOLD = Path("fonts", "Swinter-Bold.ttf")
BLACK = Path("fonts", "Swinter-Black.ttf")


def _check(check_id: str, *subresults: dict) -> dict:
    return {"check_id": check_id, "subresults": list(subresults)}


def _report(results: dict[str, list[dict]]) -> dict:
    """A `fontspector --json` report: path -> section -> checks."""

    return {"summary": {}, "results": {
        path: {"Section": checks} for path, checks in results.items()
    }}


def _glyph(name: str) -> dict:
    return {"GlyphProblem": {"glyph_name": name, "message": "x"}}


def _baseline(tmp_path: Path, *rules: str) -> Path:
    path = tmp_path / "baseline.toml"
    path.write_text("\n".join(rules), encoding="utf-8")
    return path


def _rule(ids: list[str], hits: int, font: str = "Swinter-Bold",
          kind: str = "inherited") -> str:
    quoted = ", ".join(f'"{i}"' for i in ids)
    return (f'[[accept]]\nfont = "{font}"\nids = [{quoted}]\n'
            f'hits = {hits}\nkind = "{kind}"\ncause = "test"\n')


# ---------------------------------------------------------------------------
# Findings


def test_metadata_glyphs_are_subjects():
    report = _report({str(BOLD): [_check(
        "case_mapping",
        {"severity": "FAIL", "code": "missing-case-counterparts",
         "message": "Missing ... U+01C6", "metadata": [_glyph("uni01C6")]},
        {"severity": "FAIL", "code": "missing-case-counterparts",
         "message": "Missing ... U+2132", "metadata": [_glyph("Fturn")]},
    )]})

    found = parse_report(report, "Swinter", [BOLD])

    assert [f.id for f in found] == [
        "case_mapping:missing-case-counterparts:uni01C6",
        "case_mapping:missing-case-counterparts:Fturn",
    ]
    assert {f.font for f in found} == {"Swinter-Bold"}


def test_bullets_are_subjects_when_there_is_no_metadata():
    message = ("The following glyphs had zero advance width:\n\n"
               "* uni0488 (Some(1160))\n* acutesubcomb (Some(61097))")
    report = _report({str(BOLD): [_check(
        "base_has_width",
        {"severity": "FAIL", "code": "zero-width-bases",
         "message": message},
    )]})

    found = parse_report(report, "Swinter", [BOLD])

    assert [f.id for f in found] == [
        "base_has_width:zero-width-bases:uni0488",
        "base_has_width:zero-width-bases:acutesubcomb",
    ]


def test_a_subresult_without_subject_is_one_finding():
    report = _report({str(BOLD): [_check(
        "ligature_carets",
        {"severity": "WARN", "code": "lacks-caret-pos", "message": "x"},
    )]})

    assert [f.id for f in parse_report(report, "Swinter", [BOLD])] == [
        "ligature_carets:lacks-caret-pos",
    ]


def test_pass_info_and_skip_are_no_findings():
    report = _report({str(BOLD): [_check(
        "any",
        {"severity": "PASS"},
        {"severity": "INFO", "code": "note", "message": "x"},
        {"severity": "SKIP", "code": "unfulfilled", "message": "x"},
        {"severity": "ERROR", "code": "failed-check", "message": "x"},
    )]})

    assert [f.id for f in parse_report(report, "Swinter", [BOLD])] == [
        "any:failed-check",
    ]


def test_family_checks_name_fonts_by_stem():
    # Family results are keyed by folder; their messages name the files
    # by the path given, which must not leak into the ids.
    message = (f"Detected values are:\n\n* {BLACK}: 232\n* {BOLD}: 190")
    report = _report({"fonts": [_check(
        "opentype/family/underline_thickness",
        {"severity": "FAIL", "code": "inconsistent-underline-thickness",
         "message": message},
    )]})

    found = parse_report(report, "Swinter", [BOLD, BLACK])

    assert {f.font for f in found} == {"family:Swinter"}
    assert [f.id.rsplit(":", 1)[1] for f in found] == [
        "Swinter-Black", "Swinter-Bold",
    ]


def test_fonts_are_grouped_by_typographic_family(make_font):
    bold, light = make_font("bold"), make_font("light")

    assert group_families([light, bold]) == {"Test": [bold, light]}


# ---------------------------------------------------------------------------
# Baseline


def _findings(*ids: str, font: Path = BOLD):
    checks = [_check(i.split(":")[0], {
        "severity": "WARN", "code": i.split(":")[1], "message": "x",
        "metadata": [_glyph(i.split(":")[2])],
    }) for i in ids]
    return parse_report(_report({str(font): checks}), "Swinter", [font])


def test_baseline_accepts_exactly_its_findings(tmp_path: Path):
    found = _findings("c:x:a", "c:x:b")
    baseline = _baseline(tmp_path, _rule(["c:x:a", "c:x:b"], 2))

    assert judge(found, ["Swinter-Bold"], baseline) == []
    assert all(f.accepted for f in found)


def test_a_new_finding_stays_open(tmp_path: Path):
    found = _findings("c:x:a", "c:x:new")
    baseline = _baseline(tmp_path, _rule(["c:x:a"], 1))

    assert judge(found, ["Swinter-Bold"], baseline) == []
    assert [f.id for f in found if not f.accepted] == ["c:x:new"]


def test_a_gone_finding_fails_its_rule(tmp_path: Path):
    found = _findings("c:x:a")
    baseline = _baseline(tmp_path, _rule(["c:x:a", "c:x:fixed"], 2))

    problems = judge(found, ["Swinter-Bold"], baseline)

    assert any("expected 2" in p for p in problems)
    assert any("not found: c:x:fixed" in p for p in problems)


def test_a_font_without_findings_still_checks_its_rules(tmp_path: Path):
    baseline = _baseline(tmp_path, _rule(["c:x:a"], 1, font="Swinter-Black"))

    problems = judge([], ["Swinter-Bold", "Swinter-Black"], baseline)

    assert problems == [
        "rule 1 (c:x:a): accepted 0, expected 1 [Swinter-Black]",
        "rule 1 (c:x:a): not found: c:x:a [Swinter-Black]",
    ]


def test_a_problem_of_many_fonts_is_one_line(tmp_path: Path):
    rule = _rule(["c:x:a"], 1).replace('font = "Swinter-Bold"\n', "")
    fonts = [f"Swinter-{w}" for w in ("Thin", "Light", "Bold", "Black")]

    problems = judge([], fonts, _baseline(tmp_path, rule))

    assert problems[1] == ("rule 1 (c:x:a): not found: c:x:a [Swinter-Thin, "
                           "Swinter-Light, Swinter-Bold and 1 more]")


def test_an_open_finding_of_many_fonts_is_one_group(tmp_path: Path):
    found = _findings("c:x:new") + _findings("c:x:new", font=BLACK)

    text = summary(found, [], tmp_path / "b.toml", examples=10)

    assert text.count("! c:x:new") == 1
    assert "[Swinter-Bold, Swinter-Black]" in text


def test_baseline_rejects_unknown_kinds(tmp_path: Path):
    baseline = _baseline(tmp_path, _rule(["c:x:a"], 1, kind="fine"))

    with pytest.raises(ValueError, match="kind must be one of"):
        load_accept_rules(baseline, kinds=KINDS)


def test_every_defect_in_the_baseline_names_an_open_issue():
    issues = (ROOT / ".agents" / "issues.md").read_text(encoding="utf-8")
    known = set(re.findall(r"^### (SW-\d+) ", issues, re.MULTILINE))

    for rule in load_accept_rules(ROOT / BASELINE, kinds=KINDS):
        if rule.kind == "defect":
            named = set(re.findall(r"SW-\d+", rule.cause))
            assert named and named <= known, rule.label


# ---------------------------------------------------------------------------
# Getting fontspector


def _archive(tmp_path: Path, asset: fs.Asset, payload: bytes) -> Path:
    """A release-shaped archive with the executable in a folder."""

    path = tmp_path / asset.name
    member = f"{asset.name.split('.')[0]}/{asset.exe}"
    if asset.suffix == ".zip":
        with zipfile.ZipFile(path, "w") as z:
            z.writestr(member, payload)
    else:
        with tarfile.open(path, "w:gz") as t:
            info = tarfile.TarInfo(member)
            info.size = len(payload)
            t.addfile(info, io.BytesIO(payload))
    return path


@pytest.mark.parametrize("suffix", [".tar.gz", ".zip"])
def test_unpack_takes_only_the_executable(tmp_path: Path, suffix: str):
    asset = fs.Asset("x86_64-test", "", suffix)
    archive = _archive(tmp_path, asset, b"binary")
    out = tmp_path / "out"
    out.mkdir()

    exe = fs.unpack(archive, asset.exe, out)

    assert exe.read_bytes() == b"binary"
    assert [p.name for p in out.iterdir()] == [asset.exe]


def test_verify_refuses_another_digest(tmp_path: Path):
    archive = tmp_path / "a.tar.gz"
    archive.write_bytes(b"not the release")

    with pytest.raises(fs.FontspectorError, match="SHA-256"):
        fs.verify(archive, "0" * 64)
    fs.verify(archive, hashlib.sha256(b"not the release").hexdigest())


def test_download_is_verified_and_cached(tmp_path: Path, monkeypatch):
    payload = b"#!fontspector"
    asset = fs.Asset("x86_64-test", "", ".tar.gz")
    archive = _archive(tmp_path, asset, payload)
    asset = fs.Asset(asset.target,
                     hashlib.sha256(archive.read_bytes()).hexdigest(),
                     asset.suffix)
    monkeypatch.setattr(fs, "this_asset", lambda: asset)
    calls = []

    def fake_download(url: str, out: Path) -> None:
        calls.append(url)
        out.write_bytes(archive.read_bytes())

    monkeypatch.setattr(fs, "download", fake_download)
    cache = tmp_path / "cache"

    first = fs.ensure_fontspector(cache)
    second = fs.ensure_fontspector(cache)

    assert first == second == fs.cached_path(asset, cache)
    assert first.read_bytes() == payload
    assert calls == [asset.url]


def test_offline_says_what_to_do(tmp_path: Path, monkeypatch):
    def offline(*args, **kwargs):
        raise urllib.error.URLError("no network")

    monkeypatch.setattr(fs.urllib.request, "urlopen", offline)

    with pytest.raises(fs.FontspectorError, match="--fontspector PATH"):
        fs.download("https://example.invalid/x", tmp_path / "x")


def test_a_machine_without_a_release_binary_is_told_so(monkeypatch):
    monkeypatch.setattr(fs.sys, "platform", "linux")
    monkeypatch.setattr(fs.platform, "machine", lambda: "riscv64")

    with pytest.raises(fs.FontspectorError, match="no release binary"):
        fs.this_asset()


def test_every_pinned_asset_has_a_full_digest():
    for asset in fs.ASSETS.values():
        assert re.fullmatch(r"[0-9a-f]{64}", asset.sha256), asset.name
        assert fs.VERSION in asset.url
