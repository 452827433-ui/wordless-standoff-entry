#!/usr/bin/env python3
"""Wordless Standoff: a robot vacuum faces one stubborn sock.

Pure standard library. Draws a 1024x1024 wordless cartoon scene with a
small supersampling rasterizer and writes it as a PNG to /output/entry.png
(falling back to ./output/entry.png when /output is not writable).
"""
import math
import os
import struct
import zlib

W = H = 1024
SS = 2  # supersampling factor for anti-aliasing
CW, CH = W * SS, H * SS
canvas = bytearray(CW * CH * 3)


def _blend(idx, color, alpha):
    if alpha >= 1.0:
        canvas[idx:idx + 3] = bytes(color)
    else:
        inv = 1.0 - alpha
        canvas[idx] = int(canvas[idx] * inv + color[0] * alpha)
        canvas[idx + 1] = int(canvas[idx + 1] * inv + color[1] * alpha)
        canvas[idx + 2] = int(canvas[idx + 2] * inv + color[2] * alpha)


def hspan(y, x0, x1, color, alpha=1.0):
    if y < 0 or y >= CH:
        return
    x0 = max(0, int(round(x0 * SS)))
    x1 = min(CW - 1, int(round(x1 * SS)))
    if x1 < x0:
        return
    base = (y * CW + x0) * 3
    if alpha >= 1.0:
        canvas[base:base + (x1 - x0 + 1) * 3] = bytes(color) * (x1 - x0 + 1)
    else:
        for x in range(x0, x1 + 1):
            _blend((y * CW + x) * 3, color, alpha)


def rect(x0, y0, x1, y1, color, alpha=1.0):
    for yy in range(int(y0 * SS), int(y1 * SS) + 1):
        hspan(yy, x0, x1, color, alpha)


def ellipse(cx, cy, rx, ry, color, alpha=1.0):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        hspan(yy, cx - dx, cx + dx, color, alpha)


def ring(cx, cy, rx, ry, width, color, alpha=1.0):
    y0, y1 = int((cy - ry) * SS), int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        t = (yy / SS - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        ti = (yy / SS - cy) / max(1.0, ry - width)
        if abs(ti) < 1:
            dxi = (rx - width) * math.sqrt(1 - ti * ti)
            hspan(yy, cx - dx, cx - dxi, color, alpha)
            hspan(yy, cx + dxi, cx + dx, color, alpha)
        else:
            hspan(yy, cx - dx, cx + dx, color, alpha)


def polygon(points, color, alpha=1.0):
    ys = [p[1] for p in points]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(points)
    for yy in range(y0, y1 + 1):
        y = yy / SS
        xs = []
        for i in range(n):
            x1, y1p = points[i]
            x2, y2p = points[(i + 1) % n]
            if (y1p <= y < y2p) or (y2p <= y < y1p):
                xs.append(x1 + (y - y1p) * (x2 - x1) / (y2p - y1p))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            hspan(yy, xs[i], xs[i + 1], color, alpha)


def line(x1, y1, x2, y2, width, color, alpha=1.0):
    dist = math.hypot(x2 - x1, y2 - y1)
    steps = max(1, int(dist * SS / max(1.0, width * SS * 0.4)))
    for i in range(steps + 1):
        t = i / steps
        ellipse(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t,
                width / 2, width / 2, color, alpha)


def arc(cx, cy, rx, ry, a0, a1, width, color, alpha=1.0):
    steps = max(8, int(abs(a1 - a0) * max(rx, ry) / 3))
    prev = None
    for i in range(steps + 1):
        a = a0 + (a1 - a0) * i / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            line(prev[0], prev[1], p[0], p[1], width, color, alpha)
        prev = p


def rounded_rect(x0, y0, x1, y1, r, color, alpha=1.0):
    rect(x0 + r, y0, x1 - r, y1, color, alpha)
    rect(x0, y0 + r, x1, y1 - r, color, alpha)
    for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                   (x0 + r, y1 - r), (x1 - r, y1 - r)):
        ellipse(cx, cy, r, r, color, alpha)


# Palette
WALL = (246, 238, 222)
WALL_SHADE = (238, 226, 202)
LIGHT = (255, 248, 220)
FLOOR = (196, 152, 104)
FLOOR_LINE = (168, 124, 80)
RUG = (154, 52, 56)
RUG_DARK = (128, 40, 46)
CREAM = (240, 214, 170)
INK = (38, 36, 44)
VAC_BODY = (74, 84, 98)
VAC_TOP = (102, 114, 130)
VAC_DARK = (48, 54, 66)
TEAL = (64, 196, 205)
AMBER = (245, 176, 65)
SOCK = (52, 104, 186)
SOCK_DARK = (36, 76, 142)
RED = (232, 84, 72)
YELLOW = (250, 196, 72)
WHITE = (255, 255, 255)
DUST = (206, 198, 188)


def draw_room():
    rect(0, 0, W, 640, WALL)
    rect(0, 600, W, 648, WALL_SHADE)
    # window with daylight
    polygon([(640, 90), (920, 90), (1024, 648), (560, 648)], LIGHT, 0.55)
    rounded_rect(672, 84, 912, 372, 10, (150, 118, 88))
    rect(688, 100, 896, 356, (252, 244, 214))
    rect(784, 100, 800, 356, (150, 118, 88))
    rect(688, 220, 896, 236, (150, 118, 88))
    ellipse(852, 150, 34, 34, (255, 214, 110))
    # floor boards in perspective
    rect(0, 648, W, H, FLOOR)
    for i, y in enumerate((700, 762, 836, 924)):
        rect(0, y, W, y + 5, FLOOR_LINE)
    for x in range(-300, 1400, 190):
        line(x, 648, x - 190, H, 5, FLOOR_LINE)
    # rug
    ellipse(512, 838, 468, 150, RUG_DARK)
    ellipse(512, 830, 468, 150, RUG)
    ring(512, 830, 424, 128, 7, CREAM, 0.85)
    ring(512, 830, 372, 104, 4, CREAM, 0.45)


