#!/usr/bin/env python3
"""Loaf Achieved: a flour-dusted robot's first sourdough.

Draws one 1024x1024 PNG with the standard library only: a tiny earnest
kitchen robot, apron and face dusted white with flour, one glowing eye
squinting with pride, hoisting a hilariously lopsided sourdough loaf on
a tilted board over its head. Deterministic; no randomness, no assets.

Output: $MAKEFUN_OUTPUT_DIR/entry.png (default /output/entry.png).
"""
import math
import os
import struct
import zlib

S = 2                      # supersampling factor for antialiased edges
W = H = 1024
CW = W * S
px = bytearray(CW * CW * 3)

INK = (74, 44, 32)         # warm dark-brown outline


def _span(y, x0, x1, col):
    if y < 0 or y >= CW:
        return
    x0 = max(0, x0)
    x1 = min(CW - 1, x1)
    if x1 < x0:
        return
    i = (y * CW + x0) * 3
    px[i:i + (x1 - x0 + 1) * 3] = bytes(col) * (x1 - x0 + 1)


def rect(x, y, w, h, col):
    for yy in range(int(y * S), int((y + h) * S)):
        _span(yy, int(x * S), int((x + w) * S) - 1, col)


def vgrad(x, y, w, h, top, bot):
    for j in range(int(h * S)):
        t = j / max(1, int(h * S) - 1)
        col = tuple(int(top[k] + (bot[k] - top[k]) * t) for k in range(3))
        _span(int(y * S) + j, int(x * S), int((x + w) * S) - 1, col)


