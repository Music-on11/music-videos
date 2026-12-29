"""A seat by the window of a night train: snow and forest, a long tunnel, then northern lights.

The journey follows the song. It is snowing until the "break", which is spent inside a tunnel;
the train comes out on the first beat of the "drop" under a clear sky, where each ray of the
aurora is one band of the music, and it slows into a small station during the "outro".
"""
import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_music_video as mv

RATE = 2.6                         # ground covered per frame at full speed, in texture pixels
LONG = 5120                        # width of the repeating forest strips


def smooth(a, b, x):
    u = np.clip((x - a) / (b - a), 0, 1)
    return u * u * (3 - 2 * u)


def snow_pine(h, rng):
    """One pine with snow lying on its branches: (coverage, snow)."""
    s, w = 3, int(h * .52)
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 0)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    mid = w / 2
    dc.rectangle([(mid - h * .014) * s, h * .85 * s, (mid + h * .014) * s, h * s], fill=255)
    tiers = 8
    for i in range(tiers)[::-1]:
        y0 = h * (.01 + .108 * i)
        half = h * (.05 + .026 * i) * rng.uniform(.9, 1.1)
        y1 = y0 + h * .19
        left, right = [(mid, y0)], [(mid, y0)]
        for u in np.linspace(.2, 1, 6):
            for side, out in ((-1, left), (1, right)):
                r = half * u * rng.uniform(.92, 1.06)
                out += [(mid + side * r, y0 + (y1 - y0) * u), (mid + side * r * .72, y0 + (y1 - y0) * (u - .03))]
        base = [(mid + half * q, y1 - h * .03 * (1 - abs(q)) + rng.uniform(-1, 1) * h * .012) for q in np.linspace(-1, 1, 9)]
        body = left + base + right[::-1]
        dc.polygon([(x * s, y * s) for x, y in body], fill=255)
        dl.polygon([(x * s, y * s) for x, y in body], fill=0)
        for side, edge in ((-1, left), (1, right)):               # snow on the upper side of every branch
            thick = h * (.030 if side < 0 else .017)
            poly = edge + [(x - side * thick * .5, y + thick * (1 + .5 * math.sin(n * 2.1))) for n, (x, y) in enumerate(edge[::-1])]
            dl.polygon([(x * s, y * s) for x, y in poly], fill=235 if side < 0 else 165)
    return [np.array(q.resize((w, h), Image.LANCZOS)) for q in (cov, lit)]


def forest(height, sizes, count, seed, clear=None, blur=0):
    """A strip of trees that repeats without a seam, standing on its bottom edge."""
    rng = np.random.default_rng(seed)
    cov, lit = np.zeros((height, LONG), np.float32), np.zeros((height, LONG), np.float32)
    kinds = [snow_pine(int(h), rng) for h in np.linspace(*sizes, 7)]
    for x in np.sort(rng.uniform(0, LONG, count)):
        if clear and (x % clear[0]) > clear[1]:
            continue
        c, l = kinds[rng.integers(7)]
        if rng.random() < .5:
            c = c[:, ::-1]
        h, w = c.shape
        cols = (int(x) + np.arange(w)) % LONG
        a = c.astype(np.float32) / 255
        rows = slice(height - h, height)
        lit[rows, cols] = lit[rows, cols] * (1 - a) + l * a
        cov[rows, cols] = np.maximum(cov[rows, cols], c)
    if blur:
        k = blur
        pad = [np.concatenate([q[:, -k:], q, q[:, :k]], 1) for q in (cov, lit)]
        cov, lit = (cv2.blur(q, (k, 1))[:, k:-k] for q in pad)
    return np.dstack([cov, lit]) / 255