def draw_vacuum():
    # shadow + dust puffs behind
    ellipse(330, 872, 238, 52, (90, 26, 32), 0.55)
    for cx, cy, r in ((96, 806, 40), (138, 774, 30), (74, 848, 30)):
        ellipse(cx, cy, r, r * 0.62, (226, 214, 198), 0.75)
    # body: low disc, slightly tilted toward the sock
    ellipse(330, 812, 232, 96, VAC_DARK)
    ellipse(330, 792, 232, 96, VAC_BODY)
    ellipse(330, 782, 204, 80, VAC_TOP)
    ellipse(300, 762, 130, 44, (128, 140, 156), 0.55)
    # front bumper arc facing right
    arc(330, 792, 228, 93, -0.72, 0.72, 16, AMBER)
    # lidar turret
    ellipse(268, 724, 58, 30, VAC_DARK)
    ellipse(268, 714, 58, 30, (58, 66, 80))
    ellipse(268, 712, 30, 17, TEAL)
    ellipse(258, 706, 11, 6, WHITE, 0.85)
    # side brush spinning toward the dust bunny
    for a in (-0.9, -0.55, -0.2, 0.15, 0.5):
        line(548, 842, 548 + 62 * math.cos(a), 842 + 40 * math.sin(a),
             7, WHITE)
    ellipse(548, 842, 13, 11, VAC_DARK)
    # determined face, glaring right
    ellipse(438, 786, 27, 30, (255, 240, 196))
    ellipse(496, 786, 27, 30, (255, 240, 196))
    ellipse(452, 790, 11, 13, INK)
    ellipse(510, 790, 11, 13, INK)
    line(404, 742, 462, 762, 13, INK)
    line(530, 742, 474, 762, 13, INK)
    # gritted mouth: flat line with teeth ticks
    line(438, 840, 502, 840, 7, INK)
    for tx in (452, 470, 488):
        line(tx, 832, tx, 848, 5, INK)
    # strain marks
    for x, y in ((586, 700), (606, 748), (592, 796)):
        line(x, y, x + 44, y - 14, 7, (120, 92, 60))


def draw_sock():
    ellipse(778, 884, 150, 38, (90, 26, 32), 0.55)
    # leg + foot silhouette (standing its ground)
    polygon([(700, 512), (842, 512), (842, 742), (916, 812),
             (916, 884), (700, 884), (700, 760)], SOCK)
    # heel and toe
    ellipse(724, 822, 52, 62, SOCK_DARK)
    ellipse(884, 842, 46, 44, RED)
    polygon([(842, 742), (916, 812), (916, 884), (858, 884),
             (842, 800)], SOCK)
    ellipse(884, 842, 46, 44, RED)
    # cuff stripes
    rect(700, 512, 842, 552, RED)
    rect(700, 552, 842, 588, YELLOW)
    rect(700, 588, 842, 616, WHITE)
    # outline hints
    line(700, 512, 700, 884, 8, SOCK_DARK)
    line(842, 512, 842, 742, 8, SOCK_DARK)
    # smug face
    ellipse(742, 664, 26, 30, WHITE)
    ellipse(800, 664, 26, 30, WHITE)
    ellipse(734, 668, 11, 13, INK)
    ellipse(792, 668, 11, 13, INK)
    line(712, 622, 764, 638, 12, INK)
    line(830, 622, 780, 638, 12, INK)
    arc(770, 706, 36, 20, 0.1 * math.pi, 0.75 * math.pi, 8, INK)
    # arms crossed in defiance
    line(706, 742, 838, 792, 26, SOCK_DARK)
    line(838, 742, 706, 792, 26, (44, 90, 162))
    ellipse(706, 742, 17, 17, SOCK_DARK)
    ellipse(838, 742, 17, 17, SOCK_DARK)
    # sweat-free confidence sparkle
    for cx, cy in ((668, 560), (884, 596)):
        line(cx - 16, cy, cx + 16, cy, 6, AMBER)
        line(cx, cy - 16, cx, cy + 16, 6, AMBER)


def draw_dust_bunny():
    # tiny referee between them, trembling
    ellipse(620, 902, 52, 14, (90, 26, 32), 0.45)
    for cx, cy, r in ((596, 876, 30), (624, 862, 34), (650, 878, 28),
                      (622, 884, 36)):
        ellipse(cx, cy, r, r * 0.82, DUST)
    ellipse(610, 876, 7, 9, INK)
    ellipse(638, 876, 7, 9, INK)
    ellipse(624, 894, 9, 7, (120, 108, 96))
    for x in (566, 682):
        line(x, 852, x - 12 if x < 620 else x + 12, 836, 5, (150, 138, 124))


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 2 * x * 3
            i1 = row1 + 2 * x * 3
            for c in range(3):
                raw.append((canvas[i0 + c] + canvas[i0 + 3 + c] +
                            canvas[i1 + c] + canvas[i1 + 3 + c]) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)
    return len(png)


def main():
    draw_room()
    draw_vacuum()
    draw_sock()
    draw_dust_bunny()
    out_dir = "/output"
    try:
        os.makedirs(out_dir, exist_ok=True)
        probe = os.path.join(out_dir, ".probe")
        with open(probe, "wb") as fh:
            fh.write(b"")
        os.remove(probe)
    except OSError:
        out_dir = os.path.join(os.getcwd(), "output")
        os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    size = write_png(path)
    print(f"wrote {path} ({W}x{H}, {size} bytes)")


if __name__ == "__main__":
    main()
