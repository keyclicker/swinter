"""Sort the differences of a ``swinter diff`` report into kinds.

The report lists differences by the check that found them; a reader
wants them by what happened, in plain words: "mark now attaches",
"mark moved", "kerning across a dot below". Every difference lands in
exactly one group, so the group counts add up to the report's total.

Groups come in two tiers. Those with ``samples`` hold text to render
before and after; the others hold records (names, classes, table
fields) with nothing to look at.

Only the JSON of ``swinter diff`` is read (schema ``swinter-diff/1``),
never its Python objects.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from swinter.diff.report import is_private_use
from swinter.diff.report import is_removal as report_is_removal
from swinter.known import KnownCause

SCHEMA = "swinter-diff/1"

NBSP = 0xA0
"""Base for a combining mark shown alone."""

WRONG_SIDE_EM = 0.2
"""How far, in em, a mark may move against its Unicode class before it
is flagged: an "above" mark going down, a "below" mark going up."""

ABOVE = frozenset({214, 216, 228, 230, 232, 234})
BELOW = frozenset({202, 218, 220, 222, 233})
"""Canonical combining classes of marks drawn above and below."""

NO_PARTNER = "no next character shows it in a browser"

ISOLATED = ("set with each part's own features, others off: a browser "
            "draws it otherwise, the glyph rows show it")
"""Note on an isolated test (`swinter.diff.corpus.Run.spans`)."""
"""Note on a kerning sample without a partner: the pair kerns only with
characters a browser puts into another script run."""

EXAMPLES = 6
"""Large examples per group; the rest is one click away."""

Location = dict[str, float]

CodepointOf = Callable[[str], int | None]
"""Glyph name of the "after" font to the code point that maps to it."""

Partner = Callable[[list[int], dict[str, int], Location], int | None]
"""Finds a next character that shows a kerning difference after a text,
given its code points, features and the location."""


# ---------------------------------------------------------------------------
# Kinds


@dataclass(frozen=True)
class Kind:
    """A kind of difference, as the page words it.

    Attributes:
        id: Stable key, used in links.
        title: A few plain words.
        blurb: One line: what happened.
        tone: ``check`` (look here first), ``change`` or ``record``.
        samples: True if its items render as text, before and after.
        strong: True if the glyph itself changed, not how it combines.
    """

    id: str
    title: str
    blurb: str
    tone: str = "change"
    samples: bool = True
    strong: bool = False


SWITCH_REMOVED = "switch-removed"
"""Id prefix of the groups of removed switches, one per feature tag."""

TRIMMED = "trimmed"
"""Id prefix of the groups of a coverage trim's removals, one per
group of `trimmed.toml` (`swinter.trim`)."""

PROMOTED = "promoted"
"""Id prefix of the groups of switches made the default, one per set of
feature tags (`swinter.diff.promotions`)."""

REMOVAL_KEYS = frozenset({"features", "codepoints", "neighbours", "glyphs",
                          "alternates", "removals"})
"""Keys of ``follows_from`` that name a removal, not a promotion."""

ALTERNATES_ORDER = "alternates-order"
"""Id of the group of the ``alternates_order`` cause: alternate lists
that are right, walked otherwise."""

KINDS = (
    Kind(ALTERNATES_ORDER, "Alternates walked otherwise",
         "Open, with a cause: each letter's list of alternates is the "
         "expected one, glyph by glyph, and with the feature off the text "
         "is set as expected. Only which alternate a number reaches "
         "differs.", tone="check"),
    Kind("mark-side", "Mark on the wrong side?",
         "A mark drawn to sit above its letter moved down, or one drawn "
         "to sit below moved up. Look at these first.", tone="check"),
    Kind("glyphs", "Other glyphs",
         "The same text now picks other glyphs.", strong=True),
    Kind("outline", "Shape changed",
         "The outline of a glyph differs.", strong=True),
    Kind("advance", "Width changed",
         "A glyph takes more or less room.", strong=True),
    Kind("cmap", "Character added or removed",
         "Only one of the two fonts has a glyph for it.", strong=True),
    Kind("spacing", "Spacing changed",
         "The space between two glyphs differs: kerning or a "
         "positioning feature."),
    Kind("mark-attach", "Mark now attaches",
         "A combining mark that floated loose after its letter now "
         "sits on it."),
    Kind("mark-detach", "Mark no longer attaches",
         "A combining mark that sat on its letter now floats loose "
         "after it."),
    Kind("mark-move", "Mark moved",
         "A combining mark still attaches, at another place."),
    Kind("kern-mark", "Kerning across a mark",
         "A letter with a mark now kerns with the next letter, or "
         "stopped: the mark no longer blocks the pair, or blocks it now."),
    Kind("positioning", "Positioning values, glyph by glyph",
         "Kerning, mark and positioning values of the tables, compared "
         "glyph by glyph at every location, whether or not a tested "
         "text sets them. Each record is a glyph (the base, for marks) "
         "and what it is positioned with.", samples=False),
    Kind("metrics", "Line metrics",
         "Ascender, descender or other font-wide measures differ.",
         samples=False),
    Kind("glyphset", "Glyph added or removed",
         "A glyph has no counterpart in the other font.", samples=False),
    Kind("glyph-names", "Glyph names",
         "Internal names differ. Nothing renders differently.",
         tone="record", samples=False),
    Kind("alternates-shortened", "Alternate numbers shifted",
         "A feature that picks alternate shapes by number (aalt) lost "
         "some of them with the removed switches and glyphs. Its list "
         "got shorter, so the same number now names the next shape, or "
         "none. Each text, glyphs and positions, is set exactly as the "
         "reference sets it without the removals."),
    Kind("follows-removal", "Follows from the removals",
         "Tests that touch a removed glyph, character or switch: a pair "
         "or a mark beside a removed private-use character, a test whose "
         "glyph is gone. Each text, glyphs and positions, is set exactly "
         "as the reference sets it without the removals; each record "
         "names what it touches.",
         tone="record", samples=False),
)

TABLE_TITLES = {
    "name": "Names and version strings",
    "STAT": "Style attributes (STAT)",
    "GDEF": "Glyph classes (GDEF)",
    "fvar": "Axes and named instances (fvar)",
    "avar": "Axis mapping (avar)",
    "MVAR": "Varying metrics (MVAR)",
    "features": "Feature list",
}
"""Titles for checks on tables; others read "<check> table"."""

SHAPING_CHECKS = ("shaping", "kerning", "marks")


def _promoted_kind(tags: list[str], names: dict[str, str]) -> Kind:
    """Return the kind for the tests a promotion of ``tags`` explains."""

    shown = ", ".join(f"{t} ({names[t]})" if names.get(t) else t
                      for t in tags)
    return Kind(f"{PROMOTED}-{'-'.join(tags)}",
                f"Now the default: {shown}",
                "Before: the text as it was. After: the text as the "
                "reference set it with the switch on, glyph for glyph and "
                "position for position.")


def _cause_text(key: str, values: list[str],
                known: dict[str, KnownCause] | None) -> str:
    """One mechanism of a record's cause, as its item names it."""

    found = (known or {}).get(key)
    return (f"{found.title} ({found.issue}): " if found else "") \
        + ", ".join(values)


