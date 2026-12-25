#!/usr/bin/env python3
"""Proud Cat, Obvious Crime Scene - wordless picture generator.

Draws a smug house cat sitting proudly beside an overturned flowerpot
with spilled soil and a fallen daisy. Pure standard library: writes a
PNG to /output/entry.png using zlib and struct only.
"""

import os
import struct
import zlib

W, H = 900, 900

# ---------------------------------------------------------------- palette
CREAM      = (248, 238, 220)
CREAM_DK   = (236, 222, 198)
WOOD       = (196, 148, 96)
WOOD_DK    = (168, 120, 72)
WOOD_LT    = (214, 170, 120)
BASEBOARD  = (220, 200, 170)

CAT_FUR    = (158, 158, 168)
CAT_DK     = (120, 120, 132)
CAT_LT     = (196, 196, 206)
CAT_BELLY  = (228, 228, 234)
CAT_EAR_IN = (228, 168, 168)
CAT_NOSE   = (212, 138, 138)
EYE_GREEN  = (120, 168, 96)
EYE_DARK   = (40, 44, 40)

POT        = (196, 108, 72)
POT_DK     = (164, 84, 54)
POT_LT     = (218, 136, 96)
POT_RIM    = (178, 92, 60)

SOIL       = (92, 64, 44)
SOIL_DK    = (68, 46, 32)
SOIL_LT    = (124, 92, 64)

STEM       = (96, 148, 72)
STEM_DK    = (72, 116, 54)
PETAL      = (252, 252, 252)
PETAL_SH   = (228, 228, 232)
FLOWER_CTR = (248, 200, 72)
FLOWER_CT2 = (232, 172, 48)

SHADOW     = (200, 178, 148)

# ---------------------------------------------------------------- canvas
class Canvas:
    def __init__(self, w, h, bg):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)
        r, g, b = bg
        row = bytes((r, g, b)) * w
        for y in range(h):
            self.px[y * w * 3:(y + 1) * w * 3] = row

    def set(self, x, y, c):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i] = c[0]
            self.px[i + 1] = c[1]
            self.px[i + 2] = c[2]

    def blend(self, x, y, c, a):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i]     = int(self.px[i]     * (1 - a) + c[0] * a)
            self.px[i + 1] = int(self.px[i + 1] * (1 - a) + c[1] * a)
            self.px[i + 2] = int(self.px[i + 2] * (1 - a) + c[2] * a)

    def rect(self, x0, y0, x1, y1, c):
        for y in range(max(0, y0), min(self.h, y1)):
            base = (y * self.w + max(0, x0)) * 3
            row = bytes(c) * (min(self.w, x1) - max(0, x0))
            self.px[base:base + len(row)] = row

    def ellipse(self, cx, cy, rx, ry, c):
        if rx <= 0 or ry <= 0:
            return
        for y in range(max(0, int(cy - ry)), min(self.h, int(cy + ry) + 1)):
            dy = (y - cy) / ry
            span = rx * (1 - dy * dy) ** 0.5 if abs(dy) <= 1 else 0
            if span <= 0:
                continue
            x0 = max(0, int(cx - span))
            x1 = min(self.w, int(cx + span) + 1)
            if x1 > x0:
                base = (y * self.w + x0) * 3
                self.px[base:base + (x1 - x0) * 3] = bytes(c) * (x1 - x0)

    def circle(self, cx, cy, r, c):
        self.ellipse(cx, cy, r, r, c)

    def poly(self, pts, c):
        if not pts:
            return
        ys = [p[1] for p in pts]
        y0, y1 = max(0, int(min(ys))), min(self.h, int(max(ys)) + 1)
        n = len(pts)
        for y in range(y0, y1):
            xs = []
            for i in range(n):
                x1_, y1_ = pts[i]
                x2_, y2_ = pts[(i + 1) % n]
                if (y1_ <= y < y2_) or (y2_ <= y < y1_):
                    t = (y - y1_) / (y2_ - y1_)
                    xs.append(x1_ + t * (x2_ - x1_))
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                xa, xb = int(xs[j]), int(xs[j + 1]) + 1
                xa = max(0, xa); xb = min(self.w, xb)
                if xb > xa:
                    base = (y * self.w + xa) * 3
                    self.px[base:base + (xb - xa) * 3] = bytes(c) * (xb - xa)

    def line(self, x0, y0, x1, y1, c, thick=1):
        dx = abs(x1 - x0); dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        x, y = x0, y0
        half = thick // 2
        while True:
            for ox in range(-half, half + 1):
                for oy in range(-half, half + 1):
                    self.set(x + ox, y + oy, c)
            if x == x1 and y == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy; x += sx
            if e2 <= dx:
                err += dx; y += sy

    def arc(self, cx, cy, r, a0, a1, c, thick=2):
        import math
        steps = max(8, int(abs(a1 - a0) * r / 2))
        prev = None
        for i in range(steps + 1):
            a = a0 + (a1 - a0) * i / steps
            x = int(cx + r * math.cos(a))
            y = int(cy + r * math.sin(a))
            if prev:
                self.line(prev[0], prev[1], x, y, c, thick)
            prev = (x, y)

    def save_png(self, path):
        raw = bytearray()
        stride = self.w * 3
        for y in range(self.h):
            raw.append(0)
            raw += self.px[y * stride:(y + 1) * stride]
        comp = zlib.compress(bytes(raw), 9)

        def chunk(tag, data):
            c = struct.pack(">I", len(data)) + tag + data
            c += struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
            return c

        ihdr = struct.pack(">IIBBBBB", self.w, self.h, 8, 2, 0, 0, 0)
        png = (b"\x89PNG\r\n\x1a\n"
               + chunk(b"IHDR", ihdr)
               + chunk(b"IDAT", comp)
               + chunk(b"IEND", b""))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as f:
            f.write(png)

