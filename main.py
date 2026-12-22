#!/usr/bin/env python3
"""The Cat Clearly Did Not Knock Over That Mug.

One square procedural picture, Python standard library only.
A huge orange tabby sits deadpan beside a tipped red coffee mug,
one paw still hovering incriminatingly near it, coffee flooding
toward the viewer. Rendered at 2x and downsampled for smooth edges.
Writes /output/entry.png (1024x1024). ENTRY_OUT overrides for tests.
"""
import math
import os
import struct
import sys
import zlib

W = 1024
SS = 2
CW = W * SS
canvas = bytearray(CW * CW * 3)


def C(hexstr):
    h = hexstr.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def span(y, x0, x1, col, alpha=1.0):
    if y < 0 or y >= CW:
        return
    x0 = max(0, int(x0))
    x1 = min(CW - 1, int(x1))
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 0.999:
        canvas[i:i + n * 3] = bytes(col) * n
    else:
        r, g, b = col
        ia = 1.0 - alpha
        for k in range(i, i + n * 3, 3):
            canvas[k] = int(canvas[k] * ia + r * alpha)
            canvas[k + 1] = int(canvas[k + 1] * ia + g * alpha)
            canvas[k + 2] = int(canvas[k + 2] * ia + b * alpha)


def rect(x, y, w, h, col, alpha=1.0):
    for yy in range(int(y * SS), int((y + h) * SS)):
        span(yy, x * SS, (x + w) * SS - 1, col, alpha)


def vgrad(x, y, w, h, top, bot):
    steps = int(h * SS)
    for s in range(steps):
        t = s / max(1, steps - 1)
        col = tuple(int(top[i] + (bot[i] - top[i]) * t) for i in range(3))
        span(int(y * SS) + s, x * SS, (x + w) * SS - 1, col)


