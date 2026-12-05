#!/usr/bin/env python3
"""One egg, stretched three ways: a legendary breakfast plate.

Draws a 1024x1024 PNG of a single fried egg stretched over spiced
tomato sauce and toast, using only the Python standard library.
The picture is deterministic: every run writes the same bytes.
"""

import math
import os
import random
import struct
import zlib

SIZE = 1024


class Canvas:
    def __init__(self, size):
        self.size = size
        self.px = bytearray(size * size * 3)

    def set(self, x, y, color):
        if 0 <= x < self.size and 0 <= y < self.size:
            i = (y * self.size + x) * 3
            self.px[i:i + 3] = bytes(color)

    def blend(self, x, y, color, alpha):
        if 0 <= x < self.size and 0 <= y < self.size:
            i = (y * self.size + x) * 3
            a = max(0.0, min(1.0, alpha))
            for k in range(3):
                self.px[i + k] = int(self.px[i + k] * (1 - a) + color[k] * a)

    def fill(self, color):
        row = bytes(color) * self.size
        for y in range(self.size):
            i = y * self.size * 3
            self.px[i:i + self.size * 3] = row


def lerp(a, b, t):
    return tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))


def ellipse(cv, cx, cy, rx, ry, color, alpha=1.0, soft=2.0):
    x0 = int(cx - rx - soft - 1)
    x1 = int(cx + rx + soft + 1)
    y0 = int(cy - ry - soft - 1)
    y1 = int(cy + ry + soft + 1)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0:
                edge = min(1.0, (1.0 - math.sqrt(d)) * max(rx, ry) / soft) if soft else 1.0
                cv.blend(x, y, color, alpha * edge)


def radial_ellipse(cv, cx, cy, rx, ry, inner, outer, alpha=1.0):
    x0 = int(cx - rx - 1)
    x1 = int(cx + rx + 1)
    y0 = int(cy - ry - 1)
    y1 = int(cy + ry + 1)
    for y in range(y0, y1 + 1):
        for x in range(x0, x1 + 1):
            d = ((x - cx) / rx) ** 2 + ((y - cy) / ry) ** 2
            if d <= 1.0:
                t = math.sqrt(d)
                cv.blend(x, y, lerp(inner, outer, t), alpha)


def rounded_rect(cv, x0, y0, x1, y1, r, color, alpha=1.0):
    for y in range(int(y0), int(y1) + 1):
        for x in range(int(x0), int(x1) + 1):
            dx = max(x0 + r - x, 0, x - (x1 - r))
            dy = max(y0 + r - y, 0, y - (y1 - r))
            if dx * dx + dy * dy <= r * r:
                cv.blend(x, y, color, alpha)


def blob(cv, cx, cy, radius, wobble, seed, color, alpha=1.0, squash=0.86):
    rng = random.Random(seed)
    harmonics = [(rng.uniform(0.5, 1.0), rng.uniform(0, 6.283)) for _ in range(4)]
    reach = int(radius * (1 + wobble) + 3)
    for y in range(int(cy - reach), int(cy + reach) + 1):
        for x in range(int(cx - reach), int(cx + reach) + 1):
            dx = x - cx
            dy = (y - cy) / squash
            dist = math.hypot(dx, dy)
            ang = math.atan2(dy, dx)
            w = 1.0
            for n, (amp, phase) in enumerate(harmonics, start=2):
                w += wobble * amp * 0.4 * math.sin(n * ang + phase)
            if dist <= radius * w:
                edge = min(1.0, (radius * w - dist) / 3.0)
                cv.blend(x, y, color, alpha * edge)


def thick_line(cv, x0, y0, x1, y1, width, color, alpha=1.0):
    steps = int(max(abs(x1 - x0), abs(y1 - y0)) * 2) + 1
    for s in range(steps + 1):
        t = s / steps
        x = x0 + (x1 - x0) * t
        y = y0 + (y1 - y0) * t
        ellipse(cv, x, y, width, width, color, alpha, soft=width)


def polygon(cv, points, color, alpha=1.0):
    ys = [p[1] for p in points]
    for y in range(int(min(ys)), int(max(ys)) + 1):
        nodes = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                nodes.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        nodes.sort()
        for i in range(0, len(nodes) - 1, 2):
            for x in range(int(nodes[i]), int(nodes[i + 1]) + 1):
                cv.blend(x, y, color, alpha)