# ---------------------------------------------------------------- scene
def draw_background(cv):
    # wall
    cv.rect(0, 0, W, int(H * 0.62), CREAM)
    # subtle wall panel lines
    for x in range(0, W, 150):
        cv.rect(x, 0, x + 2, int(H * 0.62), CREAM_DK)
    # baseboard
    cv.rect(0, int(H * 0.62), W, int(H * 0.62) + 18, BASEBOARD)
    cv.rect(0, int(H * 0.62) + 18, W, int(H * 0.62) + 22, WOOD_DK)
    # floor planks
    floor_y = int(H * 0.62) + 22
    cv.rect(0, floor_y, W, H, WOOD)
    for i, y in enumerate(range(floor_y, H, 56)):
        cv.rect(0, y, W, y + 3, WOOD_DK)
        off = (i % 2) * 200
        for x in range(off, W, 400):
            cv.rect(x, y, x + 3, min(y + 56, H), WOOD_DK)
    # floor highlight
    cv.rect(0, floor_y, W, floor_y + 8, WOOD_LT)

def draw_shadow(cv, cx, cy, rx, ry):
    for i in range(3):
        a = 0.18 - i * 0.05
        cv.ellipse(cx, cy, rx + i * 8, ry + i * 3, SHADOW)

def draw_flowerpot(cv):
    # overturned pot lying on its side, mouth facing right (toward cat)
    # pot body: trapezoid on its side
    cx, cy = 230, 620
    # shadow under pot and spill
    draw_shadow(cv, 300, 700, 180, 22)

    # spilled soil pile spreading right from pot mouth
    soil_pts = [
        (300, 700), (340, 668), (400, 652), (470, 648), (540, 656),
        (590, 676), (610, 700), (560, 712), (460, 716), (360, 714),
    ]
    cv.poly(soil_pts, SOIL)
    # soil texture clumps
    import math, random
    rng = random.Random(7)
    for _ in range(60):
        sx = rng.randint(310, 600)
        sy = rng.randint(655, 712)
        r = rng.randint(3, 9)
        col = rng.choice([SOIL_DK, SOIL_LT, SOIL])
        cv.ellipse(sx, sy, r, r - 2, col)
    # a few scattered specks further right (toward cat)
    for _ in range(14):
        sx = rng.randint(610, 680)
        sy = rng.randint(690, 716)
        cv.circle(sx, sy, rng.randint(2, 4), SOIL_DK)

    # pot body (lying on side, opening to the right)
    # back of pot (left, closed end) narrower; mouth (right) wider
    pot_pts = [
        (120, 590), (128, 560), (300, 548), (318, 572),
        (318, 668), (300, 692), (128, 680), (120, 650),
    ]
    cv.poly(pot_pts, POT)
    # pot shading: bottom darker
    cv.poly([(120, 650), (128, 680), (300, 692), (318, 668), (318, 640), (120, 628)], POT_DK)
    # pot highlight top
    cv.poly([(128, 560), (300, 548), (318, 572), (130, 584)], POT_LT)
    # pot rim (mouth, right side) - ellipse ring
    cv.ellipse(318, 620, 22, 62, POT_RIM)
    cv.ellipse(322, 620, 16, 52, SOIL_DK)  # dark interior
    # rim highlight
    cv.arc(318, 620, 22, -1.2, 1.2, POT_LT, 3)
    # pot base ring (left, closed end)
    cv.ellipse(124, 620, 10, 46, POT_DK)
    # decorative band on pot
    cv.poly([(200, 556), (206, 554), (206, 686), (200, 688)], POT_DK)
    cv.poly([(210, 555), (214, 554), (214, 687), (210, 688)], POT_LT)

    # fallen daisy lying in the soil
    # stem
    cv.line(420, 690, 520, 660, STEM, 5)
    cv.line(420, 692, 520, 662, STEM_DK, 2)
    # leaf on stem
    cv.ellipse(470, 668, 18, 8, STEM)
    cv.ellipse(470, 668, 14, 5, STEM_DK)
    # flower head at end of stem
    fx, fy = 530, 656
    import math
    for k in range(8):
        a = k * math.pi / 4
        px = int(fx + 22 * math.cos(a))
        py = int(fy + 22 * math.sin(a))
        cv.ellipse(px, py, 12, 8, PETAL)
        cv.ellipse(px, py + 2, 10, 5, PETAL_SH)
    cv.circle(fx, fy, 12, FLOWER_CTR)
    cv.circle(fx - 2, fy - 2, 8, FLOWER_CT2)
    # second smaller fallen bloom near pot mouth
    fx2, fy2 = 370, 680
    for k in range(6):
        a = k * math.pi / 3 + 0.3
        px = int(fx2 + 14 * math.cos(a))
        py = int(fy2 + 14 * math.sin(a))
        cv.ellipse(px, py, 8, 6, PETAL)
    cv.circle(fx2, fy2, 8, FLOWER_CTR)
    cv.line(340, 692, 370, 682, STEM, 4)