def ellipse(cx, cy, rx, ry, col, alpha=1.0):
    y0 = int((cy - ry) * SS)
    y1 = int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        dy = (yy / SS - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        span(yy, (cx - dx) * SS, (cx + dx) * SS, col, alpha)


def ellipse_ring(cx, cy, rx, ry, thick, col, alpha=1.0):
    irx, iry = rx - thick, ry - thick
    y0 = int((cy - ry) * SS)
    y1 = int((cy + ry) * SS)
    for yy in range(y0, y1 + 1):
        py = yy / SS
        dy = (py - cy) / ry
        if abs(dy) > 1:
            continue
        dx = rx * math.sqrt(1 - dy * dy)
        idy = (py - cy) / iry if iry > 0 else 2
        if abs(idy) <= 1:
            idx = irx * math.sqrt(1 - idy * idy)
            span(yy, (cx - dx) * SS, (cx - idx) * SS, col, alpha)
            span(yy, (cx + idx) * SS, (cx + dx) * SS, col, alpha)
        else:
            span(yy, (cx - dx) * SS, (cx + dx) * SS, col, alpha)


def rot_ellipse(cx, cy, rx, ry, ang, col, alpha=1.0):
    ca, sa = math.cos(ang), math.sin(ang)
    ext = math.hypot(rx, ry) + 2
    for yy in range(int((cy - ext) * SS), int((cy + ext) * SS) + 1):
        if yy < 0 or yy >= CW:
            continue
        py = yy / SS - cy
        run = None
        for xx in range(int((cx - ext) * SS), int((cx + ext) * SS) + 1):
            px = xx / SS - cx
            u = (px * ca + py * sa) / rx
            v = (-px * sa + py * ca) / ry
            inside = u * u + v * v <= 1.0
            if inside and run is None:
                run = xx
            elif not inside and run is not None:
                span(yy, run, xx - 1, col, alpha)
                run = None
        if run is not None:
            span(yy, run, int((cx + ext) * SS), col, alpha)


def polygon(pts, col, alpha=1.0):
    ys = [p[1] for p in pts]
    y0, y1 = int(min(ys) * SS), int(max(ys) * SS)
    n = len(pts)
    for yy in range(y0, y1 + 1):
        py = yy / SS
        xs = []
        for i in range(n):
            x1, yy1 = pts[i]
            x2, yy2 = pts[(i + 1) % n]
            if (yy1 <= py < yy2) or (yy2 <= py < yy1):
                xs.append(x1 + (py - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            span(yy, xs[i] * SS, xs[i + 1] * SS, col, alpha)


def circle(cx, cy, r, col, alpha=1.0):
    ellipse(cx, cy, r, r, col, alpha)


def thick_line(x1, y1, x2, y2, w, col, alpha=1.0):
    dx, dy = x2 - x1, y2 - y1
    ln = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / ln * w / 2, dx / ln * w / 2
    polygon([(x1 + nx, y1 + ny), (x2 + nx, y2 + ny),
             (x2 - nx, y2 - ny), (x1 - nx, y1 - ny)], col, alpha)
    circle(x1, y1, w / 2, col, alpha)
    circle(x2, y2, w / 2, col, alpha)


def curve(p0, p1, p2, w0, w1, col, alpha=1.0, steps=60):
    for s in range(steps + 1):
        t = s / steps
        mt = 1 - t
        x = mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0]
        y = mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1]
        circle(x, y, (w0 + (w1 - w0) * t) / 2, col, alpha)


def blob(cx, cy, rx, ry, wobbles, col, alpha=1.0):
    pts = []
    for i in range(72):
        a = i / 72 * 2 * math.pi
        f = 1.0
        for freq, amp, phase in wobbles:
            f += amp * math.sin(freq * a + phase)
        pts.append((cx + rx * f * math.cos(a), cy + ry * f * math.sin(a)))
    polygon(pts, col, alpha)


def arc(cx, cy, rx, ry, a0, a1, w, col, alpha=1.0):
    steps = 48
    prev = None
    for s in range(steps + 1):
        a = a0 + (a1 - a0) * s / steps
        p = (cx + rx * math.cos(a), cy + ry * math.sin(a))
        if prev:
            thick_line(prev[0], prev[1], p[0], p[1], w, col, alpha)
        prev = p


# ---------------------------------------------------------------- palette
CREAM_WALL = C("#f6e3bd")
WALL_BOT = C("#eecfa0")
TEAL = C("#3f8f86")
TEAL_D = C("#357a72")
TEAL_L = C("#57a89d")
WOOD = C("#a9743f")
WOOD_D = C("#8a5a2e")
WOOD_L = C("#c08a4e")
ORANGE = C("#f29a3c")
ORANGE_D = C("#d97c26")
ORANGE_DD = C("#b85f16")
CREAM = C("#fff3dd")
PINK = C("#f6a8a0")
PINK_D = C("#e87f78")
INK = C("#3a2415")
GREEN = C("#4d9e57")
RED = C("#d93a2b")
RED_D = C("#b02a1e")
RED_L = C("#ef6a55")
COFFEE = C("#4a2610")
COFFEE_L = C("#6f3d1c")
WHITE = C("#ffffff")


def draw_scene():
    # ---- room: warm wall, teal tile backsplash, wooden table
    vgrad(0, 0, 1024, 560, CREAM_WALL, WALL_BOT)
    # arched window, upper right, morning light
    ellipse(848, 168, 118, 118, C("#bfe3ec"))
    rect(730, 168, 236, 250, C("#bfe3ec"))
    ellipse(848, 168, 118, 118, C("#d8f0f4"), 0.55)
    circle(900, 128, 42, C("#ffe9a3"))
    circle(900, 128, 30, C("#fff3c4"))
    blob(790, 210, 62, 24, [(3, 0.18, 0.4)], WHITE, 0.85)
    blob(878, 262, 74, 26, [(3, 0.15, 2.0)], WHITE, 0.8)
    arc(848, 168, 122, 122, math.pi, 2 * math.pi, 14, C("#8a5a2e"))
    rect(724, 162, 13, 262, C("#8a5a2e"))
    rect(959, 162, 13, 262, C("#8a5a2e"))
    rect(724, 412, 248, 14, C("#8a5a2e"))
    rect(841, 52, 13, 374, C("#8a5a2e"))
    rect(730, 238, 236, 11, C("#8a5a2e"))
    # sunbeam slanting in
    polygon([(740, 420), (960, 420), (1024, 700), (700, 700)],
            C("#ffedb8"), 0.28)
    # shelf with plant + jars, upper left (partly behind the cat)
    rect(36, 196, 300, 16, WOOD_D)
    rect(58, 212, 14, 40, WOOD_D)
    rect(292, 212, 14, 40, WOOD_D)
    polygon([(86, 196), (150, 196), (140, 140), (96, 140)], C("#c65b39"))
    rect(82, 128, 72, 16, C("#a84a2d"))
    for (lx, ly, lr) in [(92, 104, 30), (124, 82, 34), (156, 106, 28),
                         (108, 66, 24), (146, 64, 22)]:
        ellipse(lx, ly, lr, lr * 0.72, C("#4e9a51"))
    ellipse(124, 92, 26, 18, C("#67b56a"))
    rect(196, 116, 52, 80, C("#e8b04b"))
    rect(196, 116, 52, 14, C("#c98f2e"))
    rect(262, 136, 44, 60, C("#7fb3c8"))
    rect(262, 136, 44, 12, C("#5d93a8"))
    # hanging pendant lamp
    thick_line(560, 0, 560, 84, 7, INK)
    polygon([(500, 150), (620, 150), (588, 84), (532, 84)], TEAL_D)
    ellipse(560, 152, 60, 13, C("#ffe9a3"))
    circle(560, 158, 17, C("#fff3c4"))

    # backsplash tiles
    vgrad(0, 548, 1024, 150, TEAL_L, TEAL)
    for tx in range(0, 1025, 128):
        rect(tx, 548, 5, 150, TEAL_D, 0.65)
    rect(0, 620, 1024, 5, TEAL_D, 0.65)
    rect(0, 548, 1024, 7, TEAL_D, 0.8)
    for tx in range(64, 1025, 128):
        rect(tx, 548, 40, 72, WHITE, 0.07)

    # table
    vgrad(0, 698, 1024, 326, WOOD_L, WOOD_D)
    rect(0, 698, 1024, 12, C("#d29c5c"))
    for py, alpha in [(770, 0.5), (852, 0.55), (940, 0.6)]:
        rect(0, py, 1024, 6, WOOD_D, alpha)
    for i in range(9):
        gy = 726 + i * 34
        curve((30, gy), (420, gy - 14), (990, gy + 8), 4, 4,
              WOOD_D, 0.16, steps=40)
    # soft contact shadows
    ellipse(368, 946, 292, 52, C("#5d3a17"), 0.38)
    ellipse(792, 884, 212, 40, C("#5d3a17"), 0.38)


def draw_spill():
    # coffee flooding from the mug mouth toward the viewer
    blob(806, 918, 196, 74, [(3, 0.13, 0.7), (5, 0.08, 2.1)], COFFEE)
    blob(896, 852, 108, 44, [(3, 0.16, 1.9)], COFFEE)
    blob(700, 958, 118, 48, [(4, 0.12, 0.2)], COFFEE)
    polygon([(862, 800), (930, 838), (916, 884), (838, 852)], COFFEE)
    # glossy highlights
    curve((668, 930), (790, 900), (930, 928), 13, 7, COFFEE_L, 0.9)
    curve((700, 964), (820, 944), (912, 962), 9, 5, C("#8a5427"), 0.85)
    curve((838, 852), (884, 842), (936, 858), 8, 5, COFFEE_L, 0.9)
    ellipse(760, 912, 44, 10, WHITE, 0.20)
    ellipse(892, 936, 34, 8, WHITE, 0.16)
    # splashes + droplets flying right
    for (dx, dy, dr) in [(972, 806, 13), (996, 848, 9), (948, 762, 8),
                         (1002, 902, 11), (928, 716, 7), (986, 738, 6),
                         (640, 1000, 10), (588, 972, 7)]:
        circle(dx, dy, dr, COFFEE)
        circle(dx - dr * 0.3, dy - dr * 0.3, dr * 0.32, COFFEE_L)
    # a guilty little coffee paw-print trail on the table
    for (px, py, s) in [(612, 936, 1.0), (548, 978, 0.9)]:
        ellipse(px, py, 17 * s, 13 * s, COFFEE, 0.88)
        for ox, oy in [(-19, -14), (-7, -20), (7, -20), (19, -14)]:
            ellipse(px + ox * s, py + oy * s, 6.5 * s, 8.5 * s,
                    COFFEE, 0.88)


def draw_mug():
    # tipped on its side, mouth to the lower right, handle up
    # handle first (behind body): a fat ring arc
    ellipse_ring(742, 662, 66, 58, 30, RED_D)
    ellipse_ring(742, 662, 66, 58, 17, RED)
    # body: rotated cylinder, axis from (672,742) to (884,824)
    polygon([(654, 672), (858, 746), (910, 902), (692, 814)], RED)
    polygon([(654, 672), (858, 746), (876, 800), (668, 722)], RED_L)
    polygon([(680, 768), (892, 850), (910, 902), (698, 820)], RED_D, 0.55)
    # cream stripe around the body
    polygon([(716, 692), (762, 710), (814, 866), (768, 848)], CREAM)
    polygon([(716, 692), (738, 701), (790, 857), (768, 848)],
            C("#f3dfba"))
    # base disc (left end): solid closed bottom, clearly not a second mouth
    rot_ellipse(672, 742, 34, 84, math.radians(21), RED_D)
    rot_ellipse(674, 742, 25, 74, math.radians(21), RED_L)
    rot_ellipse(676, 742, 13, 48, math.radians(21), C("#f58a76"))
    # mouth (right end): rim + dark coffee inside
    rot_ellipse(884, 824, 46, 88, math.radians(21), CREAM)
    rot_ellipse(884, 824, 38, 78, math.radians(21), COFFEE)
    rot_ellipse(878, 812, 24, 52, math.radians(21), COFFEE_L, 0.8)
    # coffee pouring out of the mouth
    polygon([(898, 856), (946, 878), (938, 920), (884, 892)], COFFEE)
    curve((916, 868), (940, 896), (928, 926), 16, 10, COFFEE)
    # shine on the glaze
    curve((676, 700), (780, 742), (856, 782), 11, 6, WHITE, 0.22)
    ellipse(726, 724, 30, 12, WHITE, 0.30)


def draw_cat():
    # ---- tail curling around the right side along the table
    curve((520, 880), (648, 958), (612, 872), 64, 52, ORANGE_D)
    curve((520, 880), (648, 958), (612, 872), 48, 38, ORANGE)
    for t in (0.45, 0.68, 0.88):
        mt = 1 - t
        x = mt * mt * 520 + 2 * mt * t * 648 + t * t * 612
        y = mt * mt * 880 + 2 * mt * t * 958 + t * t * 872
        thick_line(x - 6, y - 24, x + 10, y + 24, 15, ORANGE_DD, 0.85)
    circle(612, 872, 26, ORANGE)

    # ---- sitting body: big pear
    ellipse(362, 726, 238, 252, ORANGE)
    ellipse(362, 700, 238, 252, ORANGE_D, 0.0)
    # haunches
    ellipse(196, 828, 108, 128, ORANGE)
    ellipse(528, 828, 108, 128, ORANGE)
    ellipse(196, 848, 84, 100, ORANGE_D, 0.35)
    ellipse(528, 848, 84, 100, ORANGE_D, 0.35)
    # cream chest + belly
    ellipse(362, 756, 128, 196, CREAM)
    ellipse(362, 700, 104, 150, C("#fff9ec"))
    # side stripes
    for (sx, sy, ex, ey) in [(168, 640, 226, 664), (158, 712, 220, 730),
                             (556, 640, 498, 664), (566, 712, 504, 730)]:
        thick_line(sx, sy, ex, ey, 17, ORANGE_DD, 0.75)
    # front legs planted primly together, paws side by side
    for lx in (306, 418):
        polygon([(lx - 42, 760), (lx + 42, 760), (lx + 46, 928),
                 (lx - 46, 928)], ORANGE)
        ellipse(lx, 936, 58, 34, CREAM)
        for tx in (-24, 0, 24):
            thick_line(lx + tx, 918, lx + tx, 946, 6, ORANGE_D, 0.8)
    # hind paws peeking out at the sides
    ellipse(150, 944, 72, 32, CREAM)
    ellipse(574, 944, 72, 32, CREAM)
    for px in (150, 574):
        for tx in (-28, 0, 28):
            thick_line(px + tx, 928, px + tx, 954, 6, ORANGE_D, 0.8)

    # ---- the incriminating raised paw, hovering by the mug handle
    curve((486, 660), (566, 612), (622, 566), 78, 62, ORANGE_D)
    curve((486, 660), (566, 612), (622, 566), 62, 48, ORANGE)
    ellipse(636, 556, 52, 46, CREAM)
    for (bx, by, br) in [(612, 532, 13), (640, 522, 14), (666, 534, 13),
                         (638, 562, 19)]:
        ellipse(bx, by, br, br * 1.15, PINK_D)
    ellipse(638, 562, 12, 14, PINK)

    # ---- ears
    polygon([(196, 268), (226, 96), (352, 196)], ORANGE)
    polygon([(528, 268), (498, 96), (372, 196)], ORANGE)
    polygon([(222, 240), (240, 138), (322, 202)], PINK)
    polygon([(502, 240), (484, 138), (402, 202)], PINK)
    polygon([(222, 240), (240, 138), (282, 178)], PINK_D, 0.6)
    polygon([(502, 240), (484, 138), (442, 178)], PINK_D, 0.6)

    # ---- huge head
    ellipse(362, 368, 216, 198, ORANGE)
    ellipse(362, 330, 180, 150, C("#f7ac55"), 0.35)
    # cheek fluff
    polygon([(168, 420), (118, 486), (196, 500)], ORANGE)
    polygon([(556, 420), (606, 486), (528, 500)], ORANGE)
    # forehead tabby stripes
    for (sx, sy, ex, ey) in [(362, 186, 362, 252), (300, 196, 312, 256),
                             (424, 196, 412, 256), (244, 224, 268, 274),
                             (480, 224, 456, 274)]:
        thick_line(sx, sy, ex, ey, 16, ORANGE_DD, 0.8)
    # cream muzzle
    ellipse(362, 470, 118, 82, CREAM)
    ellipse(306, 452, 62, 52, CREAM)
    ellipse(418, 452, 62, 52, CREAM)
    # blush: caught red-pawed
    ellipse(216, 452, 42, 24, PINK, 0.55)
    ellipse(508, 452, 42, 24, PINK, 0.55)

    # ---- wide innocent eyes, pupils slid guiltily toward the mug
    for ex in (276, 448):
        ellipse(ex, 366, 58, 66, WHITE)
        ellipse_ring(ex, 366, 58, 66, 7, INK)
        ellipse(ex + 16, 372, 34, 44, GREEN)
        ellipse(ex + 16, 372, 20, 34, C("#2e6b38"))
        ellipse(ex + 16, 374, 13, 26, INK)
        circle(ex + 4, 348, 11, WHITE)
        circle(ex + 28, 392, 6, WHITE, 0.9)
    # raised innocent brows
    arc(276, 292, 56, 30, math.pi * 1.12, math.pi * 1.88, 11, ORANGE_DD)
    arc(448, 292, 56, 30, math.pi * 1.12, math.pi * 1.88, 11, ORANGE_DD)
    # upper lids, heavy with innocence
    arc(276, 366, 58, 66, math.pi * 1.08, math.pi * 1.92, 10, INK)
    arc(448, 366, 58, 66, math.pi * 1.08, math.pi * 1.92, 10, INK)

    # ---- nose + tiny deadpan mouth
    polygon([(338, 446), (386, 446), (362, 472)], PINK_D)
    ellipse(362, 450, 24, 13, PINK_D)
    ellipse(354, 445, 9, 5, PINK)
    thick_line(362, 470, 362, 490, 7, INK)
    arc(340, 488, 22, 15, math.pi * 0.08, math.pi * 0.95, 7, INK)
    arc(384, 488, 22, 15, math.pi * 0.05, math.pi * 0.92, 7, INK)
    # one flat unimpressed line under the mouth sells the act
    thick_line(330, 524, 394, 524, 6, ORANGE_D, 0.65)

    # ---- whiskers
    for (x1, y1, x2, y2) in [(258, 452, 96, 420), (256, 478, 92, 484),
                             (262, 502, 118, 544), (466, 452, 628, 420),
                             (468, 478, 632, 484), (462, 502, 606, 544)]:
        thick_line(x1, y1, x2, y2, 6, C("#8a5a34"), 0.85)
    # chin + forehead shine
    ellipse(362, 238, 90, 34, WHITE, 0.16)


def render():
    draw_scene()
    draw_spill()
    draw_mug()
    draw_cat()
    # a few coffee droplets ON the innocent paw: damning evidence
    circle(606, 584, 9, COFFEE)
    circle(656, 596, 7, COFFEE)
    circle(622, 606, 6, COFFEE_L)
    # vignette
    for i in range(26):
        a = 0.05 * (1 - i / 26)
        rect(0, i * 2, 1024, 2, INK, a)
        rect(0, 1022 - i * 2, 1024, 2, INK, a)
        rect(i * 2, 0, 2, 1024, INK, a)
        rect(1022 - i * 2, 0, 2, 1024, INK, a)


def downsample():
    out = bytearray(W * W * 3)
    for y in range(W):
        r0 = (2 * y) * CW * 3
        r1 = r0 + CW * 3
        o = y * W * 3
        for x in range(W):
            i0 = r0 + x * 6
            i1 = r1 + x * 6
            j = o + x * 3
            out[j] = (canvas[i0] + canvas[i0 + 3] +
                      canvas[i1] + canvas[i1 + 3]) >> 2
            out[j + 1] = (canvas[i0 + 1] + canvas[i0 + 4] +
                          canvas[i1 + 1] + canvas[i1 + 4]) >> 2
            out[j + 2] = (canvas[i0 + 2] + canvas[i0 + 5] +
                          canvas[i1 + 2] + canvas[i1 + 5]) >> 2
    return out


def write_png(path, pixels):
    raw = bytearray()
    stride = W * 3
    for y in range(W):
        raw.append(0)
        raw += pixels[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, W, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    render()
    pixels = downsample()
    path = os.environ.get("ENTRY_OUT") or (
        sys.argv[1] if len(sys.argv) > 1 else "/output/entry.png")
    size = write_png(path, pixels)
    print("wrote %s (%d bytes)" % (path, size))


if __name__ == "__main__":
    main()
