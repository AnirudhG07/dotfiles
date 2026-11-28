"""Painterly rendering with layered, curved brush strokes.

After A. Hertzmann, "Painterly Rendering with Curved Brush Strokes of Multiple Sizes" (SIGGRAPH 1998):
a reference picture is painted in layers, big brushes first. In each layer the canvas is compared with
the reference (blurred to the brush's scale); wherever they differ enough a stroke starts, takes the
reference colour there, and travels along the edges of the picture (at right angles to its gradient)
until the colour under it stops matching.

What makes it read as paint rather than a filter:
  * every stroke is a bundle of bristles: thin parallel lines of slightly different value, which
    converge at both ends, so strokes taper and show streaks;
  * colour jitter per stroke, a canvas weave, and an impasto light raised from a stroke height map.

    painted = paint(reference_rgb_image, seed=3, detail=mask)

Only Pillow and NumPy.
"""

import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# (radius px, error threshold, blur factor, max stroke length in steps, only inside the detail mask?)
LAYERS = (
    (34, 12, .6, 16, False),
    (18, 18, .5, 14, False),
    (9, 24, .5, 12, False),
    (4, 22, .4, 10, True),
    (2, 22, .3, 8, True),
)


def _lum(a):
    return a[..., 0] * .30 + a[..., 1] * .59 + a[..., 2] * .11


def _jitter(colour, rng, value=.05, hue=.025):
    c = np.asarray(colour, np.float32)
    c = c * (1 + rng.normal(0, value))
    c = c + rng.normal(0, hue * 255, 3)
    return tuple(int(v) for v in np.clip(c, 0, 255))


def _normals(pts):
    n = []
    for i in range(len(pts)):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(dx, dy) or 1
        n.append((-dy / L, dx / L))
    return n