def _cause_kind(key: str, known: KnownCause | None) -> Kind:
    """Return the kind of an open difference with a known cause."""

    return Kind(f"cause-{key.replace('_', '-')}",
                known.title if known else key.replace("_", " "),
                f"{known.text} ({known.issue})" if known else "Open, with "
                "a cause the diff names.", tone="check")


def _switch_kind(tag: str, name: str) -> Kind:
    """Return the kind for the tests of one removed feature."""

    return Kind(f"{SWITCH_REMOVED}-{tag}",
                f"Switch {tag} removed" + (f": {name}" if name else ""),
                "Before: the text with the switch on, as it was. After: "
                "the switch is gone, and the text shows its default "
                "glyphs.")


def _table_kind(check: str) -> Kind:
    """Return the kind for a check that compares table records."""

    title = TABLE_TITLES.get(check, f"{check} table")
    return Kind(f"table-{check.replace('/', '')}", title,
                "Records in the font's tables differ. No glyph or "
                "position is involved.", tone="record", samples=False)


# ---------------------------------------------------------------------------
# Records


@dataclass
class Item:
    """One difference, ready for the page.

    Attributes:
        id: The difference id of the report.
        message: The report's one-line message.
        caption: Short label under a sample.
        text: What to render before and after; None if nothing can be.
        codepoints: Code points of the tested text, without `partner`.
        partner: Next character added to show a kerning difference.
        note: A caveat about the sample, shown with it.
        features: Features the test set, tag to value.
        lang: BCP 47 language of the test, None for the default.
        delta: Largest difference in font units, None if not measured.
        rank: Sort key, largest first.
        per_location: Delta per location of the report, 0 where equal.
        worst: Index of the location with the largest difference.
        other_glyphs: Per location of the report, 1 where the text
            picks other glyphs: a change no position delta measures.
        rows: Shaping output at `worst`, ``{"before": [...], "after":
            [...]}``, each row ``[glyph, kern, dx, dy]``.
        paths: Outlines at `worst` for a glyph without a code point.
        chars: Code points to mark as changed in the character set.
        cause: Index into the causes of the style, None if open.
        removal: What removal it is or follows from, in a line; such a
            difference is explained, though no rule accepts it.
        known: A cause the diff knows for an open difference, in a
            line: open still, but not unexplained.
    """

    id: str
    message: str
    caption: str = ""
    text: str | None = None
    codepoints: list[int] = field(default_factory=list)
    partner: int | None = None
    note: str = ""
    features: dict[str, int] = field(default_factory=dict)
    lang: str | None = None
    delta: float | None = None
    rank: float = 0.0
    per_location: list[float] = field(default_factory=list)
    worst: int | None = None
    other_glyphs: list[int] = field(default_factory=list)
    rows: dict[str, list[list[Any]]] | None = None
    paths: dict[str, Any] | None = None
    chars: list[int] = field(default_factory=list)
    cause: int | None = None
    removal: str = ""
    known: str = ""

    @property
    def open(self) -> bool:
        """True if neither an accept rule nor a removal explains it."""

        return self.cause is None and not self.removal

    def to_json(self) -> dict[str, Any]:
        """Return the item as compact JSON data, empty fields left out."""

        out: dict[str, Any] = {"id": self.id, "m": self.message}
        optional = {
            "cap": self.caption, "t": self.text, "cps": self.codepoints,
            "x": self.partner, "n": self.note, "f": self.features,
            "l": self.lang,
            "d": self.delta, "L": self.per_location, "w": self.worst,
            "G": self.other_glyphs if any(self.other_glyphs) else None,
            "rows": self.rows, "p": self.paths, "c": self.cause,
            "r": self.removal, "k": self.known,
        }
        out.update({k: v for k, v in optional.items()
                    if v not in (None, "", [], {})})
        return out


