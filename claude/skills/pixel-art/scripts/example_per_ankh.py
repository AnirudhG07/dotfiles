"""Worked example: "Per-Ankh", a 1984 computer in an Egyptian temple, as dithered VGA pixel art.

Run:  uv run --with pillow --with numpy python example_per_ankh.py [OUT.png]

The recipe: draw smooth shapes on a small canvas (437x620) -> c.dither(palette) over the picture area
-> draw crisp 1-bit details and bitmap text AFTER dithering -> c.render() upscales x4 nearest-neighbour.
"""

import sys
from pathlib import Path

import random

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from pixel import GENEVA, MONACO, VGA_EGYPT, PixelCanvas  # noqa: E402

NO = 10
SLUG = "per_ankh"
TITLE = "Per-Ankh"

GLYPHS = "/System/Library/Fonts/Supplemental/NotoSansEgyptianHieroglyphs-Regular.ttf"
GOLD, GOLD_DARK = (240, 192, 48), (140, 90, 20)
SAND, LIME, LIME_D = (242, 216, 152), (230, 220, 196), (154, 146, 130)
INK = (12, 10, 20)


def column(c: PixelCanvas, x, top, bottom, w=34):
    """A papyrus-bundle column with an open-flower capital, lit from the centre of the room."""
    left_lit = x > c.w / 2
    light, dark = (LIME, (70, 60, 50)) if left_lit else ((70, 60, 50), LIME)
    c.shade_poly([(x - w / 2, top + 40), (x + w / 2, top + 40), (x + w / 2, bottom), (x - w / 2, bottom)], light, dark)
    # bundle ribs
    for k in range(1, 4):
        xx = x - w / 2 + k * w / 4
        c.d.line((xx, top + 44, xx, bottom), fill=(110, 100, 85))
    # bands tying the bundle
    for yy in (top + 52, top + 60, top + 68):
        c.d.rectangle((x - w / 2 - 1, yy, x + w / 2 + 1, yy + 3), fill=(180, 60, 30))
    # open papyrus capital
    c.shade_poly([(x - w / 2, top + 40), (x - w * 1.0, top + 6), (x + w * 1.0, top + 6), (x + w / 2, top + 40)],
                 (60, 150, 60), (20, 80, 40))
    c.d.rectangle((x - w * 1.05, top, x + w * 1.05, top + 6), fill=(30, 70, 160))


def temple(c: PixelCanvas, y0, y1):
    c.vgradient((0, y0, c.w, y1), (20, 18, 34), (60, 46, 40))
    # back wall with faded painted inscriptions
    rnd = random.Random(4)
    f = ImageFont.truetype(GLYPHS, 14)
    signs = "𓀀𓁟𓂀𓃀𓄿𓅓𓆣𓇳𓈖𓉐𓊪𓋹𓌀𓍿𓎛𓏏𓐍𓂋𓇋𓊽"
    for row in range(7):
        y = y0 + 14 + row * 24
        c.d.line((40, y - 4, c.w - 40, y - 4), fill=(70, 58, 52))
        for k in range(18):
            c.d.text((50 + k * 19, y), rnd.choice(signs), font=f, fill=rnd.choice([(95, 80, 60), (85, 60, 70), (60, 70, 90)]))
    # shaft of light from a clerestory window
    shaft = Image.new("L", (c.w, y1 - y0), 0)
    ImageDraw.Draw(shaft).polygon([(170, 0), (260, 0), (330, y1 - y0), (120, y1 - y0)], fill=70)
    c.img.paste(Image.new("RGB", shaft.size, (255, 230, 160)), (0, y0), shaft)
    column(c, 40, y0 - 6, y1)
    column(c, c.w - 40, y0 - 6, y1)
    # floor
    c.vgradient((0, y1 - 70, c.w, y1), (90, 70, 50), (40, 30, 26))


