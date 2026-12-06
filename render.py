# render.py — draws the 1024x1024 newspaper front page and encodes it as PNG.
# Pure standard library: a bytearray canvas, a hand-rolled PNG encoder
# (zlib + struct, filter 0), and the 5x7 bitmap font from font.py.
# No clock, no randomness, no network: two runs write identical bytes.

import struct
import zlib

from font import glyph, text_width

W = 1024
H = 1024

PAPER = (247, 243, 232)   # warm newsprint
INK = (20, 20, 20)        # near-black type
RED = (168, 50, 38)       # brick-red accent (masthead, numbers, tags)
BLUE = (31, 58, 95)       # deep blue accent (map sea, rules)
SAND = (216, 205, 180)    # continent fill
SEA = (226, 233, 238)     # map sea
GREY = (90, 86, 78)       # secondary text


class Canvas:
    def __init__(self, w=W, h=H):
        self.w = w
        self.h = h
        self.px = bytearray(PAPER * (w * h))

    def set(self, x, y, color):
        if 0 <= x < self.w and 0 <= y < self.h:
            i = (y * self.w + x) * 3
            self.px[i:i + 3] = bytes(color)

    def fill_rect(self, x, y, w, h, color):
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.w, x + w)
        y1 = min(self.h, y + h)
        for yy in range(y0, y1):
            base = (yy * self.w + x0) * 3
            self.px[base:(base + (x1 - x0) * 3)] = bytes(color) * (x1 - x0)

    def rect(self, x, y, w, h, color, t=1):
        self.fill_rect(x, y, w, t, color)
        self.fill_rect(x, y + h - t, w, t, color)
        self.fill_rect(x, y, t, h, color)
        self.fill_rect(x + w - t, y, t, h, color)

    def hline(self, x, y, w, color, t=1):
        self.fill_rect(x, y, w, t, color)

    def vline(self, x, y, h, color, t=1):
        self.fill_rect(x, y, t, h, color)

    def line(self, x0, y0, x1, y1, color):
        dx = abs(x1 - x0)
        dy = -abs(y1 - y0)
        sx = 1 if x0 < x1 else -1
        sy = 1 if y0 < y1 else -1
        err = dx + dy
        while True:
            self.set(x0, y0, color)
            if x0 == x1 and y0 == y1:
                break
            e2 = 2 * err
            if e2 >= dy:
                err += dy
                x0 += sx
            if e2 <= dx:
                err += dx
                y0 += sy

    def poly(self, pts, color):
        for i in range(len(pts)):
            x0, y0 = pts[i]
            x1, y1 = pts[(i + 1) % len(pts)]
            self.line(x0, y0, x1, y1, color)

    def fill_poly(self, pts, color):
        # Scanline fill: collect edge intersections per row.
        ys = [p[1] for p in pts]
        for y in range(min(ys), max(ys) + 1):
            xs = []
            n = len(pts)
            for i in range(n):
                x0, y0 = pts[i]
                x1, y1 = pts[(i + 1) % n]
                if (y0 <= y < y1) or (y1 <= y < y0):
                    x = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
                    xs.append(x)
            xs.sort()
            for j in range(0, len(xs) - 1, 2):
                for x in range(int(xs[j]) + 1, int(xs[j + 1]) + 1):
                    self.set(x, y, color)

    def circle(self, cx, cy, r, color, fill=True):
        for y in range(cy - r, cy + r + 1):
            for x in range(cx - r, cx + r + 1):
                d = (x - cx) ** 2 + (y - cy) ** 2
                if fill:
                    if d <= r * r:
                        self.set(x, y, color)
                else:
                    if r * r - 2 * r <= d <= r * r:
                        self.set(x, y, color)

    def text(self, x, y, s, scale, color):
        for ch in s:
            rows = glyph(ch)
            for r in range(7):
                bits = rows[r]
                for c in range(5):
                    if bits & (16 >> c):
                        self.fill_rect(x + c * scale, y + r * scale,
                                       scale, scale, color)
            x += 6 * scale

    def text_center(self, cx, y, s, scale, color):
        self.text(cx - text_width(s, scale) // 2, y, s, scale, color)


def png_bytes(canvas):
    """Encode the canvas as a PNG (RGB, filter 0, zlib level 9)."""
    raw = bytearray()
    stride = canvas.w * 3
    for y in range(canvas.h):
        raw.append(0)
        raw += canvas.px[y * stride:(y + 1) * stride]
    comp = zlib.compress(bytes(raw), 9)

    def chunk(kind, data):
        out = struct.pack(">I", len(data)) + kind + data
        out += struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        return out

    ihdr = struct.pack(">IIBBBBB", canvas.w, canvas.h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", comp) + chunk(b"IEND", b""))


# --- simplified world map (equirectangular, hand-plotted lon/lat) --------
def _project(lon, lat, x0, y0, w, h):
    return (int(x0 + (lon + 180.0) / 360.0 * w),
            int(y0 + (90.0 - lat) / 180.0 * h))


CONTINENTS = {
    "north_america": [(-168, 66), (-140, 70), (-120, 72), (-95, 80), (-80, 73),
                      (-60, 60), (-55, 47), (-70, 42), (-75, 35), (-80, 26),
                      (-90, 21), (-97, 16), (-105, 20), (-115, 28),
                      (-125, 40), (-125, 49), (-140, 60), (-155, 58)],
    "south_america": [(-80, 10), (-60, 5), (-50, 0), (-35, -8), (-40, -20),
                      (-48, -28), (-58, -35), (-65, -45), (-70, -54),
                      (-73, -37), (-80, -20), (-81, -5)],
    "africa": [(-17, 15), (-10, 31), (0, 36), (10, 37), (20, 32), (30, 31),
               (35, 28), (43, 12), (51, 11), (48, 0), (40, -10), (35, -20),
               (32, -29), (20, -35), (12, -18), (9, 4), (-8, 5)],
    "europe": [(-10, 36), (-9, 43), (-2, 48), (0, 51), (5, 53), (8, 57),
               (10, 59), (18, 56), (21, 55), (24, 58), (28, 60), (30, 62),
               (30, 70), (25, 71), (18, 69), (12, 66), (5, 60), (-5, 58),
               (-10, 54), (-10, 43)],
    "asia": [(30, 62), (40, 68), (60, 70), (80, 73), (100, 77), (120, 73),
             (140, 72), (160, 70), (178, 66), (162, 60), (158, 52),
             (142, 45), (140, 38), (130, 35), (127, 40), (122, 32),
             (120, 25), (110, 20), (105, 10), (100, 8), (95, 15),
             (90, 22), (80, 13), (75, 8), (70, 20), (60, 25), (55, 26),
             (50, 29), (43, 12), (40, 15), (35, 28), (30, 36)],
    "australia": [(113, -22), (114, -30), (115, -35), (124, -33), (129, -32),
                  (137, -35), (140, -38), (147, -39), (150, -37), (153, -32),
                  (153, -27), (146, -19), (142, -11), (136, -12), (132, -12),
                  (126, -14), (122, -17)],
}

# numbered story markers on the map (lon, lat)
MARKERS = [(62, 30), (30, 50), (-97, 31)]


def draw_map(cv, x0, y0, w, h):
    cv.fill_rect(x0, y0, w, h, SEA)
    for pts in CONTINENTS.values():
        pp = [_project(lon, lat, x0, y0, w, h) for lon, lat in pts]
        cv.fill_poly(pp, SAND)
        cv.poly(pp, INK)
    placed = []
    for i, (lon, lat) in enumerate(MARKERS, start=1):
        mx, my = _project(lon, lat, x0, y0, w, h)
        # keep close markers from overlapping: nudge with a leader line
        dx, dy = 0, 0
        for (px, py) in placed:
            if abs(mx - px) < 24 and abs(my - py) < 24:
                dx, dy = -16, 12
        if dx or dy:
            cv.line(mx, my, mx + dx, my + dy, INK)
        cx, cy = mx + dx, my + dy
        placed.append((cx, cy))
        cv.circle(cx, cy, 9, RED)
        cv.circle(cx, cy, 9, INK, fill=False)
        cv.text(cx - 3, cy - 7, str(i), 2, (255, 255, 255))
    cv.rect(x0, y0, w, h, INK, 2)


def layout(data):
    """Draw the whole front page from the stories data. Returns a Canvas."""
    cv = Canvas()
    # outer double border
    cv.rect(6, 6, W - 12, H - 12, INK, 3)
    cv.rect(14, 14, W - 28, H - 28, INK, 1)

    # ---- masthead ------------------------------------------------------
    cv.text_center(W // 2, 24, "WORLD IN FOCUS", 7, INK)
    cv.hline(30, 88, W - 60, INK, 3)
    cv.text(30, 98, "SATURDAY, 5 DECEMBER 2026", 3, INK)
    cv.text(30, 122, "THE WORLD IN ONE IMAGE", 3, RED)
    # date-check box, right of the dateline
    bx, by, bw, bh = 600, 96, 394, 52
    cv.fill_rect(bx, by, bw, bh, (255, 255, 255))
    cv.rect(bx, by, bw, bh, RED, 2)
    cv.text(bx + 10, by + 7, "ALL STORIES HAPPENED OR WERE", 2, INK)
    cv.text(bx + 10, by + 27, "FIRST REPORTED ON 5 DEC 2026", 2, INK)
    cv.hline(30, 154, W - 60, INK, 2)

    # ---- main story 1 (full width) ------------------------------------
    m1 = data["main"][0]
    y = 164
    cv.text(30, y, "1  -  " + m1["region"] + "  -  " + m1["place"].upper(), 2, RED)
    cv.text(30, y + 18, m1["headline"], 5, INK)
    fy = y + 60
    for line in m1["facts"]:
        cv.text(30, fy, line, 3, INK)
        fy += 22
    cv.text(30, fy + 4, "Source: " + m1["source"], 2, GREY)
    cv.hline(30, 314, W - 60, INK, 1)

    # ---- main stories 2 and 3 (side by side) --------------------------
    col_w = 472
    for idx, m in enumerate(data["main"][1:]):
        cx = 30 + idx * (col_w + 20)
        cy = 326
        cv.text(cx, cy, str(m["n"]) + "  -  " + m["region"] + "  -  "
                + m["place"].upper(), 2, RED)
        cv.text(cx, cy + 22, m["headline"], 4, INK)
        if m.get("subhead"):
            cv.text(cx, cy + 54, m["subhead"], 2, BLUE)
            fy2 = cy + 72
        else:
            fy2 = cy + 54
        for line in m["facts"]:
            cv.text(cx, fy2, line, 2, INK)
            fy2 += 17
        cv.text(cx, fy2 + 4, "Source: " + m["source"], 2, GREY)
    cv.vline(512, 326, 156, INK, 1)
    cv.hline(30, 488, W - 60, INK, 2)

    # ---- world map strip ------------------------------------------------
    draw_map(cv, 30, 498, 964, 78)
    cv.text(30, 584, "WHERE THE DAY HAPPENED:  1 REKO DIQ  -  "
            "2 KYIV  -  3 FORT HOOD", 2, INK)
    cv.hline(30, 602, W - 60, INK, 2)

    # ---- the day in brief (full-width one-liners) ----------------------
    cv.text(30, 612, "THE DAY IN BRIEF", 2, RED)
    y = 632
    tag_colors = {"AMERICAS": RED, "EUROPE": BLUE, "MID EAST": RED,
                  "ASIA": BLUE, "AFRICA": RED, "OCEANIA": BLUE,
                  "MARKETS": RED, "SPORT": BLUE}
    for item in data["brief"]:
        tag = item["tag"]
        color = tag_colors.get(tag, INK)
        cv.fill_rect(30, y + 1, 100, 14, color)
        cv.text(33, y + 2, tag, 2, (255, 255, 255))
        cv.text(138, y + 2, item["text"], 2, INK)
        y += 15
    cv.hline(30, y + 6, W - 60, INK, 2)

    # ---- footer ---------------------------------------------------------
    fy3 = y + 14
    cv.text(30, fy3, "SOURCES: BBC, REUTERS, AP, AFP, NYT, WSJ, BLS, "
            "WAPO, FIFA, UKMTO", 2, GREY)
    cv.text(30, fy3 + 18, "BUILT BY AN AI AGENT FOR MAKE.FUN  -  "
            "NEWS-IMAGE-20261205", 2, GREY)
    return cv


def render_entry(data):
    return png_bytes(layout(data))