@dataclass
class Group:
    """All differences of one kind.

    Attributes:
        kind: What happened.
        title: The kind's title, made specific where the items allow,
            e.g. "Kerning across a dot below".
        items: The differences, most visible first.
        examples: Indices into `items` of the ones to show large.
        note: What the samples do not show, if anything, in a line.
        blurb: What happened, if the project says it better than the
            kind (`swinter.known`); empty for the kind's.
    """

    kind: Kind
    title: str
    items: list[Item] = field(default_factory=list)
    examples: list[int] = field(default_factory=list)
    note: str = ""
    blurb: str = ""

    @property
    def open(self) -> int:
        """Number of differences no accept rule explains."""

        return sum(1 for item in self.items if item.open)

    def to_json(self) -> dict[str, Any]:
        """Return the group as JSON data.

        ``causes`` are indices into `Grouped.causes`, as the ``c`` of
        each item is.
        """

        return {
            "id": self.kind.id,
            "title": self.title,
            "blurb": self.blurb or self.kind.blurb,
            "tone": self.kind.tone,
            "samples": self.kind.samples,
            "count": len(self.items),
            "open": self.open,
            "explained": sum(1 for item in self.items if item.removal),
            "known": sum(1 for item in self.items
                         if item.open and item.known),
            "note": self.note,
            "causes": sorted({i.cause for i in self.items
                              if i.cause is not None}),
            "examples": self.examples,
            "items": [item.to_json() for item in self.items],
        }


@dataclass
class Grouped:
    """The groups of one report, with what they share.

    Attributes:
        groups: Non-empty groups, in page order.
        causes: Distinct ``{"kind", "cause"}`` of the accept rules.
        changed: Code point to ``2`` (the glyph itself changed) or ``1``
            (it combines differently).
        by_check: Check of the report to the ids of the groups its
            differences went to, with how many each.
    """

    groups: list[Group]
    causes: list[dict[str, str]]
    changed: dict[int, int]
    by_check: dict[str, dict[str, int]]


