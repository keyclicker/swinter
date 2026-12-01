"""Checks on tables that do not need shaping.

Name ids from 256 up are numbered by the compiler, so they are compared
through what refers to them (`fvar`, `STAT`, feature names), never by
number.
"""

from __future__ import annotations

from collections import Counter
from typing import Any

import uharfbuzz as hb
from fontTools.ttLib.tables._g_l_y_f import USE_MY_METRICS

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
    "and shaping are compared instead, component depth and "
    "USE_MY_METRICS by the glyf check",
    "glyph order and glyph names: compilers name glyphs differently; "
    "glyphs are paired by behaviour",
    "GSUB/GPOS lookup structure: compared by shaping; every lookup must "
    "be reached by a test",
    "head.created/modified/checkSumAdjustment: build moment",
]

# FeatureParams fields that hold a name id; 0 and 0xFFFF both mean none.
PARAM_NAME_FIELDS = ("UINameID", "FeatUILabelNameID",
                     "FeatUITooltipTextNameID", "SampleTextNameID",
                     "FirstParamUILabelNameID")
NO_NAME = (0, 0xFFFF)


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


# Fields computed from the outlines' points, not set by the sources.
BBOX_FIELDS = {
    "head": {"xMin", "yMin", "xMax", "yMax"},
    "hhea": {"minLeftSideBearing", "minRightSideBearing", "xMaxExtent"},
}


def check_metric_tables(font: Font, ref: Font, report: Report,
                        bbox_tolerance: float | None = None) -> None:
    """Compare `head`, `hhea`, `OS/2`, `post` field by field.

    With ``bbox_tolerance`` (static fonts compared by shape), the
    `BBOX_FIELDS` may differ by that many units: they follow from the
    outlines, which may differ as much.
    """

    n, near = 0, 0
    for tag in ("head", "hhea", "OS/2", "post"):
        if tag not in font.tt or tag not in ref.tt:
            if tag in font.tt or tag in ref.tt:
                _add(report, tag, "table", f"{tag} only in one font")
            continue
        a, b = _fields(font, tag), _fields(ref, tag)
        if bbox_tolerance is not None:
            for key in BBOX_FIELDS.get(tag, ()):
                if a[key] != b[key] and abs(a[key] - b[key]) <= bbox_tolerance:
                    a[key] = b[key]
                    near += 1
        n += _compare_maps(report, tag, a, b, tag)
    extra = {} if bbox_tolerance is None else {
        "bbox_fields_within_shape_tolerance": near}
    report.cover("tables", n, "fields of head/hhea/OS/2/post", **extra)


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
    """Compare features per script and language system, and their params.

    FeatureParams (`ssXX` names, `cvXX` labels and characters) compare
    by meaning: name ids resolved to text, "no name" as None. How "no
    name" is written (0 or 0xFFFF) is a separate record per table,
    ``features:<table> params null name ids``, so accepting the encoding
    never hides a changed label.
    """

    def params_of(f: Font, params) -> dict:
        info: dict[str, Any] = {"type": type(params).__name__}
        for conv in params.getConverters():
            attr, value = conv.name, getattr(params, conv.name)
            if attr == "CharCount":
                continue
            if attr in PARAM_NAME_FIELDS:
                value = None if value in NO_NAME else _name(f, value)
            elif attr == "Character":
                value = [f"U+{c:04X}" for c in value]
            info[attr] = value
        return info

    def nulls_of(f: Font) -> dict:
        """``{"GSUB cv01 FeatUITooltipTextNameID": 0xFFFF, ...}``."""

        out = {}
        for tag in ("GSUB", "GPOS"):
            if tag not in f.tt:
                continue
            for rec in f.tt[tag].table.FeatureList.FeatureRecord:
                params = rec.Feature.FeatureParams
                for attr in PARAM_NAME_FIELDS:
                    value = getattr(params, attr, None)
                    if value in NO_NAME:
                        out[f"{tag} {rec.FeatureTag} {attr}"] = value
        return out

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
                if params is not None:
                    out[f"{tag} {rec.FeatureTag} params"] = params_of(
                        f, params)
        return out

    n = _compare_maps(report, "features", registered(font), registered(ref),
                      "features of")

    nf, nr = nulls_of(font), nulls_of(ref)
    for table in ("GSUB", "GPOS"):
        differ = sorted(k for k in nf.keys() | nr.keys()
                        if k.startswith(table) and nf.get(k) != nr.get(k))
        if differ:
            _add(report, "features", f"{table} params null name ids",
                 f"{table}: {len(differ)} FeatureParams name fields write "
                 "'no name' differently", count=len(differ),
                 fields={k: {"font": nf.get(k), "reference": nr.get(k)}
                         for k in differ})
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
    for side, only in (("font", sf - sr), ("reference", sr - sf)):
        for s in only:
            _add(report, "GDEF", f"markset:{side}:{min(s)}",
                 f"mark glyph set of {len(s)} glyphs only in {side}",
                 glyphs=sorted(s), side=side)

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


# ---------------------------------------------------------------------------
# glyf: composite structure


def check_glyf(font: Font, ref: Font, gmap: GlyphMap,
               report: Report) -> None:
    """Compare component depth per glyph and the USE_MY_METRICS flags.

    HarfBuzz draws composites already resolved, so outlines cannot show
    either. Depth matters to rasterizers and hinting; USE_MY_METRICS to
    software that takes advances from FreeType's glyph loader.
    """

    if "glyf" not in font.tt or "glyf" not in ref.tt:
        return
    df, dr = _component_depths(font), _component_depths(ref)
    names_f, names_r = font.glyph_order, ref.glyph_order
    pairs = [(names_f[f], names_r[r]) for f, r in gmap.f2r.items()]

    for nf, nr in pairs:
        if df[nf] != dr[nr]:
            _add(report, "glyf", f"depth:{nr}",
                 f"component depth of {nr}: {df[nf]} != reference "
                 f"{dr[nr]}", glyph={"font": nf, "reference": nr},
                 font=df[nf], reference=dr[nr])

    uf, ur = _use_my_metrics(font), _use_my_metrics(ref)
    only_f = sorted(nr for nf, nr in pairs if nf in uf and nr not in ur)
    only_r = sorted(nr for nf, nr in pairs if nf not in uf and nr in ur)
    if only_f or only_r:
        _add(report, "glyf", "use_my_metrics",
             f"USE_MY_METRICS on {len(uf)} composites, reference "
             f"{len(ur)}", font=len(uf), reference=len(ur),
             only_in_font=only_f, only_in_reference=only_r)
    report.cover("glyf", len(pairs), "glyphs",
                 max_component_depth={"font": max(df.values(), default=0),
                                      "reference": max(dr.values(),
                                                       default=0)})


def _component_depths(font: Font) -> dict[str, int]:
    """Glyph name -> component depth: 0 simple, 1 components of simple."""

    glyf = font.tt["glyf"]
    depth: dict[str, int] = {}

    def of(name: str) -> int:
        if name not in depth:
            g = glyf[name]
            depth[name] = 1 + max(
                (of(c.glyphName) for c in g.components), default=0
            ) if g.isComposite() else 0
        return depth[name]

    for name in font.glyph_order:
        of(name)
    return depth


def _use_my_metrics(font: Font) -> set[str]:
    """Glyphs with a component that sets USE_MY_METRICS."""

    glyf = font.tt["glyf"]
    return {
        name for name in font.glyph_order
        if glyf[name].isComposite()
        and any(c.flags & USE_MY_METRICS for c in glyf[name].components)
    }
