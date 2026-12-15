#!/usr/bin/env python3
"""A small kitchen robot presents its first, very lopsided sourdough.

Everything is drawn from scratch with the Python standard library into a
1024x1024 PNG. The scene is fully deterministic: same code, same picture.
The output lands in $MAKEFUN_OUTPUT_DIR/entry.png, or /output/entry.png
when that variable is not set.
"""

import math
import os
import struct
import zlib

SIZE = 1024
SCALE = 2                       # render at double size, then average down
CANVAS = SIZE * SCALE
pixels = bytearray(CANVAS * CANVAS * 3)

BROWN = (74, 44, 32)            # outline ink used all over the scene
CREAM = (255, 246, 226)
FLOUR = (255, 250, 238)
TEAL = (122, 186, 176)
TEAL_DARK = (96, 156, 148)
FACE = (38, 64, 70)
GLOW = (255, 206, 92)
RED = (214, 84, 70)
CRUST = (206, 128, 52)
CRUST_LIGHT = (240, 182, 96)


def paint_row(row, left, right, colour):
    """Fill one horizontal run of canvas pixels with a single colour."""
    if row < 0 or row >= CANVAS:
        return
    left = max(0, left)
    right = min(CANVAS - 1, right)
    if right < left:
        return
    start = (row * CANVAS + left) * 3
    pixels[start:start + (right - left + 1) * 3] = bytes(colour) * (right - left + 1)


def box(x, y, width, height, colour):
    for row in range(int(y * SCALE), int((y + height) * SCALE)):
        paint_row(row, int(x * SCALE), int((x + width) * SCALE) - 1, colour)


def gradient_box(x, y, width, height, top, bottom):
    rows = int(height * SCALE)
    for step in range(rows):
        mix = step / max(1, rows - 1)
        colour = tuple(int(top[i] + (bottom[i] - top[i]) * mix) for i in range(3))
        paint_row(int(y * SCALE) + step, int(x * SCALE),
                  int((x + width) * SCALE) - 1, colour)


def oval(cx, cy, rx, ry, colour, tilt=0.0):
    """Filled ellipse; tilt is in radians, positive leans clockwise."""
    cos_t, sin_t = math.cos(tilt), math.sin(tilt)
    reach_x = math.sqrt((rx * cos_t) ** 2 + (ry * sin_t) ** 2)
    reach_y = math.sqrt((rx * sin_t) ** 2 + (ry * cos_t) ** 2)
    for row in range(int((cy - reach_y) * SCALE), int((cy + reach_y) * SCALE) + 1):
        dy = row / SCALE - cy
        # Solve the rotated ellipse equation for the horizontal extent.
        a = (cos_t / rx) ** 2 + (sin_t / ry) ** 2
        b = 2 * dy * cos_t * sin_t * (1 / rx ** 2 - 1 / ry ** 2)
        c = (dy * sin_t / rx) ** 2 + (dy * cos_t / ry) ** 2 - 1
        disc = b * b - 4 * a * c
        if disc < 0:
            continue
        root = math.sqrt(disc)
        paint_row(row, int((cx + (-b - root) / (2 * a)) * SCALE),
                  int((cx + (-b + root) / (2 * a)) * SCALE), colour)


def disc(cx, cy, radius, colour):
    oval(cx, cy, radius, radius, colour)


def rounded_box(x, y, width, height, corner, colour):
    box(x + corner, y, width - 2 * corner, height, colour)
    box(x, y + corner, width, height - 2 * corner, colour)
    for cx, cy in ((x + corner, y + corner), (x + width - corner, y + corner),
                   (x + corner, y + height - corner),
                   (x + width - corner, y + height - corner)):
        disc(cx, cy, corner, colour)


def polygon(points, colour):
    top = min(p[1] for p in points)
    bottom = max(p[1] for p in points)
    for row in range(int(top * SCALE), int(bottom * SCALE) + 1):
        y = row / SCALE
        crossings = []
        for i in range(len(points)):
            x1, y1 = points[i]
            x2, y2 = points[(i + 1) % len(points)]
            if (y1 <= y < y2) or (y2 <= y < y1):
                crossings.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        crossings.sort()
        for i in range(0, len(crossings) - 1, 2):
            paint_row(row, int(crossings[i] * SCALE),
                      int(crossings[i + 1] * SCALE), colour)


def stroke(x1, y1, x2, y2, width, colour):
    """Thick line with round caps, stamped along its length."""
    stamps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 3))
    for i in range(stamps + 1):
        t = i / stamps
        disc(x1 + (x2 - x1) * t, y1 + (y2 - y1) * t, width / 2, colour)