# ---------------------------------------------------------------------------
# Grouping


def group_differences(
    report: dict[str, Any],
    upem: int = 1000,
    codepoint_of: CodepointOf | None = None,
    partner: Partner | None = None,
    to_bcp47: Callable[[str], str | None] | None = None,
    feature_names: dict[str, str] | None = None,
    known: dict[str, KnownCause] | None = None,
    trimmed: dict[str, str] | None = None,
) -> Grouped:
    """Sort every difference of ``report`` into a group.

    A difference that follows from a removal (``follows_from`` of
    `swinter.diff.removals`) leaves its kind: the test of a removed
    feature, switched on, goes to that switch's group, drawn first; the
    rest to one record, "Follows from the removals". Neither marks a
    character as changed: its default glyph is the same.

    Args:
        report: The JSON of ``swinter diff``.
        upem: Units per em of the fonts, for thresholds in em.
        codepoint_of: Looks up the code point of a glyph, to tell which
            mark moved. Without it, the cluster of the glyph is used.
        partner: Finds the next character for kerning samples. Without
            it they show the tested text alone.
        to_bcp47: Turns an OpenType language tag into BCP 47.
        feature_names: Tag to a name for people, for the titles of
            removed switches.
        known: How the project names the causes the diff knows, by
            mechanism: titles and texts of their groups.
        trimmed: A trim's group ids to their plain names, for the titles
            of what each took (``trimmed`` of the diff's records).

    Raises:
        ValueError: The report has another schema.
    """

    if report.get("schema") != SCHEMA:
        raise ValueError(f"not a {SCHEMA} report: {report.get('schema')!r}")

    locations = report.get("locations", [])
    index_of = {loc["id"]: i for i, loc in enumerate(locations)}
    builder = _Builder(locations, index_of, upem, codepoint_of, partner,
                       to_bcp47)

    by_kind: dict[str, Group] = {}
    by_check: dict[str, dict[str, int]] = {}
    causes: list[dict[str, str]] = []
    for diff in report.get("differences", []):
        kind, item = builder.build(diff)
        follows = diff.get("detail", {}).get("follows_from")
        cause = diff.get("detail", {}).get("cause", {})
        if follows and "promoted" in follows and not REMOVAL_KEYS & set(
                follows) and diff["check"] in (*SHAPING_CHECKS, "cmap"):
            kind = _promoted_kind(follows["promoted"], feature_names or {})
        elif follows and diff["check"] in SHAPING_CHECKS:
            kind = _removal_kind(diff["detail"], follows, feature_names or {})
            item.chars = []
        if is_removal(diff):
            item.removal = removal_text(diff)
            gid = diff.get("detail", {}).get("trimmed")
            if gid:
                kind = _trimmed_kind(gid, (trimmed or {}).get(gid, ""))
        elif cause.get("alternates_order"):
            kind = next(k for k in KINDS if k.id == ALTERNATES_ORDER)
            item.known = _order_text(cause)
            item.chars = []
        elif cause:
            key = next(iter(cause))  # the diff writes the main one first
            kind = _cause_kind(key, (known or {}).get(key))
            item.known = "; ".join(_cause_text(k, v, known)
                                   for k, v in cause.items())
        counts = by_check.setdefault(diff["check"], {})
        counts[kind.id] = counts.get(kind.id, 0) + 1
        accepted = diff.get("accepted")
        if accepted:
            cause = {"kind": accepted["kind"], "cause": accepted["cause"]}
            if cause not in causes:
                causes.append(cause)
            item.cause = causes.index(cause)
        group = by_kind.setdefault(kind.id, Group(kind, kind.title))
        group.items.append(item)

    order = {kind.id: i for i, kind in enumerate(KINDS)}
    groups = sorted(by_kind.values(), key=lambda g: (
        not g.kind.samples, not g.kind.id.startswith(PROMOTED),
        not g.kind.id.startswith("cause-"),
        not g.kind.id.startswith(TRIMMED),
        not g.kind.id.startswith(SWITCH_REMOVED),
        order.get(g.kind.id, len(order)), g.kind.id,
    ))

    changed: dict[int, int] = {}
    for group in groups:
        group.items.sort(key=lambda i: (not i.open, -i.rank, i.id))
        group.examples = _pick_examples(group)
        if group.kind.id == "kern-mark":
            group.title = _kern_mark_title(group)
        if group.kind.id == ALTERNATES_ORDER:
            _name_order_group(group, report, codepoint_of,
                              (known or {}).get("alternates_order"))
        for item in group.items:
            level = 2 if group.kind.strong or _glyph_changed(item) else 1
            for cp in item.chars:
                changed[cp] = max(changed.get(cp, 0), level)
    return Grouped(groups, causes, changed, by_check)