def stroke(draw, pts, radius, colour, rng, alpha=235, height=None, bristles=None, taper=.22):
    """Draw one tapered, streaky stroke along pts (list of (x, y)).

    draw: ImageDraw in RGBA mode over the canvas. height: optional ImageDraw over an 'L' height map."""
    if len(pts) == 1:
        a = rng.uniform(0, math.pi)
        x, y = pts[0]
        pts = [(x - math.cos(a) * radius * .6, y - math.sin(a) * radius * .6),
               (x + math.cos(a) * radius * .6, y + math.sin(a) * radius * .6)]
    # resample so the taper is smooth even on short strokes
    if len(pts) < 6:
        dense = []
        for (xa, ya), (xb, yb) in zip(pts[:-1], pts[1:]):
            for t in np.linspace(0, 1, 4, endpoint=False):
                dense.append((xa + (xb - xa) * t, ya + (yb - ya) * t))
        dense.append(pts[-1])
        pts = dense
    normals = _normals(pts)
    n = len(pts)
    prof = []
    for i in range(n):
        t = i / (n - 1)
        prof.append(min(1, (t / taper) ** .6 if t < taper else 1) * min(1, ((1 - t) / taper) ** .6 if t > 1 - taper else 1))
    nb = bristles or int(np.clip(radius / 1.6, 3, 11))
    bw = max(1, int(round(2.2 * radius / nb)))
    if height is not None:
        hv = int(rng.uniform(110, 255))
        height.line([(int(x), int(y)) for x, y in pts], fill=hv, width=max(1, int(radius * 1.7)), joint="curve")
    for b in range(nb):
        off = ((b + .5) / nb - .5) * 2 * radius * .92 + rng.normal(0, radius * .05)
        s0 = int(rng.integers(0, max(1, n // 5)))         # ragged starts and ends
        s1 = n - int(rng.integers(0, max(1, n // 5)))
        line = [(pts[i][0] + normals[i][0] * off * prof[i], pts[i][1] + normals[i][1] * off * prof[i])
                for i in range(s0, s1)]
        if len(line) < 2:
            continue
        c = _jitter(colour, rng, .06 + .002 * radius, .014)
        a = int(np.clip(alpha * rng.uniform(.55, 1.0), 0, 255))
        draw.line(line, fill=c + (a,), width=bw, joint="curve")


def _ground(ref, rng, colour=None, mix=.55):
    """A toned ground (like gouache on tinted paper): the blurred reference pulled towards one colour,
    so the first, biggest brushes have to cover everything and gaps read as underpainting."""
    g = ref.filter(ImageFilter.GaussianBlur(60))
    return Image.blend(g, Image.new("RGB", ref.size, colour or (120, 92, 70)), mix)


def mottle(ref, seed=0, amount=.10, scale=90, hue=.25):
    """Give a flat reference the small value (and a little hue) shifts a painter mixes into every patch."""
    W, H = ref.size
    rng = np.random.default_rng(seed)
    out = np.asarray(ref, np.float32)
    for sc, k in ((scale, 1.0), (scale / 3, .5)):
        h, w = int(H / sc) + 2, int(W / sc) + 2
        v = rng.random((h, w, 1)).astype(np.float32)
        n = (1 - hue) * v + hue * rng.random((h, w, 3)).astype(np.float32)
        n = np.asarray(Image.fromarray((n * 255).astype(np.uint8)).resize((W, H), Image.BICUBIC), np.float32) / 255 - .5
        out = out * (1 + amount * k * n)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


def edges(ref, threshold=10, grow=9):
    """Where the reference has edges: the default place for small brushes."""
    g = ref.convert("L").filter(ImageFilter.FIND_EDGES).point(lambda v: 255 if v > threshold else 0)
    return g.filter(ImageFilter.MaxFilter(grow))


def weave(size, seed=0, strength=.05):
    """Canvas texture: a fine twill plus slow mottling, as a multiplier around 1."""
    w, h = size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    rng = np.random.default_rng(seed)
    t = np.sin(xx * 2 * math.pi / 5.5) * np.sin(yy * 2 * math.pi / 5.5)
    t += .5 * np.sin((xx + yy) * 2 * math.pi / 9)
    mott = np.asarray(Image.fromarray((rng.random((h // 40 + 2, w // 40 + 2)) * 255).astype(np.uint8))
                      .resize((w, h), Image.BICUBIC), np.float32) / 255 - .5
    grain = rng.normal(0, 1, (h, w)).astype(np.float32)
    return 1 + strength * (.45 * t / 1.5 + .5 * mott + .25 * grain)


def impasto(img, height, strength=.10, light=(-1, -1)):
    """Raise the strokes: shade the canvas by the slope of the stroke height map."""
    hm = np.asarray(height.filter(ImageFilter.GaussianBlur(1.3)), np.float32) / 255
    gy, gx = np.gradient(hm)
    lx, ly = light
    L = math.hypot(lx, ly)
    shade = -(gx * lx + gy * ly) / L
    a = np.asarray(img, np.float32)
    a = a * (1 + strength * 6 * shade[..., None])
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))


def paint(ref, seed=0, detail=None, layers=LAYERS, flow=None, ground=None, texture=.05, relief=.10,
          alpha=235, follow=12, verbose=False):
    """Paint a reference RGB image with layered brush strokes.

    detail: optional 'L' mask; layers flagged as detail-only paint only where it is > 0.
    flow: optional float array (h, w) of stroke angles (radians) used where the reference is flat,
          e.g. long horizontal sweeps for a sky. Default: horizontal with gentle noise.
    follow: how strong an edge must be (gradient x radius) before strokes follow it instead of the flow."""
    ref = ref.convert("RGB")
    W, H = ref.size
    rng = np.random.default_rng(seed)
    canvas = _ground(ref, rng, ground)
    height = Image.new("L", ref.size, 0)
    hd = ImageDraw.Draw(height)
    if detail is None:
        detail = edges(ref)
    det = np.asarray(detail, np.float32) > 20
    if flow is None:
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        flow = .18 * np.sin(xx / 230 + yy / 410) + .12 * np.sin(yy / 150 - xx / 330)
    count = 0
    for R, T, fs, max_len, only_detail in layers:
        blur = np.asarray(ref.filter(ImageFilter.GaussianBlur(max(1, R * fs))), np.float32)
        cv = np.asarray(canvas, np.float32)
        lum = _lum(blur)
        gy, gx = np.gradient(lum)
        gmag = np.hypot(gx, gy)
        diff = np.sqrt(((cv - blur) ** 2).sum(-1))
        g = R
        strokes = []
        for y0 in range(0, H, g):
            for x0 in range(0, W, g):
                cell = diff[y0:y0 + g, x0:x0 + g]
                if only_detail and not det[y0:y0 + g, x0:x0 + g].any():
                    continue
                if cell.mean() <= T:
                    continue
                j, i = np.unravel_index(np.argmax(cell), cell.shape)
                strokes.append((x0 + i + rng.uniform(-.3, .3) * g, y0 + j + rng.uniform(-.3, .3) * g))
        rng.shuffle(strokes)
        draw = ImageDraw.Draw(canvas, "RGBA")
        for sx, sy in strokes:
            sx, sy = float(np.clip(sx, 0, W - 1)), float(np.clip(sy, 0, H - 1))
            colour = blur[int(sy), int(sx)]
            pts = [(sx, sy)]
            x, y, ldx, ldy = sx, sy, 0.0, 0.0
            for k in range(max_len):
                xi, yi = int(x), int(y)
                if k >= 2:
                    here = blur[yi, xi]
                    if np.abs(here - cv[yi, xi]).sum() < np.abs(here - colour).sum():
                        break
                if gmag[yi, xi] * R > follow:
                    dx, dy = -gy[yi, xi], gx[yi, xi]
                    L = math.hypot(dx, dy)
                    dx, dy = dx / L, dy / L
                else:
                    a = flow[yi, xi]
                    dx, dy = math.cos(a), math.sin(a)
                if ldx * dx + ldy * dy < 0:
                    dx, dy = -dx, -dy
                if k:
                    dx, dy = .65 * dx + .35 * ldx, .65 * dy + .35 * ldy
                    L = math.hypot(dx, dy) or 1
                    dx, dy = dx / L, dy / L
                x, y = x + R * dx, y + R * dy
                if not (0 <= x < W and 0 <= y < H):
                    break
                pts.append((x, y))
                ldx, ldy = dx, dy
            stroke(draw, pts, R, colour, rng, alpha=alpha, height=hd)
        count += len(strokes)
        if verbose:
            print(f"  layer r={R}: {len(strokes)} strokes")
    out = impasto(canvas, height, relief) if relief else canvas
    if texture:
        a = np.asarray(out, np.float32) * weave(out.size, seed, texture)[..., None]
        out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8))
    if verbose:
        print(f"  {count} strokes")
    return out


# --- hand-painted details over a finished painting -----------------------------------------------------
def brush_line(img, pts, width, colour, seed=0, alpha=230, wobble=.6):
    """A thin line laid with a small brush: slight wobble, tapered ends, a few bristles."""
    rng = np.random.default_rng(seed)
    (x0, y0), (x1, y1) = pts[0], pts[-1]
    if len(pts) == 2:
        L = math.hypot(x1 - x0, y1 - y0)
        n = max(3, int(L / 18))
        pts = [(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t) for t in np.linspace(0, 1, n)]
    nx, ny = _normals(pts)[len(pts) // 2]
    pts = [(x + nx * rng.normal(0, wobble), y + ny * rng.normal(0, wobble)) for x, y in pts]
    stroke(ImageDraw.Draw(img, "RGBA"), pts, width / 2, colour, rng, alpha=alpha,
           bristles=max(2, int(width / 1.6)), taper=.12)


def dab(img, x, y, r, colour, seed=0, alpha=240):
    """A single loaded touch of the brush (a star, a highlight)."""
    rng = np.random.default_rng(seed)
    d = ImageDraw.Draw(img, "RGBA")
    a = rng.uniform(0, math.pi)
    for k in range(3):
        rr = r * rng.uniform(.7, 1.05)
        ox, oy = rng.normal(0, r * .15, 2)
        pts = [(x + ox - math.cos(a) * rr * .5, y + oy - math.sin(a) * rr * .5),
               (x + ox + math.cos(a) * rr * .5, y + oy + math.sin(a) * rr * .5)]
        stroke(d, pts, rr * .8, colour, rng, alpha=alpha, bristles=max(2, int(rr)))