def arc(points, width, colour):
    """Quadratic bezier stroke through start, control and end points."""
    (x1, y1), (cx, cy), (x2, y2) = points
    previous = None
    for i in range(41):
        t = i / 40
        x = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t * t * x2
        y = (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t * t * y2
        if previous is not None:
            stroke(previous[0], previous[1], x, y, width, colour)
        previous = (x, y)


def outlined_oval(cx, cy, rx, ry, colour, tilt=0.0, edge=7):
    oval(cx, cy, rx + edge, ry + edge, BROWN, tilt)
    oval(cx, cy, rx, ry, colour, tilt)


def outlined_box(x, y, width, height, corner, colour, edge=7):
    rounded_box(x - edge, y - edge, width + 2 * edge, height + 2 * edge,
                corner + edge, BROWN)
    rounded_box(x, y, width, height, corner, colour)


def sparkle(cx, cy, radius, colour):
    points = []
    for i in range(8):
        angle = i * math.pi / 4 - math.pi / 2
        reach = radius if i % 2 == 0 else radius * 0.32
        points.append((cx + reach * math.cos(angle), cy + reach * math.sin(angle)))
    polygon(points, colour)


def flour_puff(cx, cy, radius):
    """One soft white splotch made of overlapping pale discs."""
    blobs = ((0, 0, 1.0), (-0.7, 0.25, 0.62), (0.72, 0.2, 0.58),
             (-0.3, -0.45, 0.55), (0.38, -0.4, 0.5), (0, 0.55, 0.6))
    for dx, dy, share in blobs:
        disc(cx + dx * radius, cy + dy * radius, share * radius, FLOUR)


def draw_kitchen():
    gradient_box(0, 0, SIZE, 880, (252, 222, 168), (240, 178, 116))
    box(0, 880, SIZE, 144, (150, 92, 58))
    for i in range(6):
        box(0, 880 + i * 24, SIZE, 3, (122, 70, 42))
    disc(512, 430, 400, (253, 231, 188))       # warm halo behind the hero
    disc(512, 430, 330, (254, 238, 205))

    arc([(0, 26), (190, 96), (380, 30)], 5, (146, 84, 52))
    arc([(644, 30), (834, 96), (1024, 26)], 5, (146, 84, 52))
    flag_colours = [(214, 84, 70), (240, 164, 66), (96, 164, 150), (214, 120, 140)]
    flag_spots = [(52, 52), (128, 70), (206, 74), (282, 60),
                  (700, 60), (778, 74), (856, 70), (934, 52)]
    for i, (fx, fy) in enumerate(flag_spots):
        polygon([(fx - 24, fy), (fx + 24, fy), (fx, fy + 52)], flag_colours[i % 4])

    box(38, 392, 196, 16, (146, 84, 52))       # shelf with jars, left
    jars = ((62, 78, (240, 196, 110)), (126, 58, (196, 110, 84)),
            (182, 88, (250, 240, 220)))
    for jx, jh, jc in jars:
        outlined_box(jx, 392 - jh, 44, jh, 10, jc, 4)
        box(jx - 3, 392 - jh - 12, 50, 14, (120, 66, 44))

    stroke(896, 0, 896, 128, 6, BROWN)         # hanging lamp, right
    disc(896, 214, 46, (255, 236, 170))
    polygon([(838, 196), (954, 196), (922, 126), (870, 126)], (196, 84, 66))
    disc(896, 202, 22, (255, 224, 130))


def draw_robot():
    rounded_box(420, 848, 52, 62, 16, (96, 130, 138))    # legs under apron
    rounded_box(552, 848, 52, 62, 16, (96, 130, 138))
    outlined_box(398, 896, 96, 40, 18, (196, 84, 66), 5)  # boots
    outlined_box(530, 896, 96, 40, 18, (196, 84, 66), 5)

    outlined_box(356, 596, 312, 292, 74, TEAL, 8)         # mint enamel torso
    polygon([(408, 640), (616, 640), (656, 884), (368, 884)], BROWN)
    polygon([(416, 648), (608, 648), (646, 876), (378, 876)], CREAM)
    stroke(452, 648, 470, 600, 20, CREAM)                 # apron straps
    stroke(572, 648, 554, 600, 20, CREAM)
    disc(512, 700, 17, RED)                               # heart-ish button
    disc(500, 692, 11, RED)
    disc(524, 692, 11, RED)
    outlined_box(452, 776, 120, 84, 18, (250, 236, 204), 5)   # pocket
    stroke(512, 848, 512, 796, 6, (190, 138, 72))         # wheat sprig in pocket
    for side in (-1, 1):
        for step in range(3):
            grain_y = 806 + step * 14
            oval(512 + side * 13, grain_y, 13, 7, (222, 172, 92), side * 0.6)
    flour_puff(486, 736, 34)
    flour_puff(590, 824, 26)
    flour_puff(424, 842, 20)
    for fx, fy in ((452, 692), (560, 756), (512, 852)):
        disc(fx, fy, 7, FLOUR)

    # Long earnest arms reaching up to the board ends.
    for shoulder_x, hand_x, hand_y, bend_x in ((372, 158, 282, 210),
                                               (652, 884, 208, 820)):
        arc([(shoulder_x, 648), (bend_x, 470), (hand_x, hand_y)], 46, BROWN)
        arc([(shoulder_x, 648), (bend_x, 470), (hand_x, hand_y)], 32, TEAL)
        for t in (0.34, 0.58, 0.82):                      # segment rings
            ring_x = (1 - t) ** 2 * shoulder_x + 2 * (1 - t) * t * bend_x + t * t * hand_x
            ring_y = (1 - t) ** 2 * 648 + 2 * (1 - t) * t * 470 + t * t * hand_y
            disc(ring_x, ring_y, 19, TEAL_DARK)
            disc(ring_x, ring_y, 13, TEAL)


def draw_head():
    disc(330, 478, 34, BROWN)                             # ear knobs
    disc(330, 478, 26, (240, 164, 66))
    disc(694, 478, 34, BROWN)
    disc(694, 478, 26, (240, 164, 66))
    outlined_box(338, 318, 348, 292, 92, (168, 214, 202), 8)
    outlined_box(374, 356, 276, 216, 72, FACE, 5)         # face screen

    # Eyes turned up at the loaf: one wide, one squinting with pride.
    disc(452, 442, 40, GLOW)
    disc(452, 430, 19, (58, 36, 28))
    disc(460, 420, 7, (255, 255, 255))
    arc([(532, 448), (566, 424), (600, 448)], 15, GLOW)
    arc([(404, 388), (448, 372), (492, 386)], 11, (255, 224, 150))   # brows
    arc([(534, 384), (568, 372), (600, 388)], 11, (255, 224, 150))
    oval(408, 506, 30, 17, (244, 138, 122))               # rosy cheeks
    oval(618, 506, 30, 17, (244, 138, 122))
    arc([(474, 498), (512, 540), (550, 498)], 13, (255, 224, 150))   # grin
    polygon([(494, 520), (530, 520), (512, 544)], RED)    # tongue

    flour_puff(392, 372, 30)                              # flour on the face
    flour_puff(640, 548, 24)
    flour_puff(512, 330, 22)
    for fx, fy, fr in ((430, 548, 6), (596, 404, 5), (402, 470, 5)):
        disc(fx, fy, fr, FLOUR)

    # Tilted chef hat, squashed by the triumph overhead.
    oval(356, 330, 84, 44, BROWN, -0.42)
    oval(356, 330, 76, 37, (255, 252, 244), -0.42)
    disc(306, 300, 40, (255, 252, 244))
    disc(356, 282, 47, (255, 252, 244))
    disc(404, 302, 36, (255, 252, 244))
    arc([(292, 326), (356, 352), (420, 316)], 7, (226, 210, 188))

    arc([(610, 330), (652, 286), (640, 248)], 9, BROWN)   # antenna
    disc(638, 240, 20, BROWN)
    disc(638, 240, 14, (214, 60, 66))                     # cherry on top
    disc(632, 234, 5, (255, 190, 180))


def draw_loaf():
    board = [(104, 292), (920, 196), (934, 244), (118, 342)]
    polygon([(x, y + 10) for x, y in board], BROWN)
    polygon(board, (196, 138, 84))
    stroke(140, 312, 892, 220, 6, (164, 108, 62))         # wood grain
    stroke(170, 330, 760, 252, 5, (164, 108, 62))

    lean = -0.10
    outlined_oval(500, 188, 258, 100, CRUST, lean, 8)     # main golden dome
    oval(488, 170, 240, 85, (226, 156, 70), lean)
    oval(466, 144, 196, 62, CRUST_LIGHT, lean)
    oval(438, 122, 128, 38, (250, 206, 130), lean)
    outlined_oval(330, 158, 92, 66, (226, 156, 70), -0.35, 6)   # lopsided peak
    oval(322, 146, 72, 48, CRUST_LIGHT, -0.35)

    # The sag: a droopy lobe sliding off the board's right end.
    outlined_oval(782, 238, 74, 58, CRUST, 0.5, 7)
    oval(776, 230, 60, 44, (226, 156, 70), 0.5)
    oval(806, 282, 30, 40, CRUST, 0.2)
    oval(812, 330, 17, 30, CRUST, 0.12)                   # stretching further
    disc(816, 376, 12, (226, 156, 70))                    # a blob lets go
    arc([(848, 300), (884, 316), (898, 348)], 6, (146, 84, 52))  # wobble arcs
    arc([(862, 272), (904, 288), (922, 322)], 6, (146, 84, 52))

    for sx, sy in ((356, 138), (472, 116), (588, 106), (692, 116)):
        arc([(sx - 52, sy + 26), (sx, sy - 22), (sx + 56, sy + 18)],
            17, (252, 232, 192))                          # scoring slashes
        arc([(sx - 52, sy + 26), (sx, sy - 22), (sx + 56, sy + 18)],
            7, (255, 246, 222))

    flour_puff(392, 104, 26)                              # flour on the crust
    flour_puff(620, 84, 20)
    flour_puff(516, 168, 16)
    for sx in (392, 512, 632):                            # steam curls
        arc([(sx, 78), (sx - 26, 48), (sx + 4, 18)], 9, FLOUR)
        arc([(sx, 78), (sx - 26, 48), (sx + 4, 18)], 4, (250, 228, 196))

    for hand_x, hand_y in ((158, 282), (884, 208)):       # mitten hands
        disc(hand_x, hand_y, 34, BROWN)
        disc(hand_x, hand_y, 26, CREAM)
        for offset in (-16, 0, 16):
            stroke(hand_x + offset, hand_y - 22, hand_x + offset,
                   hand_y + 6, 7, (226, 206, 178))
    flour_puff(158, 268, 14)
    flour_puff(884, 194, 14)


def draw_extras():
    falling = ((300, 350, 7), (700, 330, 6), (770, 420, 8), (258, 470, 6),
               (640, 270, 5), (380, 262, 5), (830, 320, 6), (196, 380, 5))
    for fx, fy, fr in falling:                            # flour still falling
        disc(fx, fy, fr, (255, 252, 242))
    for sx, sy, sr in ((150, 150, 30), (884, 300, 26), (872, 96, 20),
                       (128, 560, 22), (906, 520, 24)):
        sparkle(sx, sy, sr, (250, 196, 84))

    polygon([(96, 1024), (116, 900), (216, 900), (236, 1024)], BROWN)
    polygon([(106, 1024), (124, 910), (208, 910), (226, 1024)], (244, 228, 196))
    oval(166, 906, 52, 20, (255, 252, 242))               # flour heaped in sack
    disc(166, 962, 26, (214, 164, 96))                    # wheat-ish badge
    arc([(166, 982), (166, 944), (166, 944)], 6, (146, 96, 52))

    stroke(760, 952, 934, 922, 34, BROWN)                 # rolling pin
    stroke(760, 952, 934, 922, 24, (226, 182, 124))
    stroke(724, 958, 766, 950, 15, (164, 108, 62))
    stroke(930, 924, 972, 916, 15, (164, 108, 62))
    flour_puff(846, 962, 22)


def save_png(path):
    """Downsample the double-size canvas and write a plain RGB PNG."""
    raw = bytearray()
    for y in range(SIZE):
        raw.append(0)                                     # filter: none
        upper = (2 * y) * CANVAS * 3
        lower = (2 * y + 1) * CANVAS * 3
        for x in range(SIZE):
            i_upper = upper + 6 * x
            i_lower = lower + 6 * x
            for channel in range(3):
                total = (pixels[i_upper + channel] + pixels[i_upper + 3 + channel]
                         + pixels[i_lower + channel] + pixels[i_lower + 3 + channel])
                raw.append((total + 2) // 4)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    header = struct.pack(">IIBBBBB", SIZE, SIZE, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", header)
           + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as handle:
        handle.write(png)
    return len(png)


def main():
    draw_kitchen()
    draw_robot()
    draw_head()
    draw_loaf()
    draw_extras()
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    os.makedirs(out_dir, exist_ok=True)
    size = save_png(os.path.join(out_dir, "entry.png"))
    print("wrote entry.png", size, "bytes")


if __name__ == "__main__":
    main()
