"""Checks on tables that do not need shaping.

Name ids from 256 up are numbered by the compiler, so they are compared
through what refers to them (`fvar`, `STAT`, feature names), never by
number.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import uharfbuzz as hb

from .font import Font
from .glyphmap import GlyphMap
from .report import Difference, Report

# Fields that only describe the binary layout or the build moment.
SKIP_FIELDS = {
    "head": {"checkSumAdjustment", "created", "modified", "magicNumber",
             "indexToLocFormat", "tableTag"},
    "hhea": {"numberOfHMetrics", "tableTag"},
    "post": {"extraNames", "mapping", "glyphOrder", "tableTag",
             "data"},
    "OS/2": {"tableTag"},
}

NOT_COMPARED = [
    "maxp, loca, glyf/gvar/hmtx/HVAR bytes: packing; outlines, advances "
    "and shaping are compared instead",
    "glyph order and glyph names: compilers name glyphs differently; "
    "glyphs are paired by behaviour",
    "GSUB/GPOS lookup structure: compared by shaping",
    "head.created/modified/checkSumAdjustment: build moment",
]


def _name(font: Font, name_id: int | None) -> str | None:
    if name_id is None or name_id == 0xFFFF:
        return None
    return font.tt["name"].getDebugName(name_id)


def _add(report: Report, check: str, subject: str, message: str,
         **detail: Any) -> None:
    report.add(Difference(check=check, id=f"{check}:{subject}",
                          message=message, detail=detail))


def _compare_maps(report: Report, check: str, font: dict, ref: dict,
                  what: str) -> int:
    """Diff two flat dicts key by key; return how many keys compared."""

    for key in sorted(set(font) | set(ref), key=str):
        a, b = font.get(key), ref.get(key)
        if a != b:
            _add(report, check, str(key),
                 f"{what} {key}: {a!r} != reference {b!r}",
                 key=str(key), font=a, reference=b)
    return len(set(font) | set(ref))


# ---------------------------------------------------------------------------
# name


def check_names(font: Font, ref: Font, report: Report) -> None:
    """Compare name records below 256 by id and platform."""

    def low(f: Font) -> dict:
        return {
            f"{r.platformID}/{r.platEncID}/{r.langID:#x}/{r.nameID}":
                r.toUnicode()
            for r in f.tt["name"].names if r.nameID < 256
        }

    n = _compare_maps(report, "name", low(font), low(ref), "name")

    # As sets: one compiler shares a record between users, another
    # writes it twice.
    def high(f: Font) -> set[tuple[str, str]]:
        return {
            (f"{r.platformID}/{r.platEncID}/{r.langID:#x}", r.toUnicode())
            for r in f.tt["name"].names if r.nameID >= 256
        }

    hf, hr = high(font), high(ref)
    for plat, text in sorted(hf - hr):
        _add(report, "name", f"{plat}/>=256/{text}",
             f"name {plat} {text!r} only in font", platform=plat,
             text=text, side="font")
    for plat, text in sorted(hr - hf):
        _add(report, "name", f"{plat}/>=256/{text}",
             f"name {plat} {text!r} only in reference", platform=plat,
             text=text, side="reference")
    report.cover("name", n + len(hf | hr), "records")


# ---------------------------------------------------------------------------
# fvar, avar, STAT


def check_fvar(font: Font, ref: Font, report: Report) -> None:
    """Compare axes and named instances, names resolved."""

    def axes(f: Font) -> dict:
        if "fvar" not in f.tt:
            return {}
        return {
            a.axisTag: {
                "min": a.minValue, "default": a.defaultValue,
                "max": a.maxValue, "flags": a.flags,
                "name": _name(f, a.axisNameID),
            }
            for a in f.tt["fvar"].axes
        }

    def instances(f: Font) -> dict:
        if "fvar" not in f.tt:
            return {}
        return {
            ",".join(f"{t}={v:g}" for t, v in i.coordinates.items()): {
                "name": _name(f, i.subfamilyNameID),
                "postscript": _name(f, getattr(i, "postscriptNameID",
                                               None)),
                "flags": i.flags,
            }
            for i in f.tt["fvar"].instances
        }

    n = _compare_maps(report, "fvar", axes(font), axes(ref), "axis")
    n += _compare_maps(report, "fvar", instances(font), instances(ref),
                       "instance")
    report.cover("fvar", n, "axes and instances")


def check_avar(font: Font, ref: Font, report: Report) -> None:
    """Compare axis mappings, rounded to F2Dot14 precision."""

    def maps(f: Font) -> dict:
        if "avar" not in f.tt:
            return {}
        return {
            tag: {round(k * 16384): round(v * 16384) for k, v in m.items()
                  if (k, v) not in ((-1, -1), (0, 0), (1, 1))}
            for tag, m in f.tt["avar"].segments.items()
        }

    n = _compare_maps(report, "avar", maps(font), maps(ref),
                      "avar map (F2Dot14 units)")
    report.cover("avar", n, "axes")


def check_stat(font: Font, ref: Font, report: Report) -> None:
    """Compare STAT axes and axis values, names resolved."""

    def stat(f: Font) -> dict:
        if "STAT" not in f.tt:
            return {}
        t = f.tt["STAT"].table
        axes = t.DesignAxisRecord.Axis if t.DesignAxisRecord else []
        tags = [a.AxisTag for a in axes]
        out: dict[str, Any] = {
            "elided fallback name": _name(
                f, getattr(t, "ElidedFallbackNameID", None)),
        }
        for a in axes:
            out[f"axis {a.AxisTag}"] = {
                "name": _name(f, a.AxisNameID), "ordering": a.AxisOrdering,
            }
        values = t.AxisValueArray.AxisValue if t.AxisValueArray else []
        for v in values:
            if v.Format == 4:
                where = ",".join(
                    f"{tags[r.AxisIndex]}={r.Value:g}"
                    for r in v.AxisValueRecord
                )
                entry = {}
            else:
                value = v.NominalValue if v.Format == 2 else v.Value
                where = f"{tags[v.AxisIndex]}={value:g}"
                entry = {
                    k: getattr(v, k) for k in ("LinkedValue", "RangeMinValue",
                                               "RangeMaxValue")
                    if hasattr(v, k)
                }
            entry.update(format=v.Format, flags=v.Flags,
                         name=_name(f, v.ValueNameID))
            out[f"value {where}"] = entry
        return out

    n = _compare_maps(report, "STAT", stat(font), stat(ref), "STAT")
    report.cover("STAT", n, "records")


# ---------------------------------------------------------------------------
# Fixed metrics tables


def _fields(f: Font, tag: str) -> dict:
    table = f.tt[tag]
    out = {}
    for k, v in sorted(vars(table).items()):
        if k in SKIP_FIELDS.get(tag, set()) or k.startswith("_"):
            continue
        if hasattr(v, "__dict__"):
            v = {kk: vv for kk, vv in vars(v).items()
                 if not kk.startswith("_")}
        out[k] = v
    return out


def check_metric_tables(font: Font, ref: Font, report: Report) -> None:
    """Compare `head`, `hhea`, `OS/2`, `post` field by field."""

    n = 0
    for tag in ("head", "hhea", "OS/2", "post"):
        if tag in font.tt and tag in ref.tt:
            n += _compare_maps(report, tag, _fields(font, tag),
                               _fields(ref, tag), tag)
        elif tag in font.tt or tag in ref.tt:
            _add(report, tag, "table", f"{tag} only in one font")
    report.cover("tables", n, "fields of head/hhea/OS/2/post")


def check_mvar_tags(font: Font, ref: Font, report: Report) -> None:
    """Compare which metrics MVAR varies; values are checked per location."""

    def tags(f: Font) -> set:
        if "MVAR" not in f.tt:
            return set()
        return {r.ValueTag for r in f.tt["MVAR"].table.ValueRecord}

    a, b = tags(font), tags(ref)
    for t in sorted(a ^ b):
        side = "font" if t in a else "reference"
        _add(report, "MVAR", t, f"MVAR varies {t!r} only in {side}",
             tag=t, side=side)
    report.cover("MVAR", len(a | b), "value tags")


def compare_metrics_at(font: Font, ref: Font, location_id: str,
                       found: dict[str, Difference]) -> int:
    """Compare every OpenType metric HarfBuzz knows at one location."""

    for tag in hb.OTMetricsTag:
        a, b = font.metric(tag), ref.metric(tag)
        if a == b:
            continue
        key = f"metrics:{tag.name.lower()}"
        diff = found.get(key)
        if diff is None:
            diff = found[key] = Difference(
                check="metrics", id=key,
                message=f"{tag.name.lower()} differs",
                detail={"metric": tag.name.lower()},
            )
        diff.locations.append({"location": location_id, "font": a,
                               "reference": b})
    return len(hb.OTMetricsTag)


# ---------------------------------------------------------------------------
# Layout registration and GDEF


def check_layout_features(font: Font, ref: Font, report: Report) -> None:
    """Compare which features each script and language system has."""

    def registered(f: Font) -> dict:
        out = {}
        for tag in ("GSUB", "GPOS"):
            if tag not in f.tt:
                continue
            t = f.tt[tag].table
            records = t.FeatureList.FeatureRecord
            for s in t.ScriptList.ScriptRecord:
                systems = [("dflt", s.Script.DefaultLangSys)] + [
                    (ls.LangSysTag.strip(), ls.LangSys)
                    for ls in s.Script.LangSysRecord
                ]
                for lang, ls in systems:
                    if ls is None:
                        continue
                    feats = sorted({records[i].FeatureTag
                                    for i in ls.FeatureIndex})
                    out[f"{tag} {s.ScriptTag}/{lang}"] = feats
            for rec in records:
                params = rec.Feature.FeatureParams
                if params is None:
                    continue
                info = {}
                for attr in ("UINameID", "FeatUILabelNameID",
                             "FeatUITooltipTextNameID", "SampleTextNameID",
                             "FirstParamUILabelNameID"):
                    nid = getattr(params, attr, None)
                    # 0 and 0xFFFF both mean "no name"; compilers differ.
                    if nid not in (None, 0, 0xFFFF):
                        info[attr] = _name(f, nid)
                chars = getattr(params, "Character", None)
                if chars:
                    info["characters"] = [f"U+{c:04X}" for c in chars]
                out[f"{tag} {rec.FeatureTag} params"] = info
        return out

    n = _compare_maps(report, "features", registered(font), registered(ref),
                      "features of")
    report.cover("features", n, "script/language systems and params")


def check_gdef(font: Font, ref: Font, gmap: GlyphMap,
               report: Report) -> None:
    """Compare GDEF glyph classes, mark classes and mark sets."""

    def gdef(f: Font):
        return f.tt["GDEF"].table if "GDEF" in f.tt else None

    gf, gr = gdef(font), gdef(ref)
    if gf is None or gr is None:
        if gf is not gr:
            _add(report, "GDEF", "table", "GDEF only in one font")
        return

    def classes(table, attr) -> dict[str, int]:
        cd = getattr(table, attr, None)
        return cd.classDefs if cd else {}

    names_f, names_r = font.glyph_order, ref.glyph_order
    pairs = [(names_f[f], names_r[r]) for f, r in gmap.f2r.items()]

    # Glyph classes: base, ligature, mark, component.
    cf, cr = classes(gf, "GlyphClassDef"), classes(gr, "GlyphClassDef")
    for nf, nr in pairs:
        if cf.get(nf, 0) != cr.get(nr, 0):
            _add(report, "GDEF", f"class:{nr}",
                 f"glyph class of {nr}: {cf.get(nf, 0)} != reference "
                 f"{cr.get(nr, 0)}", glyph={"font": nf, "reference": nr},
                 font=cf.get(nf, 0), reference=cr.get(nr, 0))

    # Mark attachment classes: numbers may differ, the grouping may not.
    mf, mr = classes(gf, "MarkAttachClassDef"), classes(gr,
                                                        "MarkAttachClassDef")
    votes: Counter = Counter((mf.get(nf, 0), mr.get(nr, 0))
                             for nf, nr in pairs)
    best: dict[int, int] = {}
    for (a, b), _ in votes.most_common():
        best.setdefault(a, b)
    for nf, nr in pairs:
        if best.get(mf.get(nf, 0)) != mr.get(nr, 0):
            _add(report, "GDEF", f"markattach:{nr}",
                 f"mark attachment class of {nr} groups differently",
                 glyph={"font": nf, "reference": nr})

    # Mark glyph sets, as sets of reference glyphs.
    def mark_sets(table, f2r) -> Counter:
        ms = getattr(table, "MarkGlyphSetsDef", None)
        if not ms:
            return Counter()
        out = Counter()
        for cov in ms.Coverage:
            out[frozenset(f2r(g) for g in cov.glyphs)] += 1
        return out

    sf = mark_sets(gf, lambda g: names_r[gmap.f2r.get(font.gid_of[g], 0)])
    sr = mark_sets(gr, lambda g: g)
    for s in (sf - sr):
        _add(report, "GDEF", f"markset:{min(s)}",
             f"mark glyph set of {len(s)} glyphs only in font",
             glyphs=sorted(s))
    for s in (sr - sf):
        _add(report, "GDEF", f"markset:{min(s)}",
             f"mark glyph set of {len(s)} glyphs only in reference",
             glyphs=sorted(s))

    # Ligature carets: present or not, per glyph.
    def carets(table) -> set[str]:
        lc = getattr(table, "LigCaretList", None)
        return set(lc.Coverage.glyphs) if lc else set()

    lf, lr = carets(gf), carets(gr)
    for nf, nr in pairs:
        if (nf in lf) != (nr in lr):
            _add(report, "GDEF", f"ligcaret:{nr}",
                 f"ligature carets of {nr} only in one font",
                 glyph={"font": nf, "reference": nr})
    report.cover("GDEF", len(pairs), "glyphs")
