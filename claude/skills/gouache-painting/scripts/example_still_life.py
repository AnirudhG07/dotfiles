"""For Vanshika Di: a gouache still life of her world.

A deep teal wall with a marigold-and-mango-leaf toran; her two photographs hung in gilded frames with
brass plaques; a counter with a frosted celebration cake crowned in marigolds, lit clay diyas, a hamper,
truffles and rose petals. Painted with the booklet's brush engine; photos stay crisp inside the frames.
Run:  uv run --with pillow --with numpy python example_still_life.py PHOTO_DIR [OUT.png] [--repaint]
      (PHOTO_DIR holds 1.png and 2.png; the painted layer is cached as _painted.png next to OUT)
"""

import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

sys.path.insert(0, str(Path(__file__).resolve().parent))
from brush import brush_line, dab, edges, mottle, paint, weave  # noqa: E402

ARGS = [a for a in sys.argv[1:] if not a.startswith("--")]
IMAGES = Path(ARGS[0]) if ARGS else Path.cwd()
OUT = Path(ARGS[1]) if len(ARGS) > 1 else Path.cwd() / "still-life.png"
W, H = 2160, 2700
CX = W // 2

SUP = "/System/Library/Fonts/Supplemental/"
SNELL = SUP + "SnellRoundhand.ttc"
DIDOT = SUP + "Didot.ttc"
OPTIMA = "/System/Library/Fonts/Optima.ttc"

TEAL_TOP, TEAL_LOW = (30, 78, 82), (20, 54, 60)
MARIGOLD, SAFFRON = (246, 168, 34), (232, 112, 26)
LEAF = (62, 120, 58)
GILT, GILT_DARK, GILT_LIGHT = (196, 150, 66), (140, 98, 40), (236, 200, 120)
CREAM = (250, 240, 222)
FROSTING = (250, 240, 228)
ROSE = (200, 54, 76)
CHOC = (74, 40, 30)
WOOD, WOOD_DARK = (110, 64, 40), (64, 36, 26)
CLAY = (176, 92, 54)
BRASS = (204, 156, 72)

COUNTER, FRONT, BASE = 1900, 2040, 1985

# frames: (centre x, centre y, photo width, photo file, plaque)
FRAMES = [(600, 1060, 820, "1.png", "the boss of Bakeasso"),
          (1600, 1080, 560, "2.png", "grace & gratitude")]
BORDER = 64

TIERS = [(270, 210), (190, 180)]
STAND_TOP = BASE - 80


def gradient(top, bottom, y0, y1, w=W):
    t = np.linspace(0, 1, y1 - y0, dtype=np.float32)[:, None, None]
    c = np.asarray(top, np.float32) * (1 - t) + np.asarray(bottom, np.float32) * t
    return Image.fromarray(np.broadcast_to(c, (y1 - y0, w, 3)).astype(np.uint8))


def photo_size(pw, name):
    im = Image.open(IMAGES / name)
    return pw, int(pw * im.height / im.width)