def draw_cat(cv):
    # cat sits on the right, facing slightly left toward the mess,
    # but eyes looking away with a smug half-lidded expression.
    cx = 660          # body center x
    floor = 720       # floor line for sitting

    # soft shadow under cat
    for i in range(4):
        cv.ellipse(cx, floor + 6, 120 - i * 18, 16 - i * 3, SHADOW)

    # ---- tail: smooth curve from behind, wrapping right then to front paws
    import math as _m
    tail_pts = []
    for i in range(30):
        t = i / 29.0
        a = -0.5 + t * 3.6
        r = 92 - t * 26
        tx = cx + 16 + r * _m.cos(a)
        ty = floor - 36 + r * _m.sin(a) * 0.62
        tail_pts.append((int(tx), int(ty)))
    # draw tail as tapering thick line (dark outline then fur fill)
    for i in range(len(tail_pts) - 1):
        t = i / len(tail_pts)
        th = max(3, int(16 - t * 10))
        cv.line(tail_pts[i][0], tail_pts[i][1], tail_pts[i+1][0], tail_pts[i+1][1], CAT_DK, th + 4)
    for i in range(len(tail_pts) - 1):
        t = i / len(tail_pts)
        th = max(3, int(16 - t * 10))
        cv.line(tail_pts[i][0], tail_pts[i][1], tail_pts[i+1][0], tail_pts[i+1][1], CAT_FUR, th)
    # a couple of subtle tail bands near the base
    for i in (4, 9):
        if i < len(tail_pts) - 1:
          cv.line(tail_pts[i][0], tail_pts[i][1], tail_pts[i+1][0], tail_pts[i+1][1], CAT_DK, 6)

    # ---- body: sitting pear shape
    body_pts = [
        (cx - 70, floor),
        (cx - 78, floor - 60),
        (cx - 66, floor - 130),
        (cx - 40, floor - 178),
        (cx, floor - 195),
        (cx + 40, floor - 178),
        (cx + 66, floor - 130),
        (cx + 78, floor - 60),
        (cx + 70, floor),
    ]
    cv.poly(body_pts, CAT_FUR)
    # belly patch (lighter, front)
    belly_pts = [
        (cx - 34, floor - 4),
        (cx - 40, floor - 70),
        (cx - 26, floor - 130),
        (cx, floor - 150),
        (cx + 26, floor - 130),
        (cx + 40, floor - 70),
        (cx + 34, floor - 4),
    ]
    cv.poly(belly_pts, CAT_BELLY)
    # body stripes (tabby) - short angled marks near the sides
    for i, sy in enumerate(range(floor - 155, floor - 25, 26)):
        off = 58 - i * 2
        cv.line(cx - off, sy, cx - off + 14, sy + 6, CAT_DK, 5)
        cv.line(cx + off, sy, cx + off - 14, sy + 6, CAT_DK, 5)
    # haunch (back leg) - subtle, tucked
    cv.ellipse(cx + 50, floor - 22, 24, 26, CAT_FUR)

    # ---- front paws together at bottom center
    cv.ellipse(cx - 22, floor - 8, 22, 14, CAT_LT)
    cv.ellipse(cx + 22, floor - 8, 22, 14, CAT_LT)
    cv.ellipse(cx - 22, floor - 6, 16, 9, CAT_BELLY)
    cv.ellipse(cx + 22, floor - 6, 16, 9, CAT_BELLY)
    # toe lines
    for px in (cx - 30, cx - 22, cx - 14, cx + 14, cx + 22, cx + 30):
        cv.line(px, floor - 2, px, floor - 12, CAT_DK, 2)

    # ---- head
    hx, hy = cx - 6, floor - 248
    hr = 62
    # ears (triangles) behind head circle
    cv.poly([(hx - 52, hy - 30), (hx - 64, hy - 92), (hx - 18, hy - 58)], CAT_FUR)
    cv.poly([(hx + 52, hy - 30), (hx + 64, hy - 92), (hx + 18, hy - 58)], CAT_FUR)
    # inner ears
    cv.poly([(hx - 48, hy - 36), (hx - 56, hy - 78), (hx - 26, hy - 54)], CAT_EAR_IN)
    cv.poly([(hx + 48, hy - 36), (hx + 56, hy - 78), (hx + 26, hy - 54)], CAT_EAR_IN)
    # head circle
    cv.circle(hx, hy, hr, CAT_FUR)
    # cheek fluff (slightly wider lower face)
    cv.ellipse(hx - 44, hy + 22, 24, 20, CAT_FUR)
    cv.ellipse(hx + 44, hy + 22, 24, 20, CAT_FUR)
    # forehead tabby stripes
    cv.poly([(hx - 8, hy - hr + 4), (hx - 2, hy - hr + 4), (hx - 4, hy - 30), (hx - 10, hy - 30)], CAT_DK)
    cv.poly([(hx + 2, hy - hr + 4), (hx + 8, hy - hr + 4), (hx + 10, hy - 30), (hx + 4, hy - 30)], CAT_DK)
    cv.poly([(hx - 20, hy - hr + 10), (hx - 14, hy - hr + 8), (hx - 12, hy - 34), (hx - 18, hy - 36)], CAT_DK)
    cv.poly([(hx + 14, hy - hr + 8), (hx + 20, hy - hr + 10), (hx + 18, hy - 36), (hx + 12, hy - 34)], CAT_DK)
    # cheek stripes
    cv.line(hx - 58, hy + 8, hx - 38, hy + 12, CAT_DK, 3)
    cv.line(hx - 60, hy + 20, hx - 40, hy + 22, CAT_DK, 3)
    cv.line(hx + 58, hy + 8, hx + 38, hy + 12, CAT_DK, 3)
    cv.line(hx + 60, hy + 20, hx + 40, hy + 22, CAT_DK, 3)

    # ---- face: smug, half-lidded eyes looking away (to the right, away from mess)
    eye_y = hy - 6
    # left eye (viewer left) - half closed, looking right
    cv.ellipse(hx - 26, eye_y, 16, 11, CAT_BELLY)   # eye white area
    cv.ellipse(hx - 22, eye_y + 1, 8, 9, EYE_GREEN)  # iris looking right
    cv.ellipse(hx - 20, eye_y + 1, 3, 7, EYE_DARK)   # pupil
    # upper lid (half-lidded = smug)
    cv.poly([(hx - 44, eye_y - 2), (hx - 8, eye_y - 2), (hx - 8, eye_y - 12), (hx - 44, eye_y - 10)], CAT_FUR)
    cv.line(hx - 44, eye_y - 2, hx - 8, eye_y - 2, CAT_DK, 3)
    # right eye
    cv.ellipse(hx + 26, eye_y, 16, 11, CAT_BELLY)
    cv.ellipse(hx + 30, eye_y + 1, 8, 9, EYE_GREEN)
    cv.ellipse(hx + 32, eye_y + 1, 3, 7, EYE_DARK)
    cv.poly([(hx + 8, eye_y - 2), (hx + 44, eye_y - 2), (hx + 44, eye_y - 10), (hx + 8, eye_y - 12)], CAT_FUR)
    cv.line(hx + 8, eye_y - 2, hx + 44, eye_y - 2, CAT_DK, 3)

    # ---- nose (small downward triangle)
    nx, ny = hx, hy + 18
    cv.poly([(nx - 7, ny - 4), (nx + 7, ny - 4), (nx, ny + 5)], CAT_NOSE)
    # ---- mouth: smug asymmetric smirk (right side clearly raised)
    cv.line(nx, ny + 5, nx, ny + 9, CAT_DK, 2)            # philtrum
    cv.arc(nx - 4, ny + 12, 9, 0.3, 1.4, CAT_DK, 2)       # left: flat/slight frown
    cv.arc(nx + 8, ny + 6, 14, 1.7, 2.9, CAT_DK, 3)       # right: raised smirk
    # smirk dimple
    cv.circle(nx + 20, ny + 2, 2, CAT_DK)
    # ---- whiskers
    for wy, ang in ((hy + 16, -0.15), (hy + 24, 0.0), (hy + 32, 0.15)):
        cv.line(hx - 30, wy, hx - 92, wy + int(ang * 60), CAT_DK, 2)
        cv.line(hx + 30, wy, hx + 92, wy + int(ang * 60), CAT_DK, 2)

    # ---- chest ruff (proud puffed chest)
    cv.ellipse(cx - 6, floor - 168, 30, 22, CAT_BELLY)

def main():
    out = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    path = os.path.join(out, "entry.png")
    cv = Canvas(W, H, CREAM)
    draw_background(cv)
    draw_flowerpot(cv)
    draw_cat(cv)
    cv.save_png(path)
    print(f"wrote {path} ({os.path.getsize(path)} bytes)")

if __name__ == "__main__":
    main()
