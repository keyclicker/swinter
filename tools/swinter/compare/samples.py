"""The sample texts and kerning pairs of a compare page.

English and Ukrainian come from the proof page (`swinter.proof.texts`),
so both pages read the same. The rest is written for this project and
carries no licence of its own: the other Cyrillic alphabets and Greek
lean on the letters a reference is opened for (`notes/reference-
fonts.md`).
"""

from __future__ import annotations

from swinter.proof import texts as proof_texts

english, ukrainian = proof_texts.PARAGRAPHS
apostrophes, ukrainian_alphabet, latin_alphabet = proof_texts.LINES

TEXTS = (
    {
        "id": "latin",
        "label": "Latin",
        "lang": "en",
        "lines": [
            "Quartz Rag jiving, a Raj Quiz",
            "Hamburgefonstiv RQaG 1234567890",
            latin_alphabet["text"],
        ],
        "paragraph": english["text"],
    },
    {
        "id": "ukrainian",
        "label": "Українська",
        "lang": "uk",
        "lines": [
            "Їжак з’їв ґудзик, її Київ, ЇЇ",
            apostrophes["text"],
            ukrainian_alphabet["text"],
        ],
        "paragraph": ukrainian["text"],
    },
    {
        "id": "cyrillic",
        "label": "Cyrillic",
        "lang": "und",
        "lines": [
            # Bulgarian, Serbian and Macedonian, Belarusian, Kazakh.
            "Жълт щъркел, вълк, зъб, дъжд, ябълка",
            "Љубав, њива, ђак, ћуп, џеп, јабука, ѓон, ќе, ѕвезда",
            "Ціхі вечар, шчыры сябар, у Мінску ўчора",
            "Әуе, ғылым, қала, жаңа, өзен, ұлт, үй, һәм",
            "ДЛЖКЯУЦЩЧФ длжкяуцщчф бвгзэю",
        ],
        "paragraph": (
            "Гарнитура шрифта проверяется в мелочах: ровный цвет абзаца, "
            "ритм штрихов и овалов, цифры, спокойно стоящие в строке. "
            "Длинный список: ёлка, съезд, объём, подъезд, шея, жюри, "
            "цапля, щука, эхо, чудо. Доклад, Лиля, Жук, Кий, Яма, Узел, "
            "ЦЕНТР, ЩИТ, № 5, 1 024,75 ₽."
        ),
    },
    {
        "id": "greek",
        "label": "Ελληνικά",
        "lang": "el",
        "lines": [
            "Ξεσκεπάζω την ψυχοφθόρα βδελυγμία",
            "Άνθρωπος, Ελλάδα, ΑΘΗΝΑ, ώρα, ήλιος, εύκολο",
            "ΑΒΓΔΕΖΗΘΙΚΛΜΝΞΟΠΡΣΤΥΦΧΨΩ αβγδεζηθικλμνξοπρσςτυφχψω "
            "άέήίόύώ ϊϋΐΰ",
        ],
        "paragraph": (
            "Μια γραμματοσειρά κερδίζει την εμπιστοσύνη στα μικρά: στο "
            "ομοιόμορφο χρώμα της παραγράφου, στον ρυθμό των κορμών και "
            "των καμπυλών, στα ψηφία που κάθονται ήσυχα στη γραμμή. "
            "Κρίνετέ την εδώ, στα μεγέθη της ανάγνωσης. Αθήνα, ΘΕΣΣΑΛΟΝΙΚΗ, "
            "Ύδρα, Ώρα, «εισαγωγικά», 1.024,75 €."
        ),
    },
)
"""The text sets of the page: a few lines to set large, and a
paragraph for reading sizes."""

PAIRS = (
    {
        "label": "Latin capitals",
        "pairs": "AV AT AY AW VA WA YA TA LT LY LV FA PA KO RV RT RY DY "
                 "OV OA",
    },
    {
        "label": "Latin, capital and lowercase",
        "pairs": "To Ty Te Tr Ta Yo Ya Ye Vo Va We Wo Fa Fo Pa Ky Ke Ra Rj",
    },
    {
        "label": "Latin lowercase",
        "pairs": "rv ry ra rn fa fo ff fi ty vo wo yo ke xe av aj gj",
    },
    {
        "label": "Punctuation and figures",
        "pairs": "r. r, f. y. y, T. V. P. F, L’ A’ ’s ‘A f’ f) (j “A T- -T "
                 "11 17 71 74",
    },
    {
        "label": "Cyrillic",
        "pairs": "ГА ГД Гд Го Га ТА Та То Ту УА Уд Ул РА Рд ЧА АУ АТ АЧ ЬТ "
                 "ЬУ ЬЯ ъя ьт г. т. у, Ґа",
    },
    {
        "label": "Ukrainian ї",
        "pairs": "її ЇЇ Її ії Ії ʼї ’ї 'ї «ї ї» гї її,",
    },
    {
        "label": "Greek",
        "pairs": "ΑΥ ΑΤ ΑΔ ΥΑ ΤΑ ΔΟ ΟΥ Γα Τα Υα Το Ρα Λυ γα τα ρ.",
    },
)
"""Kerning pairs by group, each a string of pairs between spaces. Pairs
that most fonts kern, and the ones around ``ї`` that Swinter cares
about (SW-20)."""


def all_pairs(extra: list[str]) -> list[dict]:
    """Return the groups of pairs as lists, with ``extra`` as one more.

    Args:
        extra: Pairs given on the command line, each a string of pairs
            between spaces.
    """

    groups = [{"label": g["label"], "pairs": g["pairs"].split()}
              for g in PAIRS]
    own = [pair for text in extra for pair in text.split()]
    if own:
        groups.append({"label": "Yours", "pairs": own})
    return groups
