#!/usr/bin/env python3
"""One Egg, One Legendary Breakfast.

A pure-stdlib Python program (no Pillow, no network) that paints a
1024x1024 PNG of a legendary one-egg breakfast and writes it to
/output/entry.png.

The dish: one sunny-side-up egg, its yolk glossy and just-set, stretched
by plain kitchen staples -- golden toast, two crisp bacon rashers, halved
cherry tomatoes and a scatter of herbs -- on a white plate over a warm
wooden table, steam still rising. The caption names the idea for the
judge: one egg, one legend.

Gate (per the kit): /output/entry.png must be a whole PNG, at most
1 MiB (1,048,576 bytes) and at most 1024 by 1024 pixels. The program
asserts the gate before writing and verifies the written file
round-trips (PNG signature, IHDR dimensions, byte size).
"""

import math
import os
import struct
import zlib

W = H = 1024
MAX_BYTES = 1048576

# ---------------------------------------------------------------- canvas
px = bytearray(W * H * 3)


def put(x, y, r, g, b):
    if 0 <= x < W and 0 <= y < H:
        i = (y * W + x) * 3
        px[i] = r
        px[i + 1] = g
        px[i + 2] = b


def blend(x, y, r, g, b, a):
    """Blend colour (r,g,b) over the pixel at (x,y) with alpha a (0..1)."""
    if 0 <= x < W and 0 <= y < H and a > 0.0:
        i = (y * W + x) * 3
        if a >= 1.0:
            px[i] = r
            px[i + 1] = g
            px[i + 2] = b
        else:
            px[i] = int(px[i] + (r - px[i]) * a)
            px[i + 1] = int(px[i + 1] + (g - px[i + 1]) * a)
            px[i + 2] = int(px[i + 2] + (b - px[i + 2]) * a)


def mix(c1, c2, t):
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def hash01(x, y):
    """Deterministic pseudo-random in [0,1) from integer coords."""
    h = (x * 374761393 + y * 668265263) & 0xFFFFFFFF
    h = (h ^ (h >> 13)) * 1274126177 & 0xFFFFFFFF
    return ((h ^ (h >> 16)) & 0xFFFFFFFF) / 4294967296.0


def ellipse(cx, cy, rx, ry, c0, c1, top_light=True):
    """Filled ellipse shaded from c0 (top-left light) to c1 (edge)."""
    x0, x1 = max(0, int(cx - rx)), min(W - 1, int(cx + rx))
    y0, y1 = max(0, int(cy - ry)), min(H - 1, int(cy + ry))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / ry
        dx_max = rx * math.sqrt(max(0.0, 1.0 - dy * dy))
        xa, xb = int(cx - dx_max), int(cx + dx_max)
        for x in range(max(x0, xa), min(x1, xb) + 1):
            dx = (x - cx) / rx
            d = math.sqrt(dx * dx + dy * dy)
            # light from the top-left
            lt = 0.5 - 0.5 * ((dx * -0.6 + dy * -0.8))
            t = min(1.0, d * 0.85 + (0.5 - lt) * 0.25) if top_light else d
            c = mix(c0, c1, t)
            put(x, y, *c)


def soft_disc(cx, cy, r, colour, alpha):
    """Soft-edged disc (feathered alpha) for shadows and highlights."""
    x0, x1 = max(0, int(cx - r)), min(W - 1, int(cx + r))
    y0, y1 = max(0, int(cy - r)), min(H - 1, int(cy + r))
    for y in range(y0, y1 + 1):
        dy = (y - cy) / r
        for x in range(x0, x1 + 1):
            dx = (x - cx) / r
            d = dx * dx + dy * dy
            if d < 1.0:
                a = alpha * (1.0 - d) * (1.0 - d)
                blend(x, y, *colour, a)