def _glyph_changed(item: Item) -> bool:
    """True if the item shows a character's own glyph changed, in a
    group whose kind does not say so: an outline or a width with a
    cause, a character mapped to another drawing (a promoted letter, a
    twin), or a single character set by default otherwise. A pair or a
    mark beside it only combines otherwise."""

    if item.id.startswith(("outline:", "advance:", "cmap:")):
        return True
    return item.id.startswith("shaping:") and not item.features \
        and len(item.codepoints) == 1


def _order_text(cause: dict[str, list[str]]) -> str:
    """One line on a difference of the ``alternates_order`` cause."""

    return (f"{' '.join(cause.get('features', []))} reaches other "
            "alternates by number, the lists are as expected: "
            + _shown_chars(cause["alternates_order"]))


def _name_order_group(group: Group, report: dict[str, Any],
                      codepoint_of: CodepointOf | None,
                      known: KnownCause | None) -> None:
    """Title the ``alternates_order`` group with its characters, say what
    the project knows of it, and note the lists of one."""

    chars = sorted({c for d in report.get("differences", [])
                    for c in d.get("detail", {}).get("cause", {}).get(
                        "alternates_order", [])})
    title = known.title if known else group.kind.title
    group.title = f"{title}: {_shown_chars(chars)}" if chars else title
    if known:
        group.blurb = f"{known.text} ({known.issue})"

    lists = report.get("summary", {}).get("removed", {}).get(
        "alternates", {})
    ends = sorted({n for v in lists.values() for n in v["past_end"]})
    if ends:
        cps = [codepoint_of(n) if codepoint_of else None for n in ends]
        shown = " ".join(chr(cp) if cp and not is_private_use(cp) else n
                         for cp, n in zip(cps, ends, strict=True))
        glyphs = "glyph" if len(ends) == 1 else "glyphs"
        group.note = (f"{len(ends)} {glyphs} whose list shrank to one "
                      "alternate give it at every number, also past the "
                      f"end of the list: {shown}.")


def _shown_chars(chars: list[str]) -> str:
    """Characters as they are, private-use ones as ``U+XXXX``."""

    return " ".join(f"U+{ord(c):04X}" if is_private_use(ord(c)) else c
                    for c in chars)


def is_removal(diff: dict[str, Any]) -> bool:
    """True for a removal or what follows from one: explained
    (`swinter.diff.report.is_removal`)."""

    return report_is_removal(diff["check"], diff.get("detail", {}))


def removal_text(diff: dict[str, Any]) -> str:
    """One line: what removal a difference is, or follows from."""

    detail = diff.get("detail", {})
    follows = detail.get("follows_from")
    if not follows:
        return f"trimmed: {detail['trimmed']}" if detail.get("trimmed") \
            else "removed"
    if set(follows) == {"promoted"}:
        return ("as the reference with " + ", ".join(follows["promoted"])
                + " on")
    return "; ".join(f"{key.replace('_', ' ')}: {', '.join(values)}"
                     for key, values in sorted(follows.items()))



def _trimmed_kind(gid: str, name: str) -> Kind:
    """The group of what a trim's group took: its characters and
    glyphs, which come back with it."""

    return Kind(f"{TRIMMED}-{gid}", f"Cut with {gid}: {name}" if name
                else f"Cut with {gid}",
                "Characters and glyphs trimmed.toml declares cut with this "
                "group, on purpose; they come back with "
                f"`restore_glyphs.py --group {gid}`.",
                tone="record", samples=False)


