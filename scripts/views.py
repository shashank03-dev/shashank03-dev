"""Draws the profile view count as a number that is on fire.

usage: python views.py <count> <out.gif>
A strip of road that sits flush under assets/hero.gif: 564 cells wide, 3 px a cell.
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

W, H, PX = 564, 68, 3
LEFT, TOP, BASE = 22, 19, 57  # the digits stand between these rows; flames use the space above
T, MS = 36, 70
CAPTION = "people watched this burn"
INK, PALE = (8, 6, 8), (232, 222, 200)
# hottest first, all taken from the explosion
HEAT = np.array([(250, 240, 178), (246, 224, 74), (247, 184, 36), (250, 124, 28), (240, 66, 22), (206, 24, 14), (128, 26, 12)])

SMALL = {  # x-height 5, ascender 7, descender 2
    "p": "..../..../1110/1001/1001/1001/1110/1000/1000", "e": "..../..../0110/1001/1111/1000/0111",
    "o": "..../..../0110/1001/1001/1001/0110", "l": "1/1/1/1/1/1/1", "w": "...../...../10001/10101/10101/10101/01010",
    "a": "..../..../0111/1001/1001/1001/0111", "t": ".../010/111/010/010/010/011", "c": ".../.../011/100/100/100/011",
    "h": "1000/1000/1110/1001/1001/1001/1001", "d": "0001/0001/0111/1001/1001/1001/0111", "i": "1/./1/1/1/1/1",
    "s": ".../.../011/100/010/001/110", "b": "1000/1000/1110/1001/1001/1001/1110",
    "u": "..../..../1001/1001/1001/1001/0111", "r": ".../.../101/110/100/100/100", "n": "..../..../1110/1001/1001/1001/1001",
}


def blur(a, sy, sx):
    """Wrapped gaussian blur, so every noise field tiles and the loop has no seam."""
    fy, fx = np.fft.fftfreq(a.shape[0])[:, None], np.fft.fftfreq(a.shape[1])[None]
    k = np.exp(-2 * np.pi**2 * ((fy * sy) ** 2 + (fx * sx) ** 2))
    out = np.fft.ifft2(np.fft.fft2(a) * k).real
    return out / np.abs(out).max()


def grow(m, n):
    for _ in range(n):
        p = np.pad(m, 1)
        m = np.logical_or.reduce([p[1 + dy : p.shape[0] - 1 + dy, 1 + dx : p.shape[1] - 1 + dx] for dy in (-1, 0, 1) for dx in (-1, 0, 1)])
    return m


def digits(text):
    """The number, drawn large and brought down to the grid. Returns its mask and right edge."""
    f = ImageFont.truetype(str(Path(__file__).with_name("Anton-Regular.ttf")), 400)
    parts = []
    for ch in text:
        b = f.getbbox(ch)
        im = Image.new("L", (b[2] - b[0], b[3] - b[1]))
        ImageDraw.Draw(im).text((-b[0], -b[1]), ch, font=f, fill=255)
        parts.append(im)
    h = BASE - TOP
    gap = 5  # two outlines and a cell of air
    ws = [im.width * h / im.height for im in parts]
    k = 1.45  # wide and heavy
    mask, x = np.zeros((H, W), bool), 0
    ws = [round(w * k) for w in ws]
    x = LEFT
    for im, w in zip(parts, ws):
        mask[TOP:BASE, x : x + w] = np.array(im.resize((w, h), Image.BOX)) > 127
        x += w + gap
    return mask, x - gap


def caption(o, left):
    x, cells = 0, []
    for ch in CAPTION:
        if ch == " ":
            x += 3
            continue
        rows = SMALL[ch].split("/")
        cells += [(x + i, y) for y, r in enumerate(rows) for i, b in enumerate(r) if b == "1"]
        x += len(rows[0]) + 1
    for cx, cy in cells:  # twice the size, standing on the same line as the number
        for dx in (0, 1):
            for dy in (0, 1):
                o[BASE - 14 + cy * 2 + dy, left + cx * 2 + dx] = (*PALE, 255)


def flames(mask, rng):
    """Flat tongues of fire standing on the top edges, in the same hand as the explosion."""
    ys, xs = np.mgrid[:H, :W]
    first = np.where(mask.any(0), mask.argmax(0), H).astype(float)
    reach = np.clip(1 - (first - TOP) / 16, 0, 1)  # low shoulders burn lower
    kernel = np.exp(-0.5 * (np.arange(-6, 7) / 2.0) ** 2)
    tall = np.convolve(reach, kernel / kernel.sum(), "same")
    foot = np.where(first < TOP + 16, first, TOP + 16)
    foot = np.convolve(np.pad(foot, 6, mode="edge"), kernel / kernel.sum(), "valid")
    big, fine = blur(rng.normal(size=(72, W)), 5.5, 2.6), blur(rng.normal(size=(72, W)), 2.6, 1.7)
    slow = blur(rng.normal(size=(T, W)), 5, 7)
    out = []
    for t in range(T):
        up = np.clip(foot[None] - ys, 0, None)
        lean = np.rint(1.6 * np.sin(2 * np.pi * (2 * t / T - up / 26 + xs / 90)) * np.clip(up / 9, 0, 1)).astype(int)
        x = (xs + lean) % W
        size = tall[x] * (13 + 4 * slow[t][x])
        n = big[(ys + 4 * t) % 72, x] * 0.62 + fine[(ys + 6 * t) % 72, x] * 0.28
        v = np.where(size > 2.5, 1 - up / np.maximum(size, 1) + n * np.clip(up / 5, 0.25, 1), 0)
        v[ys > foot[None] + 2] = 0
        v = v - np.clip((5 - ys) / 5, 0, 1)  # burn out before the top edge
        out.append(clean(np.clip(v, 0, 1)))
    return out


def clean(v):
    """Drops lone cells: a pixel stays only with three lit neighbours."""
    lit = np.pad(v > 0.13, 1)
    near = sum(np.roll(lit, (a, b), (0, 1)) for a in (-1, 0, 1) for b in (-1, 0, 1) if a or b)[1:-1, 1:-1]
    return np.where(near >= 3, v, 0)


def main(count, out):
    rng = np.random.default_rng(12)
    mask, right = digits(str(count))
    road = np.array(Image.open(Path(__file__).with_name("road.png")).convert("RGB")).astype(float)
    edge = grow(mask, 2) & ~mask
    fire = flames(mask, rng)
    a, b = blur(rng.normal(size=(72, W)), 5, 2.2), blur(rng.normal(size=(72, W)), 3, 3)
    ys, xs = np.mgrid[:H, :W]
    rise = np.clip((BASE - ys) / (BASE - TOP), 0, 1)
    sparks = [(rng.uniform(LEFT, right + 10), rng.uniform(0, 1), rng.uniform(1.5, 4), rng.uniform(26, 44), rng.integers(1, 5)) for _ in range(13)]
    frames = []
    for t in range(T):
        o = np.zeros((H, W, 4), np.uint8)
        away = np.hypot((xs - (LEFT + right) / 2) / (right - LEFT + 50), (ys - BASE) / 26)
        pool = np.floor(np.clip(1.25 - away + 0.06 * np.sin(2 * np.pi * 3 * t / T) + a[ys % 72, xs // 3] * 0.2, 0, 1) * 4) / 4
        o[..., :3] = np.clip(road + pool[..., None] * np.array([104, 44, 12]), 0, 255)  # firelight on the planks
        o[..., 3] = 255
        f = fire[t]
        lit = f > 0.13
        o[lit, :3] = HEAT[np.clip((1 - f[lit]) * 6.6, 1, 5).astype(int)]
        o[lit, 3] = 255
        for x, ph, sway, climb, hot in sparks:
            u = (t / T + ph) % 1
            sx, sy = int(x + sway * np.sin(2 * np.pi * (u + ph))), int(TOP + 4 - u * climb)
            if 0 <= sy < H and u < 0.85 and not mask[sy, sx]:
                o[sy, sx] = (*HEAT[min(6, hot + int(u * 3))], 255)
        # inside the digits: white hot at the foot, red at the top, tongues climbing through
        n = a[(ys + 2 * t) % 72, xs] * 0.30 + b[(ys + 4 * t) % 72, xs] * 0.13
        level = np.clip((rise * 0.86 + n) * 5.6, 0, 5).astype(int)
        o[mask, :3], o[mask, 3] = HEAT[level[mask]], 255
        o[edge] = (*INK, 255)
        caption(o, right + 12)
        frames.append(Image.fromarray(o[..., :3], "RGB").resize((W * PX, H * PX), Image.NEAREST))
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=MS, loop=0, optimize=False)


if __name__ == "__main__":
    main(int(sys.argv[1]), sys.argv[2])