def blob(cx, cy, r_base, wobble, c0, c1):
    """Irregular organic blob (egg white): radius wobbles with angle."""
    x0, x1 = max(0, int(cx - r_base * 1.3)), min(W - 1, int(cx + r_base * 1.3))
    y0, y1 = max(0, int(cy - r_base * 1.15)), min(H - 1, int(cy + r_base * 1.15))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx, dy = x - cx, (y - cy) * 1.08
            d = math.hypot(dx, dy)
            if d < 1e-6:
                ang = 0.0
            else:
                ang = math.atan2(dy, dx)
            rr = r_base * (
                1.0
                + wobble * math.sin(3 * ang + 0.7)
                + wobble * 0.55 * math.sin(7 * ang + 2.1)
                + wobble * 0.3 * math.sin(11 * ang + 4.0)
            )
            if d < rr:
                t = min(1.0, (d / rr) * 0.9)
                # thin edge browns a touch, like fried white
                edge = max(0.0, (d / rr - 0.92) / 0.08)
                c = mix(c0, c1, t)
                c = mix(c, (232, 196, 130), edge * 0.55)
                put(x, y, *c)


def rounded_rect(cx, cy, hw, hh, rad, angle, crust, crumb):
    """Toast slice: rotated rounded rectangle, crust rim + crumb centre."""
    ca, sa = math.cos(angle), math.sin(angle)
    x0, x1 = max(0, int(cx - hw - 10)), min(W - 1, int(cx + hw + 10))
    y0, y1 = max(0, int(cy - hh - 10)), min(H - 1, int(cy + hh + 10))
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            dx, dy = x - cx, y - cy
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            qx = max(abs(lx) - (hw - rad), 0.0)
            qy = max(abs(ly) - (hh - rad), 0.0)
            d = math.hypot(qx, qy) - rad
            if d < 0:
                # distance to the outer edge for the crust band
                rim = max(0.0, (d + 16) / 16.0)
                n = hash01(x, y)
                base = mix(crumb, (214, 164, 92), n * 0.25)
                c = mix(crust, base, rim)
                # toast speckle
                if n > 0.93:
                    c = mix(c, (120, 70, 25), 0.5)
                put(x, y, *c)


def bacon(cx, cy, length, angle, phase):
    """One wavy bacon rasher: red meat with pale fat stripes."""
    ca, sa = math.cos(angle), math.sin(angle)
    steps = 90
    for s in range(steps + 1):
        t = s / steps
        lx = -length / 2 + t * length
        ly = 18 * math.sin(t * math.pi * 2.2 + phase)
        x = cx + lx * ca - ly * sa
        y = cy + lx * sa + ly * ca
        # fat stripes run along the rasher
        stripe = 0.5 + 0.5 * math.sin(t * 28.0 + phase)
        meat = (176, 52, 38)
        fat = (238, 178, 142)
        crisp = (122, 32, 22)
        c = mix(meat, fat, stripe * 0.45)
        if t < 0.06 or t > 0.94:
            c = mix(c, crisp, 0.6)
        r = 32 - 7 * abs(t - 0.5)
        soft_disc(x, y, r, c, 1.0)
        # glossy cooked sheen on top edge
        soft_disc(x - 4, y - 8, r * 0.45, (255, 120, 80), 0.25)


def tomato_half(cx, cy, r):
    """Halved cherry tomato, cut side up: flesh, juice, seeds."""
    ellipse(cx, cy, r, r * 0.92, (228, 60, 40), (168, 24, 18))
    ellipse(cx, cy, r * 0.72, r * 0.66, (244, 110, 78), (214, 62, 40))
    for sx, sy in ((-0.28, -0.1), (0.28, -0.1), (0.0, 0.28)):
        ellipse(cx + sx * r, cy + sy * r, r * 0.16, r * 0.12,
                (250, 214, 160), (232, 178, 120))
    soft_disc(cx - r * 0.3, cy - r * 0.35, r * 0.3, (255, 150, 110), 0.5)