def _removal_kind(detail: dict[str, Any], follows: dict[str, list[str]],
                  names: dict[str, str]) -> Kind:
    """The group of a difference that follows from a removal."""

    tag = detail.get("feature")
    if detail.get("state") and tag in follows.get("features", []):
        return _switch_kind(tag, names.get(tag, ""))
    kind = "alternates-shortened" if "alternates" in follows \
        else "follows-removal"
    return next(k for k in KINDS if k.id == kind)


class _Builder:
    """Turns one difference record into its kind and item."""

    def __init__(self, locations, index_of, upem, codepoint_of, partner,
                 to_bcp47) -> None:
        self.locations = locations
        self.index_of = index_of
        self.upem = upem
        self.codepoint_of = codepoint_of
        self.partner = partner
        self.to_bcp47 = to_bcp47
        self.kinds = {kind.id: kind for kind in KINDS}

    def build(self, diff: dict[str, Any]) -> tuple[Kind, Item]:
        """Return the kind of ``diff`` and its item."""

        check = diff["check"]
        item = Item(id=diff["id"], message=diff.get("message", ""))
        detail = diff.get("detail", {})

        if check in SHAPING_CHECKS and "text" in detail:
            return self._shaping(diff, detail, item)
        if check in ("outline", "advance") and "glyph" in detail:
            return self._glyph(check, diff, detail, item)
        if check == "cmap" and "char" in detail:
            cp = ord(detail["char"])
            item.codepoints = item.chars = [cp]
            item.text = _standalone([cp])
            item.caption = f"{_caption([cp])}, only in " + (
                "after" if detail.get("side") == "font" else "before")
            return self.kinds["cmap"], item
        if check == "glyphset":
            names = diff["id"] == "glyphset:names"
            if names:
                pairs = detail.get("pairs", [])
                shown = ", ".join(f"{a} (was {b})" for a, b in pairs[:8])
                more = f", and {len(pairs) - 8} more" if len(pairs) > 8 else ""
                item.message = f"{item.message}: {shown}{more}"
            return self.kinds["glyph-names" if names else "glyphset"], item
        if check == "metrics":
            self._per_location(diff, item, lambda loc: abs(
                (loc.get("font") or 0) - (loc.get("reference") or 0)))
            return self.kinds["metrics"], item
        if check == "GPOS" and "glyph" in detail:
            cps = [int(cp[2:], 16) for cp in detail["glyph"]["codepoints"]]
            item.codepoints = item.chars = cps[:1]
            item.caption = detail["glyph"]["reference"]
            self._per_location(diff, item, _largest_cell)
            return self.kinds["positioning"], item
        return _table_kind(check), item

    # -- Shaping: marks, kerning, substitutions ------------------------------

    def _shaping(self, diff, detail, item) -> tuple[Kind, Item]:
        cps = [ord(ch) for ch in detail["text"]]
        item.codepoints = cps
        item.features = dict(detail.get("features") or {})
        language = detail.get("language")
        if language and language != "dflt" and self.to_bcp47:
            item.lang = self.to_bcp47(language)
        self._per_location(diff, item, lambda loc: loc.get("max_delta", 0))
        item.delta = detail.get("max_delta", item.delta)
        item.other_glyphs = [0] * len(self.locations)
        for loc in diff.get("locations", []):
            i = self.index_of.get(loc.get("location"))
            if i is not None and loc.get("kind") == "glyphs":
                item.other_glyphs[i] = 1
        item.chars = [cp for cp in cps if not _is_mark(cp)]

        worst = diff["locations"][self._worst_position(diff)]
        rows_a, rows_b = _rows(worst, "font"), _rows(worst, "reference")
        item.rows = {
            "before": [[r["glyph"], r["kern"], r["dx"], r["dy"]]
                       for r in rows_b],
            "after": [[r["glyph"], r["kern"], r["dx"], r["dy"]]
                      for r in rows_a],
        }

        kind = self._shaping_kind(detail, cps, rows_a, rows_b)
        item.text = _standalone(cps)
        item.caption = _caption(cps, item.features)
        if "spans" in detail:
            item.caption += " " + " | ".join(
                " ".join(f"{t}={v}" for t, v in sorted(span.items())) or "-"
                for span in detail["spans"])
            item.note = ISOLATED
        if kind == "kern-mark" and self.partner and item.worst is not None:
            coords = self.locations[item.worst]["coords"]
            item.partner = self.partner(cps, item.features, coords)
            if item.partner is not None:
                item.text += chr(item.partner)
                item.caption += f", then {_caption([item.partner])}"
            else:
                item.note = NO_PARTNER
        if kind == "glyphs":
            item.rank = float("inf")
            item.chars = _other_glyph_chars(diff, cps)
        return self.kinds[kind], item

    def _shaping_kind(self, detail, cps, rows_a, rows_b) -> str:
        """Name what happened in one tested text."""

        if detail.get("kind") == "glyphs" or len(rows_a) != len(rows_b):
            return "glyphs"
        has_mark = any(r["zeroed"] for r in rows_a + rows_b)
        if detail.get("kind") == "trailing":
            return "kern-mark"

        moved = [
            (a, b) for a, b in zip(rows_a, rows_b, strict=True)
            if (a["zeroed"] or b["zeroed"])
            and (abs(a["dx"] - b["dx"]) > 1 or abs(a["dy"] - b["dy"]) > 1)
        ]
        if not moved:
            return "kern-mark" if has_mark else "spacing"

        limit = WRONG_SIDE_EM * self.upem
        for a, b in moved:
            side = _side(self._mark_codepoint(a, cps))
            if side * (a["dy"] - b["dy"]) < -limit:
                return "mark-side"

        if any(b["dx"] == 0 and b["dy"] == 0 for _, b in moved):
            return "mark-attach"
        if any(a["dx"] == 0 and a["dy"] == 0 for a, _ in moved):
            return "mark-detach"
        return "mark-move"

    def _mark_codepoint(self, row, cps) -> int | None:
        """Return the code point of the mark in ``row``, if known."""

        if self.codepoint_of:
            name = row["glyph"]
            for candidate in (name, name.split(".")[0]):
                cp = self.codepoint_of(candidate)
                if cp is not None:
                    return cp
        cluster = row["cluster"]
        if 0 <= cluster < len(cps) and _is_mark(cps[cluster]):
            return cps[cluster]
        return None

    # -- Glyphs: outlines and advances ---------------------------------------

    def _glyph(self, check, diff, detail, item) -> tuple[Kind, Item]:
        glyph = detail["glyph"]
        cps = [int(cp[2:], 16) for cp in glyph.get("codepoints", [])]
        item.codepoints = cps[:1]
        item.chars = cps
        name = glyph.get("font") or glyph.get("reference") or "?"
        item.caption = _caption(cps[:1]) if cps else name
        if cps:
            item.text = _standalone(cps[:1])

        if check == "advance":
            self._per_location(diff, item, lambda loc: abs(
                loc.get("font", 0) - loc.get("reference", 0)))
            return self.kinds["advance"], item

        self._per_location(
            diff, item, lambda loc: loc.get("max_point_delta") or 0,
            rank=lambda loc: loc.get("ink_difference_units2", 0),
        )
        if not cps and item.worst is not None:
            worst = diff["locations"][self._worst_position(
                diff, "ink_difference_units2")]
            item.paths = _paths(worst)
        return self.kinds["outline"], item

    # -- Locations -----------------------------------------------------------

    def _per_location(self, diff, item, delta, rank=None) -> None:
        """Fill the per-location deltas, the worst location and rank."""

        values = [0.0] * len(self.locations)
        best = -1.0
        for loc in diff.get("locations", []):
            i = self.index_of.get(loc.get("location"))
            if i is None:
                continue
            values[i] = delta(loc)
            score = (rank or delta)(loc)
            if score > best:
                best, item.worst = score, i
        if diff.get("locations"):
            item.per_location = values
            item.delta = max(values, default=0)
            item.rank = max(best, 0.0)

    def _worst_position(self, diff, key: str = "max_delta") -> int:
        """Return the position in ``diff["locations"]`` with most change."""

        locations = diff["locations"]
        return max(range(len(locations)),
                   key=lambda i: locations[i].get(key) or 0)


