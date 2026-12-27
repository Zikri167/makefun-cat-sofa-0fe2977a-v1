#!/usr/bin/env python3
"""One Image: The Cat Who Definitely Didn't Touch the Sofa.

Pure-stdlib flat illustration. A small scanline rasterizer draws the scene
into an RGB framebuffer and a hand-written PNG encoder writes entry.png.
No text, no panels: an innocent black cat, a wrecked teal sofa, and one
damning puff of stuffing the cat has not noticed.
"""
import math
import os
import struct
import zlib

W = H = 1024

# ---------------------------------------------------------------- palette
INK = (24, 32, 43)          # outlines
WALL_TOP = (240, 176, 42)   # mustard
WALL_BOT = (219, 141, 28)
FLOOR = (138, 79, 45)
FLOOR_DK = (112, 61, 34)
CARPET = (178, 62, 44)      # brick red
CARPET_DK = (146, 46, 34)
CARPET_LN = (226, 138, 92)
TEAL = (13, 122, 134)       # sofa
TEAL_LT = (24, 148, 158)
TEAL_MD = (16, 108, 120)
TEAL_DK = (9, 84, 96)
TEAL_DEEP = (6, 62, 74)
CREAM = (252, 240, 205)     # stuffing
STUFF_Y = (243, 219, 152)
CAT = (26, 28, 38)          # near-black fur
CAT_LT = (58, 66, 84)       # fur detail lines
GREEN = (64, 196, 110)
GREEN_DK = (28, 128, 70)
PINK = (244, 130, 152)
PINK_DK = (214, 92, 118)
WHITE = (255, 252, 244)
WOOD = (96, 54, 30)


class Canvas:
    def __init__(self):
        self.px = bytearray(W * H * 3)

    def span(self, y, x1, x2, color):
        if y < 0 or y >= H:
            return
        x1 = max(0, int(math.ceil(x1)))
        x2 = min(W - 1, int(math.floor(x2)))
        if x2 < x1:
            return
        i = (y * W + x1) * 3
        self.px[i:i + (x2 - x1 + 1) * 3] = bytes(color) * (x2 - x1 + 1)

    def blend_span(self, y, x1, x2, color, alpha):
        if y < 0 or y >= H:
            return
        x1 = max(0, int(math.ceil(x1)))
        x2 = min(W - 1, int(math.floor(x2)))
        ia = 1.0 - alpha
        for x in range(x1, x2 + 1):
            i = (y * W + x) * 3
            self.px[i] = int(self.px[i] * ia + color[0] * alpha)
            self.px[i + 1] = int(self.px[i + 1] * ia + color[1] * alpha)
            self.px[i + 2] = int(self.px[i + 2] * ia + color[2] * alpha)

    def poly(self, pts, color):
        ys = [p[1] for p in pts]
        y0, y1 = max(0, int(math.floor(min(ys)))), min(H - 1, int(math.ceil(max(ys))))
        n = len(pts)
        for y in range(y0, y1 + 1):
            yc = y + 0.5
            xs = []
            for i in range(n):
                x1, yy1 = pts[i]
                x2, yy2 = pts[(i + 1) % n]
                if (yy1 <= yc < yy2) or (yy2 <= yc < yy1):
                    xs.append(x1 + (yc - yy1) * (x2 - x1) / (yy2 - yy1))
            xs.sort()
            for i in range(0, len(xs) - 1, 2):
                self.span(y, xs[i], xs[i + 1], color)

    def ellipse(self, cx, cy, rx, ry, color, rot=0.0, alpha=None):
        if rot:
            pts = []
            ca, sa = math.cos(rot), math.sin(rot)
            for i in range(56):
                t = 2 * math.pi * i / 56
                ex, ey = rx * math.cos(t), ry * math.sin(t)
                pts.append((cx + ex * ca - ey * sa, cy + ex * sa + ey * ca))
            self.poly(pts, color)
            return
        y0 = max(0, int(math.floor(cy - ry)))
        y1 = min(H - 1, int(math.ceil(cy + ry)))
        for y in range(y0, y1 + 1):
            d = (y + 0.5 - cy) / ry
            if abs(d) >= 1:
                continue
            dx = rx * math.sqrt(1 - d * d)
            if alpha is None:
                self.span(y, cx - dx, cx + dx, color)
            else:
                self.blend_span(y, cx - dx, cx + dx, color, alpha)

    def circle(self, cx, cy, r, color):
        self.ellipse(cx, cy, r, r, color)

    def ring(self, cx, cy, rx, ry, width, color, rot=0.0):
        self.ellipse(cx, cy, rx, ry, color, rot)
        # inner cut is painted by caller colour where needed; here we use
        # a shrinking series only when a hole colour is supplied via hole()
        self._ring_inner = (cx, cy, rx - width, ry - width, rot)

    def hole(self, color):
        cx, cy, rx, ry, rot = self._ring_inner
        self.ellipse(cx, cy, rx, ry, color, rot)

    def line(self, p1, p2, width, color):
        dx, dy = p2[0] - p1[0], p2[1] - p1[1]
        length = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / length * width / 2, dx / length * width / 2
        self.poly([(p1[0] + nx, p1[1] + ny), (p2[0] + nx, p2[1] + ny),
                   (p2[0] - nx, p2[1] - ny), (p1[0] - nx, p1[1] - ny)], color)
        self.circle(p1[0], p1[1], width / 2, color)
        self.circle(p2[0], p2[1], width / 2, color)

    def polyline(self, pts, width, color):
        for a, b in zip(pts, pts[1:]):
            self.line(a, b, width, color)


