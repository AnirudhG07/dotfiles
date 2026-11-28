---
name: pixel-art
description: Make retro dithered VGA/EGA pixel art (1984–1993 PC game look, like Doom-era or Sierra/LucasArts scenes) and DOS text-mode ANSI art from Python. Use when the user asks for pixel art, a retro game look, a "Doom-like" or 90s PC feel, VGA, dithering, a 1-bit Mac UI, or the Per-Ankh style. Pillow + NumPy only.
---

# Retro pixel art (VGA dither + DOS text mode)

Engine: `scripts/pixel.py`.
- `PixelCanvas`: a low-resolution bitmap. You draw it smooth, then quantise it to a fixed 16–32 colour
  palette with 4x4 Bayer ordered dithering, then upscale it nearest-neighbour.
- `TextScreen`: CP437 shading-block art (░▒▓█ ▀▄▌▐, 16 colours).

Worked example: `scripts/example_per_ankh.py`. A limestone 1984 all-in-one computer sits in a temple, with a
1-bit Mac-style desktop, a clerestory light shaft, papyrus columns, a cat, an oil lamp and a chunky gold title.

Run anything with:
```bash
uv run --with pillow --with numpy python script.py
```

## The recipe

```python
from pixel import GENEVA, MONACO, VGA_EGYPT, CGA16, PixelCanvas
c = PixelCanvas(437, 620, scale=4, bg=(12, 10, 20))   # 437x620 x4 = an A5 page at 300 dpi
```

1. **Paint smooth first** on the small canvas:
   - `c.vgradient(box, top, bottom)` for skies, walls and floors.
   - `c.shade_poly(pts, light, dark, axis="x"|"y")` for every solid. Light one side and darken the other;
     this is what makes forms read in 3D.
   - Draw a light shaft by pasting a warm colour through a low-alpha polygon mask, and a lamp pool as a
     low-alpha ellipse. These become dither patterns, not glows.
   - `c.d` is a normal `ImageDraw` for lines and rects. Use `c.glyph(...)` for icon glyphs.
2. **Dither** the picture area only:
   `c.dither(VGA_EGYPT, box=(0, top, c.w, bottom), strength=48)`.
   Lower `strength` gives flatter colour; higher gives more checkerboard. Make a custom palette with
   `hexes("000000", ...)`: 16–32 colours, with ramps of 3–5 shades per material.
3. **Crisp details after dithering**, so they don't dither:
   - 1-bit UI: menu bars, windows with striped title bars, a 50% grey desktop via `putpixel` checkerboard,
     icons, a pointer.
   - Small text: `c.text(x, y, s, fill, size, MONACO|GENEVA)`, with `fontmode="1"` already set.
   - Chunky titles: `c.big_text(cx, y, "TITLE", fill, size=13, factor=4, bold=True, shadow=dark_red)`
     draws small and magnifies by whole pixels, like a 90s game logo.
4. **Output**:
   - `img = c.render(crt=False, page=A5)`. Use `page=None` for the bare upscaled image and `crt=True`
     for scanlines.

## Making it feel "Doom-era"

- **Palette:** dark ramps dominate (night, shadow, brown, rust), with a few saturated accents
  (gold, carnelian, turquoise). Never use pure gradients after dithering.
- **Lighting:** one strong warm source (a lamp, window or torch). Shade everything away from it,
  and keep the corners in deep shadow.
- **Title:** a big blocky title with a hard drop shadow in a dark red (`shadow=(122, 26, 16)`).
- **Text:** monospace body text (Monaco), small Geneva captions, and a thin header bar at the top.
- **Detail:** fake detail with repeated small patterns, such as wall glyph rows, bundle ribs, and keyboard keys
  drawn as rect + shadow line.

## TextScreen (DOS/ANSI)

`TextScreen` is a 10x20 cell grid shown at 2x (87x62 cells on A5). It converts pictures into shading blocks
with one foreground and one background colour per cell from `CGA16`. It is good for BBS/ANSI title screens
and terminal UIs. Read the class in `pixel.py` for its methods.

## Art direction

- Text must be big: ≥ 11 px on the 437-wide canvas (≈ 9 pt printed). Use fewer words.
- Always view the render and check alignment. The whole-pixel look breaks if anything is drawn after `render()`.
