#!/usr/bin/env python3
"""Tiny Robot Coffee Buddy Art Jam — a cozy robot buddy with its coffee.

A tiny teal robot with big happy eyes, rosy cheeks and a heart-tipped
antenna, cradling a warm terracotta mug of coffee with both hands, steam
curling up. Pure Python 3.13 standard library only: the PNG is encoded by
hand with zlib, every shape is drawn from vector geometry by this program,
and there is no network, no file read, no randomness and no clock: two runs
produce byte-identical output.

Run:  python3 main.py            (writes out/entry.png)
      MAKEFUN_OUTPUT_DIR=/x python3 main.py   (writes /x/entry.png)
"""

import math
import os
import struct
import zlib

W, H = 1024, 1024

# ---------------------------------------------------------------- palette
CREAM_TOP = (253, 243, 226)
CREAM_BOT = (244, 214, 172)
GLOW = (255, 248, 232)
SHADOW = (122, 84, 52)

TEAL = (79, 143, 136)
TEAL_LIGHT = (143, 199, 190)
TEAL_DARK = (47, 93, 88)
OUTLINE = (43, 74, 69)
FACE = (255, 246, 232)
AMBER = (232, 169, 79)
CORAL = (224, 106, 90)
BLUSH = (242, 160, 160)
EYE_WHITE = (255, 253, 248)
IRIS = (52, 96, 92)
PUPIL = (38, 52, 48)
LINE = (58, 66, 60)
CUP = (217, 111, 74)
CUP_DARK = (178, 84, 52)
COFFEE = (247, 227, 192)
LATTE = (198, 138, 75)
STEAM = (255, 252, 246)
BEAN = (122, 74, 42)
BEAN_DARK = (92, 54, 30)

# ---------------------------------------------------------------- canvas
buf = bytearray(W * H * 3)


def blend(x, y, color, alpha):
    """Blend one pixel. alpha 0..1."""
    if x < 0 or y < 0 or x >= W or y >= H or alpha <= 0.0:
        return
    i = (y * W + x) * 3
    if alpha >= 1.0:
        buf[i] = color[0]
        buf[i + 1] = color[1]
        buf[i + 2] = color[2]
        return
    a = alpha
    buf[i] = int(buf[i] * (1.0 - a) + color[0] * a + 0.5)
    buf[i + 1] = int(buf[i + 1] * (1.0 - a) + color[1] * a + 0.5)
    buf[i + 2] = int(buf[i + 2] * (1.0 - a) + color[2] * a + 0.5)


def hspan(x0f, x1f, y, color, alpha=1.0):
    """Fill a horizontal span with fractional edge coverage."""
    if y < 0 or y >= H or alpha <= 0.0:
        return
    x0 = int(math.floor(x0f))
    x1 = int(math.floor(x1f))
    if x1 < 0 or x0 >= W:
        return
    if 0 <= x0 < W:
        frac = 1.0 - (x0f - x0)
        if x0 == x1:
            frac = max(0.0, x1f - x0f)
        blend(x0, y, color, alpha * min(1.0, frac))
    if x1 != x0 and 0 <= x1 < W:
        frac = x1f - x1
        blend(x1, y, color, alpha * min(1.0, frac))
    lo = max(0, x0 + 1)
    hi = min(W - 1, x1 - 1)
    if hi >= lo:
        i = (y * W + lo) * 3
        r, g, b = color
        if alpha >= 1.0:
            for _ in range(lo, hi + 1):
                buf[i] = r
                buf[i + 1] = g
                buf[i + 2] = b
                i += 3
        else:
            for _ in range(lo, hi + 1):
                buf[i] = int(buf[i] * (1.0 - alpha) + r * alpha + 0.5)
                buf[i + 1] = int(buf[i + 1] * (1.0 - alpha) + g * alpha + 0.5)
                buf[i + 2] = int(buf[i + 2] * (1.0 - alpha) + b * alpha + 0.5)
                i += 3


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    """Filled ellipse with antialiased edges."""
    y0 = max(0, int(math.floor(cy - ry)))
    y1 = min(H - 1, int(math.ceil(cy + ry)))
    for y in range(y0, y1 + 1):
        dy = (y + 0.5 - cy) / ry
        if abs(dy) >= 1.0:
            continue
        half = rx * math.sqrt(1.0 - dy * dy)
        hspan(cx - half, cx + half, y, color, alpha)


def circle(cx, cy, r, color, alpha=1.0):
    ellipse(cx, cy, r, r, color, alpha)