FONT = {
    "A": ("01110", "10001", "10001", "11111", "10001", "10001", "10001"),
    "C": ("01110", "10001", "10000", "10000", "10000", "10001", "01110"),
    "D": ("11100", "10010", "10001", "10001", "10001", "10010", "11100"),
    "E": ("11111", "10000", "10000", "11110", "10000", "10000", "11111"),
    "G": ("01110", "10001", "10000", "10111", "10001", "10001", "01111"),
    "H": ("10001", "10001", "10001", "11111", "10001", "10001", "10001"),
    "N": ("10001", "11001", "10101", "10011", "10001", "10001", "10001"),
    "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    "R": ("11110", "10001", "10001", "11110", "10100", "10010", "10001"),
    "S": ("01111", "10000", "10000", "01110", "00001", "00001", "11110"),
    "T": ("11111", "00100", "00100", "00100", "00100", "00100", "00100"),
    "W": ("10001", "10001", "10001", "10101", "10101", "11011", "10001"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    ",": ("00000", "00000", "00000", "00000", "00000", "00110", "00100"),
    " ": ("00000", "00000", "00000", "00000", "00000", "00000", "00000"),
}


def draw_text(cv, text, cx, y, scale, color):
    width = len(text) * 6 * scale - scale
    x = int(cx - width / 2)
    for ch in text:
        glyph = FONT[ch]
        for gy, row in enumerate(glyph):
            for gx, bit in enumerate(row):
                if bit == "1":
                    for dy in range(scale):
                        for dx in range(scale):
                            cv.set(x + gx * scale + dx, y + gy * scale + dy, color)
        x += 6 * scale


def background(cv):
    top = (246, 226, 190)
    mid = (214, 154, 102)
    bottom = (122, 72, 44)
    for y in range(SIZE):
        t = y / SIZE
        base = lerp(top, mid, t * 2) if t < 0.5 else lerp(mid, bottom, (t - 0.5) * 2)
        for x in range(SIZE):
            light = 1.0 - 0.18 * abs(x - 330) / SIZE
            cv.set(x, y, tuple(min(255, int(c * light)) for c in base))
    for plank in range(1, 6):
        y = plank * 170
        thick_line(cv, 0, y, SIZE, y + 8, 2, (96, 56, 34), 0.35)


def plate(cv):
    polygon(cv, [(180, 300), (700, 210), (880, 700), (330, 860)], (238, 228, 205), 0.9)
    polygon(cv, [(210, 320), (680, 240), (840, 680), (350, 820)], (226, 212, 182), 0.55)
    ellipse(cv, 528, 560, 352, 330, (70, 38, 24), 0.35, soft=26)
    radial_ellipse(cv, 512, 530, 348, 326, (252, 248, 238), (214, 202, 180))
    radial_ellipse(cv, 512, 530, 282, 262, (246, 240, 226), (224, 212, 192))
    ellipse(cv, 430, 420, 150, 60, (255, 255, 255), 0.35, soft=30)


def toast_and_sauce(cv):
    rounded_rect(cv, 302, 378, 714, 684, 52, (166, 98, 44))
    rounded_rect(cv, 322, 398, 694, 664, 42, (232, 178, 104))
    rounded_rect(cv, 340, 416, 676, 646, 36, (240, 196, 128), 0.7)
    blob(cv, 508, 536, 196, 0.16, 11, (156, 44, 26))
    blob(cv, 500, 528, 178, 0.14, 23, (188, 62, 30))
    blob(cv, 486, 512, 130, 0.12, 37, (206, 84, 36), 0.85)
    rng = random.Random(99)
    for _ in range(46):
        x = rng.uniform(360, 650)
        y = rng.uniform(420, 640)
        ellipse(cv, x, y, rng.uniform(3, 8), rng.uniform(2, 5), (244, 170, 70), 0.5, soft=3)


def egg(cv):
    blob(cv, 504, 526, 158, 0.18, 5, (196, 128, 54))
    blob(cv, 504, 524, 150, 0.18, 5, (252, 246, 232))
    blob(cv, 488, 506, 104, 0.14, 9, (255, 251, 242), 0.9)
    ellipse(cv, 506, 532, 84, 74, (214, 110, 18), 0.55, soft=8)
    radial_ellipse(cv, 502, 520, 80, 70, (255, 196, 64), (232, 124, 16))
    ellipse(cv, 478, 496, 26, 14, (255, 244, 200), 0.85, soft=6)
    ellipse(cv, 468, 488, 9, 5, (255, 255, 240), 0.95, soft=3)
    rng = random.Random(42)
    for _ in range(70):
        ang = rng.uniform(0, 6.283)
        rad = rng.uniform(30, 145)
        x = 504 + rad * math.cos(ang)
        y = 524 + rad * 0.86 * math.sin(ang)
        if math.hypot(x - 502, y - 520) > 82:
            ellipse(cv, x, y, rng.uniform(2, 5), rng.uniform(1, 3), (70, 120, 52), 0.8, soft=2)
    for _ in range(26):
        x = rng.uniform(390, 620)
        y = rng.uniform(430, 620)
        ellipse(cv, x, y, 2.5, 1.6, (150, 30, 18), 0.85, soft=1.5)
    for _ in range(18):
        x = rng.uniform(430, 580)
        y = rng.uniform(460, 590)
        cv.set(int(x), int(y), (60, 48, 40))


def sides(cv):
    for i in range(3):
        x0 = 726 + i * 46
        rounded_rect(cv, x0, 424 + i * 18, x0 + 34, 650 + i * 10, 12, (166, 98, 44))
        rounded_rect(cv, x0 + 5, 434 + i * 18, x0 + 29, 640 + i * 10, 9, (240, 196, 128))
    radial_ellipse(cv, 318, 340, 42, 38, (232, 84, 48), (178, 40, 24))
    radial_ellipse(cv, 318, 340, 30, 26, (246, 124, 76), (214, 66, 36))
    ellipse(cv, 306, 330, 8, 5, (255, 196, 150), 0.85, soft=3)
    radial_ellipse(cv, 382, 312, 30, 27, (232, 84, 48), (178, 40, 24))
    radial_ellipse(cv, 382, 312, 20, 17, (246, 124, 76), (214, 66, 36))
    ellipse(cv, 372, 304, 6, 4, (255, 196, 150), 0.85, soft=3)
    rounded_rect(cv, 612, 596, 664, 640, 8, (250, 216, 110))
    rounded_rect(cv, 612, 596, 664, 612, 8, (255, 234, 160))
    ellipse(cv, 638, 646, 34, 10, (248, 206, 92), 0.55, soft=5)
    thick_line(cv, 150, 430, 196, 760, 9, (196, 198, 202))
    thick_line(cv, 150, 430, 196, 760, 3, (232, 234, 238))
    for i in range(4):
        thick_line(cv, 132 + i * 13, 392, 140 + i * 13, 452, 3.5, (210, 212, 216))
    radial_ellipse(cv, 884, 186, 118, 104, (250, 246, 236), (206, 192, 168))
    radial_ellipse(cv, 884, 186, 92, 80, (96, 54, 30), (60, 32, 18))
    ellipse(cv, 852, 164, 34, 16, (150, 96, 56), 0.55, soft=8)
    for step in range(25):
        ang = -1.2 + step * 0.1
        ellipse(cv, 996 + 26 * math.cos(ang), 186 + 34 * math.sin(ang), 7, 7, (238, 230, 212), 0.95, soft=3)
    ellipse(cv, 430, 452, 46, 14, (255, 190, 110), 0.28, soft=10)
    ellipse(cv, 588, 606, 52, 16, (255, 190, 110), 0.22, soft=10)


def steam(cv):
    for base_x, phase in ((452, 0.0), (506, 1.7), (558, 3.4)):
        for step in range(56):
            t = step / 56
            x = base_x + 16 * math.sin(phase + t * 6.0)
            y = 428 - t * 150
            ellipse(cv, x, y, 7 + t * 8, 9 + t * 10, (255, 252, 244), 0.10 + 0.08 * t, soft=9)


def render():
    cv = Canvas(SIZE)
    background(cv)
    plate(cv)
    toast_and_sauce(cv)
    egg(cv)
    sides(cv)
    steam(cv)
    draw_text(cv, "ONE EGG, STRETCHED THREE WAYS", 514, 938, 3, (52, 30, 20))
    draw_text(cv, "ONE EGG, STRETCHED THREE WAYS", 512, 936, 3, (252, 240, 214))
    return cv


def png_bytes(cv):
    raw = bytearray()
    stride = SIZE * 3
    for y in range(SIZE):
        raw.append(0)
        raw.extend(cv.px[y * stride:(y + 1) * stride])

    def chunk(kind, data):
        body = kind + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
            + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))


def main():
    data = png_bytes(render())
    target = "/output/entry.png"
    try:
        os.makedirs("/output", exist_ok=True)
        with open(target, "wb") as fh:
            fh.write(data)
    except OSError:
        with open("entry.png", "wb") as fh:
            fh.write(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