def computer(c: PixelCanvas, cx, top):
    """An all-in-one carved from limestone, with an ankh where other machines put an apple."""
    W, H = 210, 230
    x0, x1 = cx - W // 2, cx + W // 2
    # case: front face lit, side in shadow
    c.shade_poly([(x0, top), (x1, top), (x1, top + H), (x0, top + H)], (250, 244, 228), LIME_D, axis="y")
    c.shade_poly([(x1, top + 6), (x1 + 16, top + 14), (x1 + 16, top + H - 4), (x1, top + H)], (150, 140, 120), (90, 84, 74))
    c.d.rectangle((x0, top, x1, top + H), outline=(80, 72, 60))
    # recessed screen bezel
    c.d.rectangle((x0 + 16, top + 14, x1 - 16, top + 150), fill=(150, 142, 126))
    c.d.rectangle((x0 + 22, top + 20, x1 - 22, top + 144), fill=(40, 40, 46))
    # chisel lines, papyrus slot, logo
    c.d.line((x0 + 4, top + 160, x1 - 4, top + 160), fill=(170, 160, 140))
    c.d.rectangle((cx + 20, top + 186, cx + 80, top + 192), fill=(60, 54, 46))
    c.d.rectangle((cx + 20, top + 186, cx + 80, top + 187), fill=(30, 26, 22))
    # stand
    c.shade_poly([(cx - 70, top + H), (cx + 70, top + H), (cx + 80, top + H + 10), (cx - 80, top + H + 10)],
                 (200, 190, 170), (120, 112, 96))
    screen = (x0 + 24, top + 22, x1 - 24, top + 142)
    return screen, (x0, x1, top, H)


def keyboard_and_mouse(c: PixelCanvas, cx, y):
    c.shade_poly([(cx - 120, y), (cx + 100, y), (cx + 112, y + 34), (cx - 132, y + 34)], (236, 228, 208), (150, 140, 120), axis="y")
    for row in range(3):
        for k in range(14):
            kx = cx - 112 + k * 15 + row * 4
            ky = y + 5 + row * 9
            c.d.rectangle((kx, ky, kx + 11, ky + 6), fill=(214, 204, 182))
            c.d.line((kx, ky + 6, kx + 11, ky + 6), fill=(130, 120, 104))
    c.d.rectangle((cx - 70, y + 32, cx + 40, y + 34), fill=(130, 120, 104))
    # the scarab mouse
    mx, my = cx + 140, y + 14
    c.d.line((mx, my - 10, mx - 6, y - 30, cx + 60, y - 34), fill=(30, 30, 30))
    c.shade_poly([(mx - 12, my - 6), (mx, my - 14), (mx + 12, my - 6), (mx + 12, my + 12), (mx, my + 18), (mx - 12, my + 12)],
                 (95, 224, 200), (14, 90, 80))
    c.d.line((mx, my - 8, mx, my + 16), fill=(10, 50, 45))
    c.d.ellipse((mx - 7, my - 18, mx + 7, my - 9), fill=(20, 90, 80))


