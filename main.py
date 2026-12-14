#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot hoists its first lopsided sourdough.

Pure-stdlib procedural illustration (no PIL, no assets, no network):
a tiny supersampling rasterizer + PNG encoder draws the scene and
writes entry.png to $MAKEFUN_OUTPUT_DIR (fallback /output).
"""
import math
import os
import struct
import zlib

S = 2                      # supersample factor
W = H = 1024 * S
buf = bytearray(W * H * 3)


def C(hexstr):
    return (int(hexstr[0:2], 16), int(hexstr[2:4], 16), int(hexstr[4:6], 16))


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def span(x0, x1, y, col, alpha=255):
    if y < 0 or y >= H:
        return
    x0 = max(0, x0)
    x1 = min(W - 1, x1)
    if x1 < x0:
        return
    base = (y * W + x0) * 3
    n = x1 - x0 + 1
    if alpha >= 255:
        buf[base:base + n * 3] = bytes(col) * n
    else:
        ia = 255 - alpha
        r, g, b = col
        for i in range(base, base + n * 3, 3):
            buf[i] = (r * alpha + buf[i] * ia) // 255
            buf[i + 1] = (g * alpha + buf[i + 1] * ia) // 255
            buf[i + 2] = (b * alpha + buf[i + 2] * ia) // 255


def vgrad(top, bottom, y0=0, y1=1024):
    for yy in range(y0, y1):
        col = lerp(top, bottom, (yy - y0) / max(1, y1 - y0 - 1))
        for y in range(yy * S, yy * S + S):
            span(0, W - 1, y, col)


def ellipse(cx, cy, rx, ry, col, alpha=255, col2=None):
    cx, cy, rx, ry = cx * S, cy * S, rx * S, ry * S
    y0, y1 = int(cy - ry), int(cy + ry)
    for y in range(y0, y1 + 1):
        t = (y - cy) / ry
        if abs(t) > 1:
            continue
        dx = rx * math.sqrt(1 - t * t)
        c = lerp(col, col2, (t + 1) / 2) if col2 else col
        span(int(cx - dx), int(cx + dx), y, c, alpha)


def polygon(pts, col, alpha=255, col2=None):
    p = [(x * S, y * S) for x, y in pts]
    ys = [q[1] for q in p]
    y0, y1 = int(min(ys)), int(max(ys))
    n = len(p)
    for y in range(y0, y1 + 1):
        xs = []
        for i in range(n):
            x1, yy1 = p[i]
            x2, yy2 = p[(i + 1) % n]
            if (yy1 <= y < yy2) or (yy2 <= y < yy1):
                xs.append(x1 + (y - yy1) * (x2 - x1) / (yy2 - yy1))
        xs.sort()
        c = col
        if col2:
            c = lerp(col, col2, (y - y0) / max(1, y1 - y0))
        for i in range(0, len(xs) - 1, 2):
            span(int(xs[i]), int(xs[i + 1]), y, c, alpha)


def capsule(x1, y1, x2, y2, r, col, alpha=255):
    ang = math.atan2(y2 - y1, x2 - x1)
    pts = []
    for i in range(9):
        a = ang - math.pi / 2 + i * math.pi / 8
        pts.append((x2 + r * math.cos(a), y2 + r * math.sin(a)))
    for i in range(9):
        a = ang + math.pi / 2 + i * math.pi / 8
        pts.append((x1 + r * math.cos(a), y1 + r * math.sin(a)))
    polygon(pts, col, alpha)


def polyline(pts, r, col, alpha=255):
    for i in range(len(pts) - 1):
        capsule(pts[i][0], pts[i][1], pts[i + 1][0], pts[i + 1][1], r, col, alpha)


def bez(p0, p1, p2, p3, n=24):
    out = []
    for i in range(n + 1):
        t = i / n
        u = 1 - t
        out.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return out


def rrect(x0, y0, x1, y1, r, col, alpha=255, col2=None):
    pts = []
    for cx, cy, a0 in ((x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                       (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)):
        for i in range(7):
            a = math.radians(a0 + i * 15)
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    polygon(pts, col, alpha, col2)


def splat(cx, cy, r, col, alpha, seed):
    """Irregular flour splat: overlapping blobs around a centre."""
    ellipse(cx, cy, r, r * 0.55, col, alpha)
    for i in range(5):
        a = seed + i * 2.39996
        d = r * (0.6 + 0.12 * ((i * 37 + int(seed * 10)) % 4))
        ellipse(cx + d * math.cos(a), cy + d * 0.5 * math.sin(a),
                r * 0.45, r * 0.26, col, int(alpha * 0.75))


# ---------------------------------------------------------------- palette
INK    = C("4a2c20")   # warm dark outline
WALL_T = C("f7d9ae")
WALL_B = C("eebd8d")
CREAM  = C("fff3dd")
FLOUR  = C("fffaf0")
METAL  = C("7fc4bd")   # robot teal
METAL_D = C("4d918c")
METAL_L = C("b8e6df")
FACE   = C("2e3a42")   # dark face screen
GLOW   = C("ffd76a")   # eye amber
APRON  = C("fdf6e9")
APRON_D = C("e8d9bd")
RED    = C("d96a57")
CRUST_T = C("eaa54e")
CRUST_B = C("b96a28")
CRUST_D = C("8f4d1a")
WOOD   = C("a9743f")
WOOD_D = C("7d5027")
WOOD_L = C("c98f52")


def background():
    vgrad(WALL_T, WALL_B)
    # soft radial warmth behind the hero
    for r, a in ((520, 26), (430, 30), (340, 34)):
        ellipse(512, 470, r, r * 0.92, C("fff0cf"), a)
    # arched window, left, morning light
    arch = [(96, 560), (96, 250)] + \
        [(96 + 105 + 105 * math.cos(math.radians(180 - i * 10)),
          250 - 105 * math.sin(math.radians(180 - i * 10))) for i in range(19)] + \
        [(306, 560)]
    polygon(arch, C("f9e3b8"))
    arch2 = [(116, 548), (116, 256)] + \
        [(201 + 85 * math.cos(math.radians(180 - i * 10)),
          256 - 85 * math.sin(math.radians(180 - i * 10))) for i in range(19)] + \
        [(286, 548)]
    polygon(arch2, C("ffeec4"), col2=C("ffd9a0"))
    ellipse(205, 300, 46, 46, C("fff7dc"), 200)          # sun
    capsule(201, 180, 201, 548, 7, C("d9a869"))          # mullions
    capsule(116, 380, 286, 380, 7, C("d9a869"))
    rrect(84, 548, 318, 574, 10, WOOD_L)                 # sill
    # shelf with jars, right (soft, uncluttered)
    rrect(742, 330, 968, 352, 8, WOOD)
    for jx, jw, jh, jc in ((766, 52, 92, "e8b4a0"), (836, 44, 70, "b7d3c5"),
                           (896, 56, 104, "f2d492")):
        rrect(jx, 330 - jh, jx + jw, 330, 12, C(jc))
        rrect(jx + 6, 330 - jh - 14, jx + jw - 6, 330 - jh + 4, 6, WOOD_D)
    rrect(742, 520, 968, 542, 8, WOOD)
    for jx, jw, jh, jc in ((772, 46, 66, "f2d492"), (838, 58, 84, "e8b4a0")):
        rrect(jx, 520 - jh, jx + jw, 520, 12, C(jc))
        rrect(jx + 6, 520 - jh - 14, jx + jw - 6, 520 - jh + 4, 6, WOOD_D)
    # hanging ladle + whisk silhouettes
    capsule(936, 556, 936, 640, 6, C("b98a5a"))
    ellipse(936, 662, 24, 30, C("caa06d"))
    capsule(884, 556, 884, 612, 6, C("b98a5a"))
    for dx in (-16, 0, 16):
        polyline(bez((884, 612), (884 + dx, 650), (884 + dx, 680), (884, 700), 12),
                 4, C("caa06d"))
    # string lights across the top corners
    for side in (0, 1):
        pts = bez((side * 1024, 26), (170 + side * 684, 120),
                  (330 + side * 364, 96), (430 + side * 164, 40), 28)
        polyline(pts, 3, C("b98a5a"))
        for i in range(2, 27, 4):
            x, y = pts[i]
            ellipse(x, y + 16, 17, 17, GLOW, 60)
            ellipse(x, y + 16, 8, 10, C("ffe9a8"))
    # counter
    polygon([(0, 856), (1024, 856), (1024, 1024), (0, 1024)], WOOD_L, col2=WOOD)
    polygon([(0, 856), (1024, 856), (1024, 880), (0, 880)], C("dda968"))
    for gy in (916, 956, 996):
        capsule(0, gy, 1024, gy - 6, 3, WOOD_D, 90)
    # checked cloth runner under the robot
    polygon([(300, 1024), (724, 1024), (668, 884), (356, 884)], C("f6e7ce"))
    for i in range(5):
        x = 356 + i * 78
        polygon([(x, 884), (x + 34, 884), (x + 52, 1024), (x + 8, 1024)], RED, 70)
    polygon([(300, 1024), (724, 1024), (668, 884), (356, 884)], RED, 0)


def props():
    # tipped flour sack, left of the robot, spilling a pile
    ellipse(196, 918, 118, 34, INK, 60)                  # shadow
    sack = bez((118, 918), (104, 812), (150, 748), (214, 742), 16) + \
        bez((214, 742), (282, 748), (300, 830), (292, 918), 16)
    polygon(sack, C("e9dcc2"), col2=C("cdb894"))
    polygon(bez((150, 760), (196, 724), (238, 724), (268, 762), 14) +
            [(252, 792), (168, 792)], C("d8c49c"))       # folded cuff
    ellipse(210, 758, 52, 20, FLOUR)                     # flour heaped in mouth
    ellipse(210, 752, 34, 14, C("ffffff"))
    ellipse(210, 838, 34, 34, C("f4ead2"))
    capsule(210, 862, 210, 816, 4, C("c9962e"))
    for wy in (824, 838, 852):
        capsule(210, wy, 196, wy - 12, 4, C("c9962e"))
        capsule(210, wy, 224, wy - 12, 4, C("c9962e"))
    capsule(168, 896, 252, 896, 5, RED, 150)             # sack stripe
    capsule(182, 912, 238, 912, 5, RED, 110)
    splat(320, 926, 62, FLOUR, 235, 1.3)                 # spilled pile
    ellipse(320, 916, 40, 16, C("ffffff"), 235)
    splat(118, 946, 40, FLOUR, 200, 4.1)
    # mixing bowl + eggs, right
    ellipse(836, 926, 104, 28, INK, 60)
    bowl = bez((742, 856), (756, 934), (916, 934), (930, 856), 20)
    polygon(bowl + [(930, 856), (742, 856)], RED, col2=C("b44a38"))
    ellipse(836, 856, 94, 20, C("f3e2c8"))
    ellipse(836, 852, 78, 15, C("f8ecd4"))               # dough in bowl
    ellipse(812, 846, 30, 10, FLOUR, 220)
    for ex, ey in ((700, 930), (762, 946)):
        ellipse(ex, ey, 24, 30, C("f7e8d2"))
        ellipse(ex - 7, ey - 10, 8, 12, C("fffaf0"), 200)
    # rolling pin leaning behind bowl
    capsule(876, 800, 972, 872, 20, WOOD_L)
    capsule(852, 782, 882, 806, 10, WOOD_D)
    capsule(966, 866, 996, 890, 10, WOOD_D)
    splat(930, 862, 26, FLOUR, 180, 2.2)


def robot():
    cx = 512
    ellipse(cx, 952, 196, 34, INK, 48)                   # ground shadow
    # ---- legs & feet (stubby, tiptoeing with effort) ----
    capsule(452, 866, 446, 922, 30, METAL_D)
    capsule(572, 866, 580, 922, 30, METAL_D)
    ellipse(438, 938, 58, 26, INK)
    ellipse(438, 932, 54, 24, RED, col2=C("b44a38"))
    ellipse(590, 938, 58, 26, INK)
    ellipse(590, 932, 54, 24, RED, col2=C("b44a38"))
    splat(420, 922, 20, FLOUR, 200, 0.7)
    # ---- arms raised overhead (behind board, drawn first) ----
    for sx, ex, hx in ((404, 330, 292), (620, 694, 732)):
        capsule(sx, 716, ex, 560, 34, INK)
        capsule(sx, 716, ex, 560, 27, METAL, )
        capsule(ex, 560, hx, 366, 32, INK)
        capsule(ex, 560, hx, 366, 25, METAL)
        ellipse(ex, 560, 34, 34, METAL_D)                # elbow joint
        ellipse(ex, 560, 15, 15, METAL_L)
        splat((sx + ex) // 2, 640, 22, FLOUR, 190, sx / 90.0)
    # ---- body: rounded barrel torso ----
    body = bez((404, 700), (388, 820), (420, 892), (512, 896), 18) + \
        bez((512, 896), (604, 892), (636, 820), (620, 700), 18) + \
        bez((620, 700), (560, 664), (464, 664), (404, 700), 14)
    polygon([(x + (x - cx) * 0.045, y + (y - 780) * 0.045) for x, y in body], INK)
    polygon(body, METAL_L, col2=METAL)
    ellipse(452, 740, 30, 66, C("ffffff"), 90)           # sheen
    # shoulder caps
    ellipse(404, 712, 42, 42, METAL_D)
    ellipse(620, 712, 42, 42, METAL_D)
    ellipse(404, 712, 18, 18, METAL_L)
    ellipse(620, 712, 18, 18, METAL_L)
    # ---- apron ----
    apron = bez((448, 688), (440, 800), (452, 884), (512, 888), 16) + \
        bez((512, 888), (572, 884), (584, 800), (576, 688), 16) + \
        [(540, 664), (484, 664)]
    polygon(apron, APRON, col2=APRON_D)
    capsule(484, 664, 470, 612, 9, APRON_D)              # neck straps
    capsule(540, 664, 554, 612, 9, APRON_D)
    rrect(472, 800, 552, 862, 14, C("f3e6cb"))           # pocket
    capsule(472, 800, 552, 800, 5, APRON_D)
    heart = bez((512, 738), (500, 718), (478, 724), (482, 744), 12) + \
        bez((482, 744), (486, 762), (502, 772), (512, 782), 12) + \
        bez((512, 782), (522, 772), (538, 762), (542, 744), 12) + \
        bez((542, 744), (546, 724), (524, 718), (512, 738), 12)
    polygon(heart, RED)                                  # little heart badge
    ellipse(498, 736, 6, 5, C("f2a08c"), 200)
    splat(466, 716, 28, FLOUR, 195, 2.9)                 # flour all over apron
    splat(556, 830, 28, FLOUR, 215, 5.4)
    splat(512, 866, 24, FLOUR, 200, 1.1)
    # flour handprint on apron
    ellipse(472, 786, 14, 16, FLOUR, 225)
    for dx, dy in ((-16, -16), (-6, -22), (5, -23), (15, -17)):
        ellipse(472 + dx, 786 + dy, 6, 11, FLOUR, 225)
    # ---- neck + head ----
    rrect(486, 620, 538, 676, 12, METAL_D)
    ellipse(cx, 512, 168, 148, INK)                      # outline
    ellipse(cx, 512, 160, 140, METAL_L, col2=METAL)
    ellipse(430, 448, 44, 62, C("ffffff"), 110)          # head sheen
    # ear caps / dials
    for ex in (356, 668):
        ellipse(ex, 524, 30, 44, METAL_D)
        ellipse(ex, 524, 17, 28, RED)
        ellipse(ex, 524, 7, 12, C("f2a08c"))
    # face screen
    ellipse(cx, 528, 128, 106, C("22303a"))
    ellipse(cx, 522, 122, 100, FACE, col2=C("3d505c"))
    # eyes: left wide & hopeful looking up, right squinting with pride
    ellipse(462, 506, 34, 42, GLOW, 90)                  # glow
    ellipse(462, 504, 25, 34, GLOW)
    ellipse(462, 496, 15, 22, C("fff3c4"))
    ellipse(470, 486, 7, 10, C("ffffff"))                # sparkle
    polyline(bez((536, 512), (556, 492), (584, 492), (602, 514), 16), 11, GLOW)
    ellipse(569, 504, 30, 26, GLOW, 70)
    # raised proud brows
    polyline(bez((430, 448), (452, 434), (478, 434), (494, 446), 12), 8, C("9fd8d2"))
    polyline(bez((532, 446), (552, 430), (582, 430), (600, 444), 12), 8, C("9fd8d2"))
    # rosy cheek glow
    ellipse(424, 566, 27, 16, C("ff8f6b"), 165)
    ellipse(602, 566, 27, 16, C("ff8f6b"), 165)
    # proud little open smile
    smile = bez((478, 564), (496, 600), (532, 600), (548, 562), 16)
    polygon(smile + bez((548, 562), (530, 580), (498, 580), (478, 564), 12),
            C("7a3b2a"))
    ellipse(513, 590, 14, 7, C("e88a72"))                # tongue
    # flour dusted all over the face
    splat(414, 466, 32, FLOUR, 185, 0.4)
    splat(614, 450, 27, FLOUR, 175, 2.0)
    splat(576, 614, 24, FLOUR, 165, 4.6)
    splat(446, 596, 19, FLOUR, 160, 1.8)
    for fx, fy, fr in ((398, 540, 7), (630, 540, 6), (560, 606, 6), (470, 428, 7)):
        ellipse(fx, fy, fr, fr, FLOUR, 200)


def loaf_and_board():
    dy = -54  # hoisted clear above the head
    def E(cx, cy, rx, ry, col, alpha=255, col2=None):
        ellipse(cx, cy + dy, rx, ry, col, alpha, col2)
    def P(pts, col, alpha=255, col2=None):
        polygon([(x, y + dy) for x, y in pts], col, alpha, col2)
    def L(pts, r, col, alpha=255):
        polyline([(x, y + dy) for x, y in pts], r, col, alpha)
    def CAP(x1, y1, x2, y2, r, col, alpha=255):
        capsule(x1, y1 + dy, x2, y2 + dy, r, col, alpha)
    def SP(cx, cy, r, col, alpha, seed):
        splat(cx, cy + dy, r, col, alpha, seed)
    # board tilted: right side dipping under the loaf's weight
    board = [(252, 398), (772, 446), (766, 486), (258, 440)]
    P([(x, y + 8) for x, y in board], INK)
    P(board, WOOD_L, col2=WOOD)
    CAP(268, 420, 756, 466, 4, WOOD_D, 130)
    CAP(272, 434, 752, 478, 4, WOOD_D, 90)
    # hands gripping board ends
    for hx, hy in ((292, 420), (732, 452)):
        E(hx, hy, 34, 30, INK)
        E(hx, hy, 28, 25, METAL_L, col2=METAL)
        for f in range(3):
            CAP(hx - 14 + f * 14, hy + 16, hx - 14 + f * 14, hy + 34, 7, METAL_D)
        SP(hx, hy - 8, 20, FLOUR, 200, hx / 70.0)
    # ---- the loaf: high proud dome left, sagging droop right ----
    outline = []
    outline += bez((302, 406), (278, 316), (344, 198), (486, 178), 22)
    outline += bez((486, 178), (596, 164), (668, 214), (700, 286), 18)
    outline += bez((700, 286), (742, 330), (758, 392), (744, 452), 16)   # droop over edge
    outline += bez((744, 452), (736, 512), (700, 540), (672, 512), 14)   # drippy tip
    outline += bez((672, 512), (652, 486), (660, 448), (646, 428), 10)
    outline += bez((646, 428), (540, 452), (392, 436), (300, 404), 16)
    cx, cy = 520, 330
    P([(x + (x - cx) * 0.03, y + (y - cy) * 0.03) for x, y in outline], INK)
    P(outline, CRUST_T, col2=CRUST_B)
    # baked shading: darker base band + warm top highlight
    base = bez((316, 392), (440, 430), (580, 434), (648, 414), 18) + \
        bez((648, 414), (540, 452), (392, 436), (316, 392), 14)
    P(base, CRUST_D, 110)
    E(452, 238, 128, 58, C("f7c46e"), 110)
    E(420, 222, 74, 34, C("ffd98c"), 120)
    E(706, 400, 34, 66, C("d98a3c"), 130)          # droop shading
    # score marks: pale diagonal slashes that opened in the oven
    for sx, sy, ln in ((388, 272, 104), (490, 230, 116), (586, 256, 96)):
        top = bez((sx - ln // 2, sy + 18), (sx - ln // 5, sy - 20),
                  (sx + ln // 4, sy - 22), (sx + ln // 2, sy - 2), 16)
        bot = bez((sx + ln // 2, sy - 2), (sx + ln // 5, sy + 12),
                  (sx - ln // 4, sy + 16), (sx - ln // 2, sy + 18), 16)
        P(top + bot, C("f6dfae"))
        L(bez((sx - ln // 2 + 8, sy + 14), (sx, sy - 6),
              (sx + ln // 4, sy - 8), (sx + ln // 2 - 8, sy + 1), 14), 4, C("fff3d0"))
    # a crack + smooth escaping steam curls
    L(bez((640, 300), (664, 330), (656, 362), (678, 392), 14), 6, CRUST_D, 200)
    for sx, ph in ((430, 0.0), (545, 1.7)):
        steam = [(sx + 20 * math.sin(ph + i * 0.34), 158 - i * 8) for i in range(13)]
        L(steam, 6, C("ffffff"), 70)
    # flour dusting on the crust
    SP(372, 330, 32, FLOUR, 150, 1.2)
    SP(612, 330, 26, FLOUR, 145, 3.9)
    SP(500, 196, 24, FLOUR, 135, 5.1)
    # crumbs tumbling off the drooping tip
    for fx, fy, fr in ((736, 632, 9), (760, 672, 7), (714, 690, 6), (776, 614, 6)):
        E(fx, fy, fr, fr * 0.8, C("d98a3c"))
        E(fx - 2, fy - 2, fr * 0.45, fr * 0.35, C("f7c46e"))
    # triumphant sparkles around the loaf
    for sx, sy, sr in ((252, 238, 20), (824, 196, 16), (716, 150, 13)):
        star = [(sx, sy - sr), (sx + sr * 0.28, sy - sr * 0.28), (sx + sr, sy),
                (sx + sr * 0.28, sy + sr * 0.28), (sx, sy + sr),
                (sx - sr * 0.28, sy + sr * 0.28), (sx - sr, sy),
                (sx - sr * 0.28, sy - sr * 0.28)]
        P(star, C("ffcf5e"), 235)


def flour_clouds():
    # soft puffs still hanging in the air from the fight with the flour bag
    for cx, cy, r, a in ((238, 640, 54, 90), (786, 626, 62, 85), (150, 470, 42, 70),
                         (872, 452, 46, 70), (330, 262, 38, 60), (706, 210, 40, 55)):
        splat(cx, cy, r, FLOUR, a, cx / 61.0)
    # drifting motes
    for i in range(46):
        x = (i * 197 + 83) % 1024
        y = (i * 149 + 41) % 820
        r = 3 + (i * 7) % 5
        ellipse(x, y, r, r, FLOUR, 120)


def finish():
    """Downsample 2x with a gentle warm vignette, then PNG-encode."""
    out = bytearray(1024 * 1024 * 3)
    for y in range(1024):
        vy = (y - 512) / 512.0
        row = y * 2 * W * 3
        orow = y * 1024 * 3
        for x in range(1024):
            vx = (x - 512) / 512.0
            vig = 1.0 - 0.16 * max(0.0, vx * vx + vy * vy - 0.55)
            i = row + x * 6
            j = orow + x * 3
            w3 = W * 3
            out[j] = min(255, int((buf[i] + buf[i + 3] + buf[i + w3] + buf[i + w3 + 3]) * 0.25 * vig))
            out[j + 1] = min(255, int((buf[i + 1] + buf[i + 4] + buf[i + w3 + 1] + buf[i + w3 + 4]) * 0.25 * vig))
            out[j + 2] = min(255, int((buf[i + 2] + buf[i + 5] + buf[i + w3 + 2] + buf[i + w3 + 5]) * 0.25 * vig))
    raw = bytearray()
    for y in range(1024):
        raw.append(0)
        raw += out[y * 3072:(y + 1) * 3072]

    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    png = (b"\x89PNG\r\n\x1a\n"
           + chunk(b"IHDR", struct.pack(">IIBBBBB", 1024, 1024, 8, 2, 0, 0, 0))
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9))
           + chunk(b"IEND", b""))
    return png


def main():
    background()
    props()
    robot()
    loaf_and_board()
    flour_clouds()
    png = finish()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "entry.png")
    with open(path, "wb") as f:
        f.write(png)
    os.chmod(path, 0o644)


if __name__ == "__main__":
    main()