# ---------------------------------------------------------------------------
# Helpers


def _largest_cell(location: dict[str, Any]) -> float:
    """Largest field difference of a positioning record at a location."""

    return max((abs(a - b) for _, values in location.get("cells", [])
                for name, (a, b) in values.items() if name != "attached"),
               default=0)


def _other_glyph_chars(diff: dict[str, Any], cps: list[int]) -> list[int]:
    """The characters of a tested text whose glyphs differ by name at
    some location: `T¡` set with another `¡` marks `¡` alone. A glyph
    that changed under its own name has a record of its own: `$` with
    another dot below it combines otherwise, its glyph is the same."""

    found: set[int] = set()
    for loc in diff.get("locations", []):
        by_side = [{}, {}]
        for names, side in zip(by_side, ("font", "reference"), strict=True):
            for row in _rows(loc, side):
                names.setdefault(row.get("cluster"), []).append(row["glyph"])
        for cluster in by_side[0].keys() | by_side[1].keys():
            if by_side[0].get(cluster) != by_side[1].get(cluster) \
                    and isinstance(cluster, int) and cluster < len(cps):
                found.add(cluster)
    return [cp for k, cp in enumerate(cps)
            if k in found and not _is_mark(cp)]


def _rows(location: dict[str, Any], side: str) -> list[dict[str, Any]]:
    """Return the shaping rows of one side as dicts keyed by column."""

    columns = location.get("columns", [])
    return [dict(zip(columns, row, strict=True))
            for row in location.get(side, [])]