def rot_pt(cx, cy, x, y, ang):
    ca, sa = math.cos(ang), math.sin(ang)
    return (cx + x * ca - y * sa, cy + x * sa + y * ca)


def rounded_rect_pts(cx, cy, w, h, r, ang=0.0):
    pts = []
    corners = [(w / 2 - r, -h / 2 + r, -90), (w / 2 - r, h / 2 - r, 0),
               (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180)]
    for ccx, ccy, start in corners:
        for i in range(9):
            t = math.radians(start + i * 90 / 8)
            pts.append(rot_pt(cx, cy, ccx + r * math.cos(t), ccy + r * math.sin(t), ang))
    return pts


def bezier(p0, p1, p2, p3, steps=28):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u**3 * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t**3 * p3[0],
                    u**3 * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t**3 * p3[1]))
    return pts


def quad(p0, p1, p2, steps=24):
    pts = []
    for i in range(steps + 1):
        t = i / steps
        u = 1 - t
        pts.append((u * u * p0[0] + 2 * u * t * p1[0] + t * t * p2[0],
                    u * u * p0[1] + 2 * u * t * p1[1] + t * t * p2[1]))
    return pts


def scaled(pts, cx, cy, f):
    return [(cx + (x - cx) * f, cy + (y - cy) * f) for x, y in pts]


def outlined(cv, pts, cx, cy, grow, fill, outline=INK):
    cv.poly(scaled(pts, cx, cy, grow), outline)
    cv.poly(pts, fill)


def outlined_ellipse(cv, cx, cy, rx, ry, fill, ow=7, rot=0.0):
    cv.ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
    cv.ellipse(cx, cy, rx, ry, fill, rot)


def outlined_rrect(cv, cx, cy, w, h, r, ang, fill, ow=8):
    cv.poly(rounded_rect_pts(cx, cy, w + 2 * ow, h + 2 * ow, r + ow, ang), INK)
    cv.poly(rounded_rect_pts(cx, cy, w, h, r, ang), fill)


def puff(cv, cx, cy, r, seed=0):
    """A cluster of stuffing circles, cream with yellow shading."""
    blobs = [(0, 0, 1.0), (-0.62, 0.18, 0.66), (0.6, 0.22, 0.7),
             (-0.3, -0.45, 0.62), (0.34, -0.42, 0.6), (0.05, 0.5, 0.66)]
    for i, (dx, dy, s) in enumerate(blobs):
        jx = ((seed * 37 + i * 53) % 11 - 5) * r * 0.03
        cv.circle(cx + dx * r + jx, cy + dy * r, r * s + 3, INK)
    for i, (dx, dy, s) in enumerate(blobs):
        jx = ((seed * 37 + i * 53) % 11 - 5) * r * 0.03
        cv.circle(cx + dx * r + jx, cy + dy * r, r * s, CREAM)
    # pale-yellow shading only as small crescents low on a few blobs,
    # so the stuffing reads as cotton, not popcorn or fried eggs
    for dx, dy in [(-0.45, 0.42), (0.42, 0.48), (0.02, 0.68)]:
        cv.ellipse(cx + dx * r, cy + dy * r, r * 0.34, r * 0.2, STUFF_Y)
    for dx, dy in [(-0.2, -0.18), (0.3, -0.3), (-0.55, 0.05)]:
        cv.ellipse(cx + dx * r, cy + dy * r, r * 0.3, r * 0.18, WHITE)


