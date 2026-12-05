#!/usr/bin/env python3
"""Cutest Cat Photo Contest -- an original kitten portrait, drawn by code.

Every pixel of the picture is produced by the drawing routines in this
file: a soft pastel backdrop, a big-eyed ginger kitten with a little pink
flower tucked behind one ear, a red ball of yarn at her paws, and a few
tiny hearts and sparkles floating around her.  Pure standard library:
the PNG is encoded by hand with zlib + struct, so the program runs in a
bare no-network sandbox with no third-party packages.

Run:  python3 main.py            (writes ./entry.png and /output/entry.png)
"""

import math
import os
import struct
import zlib

# ---------------------------------------------------------------- canvas ---
# The picture is drawn at 2x supersampling and box-downsampled to 1024,
# which gives smooth anti-aliased edges without any external library.

OUT = 1024            # final image size (square)
SS = 2                # supersampling factor
W = H = OUT * SS      # drawing buffer size


class Canvas:
    """A plain RGB raster buffer with scanline shape fillers."""

    def __init__(self, w, h):
        self.w = w
        self.h = h
        self.px = bytearray(w * h * 3)

    # -- low level ------------------------------------------------------
    def _idx(self, x, y):
        return (y * self.w + x) * 3

    def set(self, x, y, rgb):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = self._idx(x, y)
            self.px[i], self.px[i + 1], self.px[i + 2] = rgb

    def blend(self, x, y, rgb, alpha):
        """Paint rgb over the pixel with the given opacity (0..1)."""
        if 0 <= x < self.w and 0 <= y < self.h and alpha > 0:
            i = self._idx(x, y)
            a = max(0.0, min(1.0, alpha))
            for c in range(3):
                self.px[i + c] = int(self.px[i + c] * (1 - a) + rgb[c] * a)

    def hline(self, x0, x1, y, rgb, alpha=1.0):
        """Fill a horizontal run of pixels, with optional opacity."""
        y = int(y)
        if y < 0 or y >= self.h:
            return
        x0 = max(0, int(x0))
        x1 = min(self.w - 1, int(x1))
        if x1 < x0:
            return
        if alpha >= 1.0:
            i = self._idx(x0, y)
            n = x1 - x0 + 1
            self.px[i:i + n * 3] = bytes(rgb) * n
        else:
            for x in range(x0, x1 + 1):
                self.blend(x, y, rgb, alpha)

    # -- filled shapes --------------------------------------------------
    def disc(self, cx, cy, r, rgb, alpha=1.0):
        """Filled circle."""
        cx, cy, r = int(cx), int(cy), int(r)
        for dy in range(-r, r + 1):
            dx = int(math.sqrt(max(0, r * r - dy * dy)))
            self.hline(cx - dx, cx + dx, cy + dy, rgb, alpha)

    def ellipse(self, cx, cy, rx, ry, rgb, alpha=1.0):
        """Filled ellipse."""
        cx, cy, rx, ry = int(cx), int(cy), int(rx), int(ry)
        for dy in range(-ry, ry + 1):
            t = 1.0 - (dy * dy) / float(ry * ry)
            dx = int(rx * math.sqrt(max(0.0, t)))
            self.hline(cx - dx, cx + dx, cy + dy, rgb, alpha)

    def polygon(self, points, rgb, alpha=1.0):
        """Filled polygon (scanline fill, even-odd)."""
        if len(points) < 3:
            return
        ys = [p[1] for p in points]
        y0, y1 = int(min(ys)), int(max(ys))
        n = len(points)
        for y in range(y0, y1 + 1):
            xs = []
            for i in range(n):
                x0, y0p = points[i]
                x1, y1p = points[(i + 1) % n]
                if (y0p <= y < y1p) or (y1p <= y < y0p):
                    t = (y - y0p) / float(y1p - y0p)
                    xs.append(x0 + t * (x1 - x0))
            xs.sort()
            for k in range(0, len(xs) - 1, 2):
                self.hline(xs[k], xs[k + 1], y, rgb, alpha)

    def rrect(self, x0, y0, x1, y1, r, rgb, alpha=1.0):
        """Filled rounded rectangle."""
        r = min(r, (x1 - x0) // 2, (y1 - y0) // 2)
        self.polygon([(x0 + r, y0), (x1 - r, y0), (x1, y0 + r),
                      (x1, y1 - r), (x1 - r, y1), (x0 + r, y1),
                      (x0, y1 - r), (x0, y0 + r)], rgb, alpha)
        for cx, cy in ((x0 + r, y0 + r), (x1 - r, y0 + r),
                       (x0 + r, y1 - r), (x1 - r, y1 - r)):
            self.disc(cx, cy, r, rgb, alpha)

    # -- strokes --------------------------------------------------------
    def dot(self, x, y, r, rgb, alpha=1.0):
        self.disc(x, y, r, rgb, alpha)

    def line(self, x0, y0, x1, y1, width, rgb, alpha=1.0):
        """A thick line drawn as a chain of discs."""
        dist = math.hypot(x1 - x0, y1 - y0)
        steps = max(1, int(dist / max(1.0, width * 0.30)))
        for s in range(steps + 1):
            t = s / steps
            self.disc(int(x0 + (x1 - x0) * t), int(y0 + (y1 - y0) * t),
                      max(1.0, width / 2.0), rgb, alpha)

    def polyline(self, points, width, rgb, alpha=1.0, smooth=True):
        """A thick polyline, optionally smoothed through its points."""
        if smooth and len(points) > 2:
            pts = [points[0]]
            for i in range(len(points) - 1):
                p0, p1 = points[i], points[i + 1]
                pts.append(((p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2))
                pts.append(p1)
            points = pts
        for i in range(len(points) - 1):
            self.line(points[i][0], points[i][1],
                      points[i + 1][0], points[i + 1][1], width, rgb, alpha)

    def arc(self, cx, cy, r, a0, a1, width, rgb, alpha=1.0):
        """A thick arc (angles in radians)."""
        steps = max(8, int(abs(a1 - a0) * r / max(1.0, width * 0.5)))
        pts = []
        for s in range(steps + 1):
            a = a0 + (a1 - a0) * s / steps
            pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
        self.polyline(pts, width, rgb, alpha, smooth=False)


# ---------------------------------------------------------------- colours --
CREAM_BG_TOP = (255, 238, 214)     # warm cream at the top
CREAM_BG_BOT = (255, 214, 196)     # soft peach at the bottom
GLOW = (255, 246, 228)             # halo glow behind the kitten
FUR = (244, 178, 110)              # ginger fur
FUR_LIGHT = (252, 205, 150)        # pale ginger belly / muzzle
FUR_DARK = (214, 138, 72)          # tabby stripes
EAR_INNER = (255, 178, 178)        # pink inner ear
NOSE = (232, 110, 130)             # little pink nose
EYE_BROWN = (88, 52, 32)          # big dark eyes
EYE_AMBER = (176, 112, 52)         # amber ring in the eyes
HIGHLIGHT = (255, 255, 255)
BLUSH = (255, 150, 150)
WHISKER = (120, 88, 66)
YARN = (226, 82, 92)              # red yarn ball
YARN_DARK = (178, 48, 62)
FLOWER = (255, 150, 190)           # pink flower on the ear
FLOWER_CENTRE = (255, 214, 90)
HEART = (255, 150, 170)
SPARKLE = (255, 205, 90)


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))


