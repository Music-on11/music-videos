#!/usr/bin/env python3
"""Turn a song into a beat-synced "beach drive" music video for YouTube.

Setup (once):   pip install numpy opencv-python pillow imageio-ffmpeg
One song:       python make_music_video.py song.mp3 --title "Coast Road" --artist "Your Name"
Whole folder:   python make_music_video.py my_songs/ --artist "Your Name"
Quick look:     python make_music_video.py song.mp3 --preview

Each song gets a folder in videos/ holding the 1080p video, a thumbnail and
the title, description and tags to paste into YouTube.
"""
import argparse
import json
import math
import multiprocessing as mp
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H, FPS, SR = 1920, 1080, 30, 22050
HY = 583                       # horizon row
FOCAL, CAM = 620.0, 3.2        # simple road camera
BANDS = 40
DASH = 8.0                     # road units travelled per beat
TEX_LEN = 32.0
AUDIO = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".aac", ".aiff", ".aif"}
SUN_X, SUN_R = 640, 118


def ffmpeg_path():
    found = shutil.which("ffmpeg")
    if found:
        return found
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError:
        sys.exit("ffmpeg is missing. Run: pip install imageio-ffmpeg")


# ---------------------------------------------------------------- the music

def load_audio(path):
    run = subprocess.run(
        [ffmpeg_path(), "-v", "error", "-i", str(path), "-vn", "-ac", "1",
         "-ar", str(SR), "-f", "f32le", "-"], capture_output=True)
    y = np.frombuffer(run.stdout, np.float32)
    if run.returncode or len(y) < SR:
        raise ValueError(f"could not read audio: {run.stderr.decode(errors='replace').strip()}")
    return y


def spectra(y, n, hop, count):
    """Yield magnitude spectra in chunks, so long mixes fit in memory."""
    pad = np.pad(y, (n // 2, n + hop))
    win = np.hanning(n).astype(np.float32)
    for a in range(0, count, 2048):
        at = np.arange(a, min(a + 2048, count)) * hop
        at = np.minimum(at, len(pad) - n)
        yield np.abs(np.fft.rfft(pad[at[:, None] + np.arange(n)] * win, axis=1))


def follow(x, decay):
    """Jump up with a hit, then fall away smoothly."""
    out, level = np.empty_like(x), np.zeros_like(x[0])
    for i, v in enumerate(x):
        level = np.maximum(v, level * decay)
        out[i] = level
    return out


def analyse(y):
    frames = int(len(y) / SR * FPS)
    # spectrum bars and kick, one value per video frame
    freqs = np.fft.rfftfreq(2048, 1 / SR)
    edges = np.geomspace(45, 9500, BANDS + 1)
    groups = [np.flatnonzero((freqs >= a) & (freqs < b)) for a, b in zip(edges, edges[1:])]
    groups = [g if len(g) else np.array([np.argmin(abs(freqs - a))]) for g, a in zip(groups, edges)]
    low = (freqs > 30) & (freqs < 130)
    bars, bass = [], []
    for m in spectra(y, 2048, SR // FPS, frames):
        bars.append(np.stack([m[:, g].mean(1) for g in groups], 1))
        bass.append(m[:, low].mean(1))
    bars, bass = np.concatenate(bars), np.concatenate(bass)
    bars = np.clip(bars / (np.percentile(bars, 97, axis=0) + 1e-6), 0, 1.15) ** 1.3
    rise = np.maximum(np.diff(bass, prepend=0), 0)
    kick = np.clip(rise / (np.percentile(rise, 97) + 1e-6), 0, 1)

    # tempo: which steady pulse best lines up with the note attacks
    hop = 245
    prev, onset = None, []
    for m in spectra(y, 1024, hop, len(y) // hop):
        m = np.log1p(m)
        before = np.vstack([m[:1] if prev is None else prev, m[:-1]])
        onset.append(np.maximum(m - before, 0).sum(1))
        prev = m[-1:]
    onset = np.concatenate(onset)
    onset = onset - onset.mean()
    t = np.arange(len(onset)) * hop / SR
    use = slice(0, int(240 * SR / hop))
    best = (-1, 120.0, 0j)
    for bpm in np.arange(72, 172, 0.1):
        c = np.dot(onset[use], np.exp(-2j * np.pi * bpm / 60 * t[use]))
        c2, c4 = (np.dot(onset[use], np.exp(-2j * np.pi * bpm * k / 60 * t[use])) for k in (2, 4))
        score = (abs(c) + abs(c2) + abs(c4)) * math.exp(-0.5 * (math.log2(bpm / 120) / 0.7) ** 2)
        if score > best[0]:
            best = (score, bpm, c)
    return dict(frames=frames, bars=follow(bars, 0.86).astype(np.float32),
                kick=follow(kick, 0.80).astype(np.float32), bpm=float(best[1]),
                phase=float(-np.angle(best[2]) / (2 * np.pi)))


# ------------------------------------------------------------------ colours
# The song starts in golden light and ends at dusk.

KEYS = [0.0, 0.5, 1.0]
PARTS = ("top", "mid", "low", "sea", "sun", "light", "shade", "cloud")
SKIES = {   # the same eight colours at each time of day, then how starry it is
    "dawn":      [(44, 52, 110), (150, 104, 150), (255, 184, 150), (74, 84, 132), (255, 214, 176), (170, 146, 176), (34, 30, 66), (238, 158, 160), .25],
    "sunrise":   [(82, 124, 184), (238, 176, 168), (255, 218, 160), (72, 124, 150), (255, 240, 200), (246, 208, 188), (44, 44, 74), (255, 206, 184), 0],
    "morning":   [(58, 146, 206), (150, 208, 224), (240, 236, 206), (38, 146, 166), (255, 250, 228), (255, 250, 236), (26, 74, 70), (255, 252, 246), 0],
    "midday":    [(24, 116, 204), (92, 184, 232), (204, 238, 240), (14, 148, 176), (255, 252, 232), (255, 255, 250), (20, 78, 64), (255, 255, 255), 0],
    "golden":    [(52, 128, 186), (240, 188, 146), (255, 228, 172), (42, 128, 150), (255, 246, 214), (255, 240, 218), (30, 60, 58), (255, 244, 228), 0],
    "pink":      [(108, 136, 212), (244, 168, 206), (255, 214, 208), (84, 142, 186), (255, 244, 232), (255, 222, 232), (72, 48, 98), (255, 226, 240), 0],
    "sunset":    [(72, 58, 132), (226, 98, 108), (255, 178, 98), (92, 66, 122), (255, 226, 150), (232, 160, 156), (44, 28, 62), (255, 146, 124), 0],
    "ember":     [(58, 26, 62), (190, 50, 56), (255, 132, 62), (92, 38, 66), (255, 202, 112), (214, 122, 112), (34, 14, 34), (244, 96, 76), .1],
    "dusk":      [(14, 18, 54), (92, 52, 122), (244, 116, 104), (22, 26, 70), (255, 158, 104), (106, 88, 140), (12, 12, 36), (196, 84, 124), 1],
    "bluehour":  [(12, 28, 92), (44, 82, 172), (150, 160, 220), (20, 44, 112), (238, 240, 255), (104, 122, 190), (10, 16, 48), (104, 126, 204), .7],
    "night":     [(8, 12, 38), (24, 34, 84), (66, 74, 134), (12, 22, 58), (240, 240, 250), (82, 90, 146), (6, 8, 26), (58, 66, 122), 1],
    "savanna":   [(86, 150, 196), (244, 198, 132), (255, 224, 150), (120, 130, 120), (255, 246, 208), (255, 234, 200), (58, 44, 36), (255, 240, 214), 0],
    "neon":      [(16, 12, 50), (74, 30, 110), (214, 70, 150), (30, 24, 72), (240, 236, 255), (112, 94, 160), (10, 8, 30), (110, 56, 138), .6],
    "crimson":   [(16, 6, 18), (84, 12, 30), (206, 40, 44), (40, 12, 26), (255, 226, 206), (140, 88, 100), (12, 5, 14), (112, 24, 40), .5],
    "snowfall":  [(84, 98, 140), (142, 148, 184), (226, 204, 204), (120, 132, 160), (255, 226, 206), (204, 212, 234), (40, 50, 78), (176, 180, 208), 0],
    "snowdusk":  [(26, 34, 82), (62, 66, 126), (150, 122, 164), (40, 50, 90), (255, 206, 190), (128, 142, 194), (18, 24, 52), (86, 90, 146), .3],
    "polar":     [(3, 8, 26), (6, 22, 46), (18, 58, 74), (4, 16, 32), (230, 250, 240), (86, 118, 146), (5, 11, 24), (20, 50, 70), 1],
    "deepnight": [(5, 8, 28), (16, 24, 64), (48, 52, 106), (9, 16, 46), (246, 242, 236), (70, 78, 130), (5, 6, 20), (44, 50, 100), 1],
}
CARS = {"coral": ((238, 98, 84), (186, 62, 68)), "teal": ((38, 158, 160), (20, 108, 120)), "violet": ((150, 104, 214), (100, 66, 160)),
        "mint": ((128, 208, 178), (78, 156, 138)), "yellow": ((250, 194, 62), (212, 142, 40)), "cream": ((232, 156, 82), (184, 108, 58)),
        "navy": ((62, 96, 164), (38, 62, 118)), "black": ((58, 56, 70), (34, 32, 44)), "white": ((232, 232, 238), (178, 182, 196)),
        "red": ((214, 48, 52), (150, 28, 40))}
DEFAULT_LOOK = dict(scene="drive", times=["golden", "sunset", "dusk"], sun=[215, 10], car="coral", vehicle="car",
                    roadside="palms", viz="rays")


# ------------------------------------------------------------------ artwork

def tile_noise(h, w, stretch, seed, rough=1.6):
    """Smooth noise that repeats without a seam."""
    rng = np.random.default_rng(seed)
    fy, fx = np.fft.fftfreq(h)[:, None] * h, np.fft.fftfreq(w)[None] * w
    r = np.hypot(fy, fx * stretch) + 1
    n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal((h, w))) / r ** rough * (r > 3)))
    return ((n - n.mean()) / n.std()).astype(np.float32)


LANDS = {   # sand or kerb, then what lies beyond it
    "beach": ((238, 206, 158), (112, 134, 84)), "savanna": ((206, 128, 84), (196, 160, 82)),
    "desert": ((222, 170, 124), (212, 156, 112)), "city": ((150, 148, 160), (92, 92, 106)),
}


def ground_texture(land="beach"):
    near_c, far_c = LANDS[land]
    ppu, h = 32, 2048                       # across: -16..16 units, along: 32 units
    x = (np.arange(1024) + 0.5) / ppu - 16
    rng = np.random.default_rng(4)
    grain = rng.normal(0, 1, (h, 1024)).astype(np.float32)
    dunes = tile_noise(h, 1024, 1.0, 5)
    sand = np.array(near_c, np.float32) + (dunes * 7 + grain * 5)[..., None]
    road = np.array([92, 90, 100], np.float32) + (grain * 5 + dunes * 2)[..., None]
    edge = np.clip((4.25 + dunes * (0.09 if land != 'city' else 0) - np.abs(x)[None]) * 9, 0, 1)[..., None]
    img = sand * (1 - edge) + road * edge
    for lane in (-3.75, 3.75):
        m = np.clip((0.07 - np.abs(x - lane)) * 40 + 0.5, 0, 1)[None, :, None]
        img = img * (1 - m * 0.85) + 246 * m * 0.85
    z = np.arange(h) / h * TEX_LEN % DASH
    m = (np.clip((0.09 - np.abs(x)) * 40 + 0.5, 0, 1)[None] * (z < 3.4)[:, None])[..., None]
    img = img * (1 - m) + np.array([255, 236, 190], np.float32) * m
    # scrub growing beyond the sand on the land side
    scrub = np.clip((x[None] - 8.6 + dunes * (0.9 if land != 'city' else 0)) * (1.6 if land != 'city' else 9), 0, 1)[..., None] * 0.8
    img = img * (1 - scrub) + (np.array(far_c, np.float32) + (grain * 12)[..., None]) * scrub
    img = np.clip(img, 0, 255).astype(np.uint8)
    wrapped = np.vstack([img[-256:], img, img[:256]])
    far = cv2.GaussianBlur(wrapped, (0, 0), sigmaX=5, sigmaY=50)[256:-256]
    return img, far


def draw_palm(seed):
    """A palm as two layers: coverage and how much light it catches."""
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 2
    cov = Image.new("L", (w * s, h * s), 0)
    lit = Image.new("L", (w * s, h * s), 40)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    lean = rng.uniform(-150, 150)
    crown = np.array([w / 2 + lean, 400.0])
    for i in range(130):
        u = i / 129
        cx = w / 2 + lean * u ** 1.8
        cy = h - (h - 400) * u
        half = 25 - 12 * u + 20 * max(0, 1 - u * 12) + (2.5 if i % 5 == 0 else 0)
        box = [(cx - half) * s, (cy - 7) * s, (cx + half) * s, (cy + 7) * s]
        dc.ellipse(box, fill=255)
        dl.ellipse(box, fill=26)
        dl.ellipse([box[0], box[1], box[0] + half * 0.8 * s, box[3]], fill=120)
    n = 15
    for k in range(n):
        ang = math.pi * (-0.12 + 1.24 * k / (n - 1)) + rng.normal(0, 0.06)
        length = rng.uniform(330, 420)
        d = np.array([math.cos(ang), -math.sin(ang)])
        droop = rng.uniform(190, 290)
        pts = [crown + d * length * u + np.array([0, droop * u * u]) for u in np.linspace(0, 1, 46)]
        shade = int(55 + 90 * rng.random() + (50 if d[0] < 0 else 0))
        for i in range(1, 45):
            tang = pts[i + 1] - pts[i - 1]
            tang = tang / np.hypot(*tang)
            u = i / 45
            leaf = 112 * math.sin(math.pi * min(1, u * 0.86 + 0.13)) ** 0.8
            for side in (-1, 1):
                nrm = np.array([-tang[1], tang[0]]) * side
                tip = pts[i] + (nrm * 0.75 + tang * 0.7) * leaf + np.array([0, leaf * 0.35])
                b0, b1 = pts[i] - tang * 5, pts[i] + tang * 5
                poly = [tuple(q * s) for q in (b0, b1, tip)]
                dc.polygon(poly, fill=255)
                dl.polygon(poly, fill=min(255, shade + (30 if side < 0 else 0)))
        dc.line([tuple(q * s) for q in pts], fill=255, width=7 * s)
    for dx, dy in ((-22, 14), (16, 20), (-4, 32)):
        c = (crown + (dx, dy)) * s
        dc.ellipse([c[0] - 19 * s, c[1] - 19 * s, c[0] + 19 * s, c[1] + 19 * s], fill=255)
        dl.ellipse([c[0] - 19 * s, c[1] - 19 * s, c[0] + 19 * s, c[1] + 19 * s], fill=30)
    levels, size = [], 1.0
    while size > 0.02:
        wh = (max(4, round(w * size)), max(5, round(h * size)))
        levels.append((size, np.dstack([np.array(im.resize(wh, Image.LANCZOS)) for im in (cov, lit)])))
        size *= 0.6
    return levels


def draw_car(paint, surf=True):
    """An invented open-top beach car seen from behind. Returns RGBA."""
    s, w, h = 3, 460, 400
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def rr(x0, y0, x1, y1, r, fill):
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], r * s, fill=fill)

    def poly(pts, fill):
        d.polygon([(x * s, y * s) for x, y in pts], fill=fill)

    def ell(x0, y0, x1, y1, fill):
        d.ellipse([x0 * s, y0 * s, x1 * s, y1 * s], fill=fill)

    ink, cream = (30, 24, 38), (252, 236, 210)
    coral, deep = CARS[paint]
    shine = tuple(int(c + (255 - c) * 0.16) for c in coral)
    gloss = tuple(int(c + (255 - c) * 0.42) for c in coral)
    rr(56, 306, 112, 388, 14, ink)
    rr(348, 306, 404, 388, 14, ink)
    # windscreen frame
    poly([(98, 214), (128, 116), (332, 116), (362, 214)], (232, 226, 222))
    poly([(110, 214), (136, 125), (324, 125), (350, 214)], (150, 170, 190))
    poly([(150, 214), (196, 125), (232, 125), (186, 214)], (186, 200, 212))
    # surfboard resting across the back seat
    board = Image.new("RGBA", im.size, (0, 0, 0, 0))
    b = ImageDraw.Draw(board)
    b.ellipse([286 * s, 6 * s, 336 * s, 300 * s], fill=(250, 240, 214))
    b.ellipse([293 * s, 16 * s, 329 * s, 290 * s], fill=(64, 178, 180))
    b.rectangle([308 * s, 12 * s, 314 * s, 296 * s], fill=(250, 240, 214))
    if surf:
        im.alpha_composite(board.rotate(-17, center=(311 * s, 230 * s), resample=Image.BICUBIC))
    # two friends
    for x, hair, shirt in ((160, (62, 40, 38), (246, 206, 96)), (262, (150, 84, 50), (90, 150, 190))):
        rr(x - 40, 190, x + 40, 250, 24, shirt)
        rr(x - 11, 172, x + 11, 204, 8, (206, 146, 112))
        ell(x - 28, 128, x + 28, 190, hair)
    rr(110, 204, 212, 260, 16, cream)
    rr(212, 204, 314, 260, 16, cream)
    # body
    rr(40, 226, 420, 344, 40, deep)
    rr(40, 220, 420, 318, 42, coral)
    rr(84, 230, 376, 288, 26, shine)
    rr(96, 238, 364, 250, 6, gloss)
    for x in (58, 352):
        ell(x, 256, x + 50, 304, (120, 26, 40))
        ell(x + 6, 262, x + 44, 298, (236, 44, 52))
        ell(x + 15, 269, x + 29, 282, (255, 140, 124))
    rr(180, 294, 280, 326, 6, cream)
    rr(190, 303, 270, 317, 4, (70, 120, 140))
    rr(34, 326, 426, 350, 11, (226, 222, 224))
    rr(40, 330, 420, 336, 3, (255, 252, 246))
    rr(110, 350, 350, 364, 6, ink)
    return np.array(im.resize((w, h), Image.LANCZOS))