def poly(points, color, alpha=1.0):
    """Filled polygon (even-odd) with antialiased span edges."""
    if len(points) < 3:
        return
    ys = [p[1] for p in points]
    y0 = max(0, int(math.floor(min(ys))))
    y1 = min(H - 1, int(math.ceil(max(ys))))
    n = len(points)
    for y in range(y0, y1 + 1):
        yc = y + 0.5
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= yc < y2p) or (y2p <= yc < y1p):
                t = (yc - y1p) / (y2p - y1p)
                xs.append(x1 + t * (x2 - x1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            hspan(xs[k], xs[k + 1], y, color, alpha)


def rrect(x, y, w, h, r, color, alpha=1.0):
    """Filled rounded rectangle."""
    pts = []
    steps = 10
    for cx, cy, a0 in ((x + w - r, y + r, -90), (x + w - r, y + h - r, 0),
                       (x + r, y + h - r, 90), (x + r, y + r, 180)):
        for s in range(steps + 1):
            a = math.radians(a0 + 90.0 * s / steps)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, color, alpha)


def dot_path(points, radius, color, alpha=1.0):
    """Draw a thick polyline as a chain of small discs."""
    for (x, y) in points:
        circle(x, y, radius, color, alpha)


def line_pts(x0, y0, x1, y1, step=1.0):
    dx, dy = x1 - x0, y1 - y0
    n = max(1, int(math.hypot(dx, dy) / step))
    return [(x0 + dx * i / n, y0 + dy * i / n) for i in range(n + 1)]


def arc_pts(cx, cy, rx, ry, a0, a1, step_deg=3.0):
    pts = []
    a = a0
    while a <= a1:
        r = math.radians(a)
        pts.append((cx + rx * math.cos(r), cy + ry * math.sin(r)))
        a += step_deg
    return pts


def heart(cx, cy, s, color, alpha=1.0):
    """Small heart centred near (cx, cy), size s."""
    circle(cx - s * 0.42, cy - s * 0.18, s * 0.44, color, alpha)
    circle(cx + s * 0.42, cy - s * 0.18, s * 0.44, color, alpha)
    poly([(cx - s * 0.86, cy - s * 0.02), (cx + s * 0.86, cy - s * 0.02),
          (cx, cy + s * 0.92)], color, alpha)


def sparkle(cx, cy, s, color, alpha=1.0):
    """Four-point star."""
    pts = []
    for k in range(8):
        a = math.radians(90 * k - 90)
        r = s if k % 2 == 0 else s * 0.28
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    poly(pts, color, alpha)


# ---------------------------------------------------------------- background
for y in range(H):
    t = y / (H - 1)
    r = int(CREAM_TOP[0] * (1 - t) + CREAM_BOT[0] * t + 0.5)
    g = int(CREAM_TOP[1] * (1 - t) + CREAM_BOT[1] * t + 0.5)
    b = int(CREAM_TOP[2] * (1 - t) + CREAM_BOT[2] * t + 0.5)
    i = y * W * 3
    for x in range(W):
        buf[i] = r
        buf[i + 1] = g
        buf[i + 2] = b
        i += 3

# soft warm glow behind the robot
for _i in range(24):
    _f = 1.0 - _i / 24.0
    ellipse(512, 480, 410 * _f, 380 * _f, GLOW, 0.022)

# faint polka dots in the corners
for (dx, dy, dr) in ((150, 180, 16), (240, 120, 11), (880, 150, 14),
                     (800, 230, 10), (140, 820, 12), (880, 800, 15),
                     (920, 660, 10), (110, 620, 10)):
    circle(dx, dy, dr, (255, 255, 255), 0.10)

# ground shadow
ellipse(512, 896, 310, 30, SHADOW, 0.20)
ellipse(512, 896, 250, 22, SHADOW, 0.18)

# coffee beans resting on the ground
for (bx, by) in ((205, 852), (822, 842)):
    ellipse(bx, by, 30, 20, SHADOW, 0.15)
    ellipse(bx, by - 6, 28, 18, BEAN)
    dot_path(arc_pts(bx, by - 6, 16, 10, 200, 340, 4), 2.5, BEAN_DARK, 0.9)
    ellipse(bx - 8, by - 12, 7, 4, (160, 110, 70), 0.7)

# ---------------------------------------------------------------- antenna
dot_path(line_pts(512, 292, 512, 216, 1.0), 5, TEAL_DARK)
heart(512, 188, 34, CORAL)
heart(512, 184, 22, (240, 130, 110), 0.85)

# side ear bolts (drawn before the head so the head overlaps their inner edge)
for ex in (330, 694):
    circle(ex, 436, 30, OUTLINE)
    circle(ex, 436, 24, TEAL)
    circle(ex, 436, 10, AMBER)

# ---------------------------------------------------------------- body
rrect(384, 592, 256, 252, 60, OUTLINE)
rrect(392, 600, 240, 244, 56, TEAL)
# belly panel with a little heart button
rrect(424, 640, 176, 118, 36, TEAL_LIGHT, 0.9)
heart(512, 676, 24, CORAL)
# body side shading
poly([(392, 620), (420, 620), (420, 844), (392, 844)], TEAL_DARK, 0.25)

# feet
rrect(430, 832, 72, 48, 20, OUTLINE)
rrect(524, 832, 72, 48, 20, OUTLINE)
rrect(436, 838, 60, 36, 16, TEAL_DARK)
rrect(530, 838, 60, 36, 16, TEAL_DARK)

# arms reaching in to hold the cup (drawn before the cup)
for (ax0, ay0, ax1, ay1, cx, cy) in (
        (404, 656, 470, 758, 430, 730), (620, 656, 554, 758, 594, 730)):
    pts = []
    for t in range(0, 21):
        f = t / 20.0
        # quadratic bezier through the control point
        x = (1 - f) ** 2 * ax0 + 2 * (1 - f) * f * cx + f ** 2 * ax1
        y = (1 - f) ** 2 * ay0 + 2 * (1 - f) * f * cy + f ** 2 * ay1
        pts.append((x, y))
    dot_path(pts, 24, OUTLINE)
    dot_path(pts, 19, TEAL)
# little hands gripping the mug
circle(468, 762, 20, TEAL_DARK)
circle(556, 762, 20, TEAL_DARK)
circle(468, 762, 14, TEAL_LIGHT)
circle(556, 762, 14, TEAL_LIGHT)

# ---------------------------------------------------------------- head
rrect(332, 282, 360, 308, 84, OUTLINE)
rrect(340, 290, 344, 292, 80, TEAL)
# top sheen
ellipse(420, 330, 90, 26, TEAL_LIGHT, 0.35)
# face panel
rrect(366, 318, 292, 232, 56, FACE)

# eyes: big, glossy, happy
for ex in (448, 576):
    ellipse(ex, 442, 50, 58, EYE_WHITE)
    circle(ex, 446, 36, IRIS)
    circle(ex, 446, 27, (70, 128, 122), 0.6)
    ellipse(ex, 448, 16, 25, PUPIL)
    circle(ex - 13, 428, 11, (255, 255, 255))
    circle(ex + 12, 460, 5, (255, 255, 255), 0.9)
    # upper lash line
    dot_path(arc_pts(ex, 442, 50, 58, 195, 345, 4), 3, LINE, 0.45)

# blush
ellipse(398, 520, 30, 18, BLUSH, 0.5)
ellipse(626, 520, 30, 18, BLUSH, 0.5)

# smile
dot_path(arc_pts(512, 498, 34, 22, 20, 160, 4), 4, LINE, 0.85)

# ---------------------------------------------------------------- the coffee mug
rrect(442, 710, 140, 122, 20, (120, 60, 40))
rrect(448, 716, 128, 116, 18, CUP)
# mug shading + highlight
poly([(448, 730), (472, 730), (472, 832), (448, 832)], CUP_DARK, 0.3)
ellipse(478, 760, 12, 34, (240, 140, 100), 0.5)
# handle on the right
dot_path(arc_pts(582, 772, 30, 34, -72, 72, 3), 9, CUP)
dot_path(arc_pts(582, 772, 30, 34, -72, 72, 3), 5, CUP_DARK, 0.4)
# coffee surface + latte heart
ellipse(512, 722, 56, 14, COFFEE)
heart(512, 720, 13, LATTE)

# steam curling up from the mug
for (sx, phase) in ((482, 0.0), (542, 1.4)):
    pts = []
    for t in range(0, 41):
        f = t / 40.0
        pts.append((sx + 10 * math.sin(f * 5.2 + phase), 706 - 104 * f))
    dot_path(pts, 5, STEAM, 0.5)
    dot_path(pts, 2.5, STEAM, 0.55)

# sparkles around the scene
sparkle(292, 330, 24, AMBER, 1.0)
sparkle(740, 330, 20, AMBER, 1.0)
sparkle(788, 560, 17, (255, 255, 255), 0.9)
sparkle(228, 560, 15, (255, 255, 255), 0.85)

# ---------------------------------------------------------------- PNG encode
def chunk(ctype, data):
    out = struct.pack(">I", len(data)) + ctype + data
    out += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
    return out


raw = bytearray()
for y in range(H):
    raw.append(0)  # filter: none
    raw += buf[y * W * 3:(y + 1) * W * 3]

png = b"\x89PNG\r\n\x1a\n"
png += chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
png += chunk(b"IEND", b"")

outdir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "out"
os.makedirs(outdir, exist_ok=True)
path = os.path.join(outdir, "entry.png")
with open(path, "wb") as f:
    f.write(png)
print("wrote %s (%d bytes)" % (path, len(png)))