def draw_heart(cv, cx, cy, s, rgb, alpha=1.0):
    """A small heart from two discs and a triangle."""
    cv.disc(cx - s * 0.45, cy - s * 0.25, s * 0.55, rgb, alpha)
    cv.disc(cx + s * 0.45, cy - s * 0.25, s * 0.55, rgb, alpha)
    cv.polygon([(cx - s, cy - s * 0.1), (cx + s, cy - s * 0.1),
                (cx, cy + s)], rgb, alpha)


def draw_sparkle(cv, cx, cy, s, rgb, alpha=1.0):
    """A four-point star sparkle."""
    cv.polygon([(cx, cy - s), (cx + s * 0.22, cy - s * 0.22),
                (cx + s, cy), (cx + s * 0.22, cy + s * 0.22),
                (cx, cy + s), (cx - s * 0.22, cy + s * 0.22),
                (cx - s, cy), (cx - s * 0.22, cy - s * 0.22)],
               rgb, alpha)


def draw_flower(cv, cx, cy, r, petal_rgb, centre_rgb):
    """A simple five-petal flower."""
    for k in range(5):
        a = -math.pi / 2 + k * 2 * math.pi / 5
        px = cx + int(r * 0.75 * math.cos(a))
        py = cy + int(r * 0.75 * math.sin(a))
        cv.ellipse(px, py, r * 0.55, r * 0.55, petal_rgb)
    cv.disc(cx, cy, r * 0.42, centre_rgb)