def screen_ui(c: PixelCanvas, box):
    """PtahOS 1.0 in one bit, as crisp as the phosphor allows."""
    x0, y0, x1, y1 = box
    white, black = (255, 248, 232), INK
    d = c.d
    # desktop pattern: 50% grey of 1984
    for y in range(y0, y1):
        for x in range(x0, x1):
            c.img.putpixel((x, y), white if (x + y) % 2 else (150, 146, 140))
    f9 = ImageFont.truetype(GENEVA, 9)
    fg = ImageFont.truetype(GLYPHS, 11)
    # menu bar
    d.rectangle((x0, y0, x1, y0 + 11), fill=white)
    d.line((x0, y0 + 11, x1, y0 + 11), fill=black)
    d.text((x0 + 4, y0 - 1), "𓋹", font=fg, fill=black)
    mx = x0 + 18
    for m in ["File", "Edit", "Scroll", "Rites"]:
        d.text((mx, y0 + 1), m, font=f9, fill=black)
        mx += d.textlength(m, font=f9) + 8
    # a window: the scribe's open papyrus
    wx0, wy0, wx1, wy1 = x0 + 8, y0 + 20, x0 + 112, y0 + 100
    d.rectangle((wx0 + 2, wy0 + 2, wx1 + 2, wy1 + 2), fill=black)
    d.rectangle((wx0, wy0, wx1, wy1), fill=white, outline=black)
    for k in range(2, 10, 2):
        d.line((wx0 + 2, wy0 + k, wx1 - 2, wy0 + k), fill=black)
    d.rectangle((wx0 + 30, wy0 + 1, wx1 - 30, wy0 + 10), fill=white)
    d.text(((wx0 + wx1) / 2, wy0 + 6), "Scribe", font=f9, fill=black, anchor="mm")
    d.rectangle((wx0 + 4, wy0 + 2, wx0 + 10, wy0 + 8), fill=white, outline=black)
    d.line((wx0, wy0 + 11, wx1, wy0 + 11), fill=black)
    lines = ["𓋹𓊽𓂀 𓇳𓈖𓏏", "𓅓𓂋𓏏𓆑𓄿", "𓊪𓏏𓉔 𓋴𓂝𓈖𓐍"]
    for i, ln in enumerate(lines):
        d.text((wx0 + 6, wy0 + 14 + i * 15), ln, font=fg, fill=black)
    d.text((wx0 + 6, wy0 + 61), "life, stability,", font=f9, fill=black)
    d.text((wx0 + 6, wy0 + 70), "health  _", font=f9, fill=black)
    # desktop icons
    icons = [("Papyrus", y0 + 18), ("Nut", y0 + 46), ("Duat", y1 - 26)]
    ix = x1 - 24
    for name, iy in icons:
        if name == "Papyrus":
            d.rectangle((ix - 8, iy, ix + 8, iy + 12), fill=white, outline=black)
            d.ellipse((ix - 11, iy - 2, ix - 5, iy + 14), fill=white, outline=black)
            d.ellipse((ix + 5, iy - 2, ix + 11, iy + 14), fill=white, outline=black)
            for k in range(3):
                d.line((ix - 4, iy + 3 + k * 3, ix + 4, iy + 3 + k * 3), fill=black)
        elif name == "Nut":
            d.arc((ix - 12, iy, ix + 12, iy + 22), 180, 360, fill=black, width=3)
            for sx in (-6, 0, 6):
                d.point((ix + sx, iy + 5), fill=black)
        else:
            d.rectangle((ix - 7, iy, ix + 7, iy + 14), fill=white, outline=black)
            d.rectangle((ix - 3, iy + 5, ix + 3, iy + 14), fill=black)
            d.line((ix - 9, iy, ix + 9, iy), fill=black)
        tw = d.textlength(name, font=f9)
        d.rectangle((ix - tw / 2 - 1, iy + 16, ix + tw / 2 + 1, iy + 25), fill=white)
        d.text((ix, iy + 21), name, font=f9, fill=black, anchor="mm")
    # cursor: a tiny was-sceptre pointer
    px, py = x0 + 92, y0 + 64
    arrow = [(0, 0), (0, 10), (3, 7), (5, 12), (7, 11), (5, 6), (9, 6)]
    d.polygon([(px + a, py + b) for a, b in arrow], fill=white, outline=black)


def solid(mask):
    """Fill the inside of an outline drawing (flood the outside, keep the rest)."""
    m = mask.point(lambda v: 255 if v > 100 else 0).copy()
    ImageDraw.floodfill(m, (0, 0), 128)
    return m.point(lambda v: 0 if v == 128 else 255)


