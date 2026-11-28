"""Retro pixel engines: DOS text-mode art and dithered VGA pixel art.

TextScreen  - a big-cell text mode (10x20, shown at 2x), like DOS/ANSI art. Pictures are converted into
              CP437 shading blocks (░ ▒ ▓ █) and half-blocks (▀ ▄ ▌ ▐), each cell with
              one foreground and one background colour from a 16-colour palette.
PixelCanvas - a low-resolution bitmap, drawn smooth, then quantised to a fixed
              EGA/VGA palette with Bayer ordered dithering, upscaled nearest-neighbour.

Both render to an A5 page (1748 x 2480 at 300 dpi).
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps

A5 = (1748, 2480)
MONACO = "/System/Library/Fonts/Monaco.ttf"
GENEVA = "/System/Library/Fonts/Geneva.ttf"


def hexes(*hs):
    return [tuple(int(h[i:i + 2], 16) for i in (0, 2, 4)) for h in hs]


# The 16 colours of CGA/EGA text mode, in their BIOS order
CGA16 = hexes("000000", "0000AA", "00AA00", "00AAAA", "AA0000", "AA00AA", "AA5500", "AAAAAA",
              "555555", "5555FF", "55FF55", "55FFFF", "FF5555", "FF55FF", "FFFF55", "FFFFFF")
BLACK, BLUE, GREEN, CYAN, RED, MAGENTA, BROWN, LGREY, DGREY, LBLUE, LGREEN, LCYAN, LRED, LMAGENTA, YELLOW, WHITE = range(16)

# A 32-colour VGA palette, the kind a 1990 game would load for an Egyptian level
VGA_EGYPT = hexes(
    "000000", "0c0a14", "1a1626", "2a2438", "3e3650",                # night & shadow
    "0a1a4a", "12307a", "1f4fb0", "3f7ae0", "8fb4f0",                # lapis -> sky
    "3a2410", "5e3c18", "8a5a24", "b98a3c", "dcb468", "f2d898",      # wood, ochre, sand
    "6a6458", "9a9282", "c8bea8", "e6dcc4", "fff8e8",                # limestone, alabaster
    "7a1a10", "b8321c", "e8603a",                                    # carnelian, red
    "c88a10", "f0c030", "fff070",                                    # gold
    "0e5a50", "1fa08c", "5fe0c8",                                    # faience, turquoise
    "2e5a1c", "5a9a30",                                              # papyrus green
)

# CP437 shading glyphs in the VGA 8x16 font, as 8-bit row patterns (alternating rows)
SHADE_ROWS = {"░": (0x22, 0x88), "▒": (0x55, 0xAA), "▓": (0xDD, 0x77)}
SHADE_LEVEL = {"░": .25, "▒": .5, "▓": .75}

# CP437 line-drawing characters: directions (l r u d) and single (1) / double (2) rails
BOX = {"─": ("lr", 1), "│": ("ud", 1), "┌": ("rd", 1), "┐": ("ld", 1), "└": ("ru", 1), "┘": ("lu", 1),
       "├": ("udr", 1), "┤": ("udl", 1), "┬": ("lrd", 1), "┴": ("lru", 1), "┼": ("lrud", 1),
       "═": ("lr", 2), "║": ("ud", 2), "╔": ("rd", 2), "╗": ("ld", 2), "╚": ("ru", 2), "╝": ("lu", 2)}


def box_mask(dirs, rails, cw=8, ch=16):
    m = np.zeros((ch, cw), bool)
    cx, cy = cw // 2 - 1, ch // 2 - 1
    ks = (0,) if rails == 1 else (-1, 1)
    corner = rails == 2 and len(dirs) == 2 and dirs not in ("lr", "ud")
    for k in ks:
        x = cx + (k if "r" in dirs else -k) if corner else cx + k
        y = cy + (k if "d" in dirs else -k) if corner else cy + k
        if "l" in dirs:
            m[y, :x + 1] = True
        if "r" in dirs:
            m[y, x:] = True
        if "u" in dirs:
            m[:y + 1, x] = True
        if "d" in dirs:
            m[y:, x] = True
    return m


BAYER4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], dtype=np.float32) / 16 - .47


def _pad_to_a5(img, bg):
    out = Image.new("RGB", A5, bg)
    out.paste(img, ((A5[0] - img.width) // 2, (A5[1] - img.height) // 2))
    return out


def scanlines(img, scale, strength=.22):
    """Darken the last row of every pixel row, like a CRT."""
    a = np.asarray(img, dtype=np.float32)
    rows = np.arange(a.shape[0]) % scale == scale - 1
    a[rows] *= 1 - strength
    return Image.fromarray(a.clip(0, 255).astype(np.uint8))


# =============================================================================
class TextScreen:
    CW, CH = 10, 20          # one cell; at scale 2 a page is 87 x 62 cells and text is ~9 pt

    def __init__(self, cols=87, rows=62, scale=2, palette=CGA16, bg=BLACK):
        self.cols, self.rows, self.scale, self.pal = cols, rows, scale, palette
        self.ch = np.full((rows, cols), " ", dtype="<U1")
        self.fg = np.full((rows, cols), LGREY, dtype=np.int16)
        self.bg = np.full((rows, cols), bg, dtype=np.int16)
        self.page_bg = bg
        self.font = ImageFont.truetype(MONACO, 16)

    # --- writing -----------------------------------------------------------
    def put(self, x, y, s, fg=LGREY, bg=None):
        for i, c in enumerate(s):
            if 0 <= x + i < self.cols and 0 <= y < self.rows:
                self.ch[y, x + i] = c
                self.fg[y, x + i] = fg
                if bg is not None:
                    self.bg[y, x + i] = bg

    def center(self, y, s, fg=LGREY, bg=None, x0=0, x1=None):
        x1 = self.cols if x1 is None else x1
        self.put(x0 + (x1 - x0 - len(s)) // 2, y, s, fg, bg)

    def fill(self, x, y, w, h, ch=" ", fg=LGREY, bg=BLACK):
        self.ch[y:y + h, x:x + w] = ch
        self.fg[y:y + h, x:x + w] = fg
        self.bg[y:y + h, x:x + w] = bg

    def box(self, x, y, w, h, fg=LGREY, bg=None, double=True):
        tl, tr, bl, br, hz, vt = "╔╗╚╝═║" if double else "┌┐└┘─│"
        self.put(x, y, tl + hz * (w - 2) + tr, fg, bg)
        self.put(x, y + h - 1, bl + hz * (w - 2) + br, fg, bg)
        for j in range(1, h - 1):
            self.put(x, y + j, vt, fg, bg)
            self.put(x + w - 1, y + j, vt, fg, bg)

    def bar(self, y, left, right="", fg=WHITE, bg=BLUE):
        self.fill(0, y, self.cols, 1, " ", fg, bg)
        self.put(2, y, left, fg, bg)
        self.put(self.cols - 2 - len(right), y, right, fg, bg)

    # --- pictures -> ANSI art ---------------------------------------------
    def picture(self, img, x, y, w, h=None, allowed=None, halfblocks=True, alpha_cut=.5):
        """Convert an RGB(A) picture into shaded cells. Transparent cells are left alone."""
        if h is None:
            h = max(1, round(w * self.CW * img.height / img.width / self.CH))
        rgba = img.convert("RGBA").resize((w * 2, h * 2), Image.LANCZOS)
        q = np.asarray(rgba, dtype=np.float32)
        alpha = q[..., 3].reshape(h, 2, w, 2).mean((1, 3)) / 255
        q = q[..., :3].reshape(h, 2, w, 2, 3)              # [row, top/bottom, col, left/right, rgb]
        idx = np.array(allowed if allowed is not None else range(len(self.pal)))
        P = np.array(self.pal, dtype=np.float32)[idx]       # K x 3
        quads = q.transpose(0, 2, 1, 3, 4).reshape(h, w, 4, 3)   # TL TR BL BR
        full = quads.mean(2)
        var = ((quads - full[:, :, None]) ** 2).sum((2, 3))

        # uniform candidates: solid colours and fg/bg shade mixes
        best_err = np.full((h, w), np.inf)
        best = np.empty((h, w, 3), dtype=object)
        K = len(P)
        for s, glyph in ((1.0, "█"), (.75, "▓"), (.5, "▒"), (.25, "░")):
            mix = P[:, None] * s + P[None, :] * (1 - s)                   # K x K x 3
            if s == 1.0:
                mix = mix[:, :1]
            d = ((full[:, :, None, None] - mix[None, None]) ** 2).sum(-1)  # h w K K'
            flat = d.reshape(h, w, -1)
            k = flat.argmin(-1)
            err = 4 * flat.min(-1) + var
            better = err < best_err
            fi, bi = np.unravel_index(k, mix.shape[:2])
            for (j, i) in zip(*np.nonzero(better)):
                best[j, i] = (glyph, idx[fi[j, i]], idx[bi[j, i]] if s < 1 else idx[fi[j, i]])
            best_err = np.where(better, err, best_err)

        if halfblocks:
            def nearest(c):
                d = ((c[..., None, :] - P) ** 2).sum(-1)
                return d.argmin(-1), d.min(-1)
            halves = {
                "▀": (quads[:, :, [0, 1]], quads[:, :, [2, 3]]),
                "▌": (quads[:, :, [0, 2]], quads[:, :, [1, 3]]),
            }
            for glyph, (a, b) in halves.items():
                am, bm = a.mean(2), b.mean(2)
                ka, ea = nearest(am)
                kb, eb = nearest(bm)
                err = 2 * ea + 2 * eb + ((a - am[:, :, None]) ** 2).sum((2, 3)) + ((b - bm[:, :, None]) ** 2).sum((2, 3))
                err = err + 1.0          # prefer shading on ties: smoother look
                better = (err < best_err) & (ka != kb)
                for (j, i) in zip(*np.nonzero(better)):
                    best[j, i] = (glyph, idx[ka[j, i]], idx[kb[j, i]])
                best_err = np.where(better, err, best_err)

        for j in range(h):
            for i in range(w):
                if alpha[j, i] < alpha_cut or not (0 <= x + i < self.cols and 0 <= y + j < self.rows):
                    continue
                glyph, f, b = best[j, i]
                if glyph == "█" and f == b:
                    self.ch[y + j, x + i], self.fg[y + j, x + i], self.bg[y + j, x + i] = " ", f, f
                else:
                    self.ch[y + j, x + i], self.fg[y + j, x + i], self.bg[y + j, x + i] = glyph, f, b
        return h

    def banner(self, x, y, s, rows, colours, font=GENEVA, size_scale=1.0, bg=None):
        """Big letters in half-blocks; colours is a list of palette indices top -> bottom."""
        hp = rows * 2
        f = ImageFont.truetype(font, int(hp * 1.25 * size_scale))
        bbox = f.getbbox(s)
        tw = bbox[2] - bbox[0]
        img = Image.new("L", (tw + 2, bbox[3] - bbox[1] + 2), 0)
        ImageDraw.Draw(img).text((1 - bbox[0], 1 - bbox[1]), s, font=f, fill=255)
        w = max(1, round(img.width * hp / img.height / 2 * (self.CH / self.CW) / 2 * 2))
        small = np.asarray(img.resize((w, hp), Image.LANCZOS)) > 100
        for j in range(rows):
            col = colours[min(len(colours) - 1, j * len(colours) // rows)]
            for i in range(w):
                top, bot = small[2 * j, i], small[2 * j + 1, i]
                if not (top or bot):
                    continue
                cx, cy = x + i, y + j
                if not (0 <= cx < self.cols and 0 <= cy < self.rows):
                    continue
                under = self.bg[cy, cx] if bg is None else bg
                if top and bot:
                    self.ch[cy, cx], self.fg[cy, cx], self.bg[cy, cx] = "█", col, under
                elif top:
                    self.ch[cy, cx], self.fg[cy, cx], self.bg[cy, cx] = "▀", col, under
                else:
                    self.ch[cy, cx], self.fg[cy, cx], self.bg[cy, cx] = "▄", col, under
        return w

    # --- output ------------------------------------------------------------
    def render(self, crt=True):
        CW, CH = self.CW, self.CH
        pal = np.array(self.pal, dtype=np.uint8)
        a = np.zeros((self.rows * CH, self.cols * CW, 3), dtype=np.uint8)
        masks = {}
        shade = {}                       # dither patterns aligned to the page, not the cell (no seams)
        for g, rows in SHADE_ROWS.items():
            for off in range(0, 8, 2):
                m = np.zeros((CH, CW), bool)
                for r in range(CH):
                    bits = rows[r % 2]
                    m[r] = [(bits >> (7 - (b + off) % 8)) & 1 for b in range(CW)]
                shade[g, off] = m
        m = np.zeros((CH, CW), bool); m[:CH // 2] = True; masks["▀"] = m
        masks["▄"] = ~m
        m = np.zeros((CH, CW), bool); m[:, :CW // 2] = True; masks["▌"] = m
        masks["▐"] = ~m
        masks["█"] = np.ones((CH, CW), bool)
        for g, (dirs, rails) in BOX.items():
            masks[g] = box_mask(dirs, rails, CW, CH)
        text_cells = []
        for j in range(self.rows):
            for i in range(self.cols):
                c = self.ch[j, i]
                cell = a[j * CH:(j + 1) * CH, i * CW:(i + 1) * CW]
                cell[:] = pal[self.bg[j, i]]
                if c in SHADE_ROWS:
                    cell[shade[c, (i * CW) % 8]] = pal[self.fg[j, i]]
                elif c in masks:
                    cell[masks[c]] = pal[self.fg[j, i]]
                elif c != " ":
                    text_cells.append((i, j, c))
        img = Image.fromarray(a)
        d = ImageDraw.Draw(img)
        d.fontmode = "1"
        for i, j, c in text_cells:
            d.text((i * CW + CW / 2, j * CH + CH / 2), c, font=self.font, fill=self.pal[self.fg[j, i]], anchor="mm")
        img = img.resize((img.width * self.scale, img.height * self.scale), Image.NEAREST)
        if crt:
            img = scanlines(img, self.scale, .18)
        return _pad_to_a5(img, self.pal[self.page_bg])


# =============================================================================
class PixelCanvas:
    def __init__(self, w=437, h=620, scale=4, bg=(0, 0, 0)):
        self.w, self.h, self.scale = w, h, scale
        self.img = Image.new("RGB", (w, h), bg)
        self.d = ImageDraw.Draw(self.img)
        self.d.fontmode = "1"
        self.bg = bg

    def font(self, size=13, path=MONACO):
        return ImageFont.truetype(path, size)

    def vgradient(self, box, top, bottom):
        x0, y0, x1, y1 = box
        t = np.linspace(0, 1, y1 - y0)[:, None, None]
        grad = (np.array(top) * (1 - t) + np.array(bottom) * t)
        grad = np.repeat(grad, x1 - x0, axis=1).astype(np.uint8)
        self.img.paste(Image.fromarray(grad), (x0, y0))

    def hgradient(self, box, left, right, mask=None):
        x0, y0, x1, y1 = box
        t = np.linspace(0, 1, x1 - x0)[None, :, None]
        grad = (np.array(left) * (1 - t) + np.array(right) * t)
        grad = np.repeat(grad, y1 - y0, axis=0).astype(np.uint8)
        self.img.paste(Image.fromarray(grad), (x0, y0), mask)

    def shade_poly(self, pts, light, dark, axis="x"):
        """Fill a polygon with a gradient (light -> dark) across its bounding box."""
        xs, ys = [p[0] for p in pts], [p[1] for p in pts]
        box = (int(min(xs)), int(min(ys)), int(max(xs)) + 1, int(max(ys)) + 1)
        mask = Image.new("L", (box[2] - box[0], box[3] - box[1]), 0)
        ImageDraw.Draw(mask).polygon([(x - box[0], y - box[1]) for x, y in pts], fill=255)
        if axis == "x":
            self.hgradient(box, light, dark, mask)
        else:
            x0, y0, x1, y1 = box
            t = np.linspace(0, 1, y1 - y0)[:, None, None]
            grad = (np.array(light) * (1 - t) + np.array(dark) * t)
            grad = np.repeat(grad, x1 - x0, axis=1).astype(np.uint8)
            self.img.paste(Image.fromarray(grad), (x0, y0), mask)

    def text(self, x, y, s, fill, size=13, path=MONACO, bold=False, anchor="la"):
        f = self.font(size, path)
        self.d.text((x, y), s, font=f, fill=fill, anchor=anchor)
        if bold:
            self.d.text((x + 1, y), s, font=f, fill=fill, anchor=anchor)

    def big_text(self, x, y, s, fill, size=13, factor=3, path=MONACO, bold=False, shadow=None, anchor="center"):
        """Chunky title: draw small with a bitmap-like font, then magnify by whole pixels."""
        f = self.font(size, path)
        bb = f.getbbox(s)
        img = Image.new("L", (bb[2] - bb[0] + 3, bb[3] - bb[1] + 2), 0)
        dd = ImageDraw.Draw(img)
        dd.fontmode = "1"
        dd.text((1 - bb[0], 1 - bb[1]), s, font=f, fill=255)
        if bold:
            dd.text((2 - bb[0], 1 - bb[1]), s, font=f, fill=255)
        img = img.resize((img.width * factor, img.height * factor), Image.NEAREST)
        if anchor == "center":
            x = x - img.width // 2
        if shadow:
            self.img.paste(Image.new("RGB", img.size, shadow), (x + factor, y + factor), img)
        self.img.paste(Image.new("RGB", img.size, fill), (x, y), img)
        return img.width, img.height

    def glyph(self, x, y, ch, size, fill, path="/System/Library/Fonts/Supplemental/NotoSansEgyptianHieroglyphs-Regular.ttf",
              anchor="mm"):
        f = ImageFont.truetype(path, size)
        self.d.text((x, y), ch, font=f, fill=fill, anchor=anchor)

    def dither(self, palette=VGA_EGYPT, box=None, strength=48):
        """Quantise (part of) the canvas to the palette with 4x4 Bayer ordered dithering."""
        x0, y0, x1, y1 = box or (0, 0, self.w, self.h)
        a = np.asarray(self.img, dtype=np.float32)[y0:y1, x0:x1]
        H, W = a.shape[:2]
        th = np.tile(BAYER4, (H // 4 + 1, W // 4 + 1))[:H, :W, None] * strength
        P = np.array(palette, dtype=np.float32)
        b = a + th
        idx = ((b[:, :, None, :] - P[None, None]) ** 2).sum(-1).argmin(-1)
        out = np.asarray(self.img).copy()
        out[y0:y1, x0:x1] = P[idx].astype(np.uint8)
        self.img = Image.fromarray(out)
        self.d = ImageDraw.Draw(self.img)
        self.d.fontmode = "1"

    def render(self, crt=False, border=None, page=A5):
        """Upscale by whole pixels; optionally centre on a page (default A5 at 300 dpi; page=None to skip)."""
        img = self.img.resize((self.w * self.scale, self.h * self.scale), Image.NEAREST)
        if crt:
            img = scanlines(img, self.scale, .25)
        if page is None:
            return img
        out = Image.new("RGB", page, border or self.bg)
        out.paste(img, ((page[0] - img.width) // 2, (page[1] - img.height) // 2))
        return out