def frame_box(cx, cy, pw, name):
    pw, ph = photo_size(pw, name)
    return (cx - pw // 2, cy - ph // 2, cx + pw // 2, cy + ph // 2)


def tier_boxes():
    y, out = STAND_TOP, []
    for hw, h in TIERS:
        out.append((CX - hw, y - h, CX + hw, y))
        y -= h
    return out


def reference():
    img = Image.new("RGB", (W, H))
    img.paste(gradient(TEAL_TOP, TEAL_LOW, 0, COUNTER), (0, 0))
    rng = np.random.default_rng(3)
    # warm lamplight falling on the wall from the diyas and the cake (mixed paint, a lighter teal)
    lit = Image.new("L", (W, H), 0)
    ImageDraw.Draw(lit).ellipse((CX - 1100, 900, CX + 1100, 2300), fill=110)
    img.paste((70, 104, 96), (0, 0), lit.filter(ImageFilter.GaussianBlur(200)))
    top = Image.new("L", (W, H), 0)
    ImageDraw.Draw(top).ellipse((CX - 900, -200, CX + 900, 800), fill=90)
    img.paste((48, 98, 100), (0, 0), top.filter(ImageFilter.GaussianBlur(160)))
    d = ImageDraw.Draw(img)

    # damask-like wall pattern, faint
    for y in range(260, COUNTER - 60, 180):
        for x in range(90 + (y // 180 % 2) * 90, W, 180):
            d.ellipse((x - 14, y - 22, x + 14, y + 22), fill=(40, 90, 94))

    # gilded frames, with a dark inner bevel
    for cx, cy, pw, name, _ in FRAMES:
        x0, y0, x1, y1 = frame_box(cx, cy, pw, name)
        d.rectangle((x0 - BORDER, y0 - BORDER, x1 + BORDER, y1 + BORDER), fill=GILT)
        d.rectangle((x0 - BORDER, y0 - BORDER, x1 + BORDER, y0 - BORDER + 18), fill=GILT_LIGHT)
        d.rectangle((x0 - BORDER, y1 + BORDER - 18, x1 + BORDER, y1 + BORDER), fill=GILT_DARK)
        d.rectangle((x0 - 18, y0 - 18, x1 + 18, y1 + 18), fill=GILT_DARK)
        d.rectangle((x0 - 8, y0 - 8, x1 + 8, y1 + 8), fill=(236, 226, 204))      # mount
        # brass plaque
        d.rectangle((cx - 230, y1 + BORDER + 40, cx + 230, y1 + BORDER + 110), fill=BRASS)

    # counter: dark wood top and front
    img.paste(gradient((120, 74, 46), (98, 58, 36), COUNTER, FRONT), (0, COUNTER))
    img.paste(gradient(WOOD, WOOD_DARK, FRONT, H), (0, FRONT))
    d = ImageDraw.Draw(img)
    d.rectangle((0, FRONT - 8, W, FRONT + 10), fill=(150, 98, 60))
    for k in range(10):
        y = FRONT + 50 + k * 64
        d.line([(0, y), (W, y + rng.normal(0, 3))], fill=(84, 48, 32), width=4)
    sh = Image.new("L", (W, H), 0)
    sd = ImageDraw.Draw(sh)
    for x, hw in ((CX, 340), (330, 220), (1850, 190)):
        sd.ellipse((x - hw, BASE - 24, x + hw, BASE + 36), fill=130)
    img.paste((60, 34, 26), (0, 0), sh.filter(ImageFilter.GaussianBlur(16)))
    d = ImageDraw.Draw(img)

    # cake stand (brass) and the cake
    d.polygon([(CX - 80, BASE), (CX + 80, BASE), (CX + 30, STAND_TOP + 20), (CX - 30, STAND_TOP + 20)], fill=BRASS)
    d.ellipse((CX - 330, STAND_TOP - 8, CX + 330, STAND_TOP + 36), fill=(222, 178, 92))
    for i, (x0, y0, x1, y1) in enumerate(tier_boxes()):
        d.rectangle((x0, y0, x1, y1), fill=FROSTING)
        d.rectangle((x1 - (x1 - x0) * .24, y0, x1, y1), fill=(228, 214, 204))    # shaded side
        d.rectangle((x0, y0, x0 + (x1 - x0) * .07, y1), fill=(236, 224, 214))
        d.ellipse((x0, y0 - 26, x1, y0 + 26), fill=(255, 248, 238))             # top surface
        band = y0 + (y1 - y0) * .55
        d.rectangle((x0, band, x1, band + 16), fill=GILT)                       # gold ribbon

    # hamper (left)
    hx = 330
    d.rectangle((hx - 130, BASE - 300, hx - 40, BASE - 120), fill=(100, 52, 34))
    d.rectangle((hx - 30, BASE - 330, hx + 60, BASE - 120), fill=(240, 222, 170))
    d.rectangle((hx - 36, BASE - 350, hx + 66, BASE - 322), fill=GILT)
    d.rectangle((hx + 70, BASE - 270, hx + 160, BASE - 120), fill=ROSE)
    d.polygon([(hx - 220, BASE - 190), (hx + 220, BASE - 190), (hx + 180, BASE), (hx - 180, BASE)], fill=(184, 132, 74))
    d.arc((hx - 210, BASE - 500, hx + 210, BASE - 70), 190, 350, fill=(150, 104, 56), width=24)

    # truffle box (right)
    bx, bw, bh = 1850, 180, 120
    d.rectangle((bx - bw, BASE - bh, bx + bw, BASE), fill=(52, 30, 24))
    d.rectangle((bx - bw, BASE - bh, bx + bw, BASE - bh + 18), fill=GILT)

    # clay diyas
    for x in DIYAS:
        d.chord((x - 62, BASE - 70, x + 62, BASE + 10), 0, 180, fill=CLAY)
        d.ellipse((x - 62, BASE - 48, x + 62, BASE - 26), fill=(120, 58, 36))
    return mottle(img, seed=4, amount=.10, scale=120, hue=.12)


DIYAS = [620, 720, 1440, 1540]


def marigold(img, x, y, r, seed):
    dab(img, x, y, r, SAFFRON if seed % 3 == 0 else MARIGOLD, seed=seed)
    dab(img, x - r * .25, y - r * .25, r * .5, (255, 204, 80), seed=seed + 1, alpha=200)


def toran(img):
    """Marigold swags with mango leaves, and strands hanging between them."""
    rng = np.random.default_rng(5)
    swags = 5
    for s in range(swags):
        x0, x1 = s * W / swags, (s + 1) * W / swags
        for t in np.linspace(0, 1, 34):
            x = x0 + (x1 - x0) * t
            y = 60 + 120 * math.sin(math.pi * t)
            marigold(img, x + rng.normal(0, 3), y + rng.normal(0, 3), 22, seed=int(s * 100 + t * 90))
        mx = (x0 + x1) / 2
        for k in range(5):                                # mango leaves along the bottom of the swag
            lx = mx + (k - 2) * 46
            ly = 60 + 120 * math.sin(math.pi * ((lx - x0) / (x1 - x0))) + 24
            brush_line(img, [(lx, ly), (lx + 4, ly + 50), (lx, ly + 92)], 22, LEAF, seed=s * 10 + k)
            brush_line(img, [(lx, ly + 6), (lx + 1, ly + 86)], 2, (40, 86, 40), seed=s * 10 + k + 5, alpha=180)
    for s in (0, 1, 4, 5):                                # hanging strands (none over the lettering)
        x = s * W / swags
        for k in range(9):
            marigold(img, x + rng.normal(0, 2), 70 + k * 40, 20, seed=500 + s * 20 + k)
        marigold(img, x, 70 + 9 * 40 + 10, 14, seed=600 + s)


def flame(img, x, y, s, seed):
    dab(img, x, y, 14 * s, (240, 128, 30), seed=seed)
    dab(img, x, y + 2, 8 * s, (255, 220, 120), seed=seed + 1)
    dab(img, x, y - 14 * s, 6 * s, (246, 160, 50), seed=seed + 2, alpha=220)


def finish(img):
    rng = np.random.default_rng(11)
    toran(img)
    boxes = tier_boxes()
    for i, (x0, y0, x1, y1) in enumerate(boxes):
        for x in np.arange(x0 + 14, x1, 24):              # piped pearls along the base
            dab(img, x, y1 - 6, 10, (255, 250, 242), seed=int(x) + i * 1000, alpha=240)
        brush_line(img, [(x0, y0), (x0, y1)], 3, (170, 140, 130), seed=40 + i, alpha=150)
        brush_line(img, [(x1, y0), (x1, y1)], 3, (150, 120, 110), seed=50 + i, alpha=150)
    # marigold crown and rose buds on the top tier
    tx0, ty0, tx1, _ = boxes[1]
    for k, x in enumerate(np.linspace(tx0 + 30, tx1 - 30, 7)):
        marigold(img, x, ty0 - 6 + (k % 2) * 8, 26, seed=700 + k)
    for k, x in enumerate(np.linspace(tx0 + 60, tx1 - 60, 4)):
        dab(img, x, ty0 + 12, 14, ROSE, seed=720 + k)
    # marigolds around the bottom tier's ribbon
    bx0, by0, bx1, by1 = boxes[0]
    for k, x in enumerate(np.linspace(bx0 + 40, bx1 - 40, 6)):
        marigold(img, x, by0 + (by1 - by0) * .55 + 8, 18, seed=760 + k)
    # three tall candles
    d = ImageDraw.Draw(img)
    for k, x in enumerate((CX - 70, CX, CX + 70)):
        top = ty0 - 150 - (24 if k == 1 else 0)
        d.rectangle((x - 11, top, x + 11, ty0 - 16), fill=CREAM)
        for s in range(int(top), int(ty0 - 16), 26):
            d.polygon([(x - 11, s), (x + 11, s + 10), (x + 11, s + 18), (x - 11, s + 8)], fill=GILT)
        brush_line(img, [(x, top), (x, top - 14)], 3, (50, 30, 20), seed=800 + k)
        flame(img, x, top - 32, 1.0, seed=810 + k * 5)
    # diya flames
    for k, x in enumerate(DIYAS):
        flame(img, x + 40, BASE - 66, .9, seed=900 + k * 5)
    # truffles
    bx, bw, bh = 1850, 180, 120
    for r in range(2):
        for c in range(4):
            x, y = bx - 128 + c * 86, BASE - bh + 50 + r * 46
            dab(img, x, y, 28, (66, 34, 26) if (r + c) % 2 else (104, 60, 40), seed=200 + r * 10 + c)
            dab(img, x - 8, y - 8, 6, GILT_LIGHT, seed=220 + r * 10 + c, alpha=210)
    # hamper bow and weave
    hx = 330
    for ang in (-.5, .5):
        brush_line(img, [(hx, BASE - 190), (hx + 180 * math.sin(ang), BASE - 240), (hx + 220 * math.sin(ang), BASE - 180)],
                   26, ROSE, seed=int(ang * 10) + 300)
    dab(img, hx, BASE - 192, 24, (150, 30, 54), seed=310)
    for k in range(14):
        y = BASE - 180 + k * 13
        brush_line(img, [(hx - 214 + k * 3, y), (hx + 214 - k * 3, y)], 3, (140, 96, 50), seed=320 + k, alpha=170)
    # rose petals on the counter
    for k in range(70):
        x, y = rng.uniform(80, W - 80), rng.uniform(COUNTER + 30, FRONT - 20)
        if abs(x - CX) < 330 and y < BASE + 30:
            continue
        dab(img, x, y, rng.uniform(7, 12), ROSE if k % 3 else (230, 110, 120), seed=1000 + k, alpha=230)
    # gilt highlights along the frames
    for cx, cy, pw, name, _ in FRAMES:
        x0, y0, x1, y1 = frame_box(cx, cy, pw, name)
        brush_line(img, [(x0 - BORDER + 6, y0 - BORDER + 8), (x1 + BORDER - 6, y0 - BORDER + 8)], 5, (250, 226, 160), seed=cx, alpha=200)
        brush_line(img, [(x0 - BORDER + 8, y0 - BORDER + 6), (x0 - BORDER + 8, y1 + BORDER - 6)], 5, (240, 210, 140), seed=cx + 1, alpha=180)
        for k in range(int((x1 - x0) / 40)):              # beaded moulding
            dab(img, x0 - 30 + k * 40, y0 - 30, 6, GILT_LIGHT, seed=cx + 10 + k, alpha=200)
            dab(img, x0 - 30 + k * 40, y1 + 30, 6, GILT_DARK, seed=cx + 400 + k, alpha=200)
    return img


def place_photos(img):
    for cx, cy, pw, name, _ in FRAMES:
        x0, y0, x1, y1 = frame_box(cx, cy, pw, name)
        im = Image.open(IMAGES / name).convert("RGB")
        im = ImageOps.fit(im, (x1 - x0, y1 - y0), Image.LANCZOS).filter(ImageFilter.UnsharpMask(1.6, 70, 2))
        img.paste(im, (x0, y0))
        # inner shadow from the frame
        sh = Image.new("L", (x1 - x0, y1 - y0), 0)
        ImageDraw.Draw(sh).rectangle((0, 0, x1 - x0 - 1, y1 - y0 - 1), outline=255, width=14)
        sh = sh.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * .55))
        img.paste((40, 26, 16), (x0, y0), sh)
    return img


def spaced(d, xy, s, font, track, fill):
    x, y = xy
    total = sum(font.getlength(c) for c in s) + track * (len(s) - 1)
    x -= total / 2
    for c in s:
        d.text((x, y), c, font=font, fill=fill, anchor="lm")
        x += font.getlength(c) + track


def typeset(img):
    d = ImageDraw.Draw(img)
    spaced(d, (CX, 330), "ON HER BIRTHDAY", ImageFont.truetype(DIDOT, 44), 14, GILT_LIGHT)
    d.text((CX, 480), "Vanshika Di", font=ImageFont.truetype(SNELL, 240, index=2), fill=CREAM, anchor="mm")
    d.text((CX, 640), "who turns flour, sugar and faith into joy", font=ImageFont.truetype(DIDOT, 60, index=1),
           fill=(236, 216, 180), anchor="mm")
    plaque = ImageFont.truetype(DIDOT, 48, index=1)
    for cx, cy, pw, name, label in FRAMES:
        _, _, _, y1 = frame_box(cx, cy, pw, name)
        d.text((cx, y1 + BORDER + 76), label, font=plaque, fill=(46, 26, 12), anchor="mm")
    d.text((CX, 2200), "Every year you bake happiness for everyone else.", font=ImageFont.truetype(OPTIMA, 54, index=2),
           fill=(240, 222, 196), anchor="mm")
    d.text((CX, 2270), "Today, all of it comes back to you.", font=ImageFont.truetype(OPTIMA, 54, index=2),
           fill=(240, 222, 196), anchor="mm")
    d.text((CX, 2430), "Happy Birthday · Love you forever", font=ImageFont.truetype(SNELL, 120, index=2),
           fill=(252, 206, 120), anchor="mm")
    return img


def render(out):
    painted = Path(out).with_name("_painted.png")
    if painted.exists() and "--repaint" not in sys.argv:
        img = Image.open(painted).convert("RGB")
    else:
        ref = reference()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        flow = .12 * np.sin(xx / 300 + yy / 520) + .05 * np.sin(yy / 140)
        img = paint(ref, seed=9, detail=edges(ref), flow=flow, texture=0, relief=.07, ground=(40, 60, 60))
        img = finish(img)
        a = np.asarray(img, np.float32) * weave(img.size, 5, .04)[..., None]
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
        img.save(painted)
    img = typeset(place_photos(img))
    img.save(out, dpi=(300, 300))


if __name__ == "__main__":
    render(OUT)
