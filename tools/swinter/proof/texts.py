"""The sample texts of a proof page.

Written for this project, so they carry no licence of their own. The
Ukrainian text leans on what Swinter cares about: ``ґ є і ї``, the
apostrophe in its three encodings, and the letters Stage 5 redraws.
"""

from __future__ import annotations

HERO = "Quartz Rag jiving · Їжак з’їв ґудзик"
"""The line of the compare box; the reader can type over it."""

WATERFALL = "Sphinx of quartz, Raj — Чуєш їх, доцю, га? 0123456789"
"""One line with both scripts, shown at every size of `SIZES`."""

SIZES = (72, 56, 44, 34, 26, 20, 17, 15, 13, 12, 11, 10, 9)
"""Waterfall sizes in CSS pixels, largest first."""

READING_SIZES = (20, 16, 13)
"""Sizes of the paragraphs in CSS pixels."""

PARAGRAPHS = (
    {
        "lang": "en",
        "label": "English",
        "text": (
            "A typeface earns trust in small things: the even colour of "
            "a paragraph, the rhythm of stems and bowls, figures that "
            "sit quietly in a line. Judge it here, at reading sizes. "
            "Watch the space around f, j, r, t and y; check the "
            "“quotes”, the (brackets), the dashes — and numbers such as "
            "1,024.75 or 3/4. Wolf, AVATAR, Tokyo, Kyiv, LVIV, fjord, "
            "queue, raffle, Tw, Yo, P., r,"
        ),
    },
    {
        "lang": "uk",
        "label": "Українська",
        "text": (
            "Гарнітура заслуговує на довіру в дрібницях: рівний колір "
            "абзацу, ритм штамбів і овалів, цифри, що спокійно стоять "
            "у рядку. Оцініть її тут, у розмірах для читання. "
            "Придивіться до літер ґ, є, і, ї, й та до апострофа: з’їзд, "
            "п’ять, об’єм, м’який, подвір’я, бур’ян. Жебракують "
            "філософи при ґанку церкви в Гадячі, ще й шатро їхнє п’яне "
            "знаємо. Київ, ЛЬВІВ, Харків, Їжак, Ґудзик, ГАЇ, «лапки», "
            "№ 7, 1 024,75 ₴."
        ),
    },
)
"""Paragraphs for the reading sizes."""

LINES = (
    {
        "lang": "uk",
        "label": "Apostrophes: U+02BC, U+2019, U+0027",
        "text": "зʼїзд  з’їзд  з'їзд   мʼята  м’ята  м'ята",
    },
    {
        "lang": "uk",
        "label": "Українська абетка",
        "text": "АБВГҐДЕЄЖЗИІЇЙКЛМНОПРСТУФХЦЧШЩЬЮЯ "
                "абвгґдеєжзиіїйклмнопрстуфхцчшщьюя",
    },
    {
        "lang": "en",
        "label": "Latin alphabet, figures",
        "text": "ABCDEFGHIJKLMNOPQRSTUVWXYZ abcdefghijklmnopqrstuvwxyz "
                "0123456789",
    },
)
"""Single lines shown large under the paragraphs."""


def all_text() -> str:
    """Return every sample character, to check a font covers them."""

    parts = [HERO, WATERFALL]
    parts += [p["text"] for p in PARAGRAPHS]
    parts += [line["text"] for line in LINES]
    return "".join(parts)