def slash(cv, x, y, length, ang, width=13):
    """One claw slash: dark tear with cream stuffing bursting through."""
    dx, dy = math.cos(ang), math.sin(ang)
    nx, ny = -dy, dx
    pts = []
    for i in range(7):
        t = i / 6
        wob = math.sin(t * math.pi) * width * (0.75 + 0.25 * math.sin(t * 9))
        pts.append((x + dx * length * t + nx * wob, y + dy * length * t + ny * wob))
    for i in range(6, -1, -1):
        t = i / 6
        wob = math.sin(t * math.pi) * width * (0.75 + 0.25 * math.cos(t * 7))
        pts.append((x + dx * length * t - nx * wob, y + dy * length * t - ny * wob))
    cv.poly(pts, INK)
    inner = [(px + (x + dx * length / 2 - px) * 0.34,
              py + (y + dy * length / 2 - py) * 0.34) for px, py in pts]
    cv.poly(inner, CREAM)


def fur_tuft(cv, cx, cy, size, ang):
    """A wisp of black fur: three thin curved strands from one root."""
    for spread, bend in [(-0.34, -0.3), (0.0, -0.42), (0.34, -0.26)]:
        pts = []
        for i in range(9):
            t = i / 8
            u = (t - 0.5) * size
            v = (spread * t + bend * math.sin(t * math.pi * 0.7)) * size * 0.55
            pts.append(rot_pt(cx, cy, u, v, ang))
        cv.polyline(pts, max(4.0, size * 0.11), CAT)


def paw_print(cv, cx, cy, s, ang, color=CREAM):
    ca, sa = math.cos(ang), math.sin(ang)

    def place(dx, dy):
        return (cx + (dx * ca - dy * sa) * s, cy + (dx * sa + dy * ca) * s)
    x, y = place(0, 6)
    cv.ellipse(x, y, 18 * s, 15 * s, INK, ang)
    cv.ellipse(x, y, 15 * s, 12 * s, color, ang)
    for dx, dy in [(-17, -8), (-6, -14), (6, -14), (17, -8)]:
        x, y = place(dx, dy)
        cv.ellipse(x, y, 8.5 * s, 10.5 * s, INK, ang)
        cv.ellipse(x, y, 6.5 * s, 8.5 * s, color, ang)