# ---------------------------------------------------------------- picture --
def draw(cv):
    # 1. Warm pastel background: a gentle vertical gradient.
    for y in range(H):
        t = y / float(H - 1)
        col = lerp(CREAM_BG_TOP, CREAM_BG_BOT, t)
        cv.hline(0, W - 1, y, col)

    # 2. A soft glowing halo behind the kitten: concentric discs in
    # colours stepped gently from the local background towards the glow
    # colour (solid fills keep this fast; the steps are nearly invisible).
    cx, cy = W // 2, int(H * 0.52)
    bg_here = lerp(CREAM_BG_TOP, CREAM_BG_BOT, cy / float(H - 1))
    for k in range(12, 0, -1):
        t = 1.0 - k / 12.0
        cv.disc(cx, cy, int(700 * SS * k / 12.0),
                lerp(bg_here, GLOW, 0.55 * t))

    # 3. Tiny floating hearts and sparkles in the background.
    draw_heart(cv, int(W * 0.13), int(H * 0.20), 26 * SS, HEART, 0.55)
    draw_heart(cv, int(W * 0.88), int(H * 0.30), 20 * SS, HEART, 0.45)
    draw_heart(cv, int(W * 0.85), int(H * 0.82), 24 * SS, HEART, 0.5)
    draw_sparkle(cv, int(W * 0.10), int(H * 0.62), 22 * SS, SPARKLE, 0.8)
    draw_sparkle(cv, int(W * 0.90), int(H * 0.55), 18 * SS, SPARKLE, 0.7)
    draw_sparkle(cv, int(W * 0.76), int(H * 0.12), 16 * SS, SPARKLE, 0.7)
    draw_sparkle(cv, int(W * 0.22), int(H * 0.86), 15 * SS, SPARKLE, 0.6)

    # 4. A soft round rug under the kitten.
    cv.ellipse(cx, int(H * 0.93), 620 * SS, 92 * SS, (255, 226, 205))
    cv.ellipse(cx, int(H * 0.93), 560 * SS, 74 * SS, (255, 236, 222))

    # 5. Tail curling out from behind the body, on the left: one smooth
    # gentle S-curve with a pale tip, drawn as a single thick stroke.
    cv.polyline([(int(W * 0.315), int(H * 0.87)),
                 (int(W * 0.235), int(H * 0.83)),
                 (int(W * 0.175), int(H * 0.75)),
                 (int(W * 0.155), int(H * 0.66)),
                 (int(W * 0.175), int(H * 0.585)),
                 (int(W * 0.215), int(H * 0.545))],
                56 * SS, FUR, smooth=True)
    cv.disc(int(W * 0.215), int(H * 0.545), 28 * SS, FUR_LIGHT)

    # 6. Body: a plump little loaf with two front paws.
    cv.ellipse(cx, int(H * 0.82), 250 * SS, 165 * SS, FUR)
    cv.ellipse(cx, int(H * 0.86), 170 * SS, 105 * SS, FUR_LIGHT)
    for sx in (-1, 1):
        px = cx + sx * 105 * SS
        cv.ellipse(px, int(H * 0.93), 78 * SS, 52 * SS, FUR)
        cv.ellipse(px, int(H * 0.93), 58 * SS, 36 * SS, FUR_LIGHT)
        # three tiny toe lines on each paw
        for k in (-1, 0, 1):
            cv.line(px + k * 26 * SS, int(H * 0.92),
                    px + k * 26 * SS, int(H * 0.965),
                    5 * SS, FUR_DARK, 0.8)

    # 7. Ears (behind the head), with pink inner ears.
    for sx in (-1, 1):
        ex = cx + sx * 205 * SS
        ey = int(H * 0.335)
        cv.polygon([(ex - sx * 95 * SS, ey + 95 * SS),
                    (ex + sx * 40 * SS, ey - 105 * SS),
                    (ex + sx * 110 * SS, ey + 70 * SS)], FUR)
        cv.polygon([(ex - sx * 55 * SS, ey + 55 * SS),
                    (ex + sx * 28 * SS, ey - 55 * SS),
                    (ex + sx * 68 * SS, ey + 45 * SS)], EAR_INNER)

    # 8. Head: a big round face.
    cv.disc(cx, int(H * 0.50), 265 * SS, FUR)
    # pale muzzle patch
    cv.ellipse(cx, int(H * 0.60), 150 * SS, 105 * SS, FUR_LIGHT)

    # 9. Tabby stripes on the forehead and cheeks.
    for k, dx in enumerate((-72, 0, 72)):
        cv.ellipse(cx + dx * SS, int(H * 0.315) + k * 2 * SS,
                   16 * SS, 42 * SS, FUR_DARK)
    for sx in (-1, 1):
        for k, (dx, dy) in enumerate(((235, -40), (242, 20), (232, 80))):
            cv.ellipse(cx + sx * dx * SS, int(H * 0.50) + dy * SS,
                       26 * SS, 10 * SS, FUR_DARK)

    # 10. Eyes: huge, dark and glossy, with amber rings and highlights.
    for sx in (-1, 1):
        ex = cx + sx * 112 * SS
        ey = int(H * 0.475)
        cv.ellipse(ex, ey, 62 * SS, 72 * SS, EYE_AMBER)
        cv.ellipse(ex, ey, 50 * SS, 60 * SS, EYE_BROWN)
        cv.disc(ex - 18 * SS, ey - 24 * SS, 17 * SS, HIGHLIGHT)
        cv.disc(ex + 16 * SS, ey + 20 * SS, 7 * SS, HIGHLIGHT, 0.9)
        # two little lashes on the outer top corner
        cv.line(ex + sx * 38 * SS, ey - 58 * SS,
                ex + sx * 62 * SS, ey - 78 * SS, 7 * SS, EYE_BROWN)
        cv.line(ex + sx * 52 * SS, ey - 38 * SS,
                ex + sx * 80 * SS, ey - 48 * SS, 6 * SS, EYE_BROWN)

    # 11. Nose and mouth: a small soft heart-shaped nose.
    nx, ny = cx, int(H * 0.585)
    cv.polygon([(nx - 21 * SS, ny - 6 * SS), (nx + 21 * SS, ny - 6 * SS),
                (nx, ny + 19 * SS)], NOSE)
    cv.disc(nx, ny - 4 * SS, 10 * SS, NOSE)
    cv.arc(nx - 26 * SS, ny + 30 * SS, 26 * SS,
           0.15 * math.pi, 0.95 * math.pi, 7 * SS, WHISKER)
    cv.arc(nx + 26 * SS, ny + 30 * SS, 26 * SS,
           0.05 * math.pi, 0.85 * math.pi, 7 * SS, WHISKER)

    # 12. Blush cheeks.
    for sx in (-1, 1):
        cv.ellipse(cx + sx * 185 * SS, int(H * 0.575),
                   42 * SS, 26 * SS, BLUSH, 0.55)

    # 13. Whiskers: three fine lines each side.
    for sx in (-1, 1):
        for k, (dy, tilt) in enumerate(((-30, -14), (0, 0), (30, 14))):
            y0 = int(H * 0.565) + dy * SS
            cv.line(cx + sx * 130 * SS, y0,
                    cx + sx * 250 * SS, y0 + tilt * SS,
                    5 * SS, WHISKER, 0.75)

    # 14. A little pink flower tucked behind the right ear.
    draw_flower(cv, cx + 268 * SS, int(H * 0.30), 34 * SS,
                FLOWER, FLOWER_CENTRE)

    # 15. The red ball of yarn by her paws, with a loose strand.
    bx, by = int(W * 0.79), int(H * 0.885)
    cv.disc(bx, by, 74 * SS, YARN)
    cv.disc(bx - 8 * SS, by - 10 * SS, 62 * SS, (238, 104, 112))
    for a0 in (0.35, 1.45, 2.55):
        cv.arc(bx, by, 58 * SS, a0, a0 + 1.1, 8 * SS, YARN_DARK, 0.85)
    cv.arc(bx, by, 40 * SS, 2.2, 3.3, 7 * SS, YARN_DARK, 0.7)
    # a loose strand unravelling towards her paw, in a gentle wave
    strand = []
    for k in range(13):
        t = k / 12.0
        strand.append((bx - 55 * SS - t * 150 * SS,
                       by + 28 * SS + math.sin(t * math.pi * 1.6) * 16 * SS
                       + t * 22 * SS))
    cv.polyline(strand, 7 * SS, YARN_DARK, 0.9, smooth=False)