def cat(c: PixelCanvas, x, y):
    """Bastet's cat keeps the machine company: the hieroglyph E13, filled solid."""
    f = ImageFont.truetype(GLYPHS, 84)
    m = Image.new("L", (200, 200), 0)
    ImageDraw.Draw(m).text((100, 100), "𓃠", font=f, fill=255, anchor="mm")
    m = solid(m).crop((40, 40, 160, 160))
    c.img.paste(Image.new("RGB", m.size, (18, 14, 24)), (x - 60, y - 60), m)


def render(stem):
    c = PixelCanvas(437, 620, 4, bg=(12, 10, 20))
    temple(c, 92, 470)
    # desk
    c.shade_poly([(20, 420), (417, 420), (430, 452), (7, 452)], (138, 90, 36), (58, 36, 20), axis="y")
    c.d.rectangle((7, 452, 430, 460), fill=(40, 26, 14))
    screen, (x0, x1, top, H) = computer(c, 205, 168)
    keyboard_and_mouse(c, 205, 412)
    cat(c, 396, 388)
    # oil lamp
    c.d.ellipse((40, 404, 76, 418), fill=(184, 120, 50))
    c.d.polygon([(70, 406), (84, 400), (76, 412)], fill=(184, 120, 50))
    c.d.ellipse((79, 388, 89, 402), fill=(255, 240, 112))
    glow = Image.new("L", (90, 90), 0)
    ImageDraw.Draw(glow).ellipse((0, 0, 90, 90), fill=60)
    c.img.paste(Image.new("RGB", (90, 90), (255, 200, 90)), (39, 350), glow)

    c.dither(VGA_EGYPT, box=(0, 88, c.w, 470))

    # after dithering: crisp details
    screen_ui(c, screen)
    c.glyph(x0 + 34, top + 190, "𓋹", 26, GOLD_DARK)
    c.text(x0 + 52, top + 182, "Per-Ankh", INK, 9, GENEVA)
    c.text(x0 + 52, top + 192, "128K", (90, 84, 74), 9, GENEVA)

    # header, title, caption: the typography of a 1984 manual
    c.d.rectangle((0, 0, c.w, 13), fill=(30, 26, 50))
    c.text(6, 0, "CHAPTER IV . KA, THE DOUBLE", (200, 190, 170), 12, MONACO)
    c.text(c.w - 6, 0, f"PAGE {NO:02d}", (200, 190, 170), 12, MONACO, anchor="ra")
    c.big_text(c.w // 2, 22, "PER-ANKH", GOLD, 13, 4, MONACO, bold=True, shadow=(122, 26, 16))
    c.text(c.w // 2, 76, "the House of Life, now in every home . 1984", SAND, 12, GENEVA, anchor="ma")

    cap = ["The Per-Ankh, the House of Life, was the temple",
           "workshop where scribes copied, stored and taught",
           "every text in Egypt. Here it is the first computer",
           "a household could own. It shipped with one program:",
           "Scribe. Deleted files went to the Duat."]
    for i, ln in enumerate(cap):
        c.text(18, 474 + i * 14, ln, (220, 210, 190), 12, MONACO)
    c.text(c.w // 2, 552, "A personal computer is a house for your double.", (160, 150, 130), 9, GENEVA, anchor="ma")
    c.text(30, 572, "GIFT", (230, 190, 90), 11, MONACO)
    c.text(70, 572, "eyes, ears, a voice", (235, 226, 205), 11, MONACO)
    c.text(30, 586, "COST", (232, 92, 70), 11, MONACO)
    c.text(70, 586, "a house of life is also a house of watching", (232, 92, 70), 11, MONACO)
    c.text(c.w // 2, 606, "COMPUTERS TODAY, REIMAGINED WITH ANCIENT EGYPTIANS", (150, 140, 120), 9, GENEVA, anchor="ma")
    img = c.render()
    img.save(f"{stem}.png", dpi=(300, 300))
    return img


if __name__ == "__main__":
    out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path.cwd() / "per_ankh.png"
    render(out.with_suffix(""))