def draw_van(paint):
    """An invented two-tone camper seen from behind, boards on the roof."""
    s, w, h = 3, 460, 470
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def rr(x0, y0, x1, y1, r, fill):
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], r * s, fill=fill)

    ink, cream = (30, 24, 38), (250, 240, 220)
    body, deep = CARS[paint]
    gloss = tuple(int(c + (255 - c) * 0.35) for c in body)
    rr(70, 384, 128, 458, 14, ink)
    rr(332, 384, 390, 458, 14, ink)
    for x, c in ((120, (240, 120, 96)), (236, (250, 208, 96))):       # boards, seen end on
        rr(x, 30, x + 104, 46, 8, c)
        rr(x + 46, 20, x + 56, 34, 3, ink)
    rr(96, 46, 364, 56, 4, (90, 84, 100))
    rr(62, 54, 398, 300, 54, cream)
    rr(54, 220, 406, 412, 34, deep)
    rr(54, 214, 406, 392, 34, body)
    rr(70, 222, 390, 232, 5, gloss)
    rr(104, 88, 356, 196, 26, (70, 74, 96))
    rr(112, 96, 348, 188, 20, (142, 168, 190))
    d.polygon([(q[0] * s, q[1] * s) for q in ((150, 188), (204, 96), (250, 96), (196, 188))], fill=(180, 200, 214))
    for x in (112, 316):                                              # curtains
        rr(x, 96, x + 32, 188, 10, (244, 226, 190))
    rr(140, 250, 320, 352, 16, shade_of(body, 0.9))
    rr(208, 262, 252, 272, 5, (232, 228, 226))
    rr(182, 306, 278, 338, 6, cream)
    rr(192, 315, 268, 329, 4, (70, 120, 140))
    for x in (68, 356):
        rr(x, 262, x + 36, 326, 14, (120, 26, 40))
        rr(x + 5, 267, x + 31, 304, 11, (236, 44, 52))
        rr(x + 5, 306, x + 31, 321, 7, (250, 170, 80))
    rr(44, 392, 416, 418, 11, (226, 222, 224))
    rr(50, 396, 410, 402, 3, (255, 252, 246))
    return np.array(im.resize((w, h), Image.LANCZOS))