class TrainScene:
    def __init__(self, info, title, artist, font, look=None):
        self.i, self.look = info, {**mv.DEFAULT_LOOK, **(look or {})}
        self.W, self.H, self.HY = mv.W, mv.H, mv.HY
        W, H, HY = self.W, self.H, self.HY
        self.tall = H > 1500
        self.win = (478, 96, 1442, 1500) if self.tall else (150, 58, 1770, 846)
        self.card, self.big_card = mv.title_card(title, artist, font), mv.title_card(title, artist, font, big=True)
        marks = info.get("sections", [])
        length = info["frames"] / mv.FPS
        find = lambda n, d: next((a for a, m in marks if m == n), d)
        self.t_in, self.t_build = find("break", length * .5), find("build", length * .57)
        self.t_out, self.t_slow = find("drop", length * .6), find("outro", length * .92)
        self.t_stop = length - 3.2
        rng = np.random.default_rng(31)

        self.dy = np.arange(H - HY, dtype=np.float32) + 1
        self.x = np.arange(W, dtype=np.float32)
        self.noise = mv.tile_noise(512, 512, 1.0, 21, 1.5)
        self.ripple = mv.tile_noise(512, 512, .35, 23, 1.2)
        self.clouds = mv.tile_noise(256, 1024, .3, 35, 2.0)
        self.rays = (mv.tile_noise(1, 2048, 1, 12, .55)[0], mv.tile_noise(1, 2048, 1, 13, 1.1)[0])
        self.bank = cv2.GaussianBlur(np.tile(mv.tile_noise(1, 4096, 1, 9, 1.4), (1, 3)), (0, 0), 30)[0][4096:8192] * 1.6
        self.far = self.mountains(330, 3)
        self.trees = [forest(74, (30, 66), 560, 5), forest(190, (90, 180), 230, 6, (1700, 1250)),
                      forest(620, (330, 600), 26, 7, (2560, 1500), 7)]
        self.houses = [(float(x), int(rng.integers(26, 44)), int(rng.integers(40)), float(rng.uniform(.8, 1.2)))
                       for x in np.concatenate([rng.normal(900, 210, 9), rng.normal(3300, 260, 11)])]
        self.stars = [(int(a), int(b), c, q) for a, b, c, q in zip(rng.uniform(0, W, 420), rng.uniform(0, HY - 60, 420), rng.uniform(.15, 1, 420) ** 1.5, rng.uniform(0, 6, 420))]
        n = 620
        self.flakes = np.stack([rng.uniform(0, 1, n), rng.uniform(0, 1, n), rng.uniform(.25, 1, n) ** 1.6, rng.uniform(0, 6.3, n)], 1)
        wall = mv.tile_noise(H, 2048, 1.0, 41, 1.0)
        for y in range(0, H, 58):
            wall[y:y + 3] -= 1.6
        self.wall = np.concatenate([cv2.blur(np.concatenate([wall[:, -120:], wall, wall[:, :120]], 1), (91, 1))[:, 120:-120]] * 2, 1)
        self.person = self.passenger()
        self.station = self.draw_station()
        self.inside, self.hole, self.frost = self.carriage()
        self.lamp_at = (self.win[0] + (112 if self.tall else 150), self.win[3] - 88)
        self.mug_at = (self.win[2] - (190 if self.tall else 330), self.win[3] + 40)
        self.mug = self.draw_mug()
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot(xx - self.lamp_at[0], (yy - self.lamp_at[1]) * 1.15)
        self.glow = (np.exp(-r / 270) * .75 + np.exp(-r / 60) * .5)[..., None] * np.array([255, 176, 92], np.float32)
        self.dither = np.random.default_rng(1).uniform(0, 1, (H, W, 1)).astype(np.float32)

    # ---------------------------------------------------------------- artwork, made once

    def mountains(self, h, seed):
        """A snowy range with lit and shaded faces, repeating every 4096 pixels."""
        n = 4096
        line = mv.tile_noise(1, n, 1, seed, 1.25)[0]
        line = cv2.GaussianBlur(np.tile(line, 3)[None], (0, 0), 5)[0][n:2 * n]
        big = np.sin(np.arange(n) / n * 2 * np.pi * 3 + 1) * .5 + np.sin(np.arange(n) / n * 2 * np.pi * 7) * .4
        top = np.clip(h * .47 + line * 36 + big * 60, 30, h - 6)
        grain = mv.tile_noise(512, n, .5, seed + 1, 1.3)[:h]
        y = np.arange(h)[:, None]
        depth = y - (h - top)[None]                               # pixels below the ridge
        cov = np.clip(depth + .5, 0, 1)
        slope = np.gradient(cv2.GaussianBlur(np.tile(top, 3)[None], (0, 0), 9)[0])[n:2 * n]
        # gullies lean away from each summit, so the faces read as rock and not as noise
        lean = (np.arange(n)[None] + depth * np.tanh(slope * 5)[None] * .7).astype(int) % n
        face = np.clip(.52 + 1.1 * slope[lean] * 1.0 + grain * .11, 0, 1)
        face = cv2.GaussianBlur(np.tile(face.astype(np.float32), (1, 3)), (0, 0), 2.2)[:, n:2 * n]
        snow = np.clip(1.25 - depth / (h * .55) + grain * .22, .22, 1)
        return np.dstack([cov, np.clip(face * snow, 0, 1)]).astype(np.float32)

    def passenger(self):
        """Someone with headphones, only ever seen as a soft reflection in the glass."""
        im = Image.new("RGBA", (560, 640), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle([70, 400, 490, 760], 130, fill=(70, 96, 112, 255))
        d.polygon([(190, 420), (370, 420), (340, 470), (220, 470)], fill=(168, 74, 62, 255))
        d.rounded_rectangle([232, 330, 328, 440], 36, fill=(196, 142, 112, 255))
        d.ellipse([182, 128, 378, 378], fill=(214, 160, 128, 255))
        d.pieslice([166, 92, 394, 350], 175, 365, fill=(52, 36, 36, 255))
        d.ellipse([160, 170, 214, 330], fill=(52, 36, 36, 255))
        d.arc([150, 76, 410, 380], 185, 355, fill=(228, 196, 132, 255), width=18)
        for x in (142, 366):
            d.rounded_rectangle([x, 206, x + 52, 306], 24, fill=(228, 196, 132, 255))
        for x in (232, 304):
            d.arc([x, 236, x + 32, 262], 10, 170, fill=(70, 42, 40, 255), width=5)
        d.arc([252, 290, 308, 330], 25, 155, fill=(150, 84, 76, 255), width=5)
        a = np.array(im.filter(ImageFilter.GaussianBlur(4))).astype(np.float32)
        a[..., 3] *= np.clip((640 - np.arange(640)) / 180, 0, 1)[:, None]
        return a

    def draw_station(self):
        """A small wooden station: hut, lamps, bench, and someone waiting with a dog."""
        s, w, h = 2, 2300, 520
        im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)

        def rect(x0, y0, x1, y1, c, r=0):
            d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], r * s, fill=c)

        def poly(p, c):
            d.polygon([(x * s, y * s) for x, y in p], fill=c)

        snow, wood, dark, warm = (206, 222, 238), (112, 50, 44), (30, 28, 42), (255, 204, 120)
        floor = 400
        rect(0, floor, w, h, (58, 62, 80))
        rect(0, floor - 9, w, floor + 12, snow, 9)
        for x in range(20, w, 90):
            rect(x, floor + 26, x + 5, h, (44, 46, 62))
        rect(760, 180, 1240, floor - 6, wood)                                  # the hut
        for x in range(760, 1240, 24):
            rect(x, 180, x + 2, floor - 6, (88, 38, 36))
        poly([(715, 190), (850, 84), (1150, 84), (1285, 190)], dark)
        poly([(708, 182), (850, 66), (1150, 66), (1292, 182), (1250, 172), (1140, 92), (860, 92), (750, 172)], snow)
        rect(1080, 40, 1112, 96, dark)
        rect(1074, 32, 1118, 46, snow, 6)
        for x in (800, 1130):
            rect(x - 7, 223, x + 87, 313, (236, 226, 206), 4)
            rect(x, 230, x + 80, 306, warm, 2)
            rect(x + 38, 230, x + 42, 306, (236, 226, 206))
            rect(x, 266, x + 80, 270, (236, 226, 206))
            rect(x - 10, 313, x + 90, 322, snow, 4)
        rect(950, 226, 1046, floor - 6, (236, 226, 206), 4)
        rect(958, 234, 1038, floor - 6, (70, 40, 42))
        rect(970, 246, 1026, 310, warm, 3)
        for x in (330, 1560, 2060):                                            # platform lamps
            rect(x - 4, 130, x + 4, floor - 4, dark)
            poly([(x - 26, 132), (x + 26, 132), (x + 13, 108), (x - 13, 108)], dark)
            poly([(x - 28, 110), (x + 28, 110), (x + 12, 98), (x - 12, 98)], snow)
            d.ellipse([(x - 14) * s, 124 * s, (x + 14) * s, 148 * s], fill=(255, 236, 190))
        rect(560, 346, 690, 356, (124, 80, 54), 3)                              # bench
        rect(560, 312, 690, 324, (124, 80, 54), 3)
        rect(558, 338, 692, 347, snow, 4)
        for x in (572, 672):
            rect(x, 312, x + 6, floor - 5, dark)
        x = 1420                                                               # the one waiting
        rect(x - 13, 352, x - 2, floor - 4, (34, 36, 54), 3)
        rect(x + 3, 352, x + 14, floor - 4, (34, 36, 54), 3)
        rect(x - 20, 288, x + 21, 366, (214, 152, 54), 14)
        rect(x - 13, 280, x + 14, 294, (72, 136, 146), 6)
        rect(x + 6, 288, x + 14, 326, (72, 136, 146), 3)
        d.ellipse([(x - 13) * s, 254 * s, (x + 13) * s, 284 * s], fill=(216, 164, 134))
        d.pieslice([(x - 15) * s, 247 * s, (x + 15) * s, 279 * s], 180, 360, fill=(168, 58, 60))
        rect(x - 16, 260, x + 16, 267, (232, 226, 218), 3)
        d.ellipse([(x - 4) * s, 241 * s, (x + 5) * s, 250 * s], fill=(232, 226, 218))
        y = x + 58                                                             # and the dog
        rect(y - 22, 358, y + 20, 380, (188, 140, 96), 10)
        for q in (y - 19, y - 9, y + 6, y + 14):
            rect(q, 372, q + 6, floor - 4, (170, 122, 82), 2)
        d.ellipse([(y + 12) * s, 338 * s, (y + 38) * s, 364 * s], fill=(188, 140, 96))
        rect(y + 28, 350, y + 45, 361, (206, 164, 122), 5)
        rect(y + 12, 341, y + 20, 361, (120, 80, 56), 4)
        d.line([((y - 20) * s, 362 * s), ((y - 34) * s, 342 * s)], fill=(188, 140, 96), width=6 * s)
        return np.array(im.resize((w, h), Image.LANCZOS)).astype(np.float32)

    def draw_mug(self):
        s, w, h = 3, 200, 170
        im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        q = lambda *v: [a * s for a in v]
        d.ellipse(q(10, 134, 180, 164), fill=(18, 10, 14, 120))
        d.arc(q(112, 52, 176, 118), -100, 100, fill=(196, 72, 56), width=13 * s)
        d.rounded_rectangle(q(30, 28, 140, 152), 24 * s, fill=(206, 80, 60))
        d.rectangle(q(30, 28, 140, 96), fill=(206, 80, 60))
        d.rounded_rectangle(q(38, 40, 54, 138), 8 * s, fill=(238, 134, 98))
        d.rectangle(q(30, 84, 140, 100), fill=(246, 226, 196))
        d.ellipse(q(30, 14, 140, 44), fill=(236, 120, 92))
        d.ellipse(q(38, 19, 132, 41), fill=(74, 40, 30))
        d.ellipse(q(52, 24, 96, 33), fill=(134, 84, 58))
        return np.array(im.resize((w, h), Image.LANCZOS)).astype(np.float32)

    def carriage(self):
        """The inside of the carriage, painted with the light of the table lamp."""
        W, H, (x0, y0, x1, y1), s = self.W, self.H, self.win, 2
        im = Image.new("RGB", (W * s, H * s), (30, 50, 56))
        d = ImageDraw.Draw(im)
        q = lambda *v: [a * s for a in v]
        for x in range(0, W, 64):                                              # wall panelling
            d.rectangle(q(x, 0, x + 2, H), fill=(22, 38, 44))
            d.rectangle(q(x + 3, 0, x + 4, H), fill=(42, 66, 70))
        for grow, c in ((44, (74, 40, 28)), (38, (126, 74, 44)), (26, (92, 52, 34)), (13, (206, 156, 86)), (7, (140, 98, 52)), (3, (30, 24, 28))):
            d.rounded_rectangle(q(x0 - grow, y0 - grow, x1 + grow, y1 + grow), (58 + grow) * s, fill=c)
        for side in (-1, 1):                                                   # curtains tied at the edges
            edge = x0 if side < 0 else x1
            wide = 46 if self.tall else 118
            for k in range(7):
                a = edge + side * (wide * .55) - side * k * wide / 6 * 1.0
                tone = .72 + .28 * math.cos(k * 1.9)
                c = tuple(int(v * tone) for v in (150, 48, 50))
                pts = []
                for u in np.linspace(0, 1, 40):
                    tie = math.exp(-((u - .66) / .16) ** 2)
                    centre = edge + side * wide * .55
                    pts.append((a + (centre - a) * .72 * tie, y0 - 50 + (y1 + 20 - y0 + 50) * u))
                b = [(x + side * -1 * wide / 6 * 1.15, y) for x, y in pts]
                d.polygon([(x * s, y * s) for x, y in pts + b[::-1]], fill=c)
            tie_y = y0 - 50 + (y1 - y0 + 70) * .66
            cx = edge + side * wide * .4
            d.rounded_rectangle(q(cx - wide * .34, tie_y - 11, cx + wide * .34, tie_y + 11), 9 * s, fill=(214, 168, 92))
        d.rectangle(q(0, y0 - 50, W, y0 - 38), fill=(196, 148, 82))              # curtain rail
        ty = y1 + 62                                                           # table
        rng = np.random.default_rng(3)
        d.rectangle(q(0, ty, W, H), fill=(118, 68, 42))
        for _ in range(260):
            yy = rng.uniform(ty, H)
            xx = rng.uniform(-300, W)
            d.line(q(xx, yy, xx + rng.uniform(200, 900), yy + rng.uniform(-3, 3)), fill=(104, 58, 36) if rng.random() < .5 else (132, 80, 50), width=int(rng.integers(1, 4)))
        d.rectangle(q(0, ty, W, ty + 7), fill=(196, 134, 84))
        d.rectangle(q(0, ty - 12, W, ty), fill=(46, 26, 24))
        lx, by = x0 + (112 if self.tall else 150), ty + 44                      # lamp
        d.ellipse(q(lx - 74, by - 12, lx + 74, by + 20), fill=(66, 36, 26))
        d.ellipse(q(lx - 54, by - 16, lx + 54, by + 8), fill=(176, 126, 62))
        d.ellipse(q(lx - 54, by - 21, lx + 54, by + 2), fill=(222, 174, 98))
        d.rectangle(q(lx - 6, y1 - 60, lx + 6, by - 8), fill=(204, 154, 82))
        d.rectangle(q(lx - 6, y1 - 60, lx - 2, by - 8), fill=(246, 208, 138))
        d.polygon([(a * s, b * s) for a, b in ((lx - 78, y1 - 52), (lx + 78, y1 - 52), (lx + 46, y1 - 144), (lx - 46, y1 - 144))], fill=(255, 226, 164))
        d.polygon([(a * s, b * s) for a, b in ((lx - 78, y1 - 52), (lx - 40, y1 - 52), (lx - 22, y1 - 144), (lx - 46, y1 - 144))], fill=(255, 206, 132))
        d.rectangle(q(lx - 80, y1 - 57, lx + 80, y1 - 49), fill=(206, 122, 74))
        bx = x0 + (330 if self.tall else 520)                                   # an open book, and a ticket
        page = [(bx, ty + 40), (bx + 128, ty + 26), (bx + 262, ty + 40), (bx + 286, ty + 92), (bx + 134, ty + 78), (bx - 26, ty + 92)]
        d.polygon([(a * s, (b + 9) * s) for a, b in page], fill=(52, 84, 104))
        d.polygon([(a * s, b * s) for a, b in page], fill=(246, 234, 208))
        d.line(q(bx + 129, ty + 27, bx + 134, ty + 78), fill=(196, 172, 138), width=4)
        for k in range(5):
            for a, b in ((bx + 4 - k * 5, bx + 116), (bx + 144, bx + 252 + k * 5)):
                yk = ty + 42 + k * 9
                d.line(q(a, yk + (4 if a < bx + 100 else -3), b, yk + (-3 if a < bx + 100 else 4)), fill=(176, 158, 136), width=3)
        tk = bx + (330 if not self.tall else 80)
        dyk = 34 if not self.tall else 130
        d.polygon([(a * s, b * s) for a, b in ((tk, ty + dyk + 22), (tk + 118, ty + dyk), (tk + 130, ty + dyk + 36), (tk + 10, ty + dyk + 60))], fill=(236, 188, 98))
        d.line(q(tk + 86, ty + dyk + 8, tk + 97, ty + dyk + 41), fill=(150, 100, 50), width=4)
        hole = Image.new("L", (W * s, H * s), 0)
        ImageDraw.Draw(hole).rounded_rectangle(q(x0, y0, x1, y1), 58 * s, fill=255)
        # curtains and lamp stand in front of the glass: cut them out of the hole by their colour
        small = np.array(im.resize((W, H), Image.LANCZOS)).astype(np.float32)
        hole = np.array(hole.resize((W, H), Image.LANCZOS)).astype(np.float32) / 255
        glass = np.array([30, 24, 28], np.float32)                              # the colour laid under the glass
        solid = np.clip(np.abs(small - glass).sum(2) / 70, 0, 1)
        hole = hole * (1 - solid)
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot(xx - (x0 + 130), (yy - (y1 - 60)) * 1.1)
        lamp = np.exp(-r / (560 if self.tall else 760))
        light = (.20 + 1.0 * lamp)[..., None] * np.array([1.0, .86, .70], np.float32) + np.array([.05, .08, .13], np.float32)
        light = np.minimum(light, 1.15)
        inside = small * light
        near = np.hypot((xx - lx) / 90, (yy - (y1 - 98)) / 62) < 1.2             # the shade glows by itself
        inside[near] = np.maximum(inside[near], small[near] * np.array([1, .95, .86], np.float32))
        # frost creeping in from the corners of the glass
        ex = np.minimum(xx - x0, x1 - xx)
        ey = np.minimum((yy - y0) * 1.5, (y1 - yy) * .8)
        corner = np.clip(ex, 0, None) * np.clip(ey, 0, None) / 210 + .12 * np.minimum(np.clip(ex, 0, None), np.clip(ey, 0, None))
        fern = np.abs(cv2.resize(mv.tile_noise(512, 512, 1.0, 51, 1.15), (W, H)))
        frost = np.clip(1.1 - corner / 60 - fern * .34, 0, 1) * hole
        return inside, hole[..., None], frost[..., None].astype(np.float32)

    # ---------------------------------------------------------------- the journey

    def tone(self, name, q):
        n = mv.PARTS.index(name)
        keys = [np.array(mv.SKIES[k][n], np.float32) for k in self.look["times"]]
        return keys[0] + (keys[1] - keys[0]) * q if q <= 1 else keys[2]

    def travel(self, t):
        """Distance covered, slowing to a stop at the station."""
        d = min(t, self.t_slow)
        if t > self.t_slow:
            span = self.t_stop - self.t_slow
            u = min(1, (t - self.t_slow) / span)
            d += span * (u - u ** 2 + u ** 3 / 3)                 # speed falls as (1-u)^2
        speed = 1 if t < self.t_slow else max(0, 1 - (t - self.t_slow) / (self.t_stop - self.t_slow)) ** 2
        return d * mv.FPS * RATE, speed

    def strip(self, tex, shift):
        """A slice of a repeating strip, moved smoothly by fractions of a pixel."""
        n = tex.shape[1]
        a = int(math.floor(shift))
        f = shift - a
        idx = (a + np.arange(self.W + 1)) % n
        s = tex[:, idx]
        return s[:, :-1] * (1 - f) + s[:, 1:] * f

    def lay(self, img, tex, base, dark, light):
        h = tex.shape[0]
        top = max(0, base - h)
        tex = tex[h - (base - top):]
        roi = img[top:base]
        a = tex[..., :1]
        roi += (dark + (light - dark) * tex[..., 1:] - roi) * a

    def aurora(self, t, beats, bars, kick, power):
        q = 4
        w, h = self.W // q, self.HY // q
        x = np.arange(w, dtype=np.float32) * q
        y = np.arange(h, dtype=np.float32)[:, None] * q
        out = np.zeros((h, w, 3), np.float32)
        low_c, mid_c, top_c = (np.array(c, np.float32) for c in ((84, 255, 168), (54, 206, 206), (178, 84, 232)))
        scale = self.HY / 583
        for k, (base, reach, gain, drift) in enumerate(((410, 300, 1.0, 9), (300, 230, .62, -6), (470, 170, .45, 15))):
            fold = (62 * math.sin(k * 2 + t * .11) + 58 * np.sin(x / 330 + t * .23 + k * 2.1) + 26 * np.sin(x / 121 - t * .37 + k)) * scale
            bottom = base * scale + fold
            pick = np.abs(((x + drift * t * 3 + k * 500) / 24) % (2 * mv.BANDS) - mv.BANDS)            # each ray listens to one band
            level = np.interp(pick, np.arange(mv.BANDS), bars)
            ray = .55 + .30 * np.interp((x * .55 + t * drift * 2.2 + k * 333) % 2048, np.arange(2048), self.rays[0]) \
                + .22 * np.interp((x * .3 - t * drift + k * 700) % 2048, np.arange(2048), self.rays[1])
            env = np.clip(ray, .05, 1.7) * (.42 + .95 * level) * gain
            long = reach * scale * (.55 + .75 * level)
            up = (bottom - y) / long
            body = np.where(up > 0, np.exp(-np.maximum(up, 0) * 2.1), np.exp(np.minimum(up, 0) * 13)) * env
            c = np.clip(up, 0, 1)[..., None]
            colour = np.where(c < .4, low_c + (mid_c - low_c) * c / .4, mid_c + (top_c - mid_c) * (c - .4) / .6)
            out += body[..., None] * colour
        out *= power * (.80 + .25 * kick)
        return cv2.resize(cv2.GaussianBlur(out, (0, 0), 1.2), (self.W, self.HY), interpolation=cv2.INTER_LINEAR)

    def outside(self, t, beats, bars, kick):
        """Snowfall before the tunnel, northern lights over the water after it."""
        W, HY = self.W, self.HY
        after = t >= self.t_out - .4
        q = 2 if after else min(1, t / self.t_in)
        since = t - self.t_out
        dist, speed = self.travel(t)
        img = np.zeros((self.H, W, 3), np.float32)
        top, mid, low = self.tone("top", q), self.tone("mid", q), self.tone("low", q)
        light, shade, cloud = self.tone("light", q), self.tone("shade", q), self.tone("cloud", q)
        y = np.linspace(0, 1, HY, dtype=np.float32)
        img[:HY] = np.stack([np.interp(y, [0, .6, 1], [a, b, c]) for a, b, c in zip(top, mid, low)], 1)[:, None]
        if after:
            for sx, sy, b, ph in self.stars:
                v = b * (.72 + .28 * math.sin(t * 2.3 + ph)) * (1 - .8 * sy / HY)
                img[sy:sy + 2, sx:sx + 2] += v * 210
                if b > .72:
                    img[sy, max(0, sx - 3):sx + 5] += v * 60
                    img[max(0, sy - 3):sy + 5, sx] += v * 60
            img[:HY] += self.aurora(t, beats, bars, kick, .34 + .52 * float(smooth(0, 2.6, since)))
        else:                                                     # low cloud rolling by
            u = ((self.x[::4] * .55 + t * 9) % 1024)[None].astype(np.float32)
            v = np.linspace(20, 210, HY // 4, dtype=np.float32)[:, None]
            n = cv2.remap(self.clouds, np.repeat(u, HY // 4, 0), np.repeat(v, W // 4, 1), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
            a = cv2.resize(np.clip(n * .30 + .30, 0, .72), (W, HY))[..., None]
            img[:HY] += (cloud - img[:HY]) * a
        snow = light * 1.0
        far_dark = shade * .45 + low * .55
        far_light = snow * .72 + low * .28
        if after:                                                 # the aurora tints the snow
            tint = np.array([40, 128, 96], np.float32) * (.35 + .5 * float(bars[4:26].mean()) + .2 * kick)
            far_light = far_light + tint * .55
            snow = snow + tint * .45
        self.lay(img, self.strip(self.far, dist * .035 + (900 if after else 0)), HY + 2, far_dark, far_light)
        if not after:                                             # falling snow hides the distance
            haze = np.exp(-((np.arange(HY) - HY) / 150.) ** 2)[:, None, None] * (.45 + .30 * q)
            img[:HY] += (low * .8 + cloud * .2 - img[:HY]) * haze
        self.lay(img, self.strip(self.trees[0], dist * .10), HY + 5, shade * .62 + low * .38, snow * .6 + low * .4)
        self.village(img, dist, after, bars, shade, snow, low)

        # --- the ground: snow, or still black water with the sky in it
        dy = self.dy
        gh = len(dy)
        u = ((self.x[None] - W / 2) / dy[:, None] * 60 + dist) % 512
        v = np.repeat((5200 / (dy[:, None] + 8)) % 512, W, 1)
        n = cv2.remap(self.noise, u.astype(np.float32), v.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        flat = (dy / (dy + 70))[:, None]
        far_a = np.exp(-dy / 80)[:, None, None]
        base = snow * .86 + shade * .14
        field = base * (1 - far_a * .55) + low * far_a * .55 + (n * flat * 15)[..., None] * (light / 255 + .12)
        if after:
            rip = cv2.remap(self.ripple, ((self.x[None] * .5 / (1 + dy[:, None] * .006) + dist * dy[:, None] / 60 * .3 + t * 6) % 512).astype(np.float32),
                            np.repeat(((dy ** .7 * 9 + t * 5) % 512)[:, None], W, 1).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
            rows = np.clip(HY - 1 - dy * 1.55, 0, HY - 1)[:, None] + rip * (1 + dy[:, None] * .055)
            cols = self.x[None] + rip * (1 + dy[:, None] * .035)
            water = cv2.remap(img[:HY], np.clip(cols, 0, W - 1).astype(np.float32), np.clip(rows, 0, HY - 1).astype(np.float32), cv2.INTER_LINEAR)
            water = water * .74 + np.array([3, 12, 26], np.float32) + np.clip(rip - 1.1, 0, 2)[..., None] * 14
            sh = dist * 118 / 60
            edge = 118 + 17 * np.interp((self.x * .8 + sh * .8) % 4096, np.arange(4096), self.bank)
            m = np.clip((dy[:, None] - edge[None]) * .8 + .5, 0, 1)[..., None]
            lip = np.exp(-np.clip(dy[:, None] - edge[None], 0, None) / 14)[..., None] * m
            field = water + (field + lip * (snow * .35) - water) * m
        img[HY:] = field
        # --- nearer trees, a little darker as they are out of the light
        if not after:
            self.lay(img, self.strip(self.trees[1], dist * 58 / 60), HY + 58, shade * .82 + low * .18, snow * .82 + low * .10)
        near = self.trees[2]
        self.lay(img, self.strip(near, dist * 205 / 60 + 900), HY + 205, shade * .85, snow * .80)
        if t > self.t_slow - 1:
            self.arrive(img, dist, speed, light)
        self.poles(img, t, dist, speed, shade)
        self.snowfall(img, t, dist, speed, (1.0 if not after else .10) * (.45 + .55 * min(1, t / 40)), light)
        if after and since < 2.2:                                 # eyes getting used to the light again
            flash = math.exp(-max(0, since) * 2.6)
            img += (np.array([226, 255, 244], np.float32) - img) * .42 * flash
        return img

    def village(self, img, dist, after, bars, shade, snow, low):
        """Small houses among the far trees; their windows brighten with the music."""
        for x0, size, band, k in self.houses:
            x = (x0 - dist * .10) % LONG
            if x > self.W + 80:
                x -= LONG
            if x < -80:
                continue
            by = self.HY + 5
            w = size * 1.25 * k
            hgt = size * .62
            wall = shade * .75 + np.array([92, 44, 40], np.float32) * .35
            P = lambda *p: [(np.array(p) * 16).astype(np.int32)]
            cv2.fillPoly(img, P([x - w / 2, by - hgt], [x + w / 2, by - hgt], [x + w / 2, by], [x - w / 2, by]), wall.tolist(), cv2.LINE_AA, 4)
            cv2.fillPoly(img, P([x - w * .62, by - hgt + 2], [x - w * .3, by - hgt * 1.75], [x + w * .3, by - hgt * 1.75], [x + w * .62, by - hgt + 2]), (snow * .85 + low * .15).tolist(), cv2.LINE_AA, 4)
            level = .45 + .75 * float(bars[band])
            c = np.minimum(np.array([255, 196, 104], np.float32) * level, 255)
            for u in (-.26, .22):
                cx, cy = x + u * w, by - hgt * .52
                cv2.fillPoly(img, P([cx - 3.4, cy - 4], [cx + 3.4, cy - 4], [cx + 3.4, cy + 4], [cx - 3.4, cy + 4]), c.tolist(), cv2.LINE_AA, 4)
            g = 30
            a0, a1, b0, b1 = int(by - hgt * .5) - g, int(by - hgt * .5) + g, max(0, int(x) - g), min(self.W, int(x) + g)
            if b1 > b0:
                yy, xx = np.ogrid[a0:a1, b0:b1]
                d = np.hypot(xx - x, yy - (by - hgt * .5)) / g
                img[a0:a1, b0:b1] += (np.clip(1 - d, 0, 1) ** 2 * .42 * level)[..., None] * np.array([255, 170, 80], np.float32)

    def poles(self, img, t, dist, speed, shade):
        """Line-side poles, passing the middle of the window on the first beat of every bar."""
        bar = 240 / self.i["bpm"]
        gap = bar * mv.FPS * RATE
        k = 9.5                                                   # how much nearer than the ground texture
        blur = max(5, RATE * k * speed * .8)
        c = shade * .55
        first = math.floor((dist - self.W / k) / gap)
        for n in range(first, first + 12):
            x = self.W / 2 + (n * gap - dist) * k
            if not -200 < x < self.W + 200:
                continue
            for wide, y0, y1 in ((16, 0, self.H), (150, self.win[1] + 74, self.win[1] + 90)):
                a = np.clip((wide / 2 + blur / 2 - np.abs(self.x - x)) / blur, 0, 1) * min(1, wide / blur) * .9
                on = np.flatnonzero(a)
                if len(on):
                    s = slice(on[0], on[-1] + 1)
                    img[y0:y1, s] += (c - img[y0:y1, s]) * a[None, s, None]
        # wires dip between the poles
        u = ((self.x - self.W / 2) / k + dist) / gap % 1
        for y0, sag in ((82, 46), (112, 54)):
            y = self.win[1] + y0 + sag * 4 * u * (1 - u)
            pts = np.stack([self.x, y], 1)[::8]
            over = img[self.win[1]:self.win[1] + 200].copy()
            cv2.polylines(over, [((pts - [0, self.win[1]]) * 16).astype(np.int32)], False, c.tolist(), 2, cv2.LINE_AA, 4)
            img[self.win[1]:self.win[1] + 200] = img[self.win[1]:self.win[1] + 200] * .35 + over * .65

    def snowfall(self, img, t, dist, speed, amount, light):
        layer = np.zeros((self.H // 2, self.W // 2), np.uint8)
        n = int(len(self.flakes) * min(1, amount))
        x0, y0, x1, y1 = self.win
        for a, b, near, ph in self.flakes[:n]:
            fall = 60 + 190 * near
            sx = (a * (self.W + 400) - dist * (2.2 + 11 * near)) % (self.W + 400) - 200
            sy = (b * self.H + t * fall + 14 * math.sin(t * 1.7 + ph)) % self.H
            trail = RATE * (2.2 + 11 * near) * speed * .55
            if x0 - 90 < sx < x1 + 90 and y0 < sy < y1:
                r = 1 + (near > .45) + (near > .85)
                cv2.line(layer, (int(sx * 8), int(sy * 8)), (int((sx + trail) * 8), int((sy - fall / mv.FPS * .55) * 8)), int(105 + 120 * near * (1 - .35 * speed)), r, cv2.LINE_AA, 4)
        s = cv2.resize(layer, (self.W, self.H), interpolation=cv2.INTER_LINEAR).astype(np.float32)[..., None] / 255
        img += (np.minimum(light * 1.15 + 22, 255) - img) * s * .85

    def arrive(self, img, dist, speed, light):
        stop, _ = self.travel(1e9)
        k = 190 / 60
        art = self.station
        h, w = art.shape[:2]
        x = self.W / 2 - 1230 + (stop - dist) * k
        y = self.HY + 172 - 400
        a, b = max(0, int(x)), min(self.W, int(x) + w)
        if b <= a:
            return
        m = np.array([[1, 0, x - a], [0, 1, 0]], np.float32)
        pre = art.copy()
        pre[..., :3] *= pre[..., 3:] / 255
        cut = cv2.warpAffine(pre, m, (b - a, h), flags=cv2.INTER_LINEAR)
        q = int(RATE * k * speed * .7)
        if q > 1:
            cut = cv2.blur(cut, (q, 1))
        end = min(self.H, y + h)
        cut = cut[:end - y]
        roi = img[y:end, a:b]
        warm = np.zeros((end - y, b - a, 1), np.float32)
        yy, xx = np.ogrid[0:end - y, 0:b - a]
        for lx, ly, r, g in ((330, 138, 136, .9), (1560, 138, 136, .9), (2060, 138, 136, .9), (1455, 310, 200, 1.0), (840, 268, 170, .8), (1170, 268, 170, .8), (998, 278, 130, .6)):
            d = np.hypot(xx - (x - a + lx), (yy - ly)) / r
            warm[..., 0] += np.clip(1 - d, 0, 1) ** 2 * g
        lit = light / 255 * .75 + .14 + warm * np.array([.95, .72, .46], np.float32)
        glass = np.clip((cut[..., :1] - 235) / 20, 0, 1) * np.clip((cut[..., 1:2] - cut[..., 2:3] - 30) / 30, 0, 1)
        lit = lit + (1 - lit) * glass
        al = cut[..., 3:] / 255
        roi[:] = roi * (1 - al) + np.minimum(cut[..., :3] * lit, 255 * al) + warm * np.array([92, 58, 26], np.float32) * .55
        if end < self.H:                                          # the platform carries on below the picture
            img[end:, a:b] = np.array([30, 34, 48], np.float32)

    def tunnel(self, t, beats, bars, kick):
        """Rough rock, lamps going by on the beat, and your own reflection."""
        W, H, HY = self.W, self.H, self.HY
        go = int(t * mv.FPS * 71) % 2048
        wall = self.wall[:, go:go + W]
        build = t >= self.t_build
        close = float(np.clip((t - self.t_build) / (self.t_out - self.t_build), 0, 1)) if build else 0
        lit = np.full(W, .10 + .10 * close, np.float32)
        every = 2 if not build else 1 if close < .5 else .5
        for n in range(-1, 3):
            x = W * (.5 + 1.15 * (n - (beats / every) % 1) * (1 if every == 2 else .8))
            lit += np.exp(-((self.x - x) / 250) ** 2) * (.85 + .4 * kick)
        shape = np.exp(-((np.arange(H) - (HY - 250)) / 330.) ** 2)[:, None] * .85 + .15
        img = (30 + wall * 9)[..., None] * np.array([1.0, .84, .72], np.float32)
        img = img * (.35 + 2.7 * (lit[None] * shape))[..., None]
        img += ((lit[None] ** 3 * .7) * np.exp(-((np.arange(H) - (HY - 330)) / 11.) ** 2)[:, None])[..., None] * np.array([255, 196, 120], np.float32)
        img = img.astype(np.float32)
        for k, y0 in enumerate((HY + 146, HY + 182, HY + 218)):       # cables on the wall, plucked by the music
            wave = np.interp((self.x * .05 + 9 * k) % mv.BANDS, np.arange(mv.BANDS), bars) * np.sin(self.x * .021 + t * 23 + k)
            y = y0 + 13 * np.sin(self.x / 260 + beats * math.pi + k) + 24 * wave
            cv2.polylines(img, [(np.stack([self.x, y], 1)[::6] * 16).astype(np.int32)], False, (96, 74, 62), 3, cv2.LINE_AA, 4)
        # the carriage looks back at us from the dark glass
        ph, pw = self.person.shape[:2]
        big = 1.12 if not self.tall else 1.2
        nod = 5 * abs(math.sin(beats * math.pi / 2))
        cx, by = W * (.60 if not self.tall else .53), self.win[3] + 60
        m = np.array([[big, 0, cx - pw * big / 2], [0, big, by - ph * big + nod]], np.float32)
        face = cv2.warpAffine(self.person, m, (W, H))
        a = face[..., 3:] / 255 * (.50 - .30 * np.clip(lit, 0, 1)[None, :, None]) * float(smooth(self.t_in + .3, self.t_in + 1.8, t))
        img += (face[..., :3] * np.array([.86, .68, .52], np.float32) - img) * a
        if close > .55:                                           # daylight... or something like it, ahead
            g = (close - .55) / .45
            img += (g ** 2 * np.exp(-(W - self.x) / (160 + 1000 * g)))[None, :, None] * np.array([130, 255, 208], np.float32) * .9
        return img

    def draw(self, f):
        t = f / mv.FPS
        n = self.i["frames"]
        beats = t * self.i["bpm"] / 60 + self.i["phase"]
        bars, kick = self.i["bars"][f], float(self.i["kick"][f])
        W, H = self.W, self.H
        sweep = .30                                               # seconds for the tunnel mouth to cross the glass
        a_in, a_out = (t - self.t_in) / sweep, (t - self.t_out) / sweep
        if a_in <= 0 or a_out >= 1:
            view = self.outside(t, beats, bars, kick)
        elif 0 < a_in < 1 or 0 <= a_out:
            u = a_in if a_out < 0 else a_out
            edge = (self.win[2] + 60) + (self.win[0] - self.win[2] - 120) * u
            right = np.clip((self.x - edge) / 70 + .5, 0, 1)[None, :, None]
            out, tun = self.outside(t, beats, bars, kick), self.tunnel(t, beats, bars, kick)
            view = out + (tun - out) * (right if a_out < 0 else 1 - right)
        else:
            view = self.tunnel(t, beats, bars, kick)
        moving = self.travel(t)[1]                                # the carriage rocks, the view shifts a little
        dx, dy = 2.2 * math.sin(t * 2.1) * moving, (1.6 * math.sin(t * 5.3) + 2.4 * kick) * moving
        view = cv2.warpAffine(view, np.array([[1, 0, dx], [0, 1, dy]], np.float32), (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
        dark = float(np.clip(1 - view[self.win[1]:self.win[3]:16, self.win[0]:self.win[2]:16].mean() / 110, 0, 1))
        cold = (.42 + .30 * min(1, t / 60)) if t < self.t_out else .34
        view += (np.array([206, 224, 240], np.float32) * (.55 + .4 * (1 - dark)) - view) * self.frost * cold
        view += self.glow * (.13 + .15 * dark) * (.9 + .16 * kick)            # the lamp mirrored in the glass
        mood = .92 + .10 * kick
        outside_light = view[self.win[1]:self.win[3]:20, self.win[0]:self.win[2]:20].mean((0, 1)) / 255
        frame = self.inside * (mood + outside_light * .55)
        frame = frame + (view - frame) * self.hole
        self.steam(frame, t)
        self.put_mug(frame, t, kick, moving)
        frame = np.clip(frame + self.dither, 0, 255).astype(np.uint8)
        show = min(1, max(0, (t - 1.0) / 1.0)) * min(1, max(0, (8.0 - t) / 1.2))
        if show > 0 and not self.tall:
            mv.Scene.overlay(frame, self.card, show)
        fade = min(1, (f + 1) / mv.FPS, (n - f) / (mv.FPS * 1.5))
        return cv2.convertScaleAbs(frame, alpha=max(0, fade)) if fade < 1 else frame

    def steam(self, frame, t):
        cx, top = self.mug_at[0] - 14, self.mug_at[1] - 62
        h, w = 240, 180
        x0, y0 = int(cx - w / 2), int(top - h)
        yy = np.arange(h, dtype=np.float32)[:, None]
        rise = 1 - yy / h
        xx = np.arange(w, dtype=np.float32)[None] - w / 2
        a = 0
        for k in range(2):
            mid = (k * 26 - 13) + (6 + 34 * rise) * np.sin(rise * 5.2 - t * 1.5 + k * .7)
            a = a + np.exp(-((xx - mid) / (5 + 17 * rise)) ** 2) * np.sin(np.pi * np.clip(1 - rise, 0, 1) ** .7) * .20
        roi = frame[y0:y0 + h, x0:x0 + w]
        roi += (np.array([255, 238, 220], np.float32) - roi) * a[..., None]

    def put_mug(self, frame, t, kick, moving):
        h, w = self.mug.shape[:2]
        x = self.mug_at[0] - 100 + .8 * math.sin(t * 31) * moving
        y = self.mug_at[1] - 70 - 3.5 * kick * moving
        a, b = int(x), int(y)
        pre = self.mug.copy()
        pre[..., :3] *= pre[..., 3:] / 255
        art = cv2.warpAffine(pre, np.array([[1, 0, x - a], [0, 1, y - b]], np.float32), (w + 2, h + 2))
        roi = frame[b:b + h + 2, a:a + w + 2]
        roi[:] = roi * (1 - art[..., 3:] / 255) + art[..., :3] * np.array([.70, .60, .52], np.float32)

    def thumbnail(self):
        fps = mv.FPS
        a, b = int((self.t_out + 5) * fps), int((self.t_slow - 2) * fps)
        f = a + int(np.argmax(self.i["kick"][a:b] * .5 + self.i["bars"][a:b].mean(1)))
        frame = self.draw(f)
        mv.Scene.overlay(frame, self.big_card, 1)
        return cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)