# ------------------------------------------------------------------ png ----
def write_png(path, rgb, w, h):
    """Encode raw RGB bytes as a PNG (filter 0, zlib level 9)."""
    def chunk(ctype, data):
        c = struct.pack(">I", len(data)) + ctype + data
        c += struct.pack(">I", zlib.crc32(ctype + data) & 0xFFFFFFFF)
        return c

    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", ihdr)
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as f:
        f.write(png)
    return len(png)


def downsample(cv):
    """Box-average the 2x buffer down to the final 1024x1024 image."""
    out = bytearray(OUT * OUT * 3)
    src = cv.px
    sw3 = cv.w * 3
    for y in range(OUT):
        base0 = (2 * y) * sw3
        base1 = base0 + sw3
        orow = y * OUT * 3
        for x in range(OUT):
            sx = x * 6
            o = orow + x * 3
            out[o] = (src[base0 + sx] + src[base0 + sx + 3]
                      + src[base1 + sx] + src[base1 + sx + 3]) >> 2
            out[o + 1] = (src[base0 + sx + 1] + src[base0 + sx + 4]
                          + src[base1 + sx + 1] + src[base1 + sx + 4]) >> 2
            out[o + 2] = (src[base0 + sx + 2] + src[base0 + sx + 5]
                          + src[base1 + sx + 2] + src[base1 + sx + 5]) >> 2
    return bytes(out)


def main():
    cv = Canvas(W, H)
    draw(cv)
    rgb = downsample(cv)

    # Write the graded output FIRST: in the grader the repository is
    # read-only, so a local write must never run before /output is safe.
    out_dir = "/output"
    os.makedirs(out_dir, exist_ok=True)
    out_path = os.path.join(out_dir, "entry.png")
    size = write_png(out_path, rgb, OUT, OUT)
    os.chmod(out_path, 0o644)
    print("wrote /output/entry.png (%dx%d, %d bytes)" % (OUT, OUT, size))

    # Best-effort local copy next to the script; never let it raise.
    try:
        here = os.path.dirname(os.path.abspath(__file__))
        local_path = os.path.join(here, "entry.png")
        write_png(local_path, rgb, OUT, OUT)
        print("wrote %s (%dx%d, %d bytes)" % (local_path, OUT, OUT, size))
    except OSError:
        pass


if __name__ == "__main__":
    main()