def shade_of(c, k):
    return tuple(int(v * k) for v in c)


def draw_boat():
    """A small sailing boat, side on."""
    s, w, h = 3, 460, 560
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def curve(points, fill):
        d.polygon([(x * s, y * s) for x, y in points], fill=fill)

    def bez(a, b, c, n=30):
        return [((1 - t) ** 2 * a[0] + 2 * t * (1 - t) * b[0] + t * t * c[0],
                 (1 - t) ** 2 * a[1] + 2 * t * (1 - t) * b[1] + t * t * c[1]) for t in np.linspace(0, 1, n)]

    curve([(226, 20), (232, 20), (234, 472), (224, 472)], (96, 66, 58))
    curve(bez((238, 34), (396, 250), (404, 432)) + bez((404, 432), (320, 446), (238, 438)), (252, 242, 222))
    curve(bez((238, 34), (330, 160), (368, 270)) + bez((368, 270), (300, 280), (238, 274)), (244, 126, 100))
    curve(bez((238, 34), (300, 110), (330, 176)) + bez((330, 176), (280, 184), (238, 180)), (252, 242, 222))
    curve(bez((220, 56), (120, 270), (62, 436)) + bez((62, 436), (150, 420), (220, 432)), (238, 224, 204))
    curve([(226, 20), (226, 34), (190, 27)], (238, 98, 84))
    curve([(238, 440), (410, 434), (410, 441), (238, 448)], (96, 66, 58))
    for x, c, sh in ((330, (62, 40, 38), (246, 206, 96)), (372, (150, 84, 50), (90, 150, 190))):
        d.rounded_rectangle([(x - 14) * s, 456 * s, (x + 14) * s, 492 * s], 10 * s, fill=sh)
        d.ellipse([(x - 11) * s, 434 * s, (x + 11) * s, 459 * s], fill=c)
    curve([(24, 470)] + bez((24, 470), (230, 492), (440, 474)) + bez((440, 474), (424, 534), (380, 546)) + bez((92, 546), (60, 526), (24, 470)), (40, 66, 104))
    curve([(24, 470)] + bez((24, 470), (230, 492), (440, 474)) + bez((437, 486), (230, 504), (36, 484)), (252, 242, 222))
    return np.array(im.resize((w, h), Image.LANCZOS))


def levels_of(cov, lit):
    w, h = cov.size
    levels, size = [], 0.5
    while size > 0.01:
        wh = (max(4, round(w * size)), max(5, round(h * size)))
        levels.append((size * 2, np.dstack([np.array(im.resize(wh, Image.LANCZOS)) for im in (cov, lit)])))
        size *= 0.6
    return levels


def draw_pine(seed):
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 40)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    dc.rectangle([528 * s, 900 * s, 572 * s, h * s], fill=255)
    dl.rectangle([528 * s, 900 * s, 545 * s, h * s], fill=130)
    tiers = 9
    for i in range(tiers)[::-1]:
        y0, half = 60 + i * 118, 70 + i * 40
        bottom = y0 + 250
        left, right = [], []
        for u in np.linspace(0, 1, 9):
            jag = 26 * (u > 0)
            left += [(550 - half * u, y0 + 230 * u), (550 - half * u + jag, y0 + 230 * u + 6)]
            right += [(550 + half * u, y0 + 230 * u), (550 + half * u - jag, y0 + 230 * u + 6)]
        base = [(550 + half * q, bottom - 40 * abs(q) + rng.uniform(-12, 12)) for q in np.linspace(1, -1, 15)]
        poly = [(x * s, y * s) for x, y in left[::1] + base[::-1] + right[::-1]]
        dc.polygon(poly, fill=255)
        dl.polygon(poly, fill=int(56 + 7 * (tiers - i)))
        dl.polygon([(x * s, y * s) for x, y in left + [(550 - half * .25, bottom - 20)]], fill=int(118 + 8 * (tiers - i)))
    return levels_of(cov, lit)


def draw_umbrella(seed):
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 0)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    dc.rectangle([540 * s, 520 * s, 560 * s, h * s], fill=255)
    dl.rectangle([540 * s, 520 * s, 560 * s, h * s], fill=235)
    box = [70 * s, 420 * s, 1030 * s, 1240 * s]
    dc.pieslice(box, 180, 360, fill=255)
    for i, hw in enumerate((480, 330, 165, 0)):
        if hw:
            dl.pieslice([(550 - hw) * s, 420 * s, (550 + hw) * s, 1240 * s], 180, 360, fill=255 if i % 2 == 0 else 30)
    for i in range(6):
        x = 70 + i * 160
        dc.pieslice([x * s, 800 * s, (x + 160) * s, 870 * s], 0, 180, fill=255)
        dl.pieslice([x * s, 800 * s, (x + 160) * s, 870 * s], 0, 180, fill=255 if i in (0, 2, 3, 5) else 30)
    dc.ellipse([535 * s, 400 * s, 565 * s, 430 * s], fill=255)
    dc.rounded_rectangle([640 * s, 1290 * s, 1010 * s, 1330 * s], 14 * s, fill=255)      # a lounger
    dc.polygon([(640 * s, 1300 * s), (560 * s, 1170 * s), (590 * s, 1160 * s), (690 * s, 1300 * s)], fill=255)
    for x in (690, 960):
        dc.rectangle([x * s, 1320 * s, (x + 16) * s, h * s], fill=255)
    dl.rounded_rectangle([640 * s, 1290 * s, 1010 * s, 1330 * s], 14 * s, fill=235)
    return levels_of(cov, lit)


def draw_lamp(seed):
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 60)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    dc.rectangle([539 * s, 170 * s, 561 * s, h * s], fill=255)
    dc.rectangle([522 * s, 1250 * s, 578 * s, h * s], fill=255)
    dc.arc([330 * s, 90 * s, 561 * s, 320 * s], 180, 360, fill=255, width=20 * s)
    dc.polygon([(q[0] * s, q[1] * s) for q in ((290, 235), (320, 195), (362, 195), (392, 235))], fill=255)
    dc.ellipse([300 * s, 215 * s, 382 * s, 262 * s], fill=255)
    dl.ellipse([300 * s, 222 * s, 382 * s, 262 * s], fill=255)
    return levels_of(cov, lit)


def draw_acacia(seed):
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 30)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)

    def limb(a, b, bend, w0, w1):
        for u in np.linspace(0, 1, 90):
            x = a[0] + (b[0] - a[0]) * u + bend * math.sin(math.pi * u)
            y = a[1] + (b[1] - a[1]) * u
            r = w0 + (w1 - w0) * u
            dc.ellipse([(x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s], fill=255)
            dl.ellipse([(x - r) * s, (y - r) * s, (x - r * .1) * s, (y + r) * s], fill=90)

    limb((560, 1400), (540, 980), 26, 30, 20)
    tops = []
    for x in (170, 340, 520, 700, 900):
        y = 640 + rng.uniform(-40, 40)
        limb((540, 990), (x, y), (x - 540) * .12, 17, 7)
        tops.append((x, y))
    for x, y in tops + [(430, 575), (640, 570)]:
        for _ in range(34):
            q, v = rng.normal(0, 95), rng.normal(0, 17)
            r = rng.uniform(26, 48)
            cx, cy = np.clip(x + q, 70, 1030), y - 34 + v
            dc.ellipse([(cx - r * 1.5) * s, (cy - r * .62) * s, (cx + r * 1.5) * s, (cy + r * .62) * s], fill=255)
            dl.ellipse([(cx - r * 1.5) * s, (cy - r * .62) * s, (cx + r * 1.5) * s, (cy + r * .62) * s], fill=int(np.clip(110 - v * 3 + rng.uniform(-14, 14), 40, 200)))
    return levels_of(cov, lit)


def draw_cactus(seed):
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 40)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)

    def tube(pts, r):
        for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
            for u in np.linspace(0, 1, 70):
                x, y = x0 + (x1 - x0) * u, y0 + (y1 - y0) * u
                dc.ellipse([(x - r) * s, (y - r) * s, (x + r) * s, (y + r) * s], fill=255)
        for off, v in ((-.62, 150), (-.2, 105), (.25, 70)):
            for (x0, y0), (x1, y1) in zip(pts, pts[1:]):
                dl.line([(x0 + off * r) * s, y0 * s, (x1 + off * r) * s, y1 * s], fill=v, width=int(r * .26 * s))

    tube([(550, 1400), (550, 330 + rng.uniform(-40, 60))], 74)
    a, b = rng.uniform(760, 900), rng.uniform(640, 860)
    tube([(550, a), (330, a), (330, a - rng.uniform(230, 330))], 50)
    tube([(550, b), (770, b), (770, b - rng.uniform(200, 300))], 48)
    return levels_of(cov, lit)


def draw_block(seed):
    """A city block; the lit windows take a colour of their own."""
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 2
    cov, lit = Image.new("L", (w * s, h * s), 0), Image.new("L", (w * s, h * s), 0)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    top = int(rng.integers(60, 420))
    dc.rectangle([330 * s, top * s, 770 * s, h * s], fill=255)
    if rng.random() < .6:
        dc.rectangle([400 * s, (top - 50) * s, 520 * s, top * s], fill=255)
    dl.rectangle([330 * s, top * s, 342 * s, h * s], fill=46)
    dl.rectangle([330 * s, top * s, 770 * s, (top + 8) * s], fill=60)
    cols, rows = int(rng.integers(5, 8)), int((1220 - top) / 62)
    cw = 400 / cols
    for i in range(rows):
        for j in range(cols):
            v = int(rng.choice([18, 18, 26, 150, 215, 245], p=[.26, .2, .14, .14, .16, .10]))
            x, y = 350 + j * cw, top + 34 + i * 62
            dl.rectangle([x * s, y * s, (x + cw * .62) * s, (y + 36) * s], fill=v)
    dl.rectangle([350 * s, 1275 * s, 750 * s, 1375 * s], fill=170)          # shopfront
    for x in (450, 550, 650):
        dl.rectangle([x * s, 1275 * s, (x + 7) * s, 1375 * s], fill=20)
    dl.rectangle([350 * s, 1246 * s, 750 * s, 1262 * s], fill=255)
    return levels_of(cov, lit)