# ---------------------------------------------------------------- scene
def draw(cv):
    # ---- wall: mustard gradient, faint dots, skirting
    for y in range(0, 730):
        t = y / 730
        col = tuple(int(WALL_TOP[i] + (WALL_BOT[i] - WALL_TOP[i]) * t) for i in range(3))
        cv.span(y, 0, W - 1, col)
    for gy in range(46, 700, 92):
        for gx in range(46 + (gy // 92 % 2) * 46, 1024, 92):
            cv.circle(gx, gy, 5, (226, 156, 34))
    # floor with plank lines
    cv.poly([(0, 716), (1024, 686), (1024, 1024), (0, 1024)], FLOOR)
    for i in range(6):
        y = 752 + i * 52
        cv.line((0, y + 18), (1024, y - 12), 5, FLOOR_DK)
    cv.poly([(0, 700), (1024, 672), (1024, 692), (0, 722)], (250, 226, 178))
    cv.poly([(0, 700), (1024, 672), (1024, 678), (0, 706)], INK)

    # ---- crooked picture, top-left: a fish the cat also knows nothing about
    ang = math.radians(-6)
    outlined_rrect(cv, 196, 138, 300, 196, 10, ang, (250, 232, 190), 10)
    cv.poly(rounded_rect_pts(196, 138, 258, 154, 6, ang), (168, 214, 220))
    fx, fy = rot_pt(196, 138, -6, 2, ang)
    cv.ellipse(fx, fy, 72, 34, (240, 116, 64), ang)
    tx, ty = rot_pt(196, 138, 82, 2, ang)
    cv.poly([rot_pt(196, 138, 52, 2, ang), rot_pt(196, 138, 108, -34, ang),
             rot_pt(196, 138, 108, 38, ang)], (240, 116, 64))
    ex, ey = rot_pt(196, 138, -42, -8, ang)
    cv.circle(ex, ey, 8, INK)
    for bx, by, br in [(66, -48, 9), (92, -62, 6), (-88, 44, 7)]:
        px, py = rot_pt(196, 138, bx, by, ang)
        cv.ring(px, py, br, br, 3, WHITE)
        cv.hole((168, 214, 220))

    # ---- crooked wall clock above the sofa, knocked askew in the incident
    cv.circle(838, 132, 86, INK)
    cv.circle(838, 132, 76, (250, 232, 190))
    cv.circle(838, 132, 64, WHITE)
    for i in range(12):
        t = 2 * math.pi * i / 12 + 0.22
        r1 = 50 if i % 3 == 0 else 56
        cv.line((838 + r1 * math.cos(t), 132 + r1 * math.sin(t)),
                (838 + 60 * math.cos(t), 132 + 60 * math.sin(t)), 6 if i % 3 == 0 else 4, INK)
    cv.line((838, 132), (806, 96), 9, INK)
    cv.line((838, 132), (880, 148), 7, INK)
    cv.circle(838, 132, 9, CARPET)

    # ---- carpet
    cv.ellipse(560, 902, 512, 148, INK)
    cv.ellipse(560, 902, 500, 138, CARPET)
    cv.ellipse(560, 902, 442, 112, CARPET_DK)
    cv.ellipse(560, 902, 428, 104, CARPET)
    for i in range(26):
        t = 2 * math.pi * i / 26
        cv.circle(560 + 466 * math.cos(t), 902 + 124 * math.sin(t), 7, CARPET_LN)

    # ---- sofa shadow
    cv.ellipse(712, 806, 330, 52, (90, 40, 26), alpha=0.45)

    # ---- sofa, tilted a few degrees like it lost an argument
    tilt = math.radians(-5)
    # legs
    for lx, ly in [(492, 742), (918, 706)]:
        cv.poly([(lx - 16, ly), (lx + 18, ly - 4), (lx + 10, ly + 52), (lx - 8, ly + 54)], WOOD)
        cv.poly([(lx - 16, ly), (lx + 18, ly - 4), (lx + 16, ly + 8), (lx - 14, ly + 12)], INK)
    # backrest shell + cushions
    outlined_rrect(cv, 706, 452, 574, 392, 84, tilt, TEAL_MD, 9)
    outlined_rrect(cv, 574, 438, 248, 292, 56, tilt, TEAL_LT, 7)
    outlined_rrect(cv, 828, 416, 248, 292, 56, tilt, TEAL, 7)
    # cushion button tufts
    for bx, by in [(574, 438), (828, 416)]:
        cv.circle(bx, by, 10, TEAL_DK)
        cv.circle(bx - 3, by - 3, 4, TEAL_LT)
    # seat base + cushions
    outlined_rrect(cv, 706, 648, 590, 176, 52, tilt, TEAL_DK, 9)
    outlined_rrect(cv, 578, 622, 256, 122, 44, tilt, TEAL, 7)
    outlined_rrect(cv, 832, 600, 256, 122, 44, tilt, TEAL_LT, 7)
    # arms
    outlined_rrect(cv, 438, 566, 118, 318, 54, tilt, TEAL, 9)
    outlined_rrect(cv, 962, 516, 118, 330, 54, tilt, TEAL_MD, 9)
    cv.ellipse(438, 428, 46, 30, TEAL_LT, tilt)
    cv.ellipse(962, 378, 46, 30, TEAL_LT, tilt)
    # soft shade low on the back cushions, highlight along their tops
    for bx, by in [(574, 438), (828, 416)]:
        cv.poly(rounded_rect_pts(bx, by + 104, 216, 62, 28, tilt), TEAL_MD)
        cv.polyline(quad((bx - 92, by - 118), (bx, by - 140), (bx + 92, by - 128)), 10, (52, 176, 184))

    # ---- evidence 1: claw slashes + stuffing bursting from back cushions
    for i in range(4):
        slash(cv, 500 + i * 34, 330 + i * 8, 168, math.radians(58), 15)
    puff(cv, 560, 452, 40, seed=3)
    puff(cv, 618, 402, 30, seed=5)
    for i in range(3):
        slash(cv, 788 + i * 36, 322 + i * 6, 138, math.radians(64), 13)
    puff(cv, 858, 428, 34, seed=7)
    # slashes on the left arm front, right where a cat would sharpen
    for i in range(3):
        slash(cv, 442 + i * 24, 486, 92, math.radians(80), 10)
    puff(cv, 470, 596, 24, seed=9)

    # ---- evidence 2: cat-shaped dent pressed into the right seat cushion
    dx, dy = 836, 598
    cv.ellipse(dx + 6, dy + 13, 104, 40, TEAL_LT, tilt)          # rim light below
    cv.ellipse(dx, dy, 104, 40, TEAL_DK, tilt)                    # body hollow
    cv.circle(dx - 96, dy - 13, 40, TEAL_LT)
    cv.circle(dx - 96, dy - 17, 40, TEAL_DK)                      # head hollow
    cv.poly([(dx - 128, dy - 38), (dx - 122, dy - 78), (dx - 94, dy - 48)], TEAL_DK)
    cv.poly([(dx - 84, dy - 50), (dx - 62, dy - 82), (dx - 52, dy - 42)], TEAL_DK)
    cv.polyline(quad((dx + 96, dy + 8), (dx + 140, dy - 6), (dx + 128, dy - 44)), 17, TEAL_DK)
    # crease lines so it reads as a pressed-in hollow, not a second cat
    cv.polyline(quad((dx - 60, dy + 18), (dx + 10, dy + 34), (dx + 84, dy + 14)), 6, TEAL_DEEP)
    cv.polyline(quad((dx - 40, dy - 24), (dx + 24, dy - 34), (dx + 78, dy - 20)), 6, TEAL_DEEP)
    for i in range(5):                                            # black hairs in the dent
        fur_tuft(cv, dx - 56 + i * 30, dy + ((i * 29) % 21) - 8, 24, i * 0.9)

    # ---- evidence 3: cushion on the floor, upside down, spilling
    cang = math.radians(16)
    cv.ellipse(782, 916, 190, 34, (90, 40, 26), alpha=0.4)
    outlined_rrect(cv, 786, 848, 320, 156, 58, cang, TEAL_DEEP, 9)
    cv.poly(rounded_rect_pts(786, 848, 276, 114, 44, cang), TEAL_DK)
    # piped seam + a button, so it reads as a cushion underside
    cv.poly(rounded_rect_pts(786, 848, 292, 128, 48, cang), TEAL_MD)
    cv.poly(rounded_rect_pts(786, 848, 276, 114, 44, cang), TEAL_DK)
    bx, by = rot_pt(786, 852, -88, 22, cang)
    cv.circle(bx, by, 10, TEAL_DEEP)
    cv.circle(bx - 3, by - 3, 4, TEAL_LT)
    # zipper across the underside, teeth kept subtle
    z1 = rot_pt(786, 852, -120, 0, cang)
    z2 = rot_pt(786, 852, 120, 0, cang)
    cv.line(z1, z2, 6, INK)
    for i in range(17):
        px, py = rot_pt(786, 852, -112 + i * 14, 0, cang)
        cv.circle(px, py, 3, (170, 200, 205))
    zp = rot_pt(786, 852, 96, 16, cang)
    cv.circle(zp[0], zp[1], 11, STUFF_Y)
    cv.circle(zp[0], zp[1], 5, INK)
    for i in range(3):
        sx, sy = rot_pt(786, 848, -70 + i * 40, -66, cang)
        slash(cv, sx, sy, 84, math.radians(96), 14)
    puff(cv, 742, 782, 34, seed=21)   # stuffing still bursting out of the tear
    puff(cv, 640, 896, 42, seed=11)
    puff(cv, 700, 928, 30, seed=13)
    puff(cv, 596, 858, 24, seed=15)

    # ---- flying black fur + stuffing drifting in the air
    for fx, fy, fs, fa in [(486, 268, 52, 0.4), (668, 238, 44, 2.2), (918, 300, 48, 1.1),
                           (540, 560, 40, 2.8), (700, 520, 36, 0.2), (372, 660, 42, 1.7),
                           (620, 716, 38, 2.5), (884, 700, 40, 0.8)]:
        fur_tuft(cv, fx, fy, fs, fa)
    puff(cv, 640, 300, 20, seed=17)
    puff(cv, 512, 700, 22, seed=19)

    # ---- evidence 4: stuffing paw-print trail, sofa to suspect
    for px, py, ps, pa in [(566, 772, 1.0, -0.5), (492, 812, 0.95, -0.9),
                           (430, 776, 0.9, -0.4), (392, 832, 0.9, -1.0)]:
        paw_print(cv, px, py, ps, pa)

    # ================= the suspect =================
    cv.ellipse(262, 902, 212, 42, (90, 40, 26), alpha=0.45)
    # tail curled neatly around the base, tip tucked in front
    tail = (bezier((392, 790), (470, 830), (452, 912), (340, 922)) +
            bezier((340, 922), (240, 930), (150, 918), (128, 872))[1:])
    cv.polyline(tail, 52, INK)
    cv.polyline(tail, 40, CAT)
    cv.polyline(bezier((128, 872), (150, 918), (240, 930), (340, 922)), 40, CAT)
    tip = bezier((128, 872), (122, 838), (150, 812), (186, 806))
    cv.polyline(tip, 40, CAT)
    cv.circle(192, 805, 21, CAT)
    for tx, ty in [(176, 884), (232, 902), (300, 908)]:
        cv.line((tx, ty - 14), (tx + 8, ty + 12), 7, CAT_LT)

    # body: prim seated silhouette, haunch + chest
    body = (bezier((196, 520), (128, 600), (104, 730), (128, 838)) +
            bezier((128, 838), (140, 892), (210, 904), (286, 900))[1:] +
            bezier((286, 900), (380, 896), (424, 850), (420, 742))[1:] +
            bezier((420, 742), (416, 630), (366, 548), (300, 516))[1:] +
            bezier((300, 516), (262, 500), (224, 502), (196, 520))[1:])
    outlined(cv, body, 262, 706, 1.045, CAT)
    # haunch curve + a soft chest bib a shade lighter than the fur
    cv.polyline(bezier((170, 660), (140, 760), (168, 850), (252, 872)), 8, CAT_LT)
    bib = (bezier((196, 556), (206, 660), (222, 740), (262, 796)) +
           bezier((262, 796), (304, 740), (320, 656), (330, 556))[1:] +
           bezier((330, 556), (292, 592), (234, 592), (196, 556))[1:])
    cv.poly(bib, (40, 46, 62))
    for i in range(3):
        cv.polyline(quad((226, 636 + i * 46), (262, 656 + i * 46), (300, 636 + i * 46)), 6, CAT_LT)
    # teal rim light down his right side, separating him from the sofa
    cv.polyline(bezier((404, 600), (422, 700), (414, 800), (372, 862)), 9, TEAL_LT)
    # front legs pressed together, paws side by side
    for lx in (222, 298):
        cv.line((lx, 648), (lx, 856), 66, INK)
        cv.line((lx, 648), (lx, 856), 54, CAT)
        outlined_ellipse(cv, lx, 878, 44, 27, CAT, 7)
        for toe in (-16, 0, 16):
            cv.line((lx + toe, 862), (lx + toe, 884), 5, CAT_LT)
    cv.line((260, 660), (260, 850), 6, CAT_LT)
    # one hind paw peeking out beside the front paws
    outlined_ellipse(cv, 398, 848, 40, 24, CAT, 6, rot=math.radians(-18))
    for toe in (-14, 2):
        cv.line((398 + toe, 832), (404 + toe, 850), 5, CAT_LT)
    # tail wrapped primly across the front of his paws, tip tucked in
    wrap = bezier((418, 806), (440, 884), (352, 932), (238, 934)) + \
        bezier((238, 934), (150, 934), (104, 902), (112, 858))[1:]
    cv.polyline(wrap, 54, INK)
    cv.polyline(wrap, 42, CAT)
    for tx, ty, ta in [(356, 902, 0.5), (292, 920, 0.15), (226, 922, -0.1), (162, 906, -0.45)]:
        cv.line((tx - 16 * math.sin(ta), ty - 16 * math.cos(ta)),
                (tx + 16 * math.sin(ta), ty + 16 * math.cos(ta)), 8, CAT_LT)
    cv.circle(114, 850, 22, CAT)
    cv.polyline(quad((96, 838), (114, 824), (134, 838)), 7, CAT_LT)

    # ears
    for ear, inner in [([(168, 352), (176, 206), (272, 292)], [(196, 322), (202, 248), (248, 296)]),
                       ([(292, 288), (392, 204), (382, 356)], [(316, 296), (366, 246), (362, 324)])]:
        cx = sum(p[0] for p in ear) / 3
        cy = sum(p[1] for p in ear) / 3
        outlined(cv, ear, cx, cy, 1.14, CAT)
        cv.poly(inner, PINK)
    # head turned to camera
    outlined_ellipse(cv, 272, 428, 148, 138, CAT, 8)
    # cheek fluff points
    for sx, sy, ex, ey in [(132, 470, 104, 512), (412, 470, 440, 512)]:
        cv.poly([(sx, sy - 34), (ex, ey), (sx + (18 if sx < 272 else -18), sy + 40)], CAT)
    # forehead tabby marks, faint
    for mx in (238, 272, 306):
        cv.line((mx, 318), (mx, 348), 8, CAT_LT)

    # huge innocent green eyes, pupils drifting toward the sofa
    for ex in (210, 336):
        cv.ellipse(ex, 438, 40, 52, INK)
        cv.ellipse(ex, 438, 34, 46, GREEN)
        cv.ellipse(ex, 452, 30, 30, GREEN_DK)
        cv.ellipse(ex + 9, 438, 14, 30, INK)
        cv.circle(ex - 8, 416, 11, WHITE)
        cv.circle(ex + 14, 462, 6, WHITE)
        # raised innocent brows
        cv.polyline(quad((ex - 38, 372), (ex, 348), (ex + 38, 370)), 9, CAT_LT)
    # tiny pink nose + small w mouth
    nose = [(272, 512), (250, 492), (294, 492)]
    outlined(cv, nose, 272, 499, 1.22, PINK, outline=PINK_DK)
    cv.polyline(quad((272, 514), (258, 532), (240, 524)), 7, CAT_LT)
    cv.polyline(quad((272, 514), (286, 532), (304, 524)), 7, CAT_LT)
    # blush of pure innocence
    cv.ellipse(168, 508, 30, 16, PINK, alpha=0.35)
    cv.ellipse(378, 508, 30, 16, PINK, alpha=0.35)
    # neat whiskers
    for wy, tilt_w in [(486, -16), (506, 0), (526, 16)]:
        cv.line((196, wy), (78, wy + tilt_w), 6, CREAM)
        cv.line((348, wy), (466, wy + tilt_w), 6, CREAM)

    # ---- evidence 5: the puff on his head he has not noticed
    cv.polyline(quad((318, 300), (356, 262), (392, 282)), 6, CREAM)
    puff(cv, 316, 282, 34, seed=23)
    fur_tuft(cv, 452, 600, 40, 0.6)
    puff(cv, 470, 880, 18, seed=29)


# ---------------------------------------------------------------- PNG out
def write_png(path, cv):
    raw = bytearray()
    stride = W * 3
    for y in range(H):
        raw.append(0)
        raw += cv.px[y * stride:(y + 1) * stride]

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as fh:
        fh.write(png)


def output_dir():
    env = os.environ.get("MAKEFUN_OUTPUT_DIR")
    if env:
        os.makedirs(env, exist_ok=True)
        return env
    try:
        os.makedirs("/output", exist_ok=True)
        probe = os.path.join("/output", ".write-probe")
        with open(probe, "wb") as fh:
            fh.write(b"ok")
        os.remove(probe)
        return "/output"
    except OSError:
        return os.path.dirname(os.path.abspath(__file__))


def main():
    cv = Canvas()
    draw(cv)
    out = os.path.join(output_dir(), "entry.png")
    write_png(out, cv)
    print(out)


if __name__ == "__main__":
    main()
