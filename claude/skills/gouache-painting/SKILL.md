---
name: gouache-painting
description: Make hand-painted gouache / brush-stroke illustrations (posters, cards, book pages, birthday or festival art) with a Python brush engine instead of AI-looking glow art. Use when the user asks for a "brush painting", "painted" or "gouache" look, a painted card/poster, or says art looks too AI/glowy and wants real brushwork. Pillow + NumPy only.
---

# Gouache painting

A scene is laid out flat in Pillow, painted with layered curved brush strokes (Hertzmann 1998),
then finished with small-brush details, a canvas weave, and crisp type on top. The result reads
like a gouache or Canva/Blender-style painted illustration: visible strokes, mixed colour, no glow.

Engine: `scripts/brush.py`. Worked example: `scripts/example_still_life.py` (a teal wall with a
marigold toran, two photos in gilded frames, a cake, diyas, a hamper; 2160x2700).

Run anything with:
```bash
uv run --with pillow --with numpy python script.py
```

## The recipe (always in this order)

1. **Reference** (`reference()`): draw the scene flat with `ImageDraw`: gradients for sky or wall, polygons,
   ellipses, rectangles. Think in big flat colour areas and lit/shaded sides (paint one face lighter and one
   darker). End with `mottle(img, seed, amount=.10, scale=120, hue=.12)` so every patch has small value shifts.
2. **Paint**:
   ```python
   from brush import brush_line, dab, edges, mottle, paint, weave
   yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
   flow = .12*np.sin(xx/300 + yy/520) + .05*np.sin(yy/140)      # gentle stroke direction drift
   img = paint(ref, seed=9, detail=edges(ref), flow=flow, texture=0, relief=.07, ground=(r, g, b))
   ```
   - `detail` sets where the small brushes go (default: the reference's edges). You can force detail into a
     region by compositing 255 into the mask (for example around a face or glyph).
   - `ground` is the toned paper showing through. Pick a darker cousin of the main colour.
   - Painting takes about 40–70 s at 2000x2700. **Cache it** (`_painted.png`) and re-typeset from the
     cache. Repaint only with `--repaint`.
3. **Finish** (small brush, on the painted image):
   - `brush_line(img, pts, width, colour, seed, alpha)` for strings, outlines, leaves, wicks, ribbons.
   - `dab(img, x, y, r, colour, seed, alpha)` for flowers, beads, sprinkles, stars, flames and highlights.
     Two stacked dabs, one big and one small and lighter, make a lit bead or flame.
   - Use ink outlines sparingly, in a warm dark (umber, not black).
4. **Weave**:
   ```python
   a = np.asarray(img, np.float32) * weave(img.size, 5, .04)[..., None]
   ```
5. **Photos** (if any) are pasted crisp after painting, never painted, because faces distort. Frame them in
   something painted (gilded frames, polaroids with washi tape) and add an inner shadow.
   - If a painted object should sit **in front of** a photo (a cake in front of a frame), keep a copy of
     the painted layer before pasting the photos.
   - Then paste that copy back through a tight mask of the object. Loose masks drag the background along.
6. **Typeset last**, on the final image, so text stays sharp.

## Art direction (learned from the user)

- **No glow, bloom, neon or glass cards.** Light is *painted*: a lighter mixed patch of colour, a flame dab.
  Glowy borders read as "AI generated" and get rejected.
- **Big text, few words.** Body text ≥ ~42 px at 300 dpi, labels ≥ 32 px. Cut copy rather than shrink it.
- Look at every render (full page and crops). Check for collisions: text over busy strokes,
  objects in the wrong place (a palm in a river), stars inside letters. Keep decorative scatter out of
  lettering zones explicitly.
- Show one render, take direction, iterate. The user directs; Claude paints.
- For personal or celebration pieces, a *theme* beats a generic party card. Example: "a still life of her world",
  with culturally fitting details (marigold toran, diyas, rangoli, mango leaves for Indian occasions).

## Fonts (macOS)

| Font | Path / index | Use for |
|---|---|---|
| Optima | `/System/Library/Fonts/Optima.ttc` (index 0 Regular, **1 Bold, 2 Italic**) | body and captions |
| Snell Roundhand | `/System/Library/Fonts/Supplemental/SnellRoundhand.ttc` (0/1/2 = Regular/Bold/Black) | script names and greetings |
| Didot | `/System/Library/Fonts/Supplemental/Didot.ttc` (1 = Italic) | elegant small caps and plaques |
| Futura | `/System/Library/Fonts/Supplemental/Futura.ttc` (2 = Bold) | modern labels |
| Bradley Hand | `/System/Library/Fonts/Supplemental/Bradley Hand Bold.ttf` | handwritten captions |

Pillow has no tracking. For letter-spaced caps, draw one character at a time (see `spaced()` in the example).

## Palettes that worked

- **Dusk Egypt:** ultramarine → warm horizon, ochre, carnelian rims, gold.
- **Day Nile:** sky blue, field greens in strips, sandy banks, limestone.
- **Festive Indian:** deep teal wall, marigold and saffron, mango-leaf green, gilt, rose, dark wood.
- **Bakery pink:** blush wall, raspberry, mint, cream frosting, chocolate.