def draw_oncoming(paint):
    """The front of a passing car, headlights on. Returns RGBA."""
    s, w, h = 2, 400, 300
    im = Image.new("RGBA", (w * s, h * s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)

    def rr(x0, y0, x1, y1, r, fill):
        d.rounded_rectangle([x0 * s, y0 * s, x1 * s, y1 * s], r * s, fill=fill)

    body, deep = CARS[paint]
    gloss = tuple(int(c + (255 - c) * 0.3) for c in body)
    rr(50, 220, 100, 292, 12, (26, 22, 34))
    rr(300, 220, 350, 292, 12, (26, 22, 34))
    d.polygon([(x * s, y * s) for x, y in ((92, 126), (124, 34), (276, 34), (308, 126))], fill=deep)
    d.polygon([(x * s, y * s) for x, y in ((106, 122), (134, 46), (266, 46), (294, 122))], fill=(120, 144, 170))
    d.polygon([(x * s, y * s) for x, y in ((150, 122), (184, 46), (212, 46), (178, 122))], fill=(168, 186, 204))
    rr(36, 112, 364, 252, 34, body)
    rr(60, 120, 340, 130, 5, gloss)
    rr(130, 176, 270, 216, 10, (44, 40, 54))
    for y in (186, 198):
        rr(138, y, 262, y + 4, 2, (170, 168, 180))
    rr(28, 232, 372, 256, 10, (222, 218, 224))
    for x in (52, 292):
        d.ellipse([x * s, 162 * s, (x + 56) * s, 218 * s], fill=(214, 210, 214))
        d.ellipse([(x + 6) * s, 168 * s, (x + 50) * s, 212 * s], fill=(255, 250, 226))
    return np.array(im.resize((w, h), Image.LANCZOS))


def draw_tuft(seed):
    rng = np.random.default_rng(seed)
    w, h, s = 1100, 1400, 1
    cov, lit = Image.new("L", (w, h), 0), Image.new("L", (w, h), 30)
    dc, dl = ImageDraw.Draw(cov), ImageDraw.Draw(lit)
    for _ in range(46):
        x = rng.normal(550, 120)
        lean, tall, bw = rng.normal((x - 550) * 1.5, 70), rng.uniform(500, 1250), rng.uniform(16, 30)
        mid = (x + lean * .35, h - tall * .6)
        poly = [(x - bw, h), (mid[0] - bw * .7, mid[1]), (x + lean, h - tall), (mid[0] + bw * .7, mid[1]), (x + bw, h)]
        dc.polygon(poly, fill=255)
        dl.polygon(poly, fill=int(rng.uniform(60, 210)))
    return levels_of(cov, lit)


def draw_skyline():
    """Tall lit buildings; the scene lifts each one with its own frequency."""
    rng = np.random.default_rng(77)
    out, x = [], 0
    while x < 2000:
        w = int(rng.integers(26, 58))
        wall = np.zeros((420, w), np.uint8)
        for y in range(8, 420, 11):
            for u in range(5, w - 6, 9):
                if rng.random() < 0.42:
                    wall[y:y + 5, u:u + 4] = rng.integers(120, 255)
        out.append((x, w, int(rng.integers(22, 92)), wall, rng.random() < 0.25))
        x += w + int(rng.integers(-4, 8))
    return out


def find_font(custom, size):
    names = [custom] if custom else [
        "Outfit-Bold.ttf", "Poppins-Bold.ttf", "Montserrat-Bold.ttf",
        "/System/Library/Fonts/Avenir Next.ttc", "/System/Library/Fonts/HelveticaNeue.ttc",
        "segoeuib.ttf", "arialbd.ttf", "DejaVuSans-Bold.ttf"]
    for n in names:
        try:
            return ImageFont.truetype(n, size)
        except OSError:
            if custom:
                sys.exit(f"Could not open the font {custom}")
    return ImageFont.load_default(size)


def title_card(title, artist, font, big=False):
    """Title and artist as an RGBA picture the size of the frame."""
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    size, limit = (190, 1680) if big else (118, 1500)
    f = find_font(font, size)
    while d.textlength(title, font=f) > limit and size > 34:
        size -= 4
        f = find_font(font, size)
    y = 190 if big else 150
    d.text((W / 2, y), title, font=f, fill=(255, 250, 238, 255), anchor="mm")
    if artist:
        d.text((W / 2, y + size * 0.62 + 34), artist, font=find_font(font, 62 if big else 42),
               fill=(255, 250, 238, 255), anchor="mm")
    shadow = Image.new("RGBA", (W, H), (30, 14, 44, 0))
    shadow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(14)).point(lambda v: min(255, int(v * 0.9))))
    shadow.alpha_composite(im)
    return np.array(shadow)


# -------------------------------------------------------------------- scene