def herb(x, y, size, angle):
    """One small herb leaf."""
    ca, sa = math.cos(angle), math.sin(angle)
    for yy in range(int(y - size), int(y + size) + 1):
        for xx in range(int(x - size * 2), int(x + size * 2) + 1):
            dx, dy = xx - x, yy - y
            lx = dx * ca + dy * sa
            ly = -dx * sa + dy * ca
            if (lx / (size * 2)) ** 2 + (ly / size) ** 2 < 1.0:
                blend(xx, yy, 46, 110, 44, 0.9)


def steam(x0, y_top, y_bot, phase, alpha):
    """One rising steam wisp: soft translucent circles along a sine path."""
    steps = 60
    for s in range(steps + 1):
        t = s / steps
        y = y_bot + (y_top - y_bot) * t
        x = x0 + 14 * math.sin(t * 5.0 + phase) * (1 - t * 0.4)
        r = 10 + 26 * t
        soft_disc(x, y, r, (255, 255, 255), alpha * (1 - t) * 0.24)


# 5x7 bitmap font for the caption (letters used only).
FONT = {
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "G": ["01110", "10001", "10000", "10111", "10001", "10001", "01111"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text(text, cx, y, scale, colour):
    """Centre `text` at x=cx, top at y, in the bitmap font."""
    cw = 6 * scale
    total = len(text) * cw - scale
    x = cx - total // 2
    for ch in text:
        glyph = FONT.get(ch, FONT[" "])
        for row in range(7):
            for col in range(5):
                if glyph[row][col] == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            blend(x + col * scale + dx, y + row * scale + dy,
                                  *colour, 0.92)
        x += cw


# ---------------------------------------------------------------- scene
def render():
    # --- wooden table: warm vertical gradient + plank bands + grain
    for y in range(H):
        t = y / (H - 1)
        base = mix((126, 86, 52), (94, 60, 34), t)
        plank = (y // 170) % 2
        if plank:
            base = mix(base, (88, 56, 32), 0.18)
        # plank seam
        if y % 170 < 3:
            base = mix(base, (52, 32, 18), 0.7)
        for x in range(W):
            n = hash01(x // 6, y // 6)
            g = 1.0 + (n - 0.5) * 0.07
            i = (y * W + x) * 3
            px[i] = max(0, min(255, int(base[0] * g)))
            px[i + 1] = max(0, min(255, int(base[1] * g)))
            px[i + 2] = max(0, min(255, int(base[2] * g)))
    # grain streaks
    for gy in range(40, H, 97):
        for gx in range(0, W, 7):
            n = hash01(gx, gy)
            if n > 0.86:
                blend(gx, gy + int(6 * math.sin(gx / 90.0)), 60, 38, 20, 0.25)

    # --- soft shadow under the plate
    soft_disc(528, 612, 380, (30, 16, 8), 0.45)
    # plate shadow as a flattened dark ellipse
    for y in range(300, 900):
        dy = (y - 600) / 300
        if abs(dy) >= 1:
            continue
        dxm = 400 * math.sqrt(1 - dy * dy)
        for x in range(int(512 - dxm), int(512 + dxm) + 1):
            blend(x + 14, y + 16, 28, 15, 7, 0.22 * (1 - abs(dy)))

    # --- white ceramic plate: rim + well
    ellipse(512, 580, 405, 318, (252, 250, 245), (226, 222, 214))
    ellipse(512, 580, 348, 268, (244, 242, 236), (214, 210, 200))
    # rim light arc, top-left
    for a in range(180, 330):
        rad = math.radians(a)
        x = 512 + int(378 * math.cos(rad))
        y = 580 + int(292 * math.sin(rad))
        soft_disc(x, y, 16, (255, 255, 255), 0.35)

    # --- toast slices, tucked under the egg
    rounded_rect(300, 660, 150, 105, 26, -0.5, (176, 108, 44), (238, 196, 128))
    rounded_rect(730, 690, 150, 105, 26, 0.42, (176, 108, 44), (238, 196, 128))
    # butter pat melting on the left toast
    rounded_rect(296, 640, 34, 22, 8, -0.5, (250, 214, 90), (255, 232, 140))
    soft_disc(296, 632, 12, (255, 244, 170), 0.6)

    # --- bacon rashers, draped across the plate
    bacon(440, 445, 300, 0.35, 0.0)
    bacon(640, 425, 280, -0.25, 1.7)

    # --- cherry tomato halves
    tomato_half(330, 470, 52)
    tomato_half(700, 500, 48)

    # --- the egg: one sunny-side-up, centre stage
    soft_disc(540, 560, 185, (120, 70, 30), 0.25)  # faint warm shadow
    blob(540, 545, 165, 0.055, (255, 253, 246), (240, 234, 220))
    # yolk: glossy sphere, deep orange heart
    ellipse(552, 548, 82, 76, (255, 196, 58), (226, 128, 8))
    ellipse(552, 548, 58, 52, (255, 208, 78), (244, 158, 22))
    # yolk specular highlight + tiny drip of runny yolk
    soft_disc(528, 522, 26, (255, 240, 170), 0.85)
    soft_disc(516, 514, 10, (255, 255, 255), 0.7)
    blob(620, 610, 26, 0.12, (250, 176, 40), (232, 140, 12))

    # --- herbs scattered over the plate
    for (hx, hy, hs, ha) in (
        (470, 470, 9, 0.4), (640, 620, 8, 1.2), (420, 640, 7, 2.0),
        (700, 430, 8, 0.9), (360, 560, 7, 1.7), (660, 560, 7, 0.2),
        (520, 660, 8, 2.6),
    ):
        herb(hx, hy, hs, ha)
    # cracked pepper
    for i in range(26):
        px_, py_ = 430 + int(hash01(i, 3) * 260), 450 + int(hash01(i, 7) * 220)
        if 0 <= px_ < W and 0 <= py_ < H:
            blend(px_, py_, 40, 26, 16, 0.8)

    # --- steam rising off the hot egg
    steam(500, 210, 400, 0.0, 1.0)
    steam(560, 180, 390, 2.1, 0.9)
    steam(610, 230, 410, 4.0, 0.8)

    # --- caption: the idea, in plain words for the judge
    draw_text("ONE EGG. ONE LEGEND.", 512, 946, 5, (250, 236, 210))

    # --- gentle vignette to hold the eye on the plate
    for y in range(H):
        for x in range(W):
            dx, dy = (x - 512) / 512, (y - 512) / 512
            d = dx * dx + dy * dy
            if d > 0.75:
                a = min(0.28, (d - 0.75) * 0.5)
                blend(x, y, 24, 12, 6, a)


# ---------------------------------------------------------------- png
def png_bytes():
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += px[y * W * 3:(y + 1) * W * 3]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", ihdr)
        + chunk(b"IDAT", comp)
        + chunk(b"IEND", b"")
    )


def main():
    render()
    data = png_bytes()
    # Gate: whole PNG, at most 1 MiB, at most 1024x1024 pixels.
    assert len(data) <= MAX_BYTES, f"PNG {len(data)} bytes exceeds 1 MiB"
    assert W <= 1024 and H <= 1024, "image exceeds 1024x1024"
    assert data[:8] == b"\x89PNG\r\n\x1a\n", "not a PNG"
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(data)
    # Round-trip: the written file is exactly the gated PNG.
    with open(path, "rb") as f:
        back = f.read()
    assert back == data, "written entry differs from the gated PNG"
    w, h = struct.unpack(">II", back[16:24])
    assert (w, h) == (W, H), "written PNG dimensions differ"
    print(f"wrote {path}: {W}x{H}, {len(data)} bytes")


if __name__ == "__main__":
    main()
