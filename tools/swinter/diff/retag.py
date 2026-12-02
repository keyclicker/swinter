"""Features the font renamed: the reference, its tags renamed to match.

A change may move a switch to another tag with its rules unchanged
(SW-113: `cv05` to `cv01`, `ss03` to `ss04`). Every test that sets the
new tag in the font must then be shaped in the reference with the old
one. `retagged` renames the reference's features once, in memory, so
the font and the reference name each switch alike: a test of `cv01`
sets the reference's old `cv05`, and its lookups and FeatureParams
(names resolved to text) are compared as one feature's.

Only the tags change: the lookups, their order, the name ids and every
other table stay the reference's. The renames apply at once, so tags
may trade places (`cv05` to `cv01` and `cv11` to `cv05`).
"""

from __future__ import annotations

import io

from fontTools.ttLib import TTFont

from .font import Font

Retag = dict[str, str]
"""Old tag of the reference to the font's new tag."""


def retagged(ref: Font, retag: Retag) -> Font:
    """``ref`` with its `GSUB` and `GPOS` features renamed by
    ``retag``, a font in memory. Tags the reference lacks are ignored,
    as with ``--promoted``: one ``--retag`` serves both styles, and the
    Italic has no single-storey `a`.

    Raises:
        ValueError: A new tag is one the reference keeps under its own
            name.
    """

    tt = TTFont(io.BytesIO(ref.data))
    tags = {rec.FeatureTag for table in ("GSUB", "GPOS") if table in tt
            for rec in tt[table].table.FeatureList.FeatureRecord}
    retag = {old: new for old, new in retag.items() if old in tags}
    if not retag:
        return ref
    taken = sorted((set(retag.values()) & tags) - retag.keys())
    if taken:
        raise ValueError(f"--retag: the reference keeps {taken}")

    for table in ("GSUB", "GPOS"):
        if table in tt:
            _rename(tt[table].table, retag)
    out = io.BytesIO()
    tt.save(out)
    return Font(ref.path, out.getvalue())


def _rename(table, retag: Retag) -> None:
    """Rename the features of one layout table and keep its feature list
    sorted by tag, as the specification asks: every index into it,
    from language systems and feature variations, follows."""

    records = table.FeatureList.FeatureRecord
    for rec in records:
        rec.FeatureTag = retag.get(rec.FeatureTag, rec.FeatureTag)
    order = sorted(range(len(records)),
                   key=lambda i: (records[i].FeatureTag, i))
    new_index = {old: new for new, old in enumerate(order)}
    table.FeatureList.FeatureRecord = [records[i] for i in order]

    for script in table.ScriptList.ScriptRecord:
        systems = [script.Script.DefaultLangSys] + [
            ls.LangSys for ls in script.Script.LangSysRecord]
        for ls in systems:
            if ls is None:
                continue
            ls.FeatureIndex = sorted(new_index[i] for i in ls.FeatureIndex)
            if ls.ReqFeatureIndex != 0xFFFF:
                ls.ReqFeatureIndex = new_index[ls.ReqFeatureIndex]
    variations = getattr(table, "FeatureVariations", None)
    for record in variations.FeatureVariationRecord if variations else ():
        for sub in record.FeatureTableSubstitution.SubstitutionRecord:
            sub.FeatureIndex = new_index[sub.FeatureIndex]


def parse(text: str) -> Retag:
    """Parse ``OLD=NEW,...`` of ``--retag``.

    Raises:
        ValueError: Not tag pairs, or two old tags given one new tag.
    """

    out: Retag = {}
    for part in filter(None, (p.strip() for p in text.split(","))):
        old, sep, new = part.partition("=")
        if not sep or len(old) != 4 or len(new) != 4 or old in out:
            raise ValueError(f"not OLD=NEW,...: {text!r}")
        out[old] = new
    if len(set(out.values())) != len(out):
        raise ValueError(f"two tags renamed to one: {text!r}")
    return out
