"""The drawing surface: facts about pixels, no golden images."""

from __future__ import annotations

from pathlib import Path

import uharfbuzz as hb
from PIL import Image

from swinter.canvas import Canvas, Placer, text_box

RED = (255, 0, 0)
BLUE = (0, 0, 255)
WHITE = (255, 255, 255)


def _box(x0, y0, x1, y1):
    return [("M", ((x0, y0),)), ("L", ((x1, y0),)), ("L", ((x1, y1),)),
            ("L", ((x0, y1),)), ("Z", ())]


def test_layers_paint_in_order_where_their_shapes_are():
    canvas = Canvas(100, 60)
    canvas.layer("#ff0000").rect((10, 10, 50, 50))
    canvas.layer("#0000ff").rect((30, 10, 70, 50))
    image = canvas.render()

    assert image.size == (100, 60)
    assert image.getpixel((20, 30)) == RED
    assert image.getpixel((40, 30)) == BLUE  # the later layer wins
    assert image.getpixel((60, 30)) == BLUE
    assert image.getpixel((80, 30)) == WHITE
    assert image.getpixel((20, 55)) == WHITE


def test_y_runs_down_and_curves_are_filled():
    canvas = Canvas(100, 100)
    canvas.layer("#ff0000").circle((30, 20), 10)
    image = canvas.render()

    assert image.getpixel((30, 20)) == RED
    assert image.getpixel((30, 80)) == WHITE
    assert image.getpixel((38, 28)) == WHITE  # outside the round corner


def test_outline_rings_and_frames_are_hollow():
    canvas = Canvas(100, 100)
    layer = canvas.layer("#ff0000")
    layer.circle((30, 30), 20, outline=4)
    layer.rect((60, 10, 90, 40), outline=3)
    image = canvas.render()

    assert image.getpixel((30, 30)) == WHITE
    assert image.getpixel((30, 12)) == RED
    assert image.getpixel((75, 25)) == WHITE
    assert image.getpixel((61, 25)) == RED


def test_shapes_of_one_layer_do_not_darken_each_other():
    canvas = Canvas(60, 60)
    layer = canvas.layer("#000000", opacity=0.5)
    layer.rect((0, 0, 40, 40))
    layer.line((0, 20), (60, 20), 10)
    image = canvas.render()

    alone, crossed = image.getpixel((50, 20)), image.getpixel((20, 20))
    assert alone == crossed
    assert 120 <= alone[0] <= 135


def test_a_fill_keeps_the_winding_of_its_outline():
    inner = _box(20, 20, 40, 40)
    inner_reversed = [inner[0], *reversed(inner[1:4]), inner[4]]
    canvas = Canvas(60, 60)
    canvas.layer("#ff0000").fill(_box(0, 0, 60, 60) + inner_reversed)
    image = canvas.render()

    assert image.getpixel((10, 10)) == RED
    assert image.getpixel((30, 30)) == WHITE  # the counter


def test_clip_limits_a_layer():
    canvas = Canvas(100, 100)
    canvas.layer("#ff0000", clip=(20, 20, 60, 60)).circle((40, 40), 200)
    image = canvas.render()

    assert image.getpixel((40, 40)) == RED
    assert image.getpixel((10, 40)) == WHITE
    assert image.getpixel((70, 40)) == WHITE


def test_shapes_far_outside_the_canvas_are_fine():
    # A glyph at 200 pixels per unit reaches hundreds of thousands of
    # pixels beyond the picture.
    canvas = Canvas(50, 50)
    canvas.layer("#ff0000").fill(_box(-400_000, -400_000, 25, 400_000))
    image = canvas.render()

    assert image.getpixel((10, 25)) == RED
    assert image.getpixel((40, 25)) == WHITE


def test_dashes_leave_gaps():
    canvas = Canvas(100, 20)
    canvas.layer("#ff0000").line((0, 10), (100, 10), 4, dash=(10, 10))
    image = canvas.render()

    assert image.getpixel((5, 10)) == RED
    assert image.getpixel((15, 10)) == WHITE
    assert image.getpixel((25, 10)) == RED


def test_a_font_glyph_lands_at_its_origin_and_scale(make_font):
    path = make_font()
    font = hb.Font(hb.Face(path.read_bytes()))
    gid = font.get_nominal_glyph(ord("A"))  # a box, 20..260 x 0..700

    canvas = Canvas(200, 200)
    canvas.layer("#ff0000").glyph(font, gid, 0.2, (50, 180))
    image = canvas.render()

    assert image.getpixel((50 + 28, 180 - 70)) == RED
    assert image.getpixel((50 + 2, 180 - 70)) == WHITE   # left bearing
    assert image.getpixel((50 + 60, 180 - 70)) == WHITE  # right of it
    assert image.getpixel((50 + 28, 180 - 150)) == WHITE  # above it


def test_labels_are_drawn_and_measured():
    canvas = Canvas(200, 60)
    box = canvas.text((20, 20), "capHeight 1490", 14, "#000000")
    image = canvas.render()

    left, top, right, bottom = (round(v) for v in box)
    assert left >= 20 and right > left + 60
    inked = image.crop((left, top, right, bottom)).getbbox()
    assert inked is not None
    assert image.crop((right + 6, 0, 200, 60)).convert("L").getextrema() == (
        255, 255)
    assert box == text_box((20, 20), "capHeight 1490", 14)


def test_placer_keeps_labels_off_reserved_spots():
    placer = Placer((0, 0, 200, 100))
    placer.reserve((100, 30, 200, 50))  # right of the point is taken

    (x, y), anchor = placer.place((95, 40), "label", 12, 8, (1, 0))
    left, top, right, bottom = text_box((x, y), "label", 12, anchor)

    assert not (left < 200 and right > 100 and top < 50 and bottom > 30)
    assert placer.place((95, 40), "label", 12, 8, (1, 0)) != ((x, y), anchor)


def test_save_writes_a_png(tmp_path: Path):
    canvas = Canvas(40, 30, "#eeeeee")
    canvas.layer("#ff0000").rect((0, 0, 10, 10))
    out = tmp_path / "deep" / "picture.png"
    canvas.save(out)

    with Image.open(out) as image:
        assert image.format == "PNG"
        assert image.size == (40, 30)
        assert image.getpixel((5, 5)) == RED
