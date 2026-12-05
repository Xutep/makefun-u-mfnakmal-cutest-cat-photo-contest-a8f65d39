#!/usr/bin/env python3
"""Cutest Cat Photo Contest entry.

Draws, pixel by pixel with the Python standard library only, a cute
orange tabby kitten called Mochi sitting with a ball of yarn, and
writes the picture to /output/entry.png (1024x1024 PNG, <= 1 MiB).

No external libraries, no network, no randomness: two runs produce
byte-identical output.
"""

import math
import os
import struct
import sys
import zlib
from pathlib import Path

W = 1024
H = 1024

# ---------------------------------------------------------------- canvas

class Canvas:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    def blend(self, x, y, rgb, alpha):
        """Blend rgb (tuple) onto pixel (x, y) with alpha 0..1."""
        if x < 0 or y < 0 or x >= self.w or y >= self.h or alpha <= 0.0:
            return
        if alpha >= 1.0:
            i = (y * self.w + x) * 3
            self.px[i] = rgb[0]
            self.px[i + 1] = rgb[1]
            self.px[i + 2] = rgb[2]
            return
        i = (y * self.w + x) * 3
        inv = 1.0 - alpha
        self.px[i] = int(self.px[i] * inv + rgb[0] * alpha + 0.5)
        self.px[i + 1] = int(self.px[i + 1] * inv + rgb[1] * alpha + 0.5)
        self.px[i + 2] = int(self.px[i + 2] * inv + rgb[2] * alpha + 0.5)

    def span(self, y, x0f, x1f, rgb, alpha=1.0):
        """Fill a horizontal span on row y from float x0f to x1f,
        with fractional coverage on the edge pixels (anti-aliasing)."""
        if y < 0 or y >= self.h or alpha <= 0.0:
            return
        x0f = max(x0f, 0.0)
        x1f = min(x1f, float(self.w))
        if x1f <= x0f:
            return
        xi0 = int(math.floor(x0f))
        xi1 = int(math.ceil(x1f)) - 1
        # left edge pixel
        left_cov = min(1.0, (xi0 + 1.0) - x0f)
        if xi0 == xi1:
            self.blend(xi0, y, rgb, alpha * max(0.0, x1f - x0f))
            return
        self.blend(xi0, y, rgb, alpha * left_cov)
        # right edge pixel
        right_cov = x1f - xi1
        self.blend(xi1, y, rgb, alpha * right_cov)
        # solid middle
        row = y * self.w * 3
        if alpha >= 1.0:
            for x in range(xi0 + 1, xi1):
                i = row + x * 3
                self.px[i] = rgb[0]
                self.px[i + 1] = rgb[1]
                self.px[i + 2] = rgb[2]
        else:
            for x in range(xi0 + 1, xi1):
                self.blend(x, y, rgb, alpha)

    def circle(self, cx, cy, r, rgb, alpha=1.0):
        r2 = r * r
        y0 = max(0, int(math.floor(cy - r)))
        y1 = min(self.h - 1, int(math.ceil(cy + r)))
        for y in range(y0, y1 + 1):
            dy = y + 0.5 - cy
            d = r2 - dy * dy
            if d <= 0:
                continue
            dx = math.sqrt(d)
            self.span(y, cx - dx, cx + dx, rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(self.h - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            dy = (y + 0.5 - cy) / ry
            d = 1.0 - dy * dy
            if d <= 0:
                continue
            dx = rx * math.sqrt(d)
            self.span(y, cx - dx, cx + dx, rgb, alpha)

    def polygon(self, pts, rgb, alpha=1.0):
        """Scanline fill of a simple polygon (list of (x, y))."""
        ys = [p[1] for p in pts]
        y0 = max(0, int(math.floor(min(ys))))
        y1 = min(self.h - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x0, y0p = pts[i]
                x1, y1p = pts[(i + 1) % n]
                if (y0p <= yc < y1p) or (y1p <= yc < y0p):
                    t = (yc - y0p) / (y1p - y0p)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.span(y, xs[k], xs[k + 1], rgb, alpha)

    def thick_line(self, x0, y0, x1, y1, rgb, alpha=1.0, width=3.0):
        steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
        r = width / 2.0
        for s in range(steps + 1):
            t = s / steps
            self.circle(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, r, rgb, alpha)

    def arc(self, cx, cy, r, a0, a1, rgb, alpha=1.0, width=4.0):
        steps = max(8, int(abs(a1 - a0) * r / 6.0))
        prev = None
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            p = (cx + r * math.cos(a), cy + r * math.sin(a))
            if prev is not None:
                self.thick_line(prev[0], prev[1], p[0], p[1], rgb, alpha, width)
            prev = p


# ---------------------------------------------------------------- palette

CREAM_TOP = (255, 246, 232)
CREAM_BOT = (255, 227, 194)
GLOW = (255, 214, 160)
FLOOR = (247, 217, 168)
ORANGE = (246, 168, 60)
ORANGE_DARK = (217, 126, 31)
ORANGE_LIGHT = (252, 196, 110)
BELLY = (255, 232, 194)
PINK = (232, 122, 138)
PINK_SOFT = (245, 178, 188)
BROWN = (90, 58, 32)
BROWN_SOFT = (138, 90, 43)
WHITE = (255, 255, 255)
IRIS = (176, 118, 42)
PUPIL = (43, 26, 18)
YARN = (232, 93, 93)
YARN_DARK = (198, 64, 64)
HEART = (238, 110, 130)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t + 0.5) for i in range(3))


# ---------------------------------------------------------------- drawing

def draw(cv):
    # -- warm vertical gradient background
    for y in range(H):
        t = y / (H - 1)
        c = lerp(CREAM_TOP, CREAM_BOT, t)
        cv.span(y, 0, W, c)

    # -- soft radial glow behind the cat
    gx, gy, gr = 512, 470, 520
    for y in range(max(0, gy - gr), min(H, gy + gr + 1)):
        dy = y + 0.5 - gy
        for x in range(max(0, gx - gr), min(W, gx + gr + 1)):
            dx = x + 0.5 - gx
            d = math.sqrt(dx * dx + dy * dy) / gr
            if d < 1.0:
                a = (1.0 - d) * 0.35
                cv.blend(x, y, GLOW, a)

    # -- gentle sun rays (very subtle, behind everything)
    for k in range(12):
        ang = k * math.pi / 6.0 + 0.13
        x1 = 512 + 560 * math.cos(ang)
        y1 = 470 + 560 * math.sin(ang)
        x2 = 512 + 560 * math.cos(ang + 0.10)
        y2 = 470 + 560 * math.sin(ang + 0.10)
        cv.polygon([(512, 470), (x1, y1), (x2, y2)], (255, 240, 200), 0.10)

    # -- clouds
    for (cx, cy, s) in [(150, 130, 1.0), (880, 110, 1.15), (820, 240, 0.7)]:
        cv.ellipse(cx, cy, 90 * s, 30 * s, WHITE, 0.85)
        cv.ellipse(cx - 55 * s, cy + 12 * s, 55 * s, 22 * s, WHITE, 0.85)
        cv.ellipse(cx + 55 * s, cy + 12 * s, 60 * s, 24 * s, WHITE, 0.85)

    # -- floating hearts
    def heart(cx, cy, s, color, alpha=0.95):
        cv.circle(cx - 0.45 * s, cy - 0.25 * s, 0.55 * s, color, alpha)
        cv.circle(cx + 0.45 * s, cy - 0.25 * s, 0.55 * s, color, alpha)
        cv.polygon([(cx - 0.95 * s, cy - 0.05 * s), (cx + 0.95 * s, cy - 0.05 * s),
                    (cx, cy + 1.0 * s)], color, alpha)

    heart(175, 300, 26, HEART)
    heart(858, 250, 20, HEART, 0.9)
    heart(845, 640, 16, PINK_SOFT, 0.9)
    heart(150, 620, 15, PINK_SOFT, 0.85)

    # -- floor band
    for y in range(820, H):
        t = (y - 820) / (H - 820)
        cv.span(y, 0, W, lerp(FLOOR, (240, 200, 140), t))

    # -- soft shadow under the cat
    cv.ellipse(512, 892, 265, 44, (120, 70, 30), 0.20)
    cv.ellipse(512, 892, 210, 34, (120, 70, 30), 0.15)

    # -- tail: curled around the right side (chain of circles)
    tail_pts = []
    for i in range(41):
        t = i / 40.0
        # bezier from body right, out and curling up
        x = (1 - t) ** 2 * 660 + 2 * (1 - t) * t * 830 + t * t * 800
        y = (1 - t) ** 2 * 800 + 2 * (1 - t) * t * 850 + t * t * 640
        tail_pts.append((x, y))
    for i, (x, y) in enumerate(tail_pts):
        r = 52 - 22 * (i / 40.0)
        cv.circle(x, y, r, ORANGE)
    # tail stripes
    for i in (8, 18, 28, 36):
        x, y = tail_pts[i]
        cv.circle(x, y, 50 - 20 * (i / 40.0), ORANGE_DARK, 0.42)
        cv.circle(x, y, 40 - 16 * (i / 40.0), ORANGE)

    # -- body (sitting)
    cv.ellipse(512, 700, 205, 185, ORANGE)
    # body side stripes
    for (sx, sy, rx, ry) in [(330, 660, 16, 42), (694, 660, 16, 42),
                             (345, 760, 14, 36), (680, 760, 14, 36)]:
        cv.ellipse(sx, sy, rx, ry, ORANGE_DARK, 0.45)
    # belly patch
    cv.ellipse(512, 735, 128, 122, BELLY)

    # -- back paws peeking at the sides of the body base
    cv.ellipse(330, 845, 62, 34, ORANGE_LIGHT)
    cv.ellipse(694, 845, 62, 34, ORANGE_LIGHT)

    # -- ears (behind head)
    cv.polygon([(352, 305), (428, 168), (482, 312)], ORANGE)
    cv.polygon([(542, 312), (596, 168), (672, 305)], ORANGE)
    cv.polygon([(382, 288), (432, 205), (462, 292)], PINK_SOFT)
    cv.polygon([(562, 292), (592, 205), (642, 288)], PINK_SOFT)

    # -- head
    cv.circle(512, 430, 195, ORANGE)
    # cheek fluff
    cv.circle(330, 480, 42, ORANGE)
    cv.circle(694, 480, 42, ORANGE)
    # forehead stripes
    for (sx, sy) in [(468, 268), (512, 256), (556, 268)]:
        cv.ellipse(sx, sy, 11, 30, ORANGE_DARK, 0.55)
    # chin patch
    cv.ellipse(512, 560, 78, 46, BELLY, 0.9)

    # -- eyes (big and bright)
    for ex in (435, 589):
        cv.ellipse(ex, 430, 54, 60, WHITE)
        cv.circle(ex, 434, 36, IRIS)
        cv.circle(ex, 434, 36, (140, 90, 25), 0.35)  # iris shading ring
        cv.circle(ex, 436, 17, PUPIL)
        cv.circle(ex - 12, 420, 11, WHITE)
        cv.circle(ex + 10, 448, 5, WHITE, 0.9)
        # upper lash line
        cv.arc(ex, 430, 56, math.pi * 1.08, math.pi * 1.92, BROWN, 0.85, 5)

    # -- blush
    cv.circle(388, 548, 30, PINK, 0.38)
    cv.circle(636, 548, 30, PINK, 0.38)

    # -- nose + mouth
    cv.polygon([(488, 505), (536, 505), (512, 534)], PINK)
    cv.circle(505, 512, 6, (255, 255, 255), 0.7)
    cv.arc(493, 540, 24, math.radians(15), math.radians(165), BROWN, 0.9, 4)
    cv.arc(531, 540, 24, math.radians(15), math.radians(165), BROWN, 0.9, 4)
    cv.thick_line(512, 534, 512, 542, BROWN, 0.9, 4)

    # -- whiskers
    for (x0, y0, x1, y1) in [(398, 498, 296, 470), (400, 524, 292, 528),
                             (404, 550, 306, 578)]:
        cv.thick_line(x0, y0, x1, y1, BROWN_SOFT, 0.75, 3)
    for (x0, y0, x1, y1) in [(626, 498, 728, 470), (624, 524, 732, 528),
                             (620, 550, 718, 578)]:
        cv.thick_line(x0, y0, x1, y1, BROWN_SOFT, 0.75, 3)

    # -- front paws with toe beans
    for px in (430, 594):
        cv.ellipse(px, 848, 56, 40, BELLY)
        cv.ellipse(px, 848, 56, 40, ORANGE_LIGHT, 0.35)
        for dx in (-18, 18):
            cv.thick_line(px + dx, 838, px + dx, 862, ORANGE_DARK, 0.5, 3)
        cv.circle(px - 20, 868, 7, PINK, 0.9)
        cv.circle(px + 20, 868, 7, PINK, 0.9)
        cv.circle(px, 872, 8, PINK, 0.9)

    # -- ball of yarn with a loose string to the paw
    cv.circle(208, 838, 72, YARN)
    cv.arc(208, 838, 58, math.radians(-80), math.radians(95), YARN_DARK, 0.8, 5)
    cv.arc(208, 838, 44, math.radians(100), math.radians(265), YARN_DARK, 0.8, 5)
    cv.arc(208, 838, 26, math.radians(200), math.radians(330), YARN_DARK, 0.8, 4)
    cv.arc(208, 838, 62, math.radians(150), math.radians(215), YARN_DARK, 0.7, 4)
    cv.circle(182, 806, 10, (255, 255, 255), 0.55)
    # string curling from yarn to front paw
    pts = []
    for i in range(25):
        t = i / 24.0
        x = (1 - t) ** 2 * 272 + 2 * (1 - t) * t * 330 + t * t * 392
        y = (1 - t) ** 2 * 872 + 2 * (1 - t) * t * 905 + t * t * 872
        pts.append((x, y))
    for a, b in zip(pts, pts[1:]):
        cv.thick_line(a[0], a[1], b[0], b[1], YARN_DARK, 0.9, 4)

    # -- caption: MOCHI in a chunky 5x7 pixel font
    font = {
        "M": ("10001", "11011", "10101", "10001", "10001", "10001", "10001"),
        "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
        "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
        "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
        "I": ("01110", "00100", "00100", "00100", "00100", "00100", "01110"),
    }
    text = "MOCHI"
    scale = 7
    cw = 5 * scale + 6
    total = len(text) * cw - 6
    x0 = (W - total) // 2
    y0 = 952
    for ci, ch in enumerate(text):
        glyph = font[ch]
        ox = x0 + ci * cw
        for r, row in enumerate(glyph):
            for c, bit in enumerate(row):
                if bit == "1":
                    for dy in range(scale):
                        cv.span(y0 + r * scale + dy,
                                ox + c * scale, ox + (c + 1) * scale,
                                BROWN, 0.92)
    # little heart after the name
    heart(x0 + total + 26, y0 + 22, 15, HEART)

    # -- gentle vignette to keep the focus on the cat
    for y in range(H):
        dy = (y + 0.5 - 512) / 512.0
        for x in range(W):
            dx = (x + 0.5 - 512) / 512.0
            d = math.sqrt(dx * dx + dy * dy)
            if d > 0.92:
                cv.blend(x, y, (120, 70, 30), min(0.12, (d - 0.92) * 0.9))


# ---------------------------------------------------------------- PNG encode

def png_bytes(cv):
    def chunk(tag, data):
        out = struct.pack(">I", len(data)) + tag + data
        out += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    raw = bytearray()
    for y in range(H):
        raw.append(0)  # filter: none
        raw += cv.px[y * W * 3:(y + 1) * W * 3]
    idat = zlib.compress(bytes(raw), 9)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", idat) + chunk(b"IEND", b""))


def main():
    out_dir = Path("/output")
    try:
        out_dir.mkdir(parents=True, exist_ok=True)
        probe = out_dir / ".write-test"
        probe.write_bytes(b"")
        probe.unlink()
    except OSError:
        out_dir = Path("output")
        out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / "entry.png"

    cv = Canvas(W, H)
    draw(cv)
    data = png_bytes(cv)
    out_path.write_bytes(data)
    print(f"wrote {out_path} ({len(data)} bytes, {W}x{H})")
    if len(data) > 1_048_576:
        print("ERROR: over the 1 MiB gate", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