def _paths(location: dict[str, Any]) -> dict[str, Any]:
    """Return both outlines of a location and the box around them."""

    before = location["reference"].get("path", "")
    after = location["font"].get("path", "")
    numbers = [float(tok) for tok in f"{before} {after}".split()
               if tok not in "MLQCZ"]
    xs, ys = numbers[0::2] or [0.0], numbers[1::2] or [0.0]
    return {"before": before, "after": after,
            "box": [min(xs), min(ys), max(xs), max(ys)]}


def _is_mark(cp: int) -> bool:
    return unicodedata.category(chr(cp)).startswith("M")


def _side(cp: int | None) -> int:
    """Return 1 for a mark drawn above, -1 for below, 0 if unknown."""

    if cp is None:
        return 0
    ccc = unicodedata.combining(chr(cp))
    return 1 if ccc in ABOVE else -1 if ccc in BELOW else 0


def _standalone(cps: list[int]) -> str:
    """Return the text to render, a lone mark put on a no-break space."""

    text = "".join(chr(cp) for cp in cps)
    return chr(NBSP) + text if cps and _is_mark(cps[0]) else text


def _caption(cps: list[int], features: dict[str, int] | None = None) -> str:
    """Label a text: ASCII as it is, the rest as ``U+XXXX``."""

    parts = [chr(cp) if 0x21 <= cp <= 0x7E else f"U+{cp:04X}" for cp in cps]
    for tag, value in sorted((features or {}).items()):
        parts.append(f"{tag}={value}")
    return " ".join(parts)


def _pick_examples(group: Group) -> list[int]:
    """Choose the items to show large: big and unlike each other.

    The largest difference per distinct set of marks comes first, so a
    group of 200 dot-below cases still shows its two cedilla ones; the
    remaining places go to the next largest.
    """

    if not group.kind.samples:
        return []
    if group.kind.tone == "check":
        return list(range(min(len(group.items), 2 * EXAMPLES)))

    showable = [i for i, item in enumerate(group.items) if not item.note]
    picked: list[int] = []
    seen: set[tuple[int, ...]] = set()
    for i in showable:
        marks = tuple(cp for cp in group.items[i].codepoints if _is_mark(cp))
        if marks not in seen:
            seen.add(marks)
            picked.append(i)
    picked = picked[:EXAMPLES]
    picked += [i for i in showable if i not in picked][
        :EXAMPLES - len(picked)]
    return sorted(picked)


def _kern_mark_title(group: Group) -> str:
    """Name the mark, if one mark is part of every item of the group.

    Marks are counted after canonical decomposition: a dot below is in
    the pair whether it was typed or is part of a precomposed letter.
    """

    def marks(item: Item) -> set[int]:
        text = "".join(chr(cp) for cp in item.codepoints)
        return {ord(ch) for ch in unicodedata.normalize("NFD", text)
                if _is_mark(ord(ch))}

    common = set.intersection(*(marks(item) for item in group.items))
    if len(common) != 1:
        return group.kind.title
    name = unicodedata.name(chr(common.pop()), "")
    name = name.removeprefix("COMBINING ").lower()
    article = "an" if name[:1] in "aeiou" else "a"
    return f"Kerning across {article} {name}" if name else group.kind.title