def ellipse(cx, cy, rx, ry, col, rot=0.0):
    """Filled ellipse, optionally rotated (radians)."""
    ca, sa = math.cos(rot), math.sin(rot)
    ext = math.sqrt((rx * ca) ** 2 + (ry * sa) ** 2)
    exty = math.sqrt((rx * sa) ** 2 + (ry * ca) ** 2)
    for yy in range(int((cy - exty) * S), int((cy + exty) * S) + 1):
        dy = yy / S - cy
        # solve ((dx*ca+dy*sa)/rx)^2 + ((-dx*sa+dy*ca)/ry)^2 = 1 for dx
        a = (ca / rx) ** 2 + (sa / ry) ** 2
        b = 2 * dy * (ca * sa / rx ** 2 - sa * ca / ry ** 2)
        c = (dy * sa / rx) ** 2 + (dy * ca / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        x0 = cx + (-b - root) / (2 * a)
        x1 = cx + (-b + root) / (2 * a)
        _span(yy, int(x0 * S), int(x1 * S), col)


def circle(cx, cy, r, col):
    ellipse(cx, cy, r, r, col)


def rrect(x, y, w, h, r, col):
    rect(x + r, y, w - 2 * r, h, col)
    rect(x, y + r, w, h - 2 * r, col)
    for cx, cy in ((x + r, y + r), (x + w - r, y + r),
                   (x + r, y + h - r), (x + w - r, y + h - r)):
        circle(cx, cy, r, col)


def poly(pts, col):
    ys = [p[1] for p in pts]
    for yy in range(int(min(ys) * S), int(max(ys) * S) + 1):
        y = yy / S
        xs = []
        for i in range(len(pts)):
            x1, y1 = pts[i]
            x2, y2 = pts[(i + 1) % len(pts)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for i in range(0, len(xs) - 1, 2):
            _span(yy, int(xs[i] * S), int(xs[i + 1] * S), col)


def line(x1, y1, x2, y2, w, col):
    """Thick round-capped line, stamped along its length."""
    n = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
    for i in range(n + 1):
        t = i / n
        circle(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, w / 2, col)


def curve(pts, w, col):
    """Quadratic-bezier thick stroke through 3 control points."""
    (x1, y1), (cx, cy), (x2, y2) = pts
    prev = None
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2
        y = (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2
        if prev:
            line(prev[0], prev[1], x, y, w, col)
        prev = (x, y)


def outlined_ellipse(cx, cy, rx, ry, col, rot=0.0, ow=7):
    ellipse(cx, cy, rx + ow, ry + ow, INK, rot)
    ellipse(cx, cy, rx, ry, col, rot)


def outlined_rrect(x, y, w, h, r, col, ow=7):
    rrect(x - ow, y - ow, w + 2 * ow, h + 2 * ow, r + ow, INK)
    rrect(x, y, w, h, r, col)


def star(cx, cy, r, col):
    pts = []
    for i in range(8):
        ang = i * math.pi / 4 - math.pi / 2
        rad = r if i % 2 == 0 else r * 0.32
        pts.append((cx + rad * math.cos(ang), cy + rad * math.sin(ang)))
    poly(pts, col)


def flour_blob(cx, cy, r):
    """A soft white flour splotch: overlapping pale circles."""
    for dx, dy, rr in ((0, 0, 1.0), (-0.7, 0.25, 0.62), (0.72, 0.2, 0.58),
                       (-0.3, -0.45, 0.55), (0.38, -0.4, 0.5), (0, 0.55, 0.6)):
        circle(cx + dx * r, cy + dy * r, rr * r, (255, 250, 238))


def scene():
    # ---- warm bakery wall and floor -------------------------------------
    vgrad(0, 0, W, 880, (252, 222, 168), (240, 178, 116))
    rect(0, 880, W, 144, (150, 92, 58))
    for i in range(6):                       # floor planks
        rect(0, 880 + i * 24, W, 3, (122, 70, 42))
    circle(512, 430, 400, (253, 231, 188))   # warm halo behind the hero
    circle(512, 430, 330, (254, 238, 205))

    # bunting across the top corners
    curve([(0, 26), (190, 96), (380, 30)], 5, (146, 84, 52))
    curve([(644, 30), (834, 96), (1024, 26)], 5, (146, 84, 52))
    flag_cols = [(214, 84, 70), (240, 164, 66), (96, 164, 150), (214, 120, 140)]
    for i, (fx, fy) in enumerate([(52, 52), (128, 70), (206, 74), (282, 60),
                                  (700, 60), (778, 74), (856, 70), (934, 52)]):
        poly([(fx - 24, fy), (fx + 24, fy), (fx, fy + 52)], flag_cols[i % 4])

    # shelf with jars, left; hanging lamp, right
    rect(38, 392, 196, 16, (146, 84, 52))
    for jx, jh, jc in ((62, 78, (240, 196, 110)), (126, 58, (196, 110, 84)),
                       (182, 88, (250, 240, 220))):
        outlined_rrect(jx, 392 - jh, 44, jh, 10, jc, 4)
        rect(jx - 3, 392 - jh - 12, 50, 14, (120, 66, 44))
    line(896, 0, 896, 128, 6, INK)
    circle(896, 214, 46, (255, 236, 170))
    poly([(838, 196), (954, 196), (922, 126), (870, 126)], (196, 84, 66))
    circle(896, 202, 22, (255, 224, 130))

    # ---- robot body ------------------------------------------------------
    # little legs and boots peeking under the apron
    rrect(420, 848, 52, 62, 16, (96, 130, 138))
    rrect(552, 848, 52, 62, 16, (96, 130, 138))
    outlined_rrect(398, 896, 96, 40, 18, (196, 84, 66), 5)
    outlined_rrect(530, 896, 96, 40, 18, (196, 84, 66), 5)

    # torso: mint enamel body, cream apron over it
    outlined_rrect(356, 596, 312, 292, 74, (122, 186, 176), 8)
    poly([(408, 640), (616, 640), (656, 884), (368, 884)], INK)
    poly([(416, 648), (608, 648), (646, 876), (378, 876)], (255, 246, 226))
    line(452, 648, 470, 600, 20, (255, 246, 226))     # apron straps
    line(572, 648, 554, 600, 20, (255, 246, 226))
    circle(512, 700, 17, (214, 84, 70))               # heart-ish button
    circle(500, 692, 11, (214, 84, 70))
    circle(524, 692, 11, (214, 84, 70))
    outlined_rrect(452, 776, 120, 84, 18, (250, 236, 204), 5)   # pocket
    flour_blob(486, 736, 34)                          # flour on the apron
    flour_blob(590, 824, 26)
    flour_blob(424, 842, 20)
    for fx, fy in ((452, 692), (560, 756), (512, 852)):  # flour handprint dots
        circle(fx, fy, 7, (255, 250, 238))

    # ---- long earnest arms, raised to the board --------------------------
    for sx, ex, ey, bend in ((372, 158, 282, 210), (652, 884, 208, 820)):
        curve([(sx, 648), (bend, 470), (ex, ey)], 46, INK)
        curve([(sx, 648), (bend, 470), (ex, ey)], 32, (122, 186, 176))
        for t in (0.34, 0.58, 0.82):                  # segment rings
            x = (1 - t) ** 2 * sx + 2 * (1 - t) * t * bend + t * t * ex
            y = (1 - t) ** 2 * 648 + 2 * (1 - t) * t * 470 + t * t * ey
            circle(x, y, 19, (96, 156, 148))
            circle(x, y, 19 - 6, (122, 186, 176))

    # ---- head -------------------------------------------------------------
    circle(330, 478, 34, INK)                         # ear knobs
    circle(330, 478, 26, (240, 164, 66))
    circle(694, 478, 34, INK)
    circle(694, 478, 26, (240, 164, 66))
    outlined_rrect(338, 318, 348, 292, 92, (168, 214, 202), 8)
    outlined_rrect(374, 356, 276, 216, 72, (38, 64, 70), 5)   # face screen

    # eyes looking up at the loaf: one wide, one squinting with pride
    circle(452, 442, 40, (255, 206, 92))
    circle(452, 430, 19, (58, 36, 28))
    circle(460, 420, 7, (255, 255, 255))
    curve([(532, 448), (566, 424), (600, 448)], 15, (255, 206, 92))  # squint
    curve([(404, 388), (448, 372), (492, 386)], 11, (255, 224, 150))  # brows
    curve([(534, 384), (568, 372), (600, 388)], 11, (255, 224, 150))
    ellipse(408, 506, 30, 17, (244, 138, 122))        # rosy cheeks
    ellipse(618, 506, 30, 17, (244, 138, 122))
    curve([(474, 498), (512, 540), (550, 498)], 13, (255, 224, 150))  # grin
    poly([(494, 520), (530, 520), (512, 544)], (214, 84, 70))         # tongue

    flour_blob(392, 372, 30)                          # flour dusted on face
    flour_blob(640, 548, 24)
    flour_blob(512, 330, 22)
    for fx, fy, fr in ((430, 548, 6), (596, 404, 5), (402, 470, 5)):
        circle(fx, fy, fr, (255, 250, 238))

    # tilted chef hat, squashed by the triumph overhead
    ellipse(356, 330, 84, 44, INK, -0.42)
    ellipse(356, 330, 76, 37, (255, 252, 244), -0.42)
    circle(306, 300, 40, (255, 252, 244))
    circle(356, 282, 47, (255, 252, 244))
    circle(404, 302, 36, (255, 252, 244))
    curve([(292, 326), (356, 352), (420, 316)], 7, (226, 210, 188))

    # antenna with a cherry on top, wobbling right
    curve([(610, 330), (652, 286), (640, 248)], 9, INK)
    circle(638, 240, 20, INK)
    circle(638, 240, 14, (214, 60, 66))
    circle(632, 234, 5, (255, 190, 180))

    # ---- the board, tilted, and the lopsided loaf ------------------------
    board = [(104, 292), (920, 196), (934, 244), (118, 342)]
    poly([(x, y + 10) for x, y in board], INK)
    poly(board, (196, 138, 84))
    line(140, 312, 892, 220, 6, (164, 108, 62))       # wood grain
    line(170, 330, 760, 252, 5, (164, 108, 62))

    # loaf body: big golden dome leaning left, sagging over the right edge
    rot = -0.10
    outlined_ellipse(500, 188, 258, 100, (206, 128, 52), rot, 8)
    ellipse(488, 170, 240, 85, (226, 156, 70), rot)
    ellipse(466, 144, 196, 62, (240, 182, 96), rot)
    ellipse(438, 122, 128, 38, (250, 206, 130), rot)
    outlined_ellipse(330, 158, 92, 66, (226, 156, 70), -0.35, 6)  # lopsided peak
    ellipse(322, 146, 72, 48, (240, 182, 96), -0.35)
    # the sag: a droopy lobe sliding off the board's right end
    outlined_ellipse(782, 238, 74, 58, (206, 128, 52), 0.5, 7)
    ellipse(776, 230, 60, 44, (226, 156, 70), 0.5)
    ellipse(806, 282, 30, 40, (206, 128, 52), 0.2)    # drip about to fall
    ellipse(812, 330, 17, 30, (206, 128, 52), 0.12)   # stretching further...
    circle(816, 376, 12, (226, 156, 70))              # ...and a blob lets go
    curve([(848, 300), (884, 316), (898, 348)], 6, (146, 84, 52))  # wobble arc
    curve([(862, 272), (904, 288), (922, 322)], 6, (146, 84, 52))
    # scoring slashes, pale and proud
    for sx, sy in ((356, 138), (472, 116), (588, 106), (692, 116)):
        curve([(sx - 52, sy + 26), (sx, sy - 22), (sx + 56, sy + 18)],
              17, (252, 232, 192))
        curve([(sx - 52, sy + 26), (sx, sy - 22), (sx + 56, sy + 18)],
              7, (255, 246, 222))
    flour_blob(392, 104, 26)                          # flour dusting on crust
    flour_blob(620, 84, 20)
    flour_blob(516, 168, 16)
    # fresh-from-the-oven steam curls rising off the crust
    for sx in (392, 512, 632):
        curve([(sx, 78), (sx - 26, 48), (sx + 4, 18)], 9, (255, 250, 238))
        curve([(sx, 78), (sx - 26, 48), (sx + 4, 18)], 4, (250, 228, 196))

    # mitten hands gripping the board ends, over the top
    for hx, hy in ((158, 282), (884, 208)):
        circle(hx, hy, 34, INK)
        circle(hx, hy, 26, (255, 246, 226))
        for dx in (-16, 0, 16):
            line(hx + dx, hy - 22, hx + dx, hy + 6, 7, (226, 206, 178))
    flour_blob(158, 268, 14)
    flour_blob(884, 194, 14)

    # flour still falling, sparkles of triumph
    for fx, fy, fr in ((300, 350, 7), (700, 330, 6), (770, 420, 8),
                       (258, 470, 6), (640, 270, 5), (380, 262, 5),
                       (830, 320, 6), (196, 380, 5)):
        circle(fx, fy, fr, (255, 252, 242))
    for sx, sy, sr in ((150, 150, 30), (884, 300, 26), (872, 96, 20),
                       (128, 560, 22), (906, 520, 24)):
        star(sx, sy, sr, (250, 196, 84))

    # ---- counter props: flour sack and rolling pin -----------------------
    poly([(96, 1024), (116, 900), (216, 900), (236, 1024)], INK)
    poly([(106, 1024), (124, 910), (208, 910), (226, 1024)], (244, 228, 196))
    ellipse(166, 906, 52, 20, (255, 252, 242))        # flour heaped in sack
    circle(166, 962, 26, (214, 164, 96))              # wheat-ish badge
    curve([(166, 982), (166, 944), (166, 944)], 6, (146, 96, 52))
    line(760, 952, 934, 922, 34, INK)                 # rolling pin
    line(760, 952, 934, 922, 24, (226, 182, 124))
    line(724, 958, 766, 950, 15, (164, 108, 62))
    line(930, 924, 972, 916, 15, (164, 108, 62))
    flour_blob(846, 962, 22)


def write_png(path):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        row0 = (2 * y) * CW * 3
        row1 = (2 * y + 1) * CW * 3
        for x in range(W):
            i0 = row0 + 6 * x
            i1 = row1 + 6 * x
            for k in range(3):
                raw.append((px[i0 + k] + px[i0 + 3 + k] +
                            px[i1 + k] + px[i1 + 3 + k] + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    png = (b"\x89PNG\r\n\x1a\n" +
           chunk(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) +
           chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def main():
    scene()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = write_png(os.path.join(out_dir, "entry.png"))
    print("wrote entry.png", size, "bytes")


if __name__ == "__main__":
    main()