class Scene:
    def __init__(self, info, title, artist, font, look=None):
        self.i = info
        self.look = {**DEFAULT_LOOK, **(look or {})}
        self.sun_x = W // 2 if self.look.get('land') == 'city' else SUN_X
        self.sail = self.look['scene'] == 'sail'
        self.land = self.look.get('land', 'beach')
        self.tex, self.tex_far = ground_texture(self.land)
        makers = {'palms': draw_palm, 'pines': draw_pine, 'umbrellas': draw_umbrella, 'lamps': draw_lamp,
                  'tufts': draw_tuft, 'acacias': draw_acacia, 'cacti': draw_cactus, 'blocks': draw_block}
        self.kinds = [k for k in (self.look['roadside'], self.look.get('extra'), None if self.land == 'city' else 'tufts') if k]
        self.traffic = [draw_oncoming(c) for c in ('white', 'navy', 'red', 'yellow')] if not self.sail else []
        self.palms = {k: [makers[k](q) for q in (2, 7, 11)] if k not in ('umbrellas', 'lamps') else [makers[k](2)] * 3 for k in self.kinds}
        self.skyline = draw_skyline() if self.look.get('skyline') else []
        self.car = draw_boat() if self.sail else (draw_van if self.look['vehicle'] == 'van' else lambda c: draw_car(c, self.look.get('board', True)))(self.look['car'])
        self.lights = (300, 86, 374) if self.look['vehicle'] == 'van' else (280, 83, 377)   # row, left, right
        self.card = title_card(title, artist, font)
        self.big_card = title_card(title, artist, font, big=True)
        gh = H - HY
        self.dy = (np.arange(gh, dtype=np.float32) + 0.7)
        self.z = CAM * FOCAL / self.dy
        self.unit = self.z / FOCAL                                  # road units per pixel
        x = np.arange(W, dtype=np.float32)
        self.x = x
        self.X0 = (x[None] - W / 2) * self.unit[:, None]
        self.bend = 1 - np.exp(-self.z / 55)
        self.haze = (1 - np.exp(-self.z / 110))[:, None, None]
        self.far_mix = np.clip((self.z - 14) / 26, 0, 1)[:, None, None].astype(np.float32)
        self.noise = tile_noise(512, 512, 1.0, 21, 1.2)
        self.clouds = tile_noise(256, 1024, 0.28, 34, 2.1)
        self.sea_u = (x[None] - self.sun_x) / (0.9 + self.dy[:, None] * 0.020) * 0.32
        self.sea_v = np.repeat((self.dy ** 0.62 * 11)[:, None], W, 1)
        self.sea_v = self.sea_v.astype(np.float32)
        self.column = np.exp(-((x[None] - self.sun_x) / (120 + self.dy[:, None] * 0.9)) ** 2).astype(np.float32)
        self.dither = np.random.default_rng(1).uniform(0, 1, (H, W, 1)).astype(np.float32)
        ridge = tile_noise(1, 4096, 1.0, 9, 1.5)[0]
        self.ridge = cv2.GaussianBlur(ridge[None], (0, 0), 14)[0]
        rng = np.random.default_rng(8)
        self.stars = [(int(a), int(b), c) for a, b, c in
                      zip(rng.uniform(0, W, 170), rng.uniform(0, HY - 203, 170), rng.uniform(0.3, 1, 170))]
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        r = np.hypot((xx - W / 2) / (W * 0.62), (yy - H * 0.5) / (H * 0.70))
        v = 1 - 0.30 * np.clip(r - 0.55, 0, 1) ** 1.5
        self.vignette = np.repeat((v * 255).astype(np.uint8)[..., None], 3, 2)
        g = np.hypot(*np.mgrid[-60:61, -60:61]) / 60
        self.lamp = (np.clip(1 - g, 0, 1) ** 2.2)[..., None].astype(np.float32) * np.array([255, 70, 60], np.float32)

    def tone(self, name, p):
        n = PARTS.index(name)
        return np.array([np.interp(p, KEYS, [SKIES[k][n][i] for k in self.look["times"]]) for i in range(3)], np.float32)

    def sky(self, t, p, sun_y, kick):
        q = 4
        w, h = W // q, HY // q + 1
        y = np.linspace(0, 1, h, dtype=np.float32)
        col = np.stack([np.interp(y, [0, 0.62, 1], [a, b, c]) for a, b, c in
                        zip(self.tone("top", p), self.tone("mid", p), self.tone("low", p))], 1).astype(np.float32)
        img = np.repeat(col[:, None], w, 1)
        # drifting cloud bands
        u = (np.arange(w, dtype=np.float32)[None] * 1.1 + t * 2.2) % 1024
        v = (y[:, None] * 170 + y[:, None] ** 2 * 80) * (HY / 583)
        n = cv2.remap(self.clouds, np.repeat(u, h, 0), np.repeat(v, w, 1).astype(np.float32),
                      cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        a = np.clip((n - 0.35) * 0.55, 0, 0.62) * np.clip(np.sin(np.pi * np.clip(y * 0.98 + 0.05, 0, 1)), 0, 1)[:, None]
        img += (self.tone("cloud", p) - img) * a[..., None]
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32) * q
        r = np.hypot(xx - self.sun_x, yy - sun_y)
        glow = np.exp(-r / 210) * (0.62 + 0.26 * kick)
        img += (self.tone("sun", p) - img) * np.clip(glow, 0, 1)[..., None]
        return cv2.resize(img, (W, HY), interpolation=cv2.INTER_CUBIC)

    def draw(self, f):
        i = self.i
        n, t = i["frames"], f / FPS
        p = f / max(1, n - 1)
        kick, bars = float(i["kick"][f]), i["bars"][f]
        self.level = bars
        part_name = next((n for a, n in reversed(i.get('sections', [])) if t >= a), '')
        beats = t * i["bpm"] / 60 + i["phase"]
        dist = beats * DASH
        curve = 190 * math.sin(beats * 2 * math.pi / 64)
        high, end = self.look['sun']
        sun_y = HY - (high + (end - high) * p ** 1.1)
        mirror = self.look.get('mirror')

        # --- sky, stars, sun and its spectrum rays
        frame = np.empty((H, W, 3), np.uint8)
        sky = np.clip(self.sky(t, p, sun_y, kick) + self.dither[:HY], 0, 255).astype(np.uint8)
        dark = float(np.interp(p, KEYS, [SKIES[k][8] for k in self.look['times']]))
        if dark > 0:
            for sx, sy, b in self.stars:
                tw = b * dark * (0.75 + 0.25 * math.sin(t * 2 + sx)) * (1 - sy / (HY - 183))
                if tw > 0.05:
                    c = sky[sy, sx].astype(float)
                    c = c + (255 - c) * tw
                    cv2.circle(sky, (sx * 8, sy * 8), 11, c.tolist(), -1, cv2.LINE_AA, 3)
        sunc = self.tone("sun", p)
        rad = SUN_R * (0.62 if self.look.get('moon') else 1) * (1 + 0.05 * kick)
        layer = np.zeros((HY, 760), np.uint8)
        viz = self.look['viz']
        ox = self.sun_x - 380
        if viz == 'ring':                                     # two soft lines that ripple with the music
            ang = np.linspace(0, 2 * np.pi, 361)
            level = np.concatenate([bars, bars[::-1]])
            level = np.convolve(np.tile(level, 3), np.hanning(13)[1:-1] / np.hanning(13).sum(), 'same')[BANDS * 2:BANDS * 4 + 1]
            for gap, amp, wide in ((20, 80, 5), (38, 125, 3)):
                r0 = rad + gap + amp * np.interp(ang / (2 * np.pi) * BANDS * 2, np.arange(BANDS * 2 + 1), level)
                q = np.stack([self.sun_x - ox + np.cos(ang + np.pi / 2) * r0, sun_y + np.sin(ang + np.pi / 2) * r0], 1)
                cv2.polylines(layer, [(q * 16).astype(np.int32)], True, 190, wide, cv2.LINE_AA, 4)
        for k in range(BANDS * 2 if viz == 'rays' else 0):
            v = bars[k if k < BANDS else 2 * BANDS - 1 - k]
            a = math.pi / 2 + 2 * math.pi * (k + 0.5) / (BANDS * 2)
            r0, r1 = rad + 20, rad + 24 + 105 * float(v)
            pts = [(int((self.sun_x - ox + math.cos(a) * r) * 16), int((sun_y + math.sin(a) * r) * 16)) for r in (r0, r1)]
            cv2.line(layer, pts[0], pts[1], 205, 6, cv2.LINE_AA, 4)
        cv2.circle(layer, (380 * 16, int(sun_y * 16)), int(rad * 16), 255, -1, cv2.LINE_AA, 4)
        part = sky[:, ox:ox + 760]
        a = layer[..., None].astype(np.float32) / 255
        part[:] = (part * (1 - a) + sunc * a).astype(np.uint8)

        if self.look.get("moon"):
            for dx, dy, q in ((-0.35, -0.2, 0.2), (0.25, 0.3, 0.26), (0.3, -0.38, 0.13), (-0.2, 0.42, 0.12)):
                cy = sun_y + dy * rad
                if cy + q * rad < HY:
                    cv2.circle(sky, (int((self.sun_x + dx * rad) * 16), int(cy * 16)), int(q * rad * 16), (sunc * 0.9).tolist(), -1, cv2.LINE_AA, 4)
        self.sky_life(sky, t, beats, dark, part_name, kick)
        # --- distant hills on the land side
        low, shade = self.tone("low", p), self.tone("shade", p)
        for depth, height, mix in ((0.25, 74, 0.45), (0.5, 40, 0.68)):
            shift = curve * 0.35 + 900 * depth
            xs = (self.x + shift) % 4096
            edge_x = W * 0.62 if self.sail else W * 0.50
            top = (np.clip((self.x - edge_x + depth * 260) / 620, 0, 1) ** 0.7
                   * (height + 17 * np.interp(xs, np.arange(4096), self.ridge)))
            if self.land in ('savanna', 'desert'):
                top = height * 0.8 + 21 * np.interp(xs, np.arange(4096), self.ridge)
            elif self.land == 'city':
                top = top * 0
            pts = np.stack([self.x, HY - np.maximum(top, 0)], 1)
            pts = np.vstack([pts, [[W, HY + 2], [0, HY + 2]]])
            cv2.fillPoly(sky, [(pts * 16).astype(np.int32)], (low * (1 - mix) + shade * mix).tolist(), cv2.LINE_AA, 4)
        # --- city lights: every building rises and falls with its own frequency
        for n_b, (bx, bw, base, wall, mast) in enumerate(self.skyline):
            bx = bx + (0 if self.land == 'city' else 900) + int(curve * 0.35 if not self.sail else 0)
            if bx < 0 or bx + bw > W:
                continue
            tall = min(400, int(base * (1 if self.land == 'city' else min(1, 0.35 + n_b / 9)) + 105 * float(bars[n_b * 7 % BANDS]) ** 1.0))
            face = low * 0.24 + shade * 0.76
            roi = sky[HY - tall:HY, bx:bx + bw]
            on = wall[:tall, :, None].astype(np.float32) / 255 * (0.25 + 0.75 * dark)
            roi[:] = (face * (1 - on) + np.array([255, 214, 140], np.float32) * on).astype(np.uint8)
            if mast:
                cv2.line(sky, (bx + bw // 2, HY - tall - 26), (bx + bw // 2, HY - tall), face.tolist(), 2, cv2.LINE_AA)
                cv2.circle(sky, (bx + bw // 2, HY - tall - 27), 3, (255, 90, 90), -1, cv2.LINE_AA)
        if self.land == 'beach' or self.sail:
            self.horizon_boats(sky, t, self.tone('light', p) / 255, low)
        frame[:HY] = sky

        # --- road and sand
        light = self.tone("light", p) / 255
        if not self.sail:
            X = self.X0 - (curve * self.bend * self.unit)[:, None]
            side = X if self.land == 'beach' else np.abs(X)
            field = np.maximum(side - 12, 0)                         # repeat the scrub out to the hills
            field = np.minimum(side, 12) + 3.5 - np.abs(field % 7 - 3.5)
            mx = np.clip((field + 16) * 32 - 0.5, 0, 1022).astype(np.float32)
            my = np.repeat((((self.z + dist) % TEX_LEN) * 64)[:, None], W, 1).astype(np.float32)
            # the sharp texture is only seen close up, the soft one only far away
            n0, f1 = int(np.argmax(self.far_mix[:, 0, 0] < 1)), int(np.argmax(self.far_mix[:, 0, 0] <= 0))
            ground = np.empty((H - HY, W, 3), np.float32)
            near = cv2.remap(self.tex, mx[n0:], my[n0:], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
            far = cv2.remap(self.tex_far, mx[:f1], my[:f1], cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP).astype(np.float32)
            ground[:n0] = far[:n0]
            ground[f1:] = near[f1 - n0:]
            ground[n0:f1] = near[:f1 - n0] + (far[n0:f1] - near[:f1 - n0]) * self.far_mix[n0:f1]
            ground *= light
            ground += (low * 0.92 - ground) * (self.haze * 0.8)

        # --- sea with sun glitter
        sw = W if self.sail else min(W, int(W / 2 + max(curve, 0) + 60))      # columns the water can reach
        g1 = cv2.remap(self.noise, ((self.sea_u[:, :sw] + t * 5) % 512).astype(np.float32),
                       (self.sea_v[:, :sw] + t * 15) % 512, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        g2 = cv2.remap(self.noise, ((self.sea_u[:, :sw] * 1.3 - t * 7 + 200) % 512).astype(np.float32),
                       (self.sea_v[:, :sw] * 1.2 + t * 9 + 90) % 512, cv2.INTER_LINEAR, borderMode=cv2.BORDER_WRAP)
        wave = g1 + g2
        column = self.column[:, :sw]
        deep = self.tone("sea", p)
        far_a = np.exp(-self.dy / 95)[:, None, None]
        sea = deep * (1 - far_a * 0.62) + low * far_a * 0.62
        sea = sea + wave[..., None] * 9
        glint = np.clip((wave - 0.75 + column * (1.15 + 0.35 * kick)) * 1.5, 0, 1) * (0.10 + 0.90 * column)
        sea = sea + (sunc - sea) * glint[..., None]

        # --- our headlights on the tarmac after dark
        night = float(np.clip(1.25 - light.mean() * 1.7, 0, 1)) if not self.sail else 0
        if night > 0.05:
            rows_ = slice(70, 330)
            reach = np.clip((self.z[rows_] - 5.6) / 2.5, 0, 1) * np.exp(-self.z[rows_] / 15)
            cone = np.exp(-((X[rows_] + 1.95) / (1.1 + self.z[rows_][:, None] * 0.075)) ** 2) * reach[:, None]
            ground[rows_] += (cone * night * 1.05)[..., None].astype(np.float32) * np.array([255, 232, 186], np.float32) * (0.35 + ground[rows_] / 300)

        # --- what stands on the horizon shimmers in the water
        if self.sail or self.skyline and self.land == 'beach':
            deep_px = 190
            mirror_y = np.clip(HY - 2 - (self.dy[:deep_px] * 1.5 + g1[:deep_px, 0] * 0), 0, HY - 1)
            wob = g1[:deep_px] * (1 + self.dy[:deep_px, None] * 0.09)
            glass = cv2.remap(sky, (self.x[None, :sw] + wob).astype(np.float32),
                              (mirror_y[:, None] + wob).astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
            fade_in = 0.42 * (1 - self.dy[:deep_px, None, None] / deep_px)
            sea[:deep_px] += (glass - sea[:deep_px]) * fade_in

        # --- shoreline: wet sand, water, foam rolling in every 8 beats
        if self.sail:
            ground = sea
        elif self.land != 'beach':
            full = ground
        else:
            roll = math.sin(beats * 2 * math.pi / 8)
            along = (self.z + dist)[:, None]
            shore = -11.2 + 0.55 * roll + 0.35 * np.sin(along * 0.31) + 0.18 * np.sin(along * 0.83 + 1)
            full, X = ground, X[:, :sw + 260]
            ground = full[:, :sw + 260]
            d = X - shore
            soft = 1 / np.maximum(self.unit[:, None] * 1.5, 0.05)
            wet = np.clip(1 - (d - 0.2) / 1.5, 0, 1)[..., None] * 0.40
            ground += (deep * 0.5 + low * 0.3 - ground) * wet
            water = np.clip(-d * soft + 0.5, 0, 1)[..., None]
            ground[:, :sw] += (sea - ground[:, :sw]) * water[:, :sw]
            foam = np.exp(-((d + 0.10) / 0.20) ** 2) + 0.55 * np.exp(-((d + 1.35 + 0.4 * roll) / 0.16) ** 2) * np.pad(g1 > -0.3, ((0, 0), (0, X.shape[1] - sw)))
            ground += (np.array([255, 248, 240], np.float32) * (0.35 + 0.65 * light) - ground) * np.clip(foam * 0.85, 0, 1)[..., None]
        ground = ground if self.sail else full
        frame[HY:] = np.clip(ground + self.dither[HY:], 0, 255).astype(np.uint8)

        if self.look.get("rain"):                                 # wet tarmac mirrors the lights
            wet_h = 330
            y = np.clip(HY - 1 - self.dy[:wet_h] * 0.9 + g1[:wet_h, 0] * 0, 0, HY - 1)
            wob = np.sin(self.dy[:wet_h] * 0.5 + dist * 2.2) * (1 + self.dy[:wet_h] * 0.03)
            shine = cv2.remap(sky, np.clip(self.x[None] + wob[:, None], 0, W - 1).astype(np.float32),
                              np.repeat(y[:, None], W, 1).astype(np.float32), cv2.INTER_LINEAR)
            shine = cv2.blur(shine, (3, 25))
            a = (0.55 * (1 - self.dy[:wet_h] / wet_h))[:, None, None]
            roi = frame[HY:HY + wet_h]
            roi[:] = (roi * (1 - a) + shine * a).astype(np.uint8)

        # --- palms, furthest first; the car sits among them by depth
        items = []
        rows = {"palms": ((6.6, 16, 3, 0), (-6.3, 32, 13, 1), (11.5, 16, 11, 2)),
                "pines": ((7.2, 11, 3, 0), (11.5, 9, 8, 1), (17, 8, 5, 2), (-6.6, 48, 13, 1)),
                "umbrellas": ((-7.0, 16, 5, 0), (-9.0, 16, 13, 1), (7.0, 32, 9, 2)),
                "lamps": ((5.2, 24, 5, 0), (-5.2, 24, 17, 1)),
                "acacias": ((9.5, 27, 5, 0), (-10.5, 32, 19, 1), (20, 21, 11, 2), (-22, 23, 3, 0)),
                "cacti": ((7.4, 19, 5, 0), (-7.8, 23, 13, 1), (15, 15, 9, 2), (-16, 17, 2, 0)),
                "tufts": ((5.3, 5, 1, 0), (-5.2, 6, 3, 1), (8.4, 4, 2, 2), (-8.0, 7, 5, 0) if self.land != 'beach' else (9.6, 5, 3, 1)),
                "blocks": ((11, 9, 3, 0), (-11, 9, 7, 1), (17.5, 9, 6, 2), (-17.5, 9, 1, 1))}
        for what in self.kinds if not self.sail else ():
            for side, gap, off, kind in rows[what]:
                first = math.ceil((dist + 2.2 - off) / gap)
                for k in range(first, first + int((230 if what != 'tufts' else 30) / gap)):
                    z = off + k * gap - dist
                    jitter = math.sin(k * 12.9898 + kind * 7) * (0 if what in ('lamps', 'blocks') else 0.7)
                    items.append((z, side + jitter, (k * 7 + kind) % 3, k, what))
        if self.traffic:
            first = math.ceil((dist * 1.9 + 2.2 - 60) / 74)
            for k in range(first, first + 3):
                if (k * 2654435761 >> 5) % 5 < 3:                       # not every slot, so it feels natural
                    items.append((60 + k * 74 - dist * 1.9, 0, 0, k, 'traffic'))
        items.sort(reverse=True)
        lit_c = self.tone("light", p) * np.array([0.52, 0.66, 0.46], np.float32)
        if self.sail:
            self.put_boat(frame, t, beats, kick, light)
        car_done = self.sail
        for z, xw, kind, k, what in items:
            if not car_done and z < 5.2:
                self.put_car(frame, curve, beats, kick, light, p)
                car_done = True
            if what == 'traffic':
                self.put_traffic(frame, z, k, curve, light, night)
                continue
            self.put_palm(frame, what, z, xw, kind, k, curve, beats, shade, lit_c, low)
        if not car_done:
            self.put_car(frame, curve, beats, kick, light, p)

        if mirror:
            frame = cv2.flip(frame, 1)
        if self.look.get("rain"):
            drops = np.random.default_rng(f)
            streaks = np.zeros((H, W), np.uint8)
            for x, y, q in zip(drops.uniform(-60, W, 230), drops.uniform(-90, H, 230), drops.uniform(0.4, 1, 230)):
                cv2.line(streaks, (int(x), int(y)), (int(x + 13 * q), int(y + 74 * q)), int(46 * q), 1 + (q > 0.8), cv2.LINE_AA)
            frame = cv2.add(frame, cv2.merge([streaks, streaks, streaks]))
        frame = cv2.multiply(frame, self.vignette, scale=1 / 255)

        # --- title, then fades at both ends
        show = min(1, max(0, (t - 1.0) / 1.0)) * min(1, max(0, (8.0 - t) / 1.2))
        if show > 0:
            self.overlay(frame, self.card, show)
        fade = min(1, (f + 1) / FPS, (n - f) / (FPS * 1.5))
        if fade < 1:
            frame = cv2.convertScaleAbs(frame, alpha=max(0, fade))
        return frame

    @staticmethod
    def overlay(frame, card, alpha):
        rows = slice(40, 440)
        a = card[rows, :, 3:].astype(np.float32) * (alpha / 255)
        frame[rows] = (frame[rows] * (1 - a) + card[rows, :, :3] * a).astype(np.uint8)

    def put_palm(self, frame, what, z, xw, kind, k, curve, beats, shade, lit_c, haze_c):
        tall = {'palms': (9.0, 1.4), 'pines': (9.5, 2.2), 'umbrellas': (3.6, 0.2), 'lamps': (7.0, 0),
                'tufts': (0.62, 0.22), 'acacias': (8.5, 1.2), 'cacti': (4.6, 1.2), 'blocks': (19, 5)}[what]
        scale = FOCAL / z * (tall[0] + tall[1] * math.sin(k * 3.1)) / 1400
        base_x = W / 2 + xw * FOCAL / z + curve * (1 - math.exp(-z / 55))
        base_y = HY + CAM * FOCAL / z
        if scale * 1400 < 14:
            return
        if what == 'tufts' and z > 30:
            return
        size, art = min(self.palms[what][kind], key=lambda l: abs(math.log(l[0] / min(scale * 1.15, 1))))
        s = scale / size
        ah, aw = art.shape[:2]
        sway = {'palms': 0.030, 'pines': 0.008, 'tufts': 0.05}.get(what, 0) * math.sin(beats * math.pi / 2 + k)
        flip = -1 if what == 'lamps' and xw < 0 else 1
        m = np.array([[s * flip, -sway * s, base_x - flip * s * aw / 2 + sway * s * ah], [0, s, base_y - s * ah]], np.float32)
        x0 = max(0, int(base_x - s * aw / 2 - abs(sway) * s * ah) - 2)
        x1 = min(W, int(base_x + s * aw / 2 + abs(sway) * s * ah) + 2)
        y0, y1 = max(0, int(base_y - s * ah) - 2), min(H, int(base_y) + 2)
        if x1 <= x0 or y1 <= y0:
            return
        m[0, 2] -= x0
        m[1, 2] -= y0
        out = cv2.warpAffine(art, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR).astype(np.float32) / 255
        fog = (1 - math.exp(-z / 95)) * 0.8
        near = np.clip((z - 2.2) / 1.2, 0, 1)                 # melt away as it passes the camera
        c0 = shade * (1 - fog) + haze_c * fog
        c1 = lit_c * (1 - fog) + haze_c * fog
        if what == "umbrellas":
            tint = lit_c / np.array([0.52, 0.66, 0.46], np.float32) / 255
            pair = [(238, 96, 92), (32, 150, 160), (246, 176, 60)][k % 3]
            c0 = np.array([255, 248, 232], np.float32) * tint * (1 - fog) + haze_c * fog
            c1 = np.array(pair, np.float32) * tint * (1 - fog) + haze_c * fog
            c0, c1 = (c0, c1) if k % 2 else (c0, c1)
        elif what == "blocks":
            glow = [(255, 206, 130), (255, 120, 190), (110, 210, 255), (255, 232, 190)][k * 5 % 4]
            c0 = shade * 1.25 * (1 - fog) + haze_c * fog * 0.75
            c1 = np.minimum(np.array(glow, np.float32) * (0.42 + 0.85 * float(self.level[k * 7 % BANDS])), 255) * (1 - fog * 0.5) + haze_c * fog * 0.5
        elif what == "cacti":
            c1 = lit_c * (1 - fog) + haze_c * fog
        elif what == "lamps":
            c1 = np.array([255, 226, 160], np.float32)
        a = out[..., :1] * float(near) * min(1, (225 - z) / 40)
        roi = frame[y0:y1, x0:x1]
        roi[:] = (roi * (1 - a) + (c0 + (c1 - c0) * out[..., 1:]) * a).astype(np.uint8)

        if what == "lamps" and z > 2.6:          # pool of warm light round each lamp
            gx, gy, gr = base_x - flip * scale * 209, base_y - scale * 1160, max(6, int(scale * 520))
            x0, y0 = int(gx) - gr, int(gy) - gr
            a0, a1, b0, b1 = max(0, y0), min(H, y0 + 2 * gr), max(0, x0), min(W, x0 + 2 * gr)
            if a1 > a0 and b1 > b0:
                yy, xx = np.ogrid[a0 - gy:a1 - gy, b0 - gx:b1 - gx]
                glow = np.clip(1 - np.sqrt(xx * xx + yy * yy) / gr, 0, 1) ** 2.6 * min(1, (225 - z) / 40) * 0.8
                roi = frame[a0:a1, b0:b1]
                roi[:] = np.clip(roi + glow[..., None] * np.array([255, 196, 110]), 0, 255).astype(np.uint8)

    def sky_life(self, sky, t, beats, dark, part, kick):
        """Birds by day; shooting stars by night, and fireworks when the drop lands."""
        if dark < 0.35:
            for flock in range(2):
                t0 = t * (15 + 5 * flock) + flock * 1250
                for n in range(6 - flock * 2):
                    x = (t0 + n * 38 + 17 * math.sin(n * 2.4)) % (W + 400) - 200
                    y = HY - 348 + flock * 95 + abs(n - 2) * 15 + 9 * math.sin(t * 0.7 + n)
                    flap = math.sin(t * 7.5 + n * 1.3) * 7
                    size = 13 - flock * 4
                    c = (self.tone("shade", 0.5) * 0.8 + 20).tolist()
                    pts = np.array([[x - size, y - flap], [x - size * .4, y - 3 - flap * .2], [x, y], [x + size * .4, y - 3 - flap * .2], [x + size, y - flap]])
                    cv2.polylines(sky, [(pts * 16).astype(np.int32)], False, c, 2, cv2.LINE_AA, 4)
        else:
            n = int(t // 7)
            age = t % 7
            if age < 0.8:
                rng = np.random.default_rng(n + 40)
                x, y = rng.uniform(300, W - 200), HY - 583 + rng.uniform(30, 190)
                for q in range(14):
                    u = age / 0.8 - q * 0.02
                    if 0 < u < 1:
                        a = (1 - q / 14) * math.sin(math.pi * u) * min(1, dark * 1.5)
                        p0 = (int(x - 330 * u), int(y + 130 * u))
                        base = sky[min(HY - 1, p0[1]), int(np.clip(p0[0], 0, W - 1))].astype(float)
                        cv2.line(sky, p0, (p0[0] + 7, p0[1] - 3), (base + (255 - base) * a).tolist(), 2, cv2.LINE_AA)
        if part == "drop" and dark > 0.35:
            layer = np.zeros((HY, W, 3), np.uint8)
            for n in range(int(beats // 4) - 1, int(beats // 4) + 1):
                age = (beats - n * 4) / 6.5
                if not 0 <= age < 1:
                    continue
                rng = np.random.default_rng(n + 900)
                cx, cy = rng.uniform(260, W - 260), HY - 583 + rng.uniform(110, 300)
                tint = np.array([(255, 190, 90), (255, 110, 170), (110, 210, 255), (170, 255, 190), (255, 240, 200)][n % 5], float)
                reach = rng.uniform(120, 200) * (1 - (1 - age) ** 3)
                for q in range(54):
                    a = q * 2 * math.pi / 54 + rng.uniform(-.05, .05)
                    v = rng.uniform(.55, 1)
                    x1, y1 = cx + math.cos(a) * reach * v, cy + math.sin(a) * reach * v + 70 * age * age
                    x0, y0 = cx + math.cos(a) * reach * v * .84, cy + math.sin(a) * reach * v * .84 + 62 * age * age
                    cv2.line(layer, (int(x0 * 8), int(y0 * 8)), (int(x1 * 8), int(y1 * 8)), (tint * (1 - age) ** 1.3).tolist(), 2, cv2.LINE_AA, 3)
            soft = cv2.GaussianBlur(cv2.resize(layer, (W // 4, HY // 4), interpolation=cv2.INTER_AREA), (0, 0), 3)
            cv2.add(sky, layer, dst=sky)
            cv2.add(sky, cv2.convertScaleAbs(cv2.resize(soft, (W, HY)), alpha=1.5), dst=sky)

    def horizon_boats(self, sky, t, light, low):
        """Small sails far out on the water."""
        for n, (x0, size, v) in enumerate(((120, 25, 2.2), (330, 15, -1.3), (800, 19, 1.6)) if not self.sail else ((90, 17, 1.8), (420, 25, -1.6), (760, 14, 1.2))):
            x = (x0 + v * t) % (W * 0.48)
            sail = np.array([255, 246, 230]) * light * 0.8 + low * 0.2
            hull = np.array([60, 60, 84]) * light * 0.7 + low * 0.3
            bob = math.sin(t * 0.9 + n * 2) * 0.8
            tri = np.array([[x, HY - 4 - size * 2.1 + bob], [x, HY - 5 + bob], [x + size * .95, HY - 5 + bob]])
            jib = np.array([[x - 2, HY - 4 - size * 1.8 + bob], [x - 2, HY - 5 + bob], [x - size * .6, HY - 5 + bob]])
            for shape, c in ((tri, sail), (jib, sail * 0.88)):
                cv2.fillPoly(sky, [(shape * 16).astype(np.int32)], c.tolist(), cv2.LINE_AA, 4)
            hl = np.array([[x - size * .8, HY - 4 + bob], [x + size * 1.1, HY - 4 + bob], [x + size * .8, HY], [x - size * .5, HY]])
            cv2.fillPoly(sky, [(hl * 16).astype(np.int32)], hull.tolist(), cv2.LINE_AA, 4)

    def put_traffic(self, frame, z, n, curve, light, night):
        art = self.traffic[n % 4]
        s = FOCAL / z * 3.3 / 400
        cx = W / 2 + 1.95 * FOCAL / z + curve * (1 - math.exp(-z / 55))
        by = HY + CAM * FOCAL / z
        w, h = int(400 * s), int(300 * s)
        if w < 4:
            return
        x0, y0 = int(cx - w / 2), int(by - h)
        a0, a1, b0, b1 = max(0, y0), min(H, y0 + h), max(0, x0), min(W, x0 + w)
        if a1 > a0 and b1 > b0:
            pic = cv2.resize(art, (w, h), interpolation=cv2.INTER_AREA if s < 1 else cv2.INTER_LINEAR)[a0 - y0:a1 - y0, b0 - x0:b1 - x0].astype(np.float32)
            a = pic[..., 3:] / 255 * float(np.clip((z - 2.2) / 0.8, 0, 1)) * min(1, (200 - z) / 40)
            roi = frame[a0:a1, b0:b1]
            roi[:] = (roi * (1 - a) + pic[..., :3] * (0.14 + 0.86 * light) * a).astype(np.uint8)
        for side in (-1, 1):
            gx, gy, gr = cx + side * 120 * s, by - h + 190 * s, int(max(5, (60 + 130 * night) * s + 5 * night))
            p0, q0 = int(gy) - gr, int(gx) - gr
            a0, a1, b0, b1 = max(0, p0), min(H, p0 + 2 * gr), max(0, q0), min(W, q0 + 2 * gr)
            if a1 > a0 and b1 > b0:
                yy, xx = np.ogrid[a0 - gy:a1 - gy, b0 - gx:b1 - gx]
                glow = np.clip(1 - np.sqrt(xx * xx + yy * yy) / gr, 0, 1) ** 2.4 * (0.35 + 0.65 * night) * float(np.clip((z - 2.2) / 0.8, 0, 1))
                roi = frame[a0:a1, b0:b1]
                roi[:] = np.clip(roi + glow[..., None] * np.array([255, 240, 205]), 0, 255).astype(np.uint8)

    def put_boat(self, frame, t, beats, kick, light):
        h, w = self.car.shape[:2]
        cx, by = 1160 + 26 * math.sin(t * 0.13), HY + 285 + 5 * math.sin(beats * math.pi / 4) - 5 * kick
        tilt = 2.6 * math.sin(beats * math.pi / 8 + 0.6)
        pad = 70
        x0, y0, ww, hh = int(cx - w / 2) - pad, int(by - h) - 30, w + 2 * pad, h + 60
        art = self.car.astype(np.float32)
        art[..., :3] *= art[..., 3:] / 255
        m = cv2.getRotationMatrix2D((w / 2, h - 20), tilt, 1.12)
        m[0, 2] += cx - w / 2 - x0
        m[1, 2] += by - h - y0
        art = cv2.warpAffine(art, m, (ww, hh), flags=cv2.INTER_LINEAR)
        # broken reflection below the hull
        flip = cv2.flip(art, 0)
        rh = min(H, int(by) + 200) - int(by) + 10
        ry = np.arange(rh, dtype=np.float32)
        wx = np.arange(ww, dtype=np.float32)[None] + (np.sin(ry * 0.34 + t * 5) * (2 + ry * 0.07) + np.sin(ry * 0.13 - t * 3) * 5)[:, None]
        wy = np.repeat((ry * 1.9 + 30)[:, None], ww, 1)
        ref = cv2.remap(flip, wx.astype(np.float32), wy.astype(np.float32), cv2.INTER_LINEAR)
        roi = frame[int(by) - 10:int(by) - 10 + rh, x0:x0 + ww]
        a = ref[..., 3:] / 255 * (0.62 * np.clip(1 - ry / rh, 0, 1) * (0.72 + 0.28 * np.sin(ry * 0.55 + t * 6)))[:, None, None]
        tone = ref[..., :3] * light / np.maximum(ref[..., 3:] / 255, 0.02)
        roi[:] = np.clip(roi * (1 - a) + tone * 0.8 * a, 0, 255).astype(np.uint8)
        roi = frame[y0:y0 + hh, x0:x0 + ww]
        a = art[..., 3:] / 255
        roi[:] = np.clip(roi * (1 - a) + art[..., :3] * (0.14 + 0.86 * light), 0, 255).astype(np.uint8)
        # foam along the waterline
        for k in range(26):
            fx = cx - 200 + k * 16 + 6 * math.sin(k * 2.1 + t * 2)
            cv2.ellipse(frame, (int(fx * 8), int((by + 2 + 3 * math.sin(k * 1.7 + t * 4)) * 8)), (int((9 + 5 * math.sin(k + t * 3)) * 8), 22), 0, 0, 360,
                        (np.array([255, 250, 244]) * (0.35 + 0.65 * light)).tolist(), -1, cv2.LINE_AA, 3)

    def put_car(self, frame, curve, beats, kick, light, p):
        z = 5.2
        cx = W / 2 - 1.95 * FOCAL / z + curve * (1 - math.exp(-z / 55))
        by = HY + CAM * FOCAL / z
        bounce = 5 * kick + 1.5 * math.sin(beats * math.pi)
        lean = curve / 190 * 0.022
        h, w = self.car.shape[:2]
        x0, y0 = int(cx - w / 2 - 20), int(by - h - 24)
        ww, hh = w + 40, h + 60
        roi = frame[y0:y0 + hh, x0:x0 + ww]
        sh = np.zeros(roi.shape[:2], np.uint8)
        cv2.ellipse(sh, (ww // 2, h + 14), (182, 16), 0, 0, 360, 150, -1, cv2.LINE_AA)
        sh = cv2.GaussianBlur(sh, (0, 0), 7)
        body = roi * (1 - sh[..., None].astype(np.float32) / 255)
        m = cv2.getRotationMatrix2D((w / 2, h), math.degrees(lean), 0.88)
        m[0, 2] += cx - w / 2 - x0
        m[1, 2] += by - h - y0 + 10 - bounce
        art = self.car.astype(np.float32)
        art[..., :3] *= art[..., 3:] / 255                    # clean edges when tilted
        art = cv2.warpAffine(art, m, (ww, hh), flags=cv2.INTER_LINEAR)
        a = art[..., 3:] / 255
        body = body * (1 - a) + art[..., :3] * (0.12 + 0.88 * light)
        power = 0.25 + 0.65 * (1 - float(light.mean())) + 0.75 * kick
        row, left, right = self.lights
        for lx in (left, right):
            q = m @ np.array([lx, row, 1])
            u, v = int(q[0]) - 60, int(q[1]) - 60
            a0, a1, b0, b1 = max(0, v), min(hh, v + 121), max(0, u), min(ww, u + 121)
            body[a0:a1, b0:b1] += self.lamp[a0 - v:a1 - v, b0 - u:b1 - u] * power
        roi[:] = np.clip(body, 0, 255).astype(np.uint8)

    def thumbnail(self):
        """A bright mid-song frame with a large title."""
        n = self.i["frames"]
        a, b = int(n * 0.36), max(int(n * 0.36) + 1, int(n * 0.50))
        f = a + int(np.argmax(self.i["kick"][a:b] + self.i["bars"][a:b].mean(1)))
        frame = self.draw(f)
        self.overlay(frame, self.big_card, 1)
        return cv2.resize(frame, (1280, 720), interpolation=cv2.INTER_AREA)


# ---------------------------------------------------------------- rendering

def scene_for(info, title, artist, font, look=None):
    if (look or {}).get("scene") == "train":
        from train_scene import TrainScene
        return TrainScene(info, title, artist, font, look)
    return Scene(info, title, artist, font, look)


def render_part(job):
    args, start, stop, out, quality, say = job
    cv2.setNumThreads(1)
    scene = scene_for(*args)
    tmp = out.with_name("tmp_" + out.name)
    enc = subprocess.Popen(
        [ffmpeg_path(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p",
         "-c:v", "libx264", "-preset", "faster", "-crf", str(quality), "-maxrate", "4200k", "-bufsize", "8400k", "-g", str(FPS * 2),
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(tmp)],
        stdin=subprocess.PIPE)
    for f in range(start, stop):
        enc.stdin.write(scene.draw(f).tobytes())
        if say and (f - start) % 150 == 0:
            print(f"  {100 * (f - start) // (stop - start)}%", flush=True)
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("ffmpeg could not write the video")
    tmp.replace(out)


def slug(text):
    return re.sub(r"[^\w\- ]+", "", text).strip() or "video"


def details(title, artist, bpm, entry=None):
    name = f"{artist} - {title}" if artist else title
    entry = entry or {}
    line = entry.get("description", "Windows down, sea on one side, sun going down.")
    tags = ["driving music", "instrumental", "visualizer"] if (entry.get("seed", 0) > 2000) else [
        "house music", "beach house", "summer house", "driving music", "instrumental", "visualizer"]
    tags = list(dict.fromkeys(entry.get("tags", []) + tags + ([artist] if artist else [])))
    hashes = " ".join("#" + t.replace(" ", "") for t in tags[:3])
    return dict(title=entry.get("youtube_title") or f"{name} (Official Visualizer)", tags=tags,
                description=f"{name}\n\n{line}\n\nTempo: about {bpm:.0f} BPM\n\n{hashes} #visualizer")


def make(song, title, artist, font, out_dir, workers, quality, preview, entry=None):
    print(f"\n{title}: listening to the song...", flush=True)
    info = analyse(load_audio(song))
    if entry:                                    # our own track: the tempo is known exactly
        info.update(bpm=float(entry['music']['bpm']), phase=0.0)
        at, marks = 0.0, []
        for name, bars_ in entry['music'].get('plan', []):
            marks.append((at, name))
            at += bars_ * 240 / entry['music']['bpm']
        info['sections'] = marks
    print(f"  {info['frames'] / FPS:.0f} seconds, about {info['bpm']:.0f} BPM", flush=True)
    folder = Path(out_dir) / slug(title)
    folder.mkdir(parents=True, exist_ok=True)
    args = (info, title, artist, font, (entry or {}).get('look'))
    if preview:
        scene = scene_for(*args)
        shots = [scene.draw(int(info["frames"] * q)) for q in (0.12, 0.38, 0.65, 0.9)]
        sheet = np.vstack([np.hstack(shots[:2]), np.hstack(shots[2:])])
        Image.fromarray(cv2.resize(sheet, (W, H), interpolation=cv2.INTER_AREA)).save(folder / "preview.jpg", quality=92)
        print(f"  Saved {folder / 'preview.jpg'}")
        return
    Image.fromarray(scene_for(*args).thumbnail()).save(folder / "thumbnail.jpg", quality=92)
    info_text = details(title, artist, entry["music"]["bpm"] if entry else info["bpm"], entry)
    (folder / "youtube.json").write_text(json.dumps(info_text, indent=1), encoding="utf-8")
    (folder / "youtube details.txt").write_text(
        f"TITLE\n{info_text['title']}\n\nDESCRIPTION\n{info_text['description']}\n\nTAGS\n{', '.join(info_text['tags'])}\n", encoding="utf-8")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        tmp = Path(tmp)
        cuts = np.linspace(0, info["frames"], workers + 1).astype(int)
        jobs = [(args, int(a), int(b), tmp / f"part{k}.mp4", quality, k == 0)
                for k, (a, b) in enumerate(zip(cuts, cuts[1:])) if b > a]
        with mp.get_context("spawn").Pool(len(jobs)) as pool:
            pool.map(render_part, jobs, chunksize=1)
        (tmp / "list.txt").write_text("".join(f"file '{j[3].name}'\n" for j in jobs))
        final = folder / f"{slug(title)}.mp4"
        done = tmp / "final.mp4"
        subprocess.run(
            [ffmpeg_path(), "-v", "error", "-y", "-f", "concat", "-i", str(tmp / "list.txt"),
             "-i", str(song), "-map", "0:v", "-map", "1:a:0", "-c:v", "copy", "-c:a", "aac",
             "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", str(done)], check=True)
        done.replace(final)
    print(f"  Done: {final}", flush=True)


def main():
    ap = argparse.ArgumentParser(description="Turn songs into beach drive music videos.")
    ap.add_argument("song", type=Path, help="a song, or a folder of songs")
    ap.add_argument("--title", help="song title (default: the file name)")
    ap.add_argument("--artist", default="", help="artist or channel name")
    ap.add_argument("--font", help="path to a .ttf or .otf font for the title")
    ap.add_argument("--out", default="videos", help="where to save (default: videos)")
    ap.add_argument("--preview", action="store_true", help="save four sample frames only")
    ap.add_argument("--quality", type=int, default=19, help="lower is better and bigger (default 19)")
    ap.add_argument("--workers", type=int, default=min(8, os.cpu_count() or 2))
    a = ap.parse_args()
    if a.song.is_dir():
        songs = sorted(s for s in a.song.iterdir() if s.suffix.lower() in AUDIO)
    else:
        songs = [a.song] if a.song.is_file() else []
    if not songs:
        sys.exit(f"No songs found at {a.song}")
    failed = 0
    book = Path(__file__).parent / 'catalog.json'
    catalog = json.loads(book.read_text(encoding='utf-8')) if book.is_file() else []
    for s in songs:
        title = a.title if a.title and len(songs) == 1 else re.sub(r"[_]+", " ", s.stem).strip()
        try:
            entry = next((e for e in catalog if e['title'].lower() == title.lower()), None)
            make(s, title, a.artist, a.font, a.out, max(1, a.workers), a.quality, a.preview, entry)
        except (ValueError, RuntimeError, subprocess.CalledProcessError) as e:
            failed += 1
            print(f"  Skipped {s.name}: {e}", file=sys.stderr)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
