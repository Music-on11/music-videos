#!/usr/bin/env python3
"""Write an original instrumental from a style in catalog.json.

    python make_track.py "Slow Tide" out.wav
"""
import json
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, fftconvolve, sosfilt

SR = 44100
MAJOR = [0, 2, 4, 5, 7, 9, 11]
PENTA = [0, 2, 4, 7, 9]
# How loud each part sits while it is playing.
LEVELS = dict(drum=.130, bass=.066, pad=.066, keys=.046, lead=.070, arp=.022, fx=.018)
ENERGY = {  # section: which parts play, and how bright it is
    "intro": dict(drum=.6, bass=0, keys=.0, lead=0, arp=0, bright=.15),
    "groove": dict(drum=.9, bass=.8, keys=.6, lead=0, arp=0, bright=.3),
    "verse": dict(drum=1, bass=1, keys=.9, lead=0, arp=1, bright=.5),
    "hook": dict(drum=1, bass=1, keys=1, lead=1, arp=0, bright=.75),
    "break": dict(drum=0, bass=0, keys=.7, lead=.6, arp=1, bright=.55),
    "build": dict(drum=0, bass=0, keys=.9, lead=0, arp=1, bright=.9),
    "drop": dict(drum=1, bass=1, keys=1, lead=1, arp=1, bright=1.),
    "outro": dict(drum=.8, bass=.7, keys=.5, lead=0, arp=0, bright=.25),
}


# Drum patterns on a grid of sixteenths. Styles not listed here use the originals below.
BEATS = {
    "afro": dict(kicks=(0, 4, 8, 12), snares=(), rims=(3, 6, 10, 14), hats=(2, 6, 10, 14), shaker=1.5, congas=9),
    "piano": dict(kicks=(0, 4, 8, 12), snares=(), rims=(4, 7, 12, 15), hats=(2, 6, 10, 14), shaker=1.7, congas=6),
    "garage": dict(kicks=(0, 10), snares=(4, 12), rims=(7, 15), hats=(2, 3, 6, 9, 11, 14), shaker=.8, congas=0),
    "phonk": dict(kicks=(0, 4, 8, 12), snares=(4, 12), rims=(), hats=(0, 2, 4, 6, 8, 10, 12, 13, 14), shaker=0, congas=0),
    "techno": dict(kicks=(0, 4, 8, 12), snares=(4, 12), rims=(7, 10), hats=(2, 6, 10, 14), shaker=.8, congas=0),
    "lofi": dict(kicks=(0, 7, 10), snares=(4, 12), rims=(), hats=(0, 2, 4, 6, 8, 10, 12, 14), shaker=0, congas=0),
    "organic": dict(kicks=(0, 4, 8, 12), snares=(), rims=(3, 7, 11, 14), hats=(2, 6, 10, 14), shaker=1.3, congas=7),
    "dnb": dict(kicks=(0, 10), snares=(4, 12), rims=(), hats=(0, 2, 4, 6, 8, 10, 12, 14), shaker=.9, congas=0),
    "dembow": dict(kicks=(0, 4, 8, 12), snares=(3, 6, 11, 14), rims=(), hats=(2, 6, 10, 14), shaker=.7, congas=3),
}


def hz(m):
    return 440 * 2 ** ((m - 69) / 12)


def tt(d):
    return np.arange(int(d * SR)) / SR


def filt(x, c, kind="low", order=2):
    return sosfilt(butter(order, c, kind, fs=SR, output="sos"), x, axis=0)


def edge(x, a=.004, r=.02):
    n = len(x)
    i = np.arange(n)
    return x * np.minimum(1, i / (a * SR)) * np.minimum(1, (n - i) / (r * SR))


def saw(f, d, ph=0.):
    dt = f / SR
    p = (tt(d) * f + ph) % 1
    y = 2 * p - 1
    m = p < dt
    q = p[m] / dt
    y[m] -= q + q - q * q - 1
    m = p > 1 - dt
    q = (p[m] - 1) / dt
    y[m] -= q * q + q + q + 1
    return y


def make(style, seed):
    rng = np.random.default_rng(seed)
    b = 60 / style["bpm"]
    B = 4 * b
    plan = [s for s, n in style["plan"] for _ in range(n)]
    bars = len(plan)
    N = int(bars * B * SR) + 3 * SR
    key = style["key"]                       # semitones above C
    swing = style.get("swing", .1)
    bus = {k: np.zeros((N, 2), np.float32) for k in LEVELS}
    duck = np.ones(N)

    def add(k, x, t, g, pan=0.):
        i = int(t * SR)
        n = min(len(x), N - i)
        if n <= 0:
            return
        x = x[:n]
        if x.ndim == 1:
            x = x[:, None] * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * 1.414
        bus[k][i:i + n] += (x * g).astype(np.float32)

    def step(k):                             # time of a sixteenth, with swing
        return (k + (swing if k % 2 else 0)) * b / 4

    # ---- harmony: scale degrees to seventh and ninth chords
    def note(deg):
        return MAJOR[deg % 7] + 12 * (deg // 7)

    chords, roots = [], []
    for deg in style["chords"]:
        tones = [note(deg + j) for j in (0, 2, 4, 6, 8)]
        if deg % 7 == 4:
            tones[3] = note(deg + 5)         # a sixth is sweeter than a dominant seventh
        if deg % 7 in (2, 6):
            tones[4] = note(deg + 7)         # avoid the harsh flat ninth
        v = [48 + key + t for t in tones]
        while np.mean(v) > 63:
            v = [x - 12 for x in v]
        while np.mean(v) < 55:
            v = [x + 12 for x in v]
        chords.append(sorted(v))
        r = 36 + (key + note(deg)) % 12
        roots.append(r - 12 if r > 43 else r)
    nc = len(chords)
    hold = style.get("hold", 1)              # bars per chord; fast songs change every second bar

    # ---- drums
    t = tt(.36)
    kick = np.tanh(1.5 * np.sin(2 * np.pi * (47 * t + 4.2 * (1 - np.exp(-t * 34)))) * np.exp(-t * style.get("kick", 9.5)))
    kick = edge(kick, .0008, .03)
    nz = rng.standard_normal(SR)

    def burst(d, c, kind, dec):
        return edge(filt(nz, c, kind, 4)[:int(d * SR)] * np.exp(-tt(d) * dec), .0005, .01)

    ohat, hat = burst(.2, 7500, "high", 17), burst(.06, 9000, "high", 70)
    shaker = edge(filt(nz, [5000, 11000], "band")[:int(.09 * SR)] * np.sin(np.pi * tt(.09) / .09) ** 2)
    clap = burst(.24, [1000, 6000], "band", 20)
    s = int(.012 * SR)
    clap[s:] += .6 * burst(.24, [1000, 6000], "band", 60)[:len(clap) - s]
    rim = edge(np.sin(2 * np.pi * 820 * tt(.05)) * np.exp(-tt(.05) * 90) + burst(.05, 3000, "high", 90) * .4, .0005)

    def conga(f):
        t = tt(.22)
        return edge(np.sin(2 * np.pi * (f * t + 1.2 * (1 - np.exp(-t * 40)))) * np.exp(-t * 20))

    kicks = {"four": (0, 4, 8, 12), "chill": (0, 7, 10), "tropical": (0, 4, 8, 12), "broken": (0, 6, 10)}.get(style["drums"])
    if style["drums"] == "dnb":              # a cracking snare and soft ghost notes between the beats
        t = tt(.26)
        crack = np.tanh(1.7 * (np.sin(2 * np.pi * (192 * t + 1.1 * (1 - np.exp(-t * 60)))) * np.exp(-t * 22) + .5 * np.sin(2 * np.pi * 331 * t) * np.exp(-t * 34)))
        crack = edge(crack * .8 + burst(.26, 1800, "high", 17) * .8, .0006, .03)
        ghost = edge(filt(crack, 3800), .001, .03)
        ride = edge(sum(np.sin(2 * np.pi * f * tt(.3)) for f in (3170, 4410, 5230, 6890)) * .12 * np.exp(-tt(.3) * 13) + burst(.3, 7000, "high", 16) * .5, .0005, .05)
    beat = BEATS.get(style["drums"])
    snare = clap if style["drums"] != "chill" else rim * 1.6
    if beat:
        kicks = beat["kicks"]
        spots = np.sort(rng.choice([1, 2, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15], beat["congas"], False)) if beat["congas"] else []
        tuned = [(int(k), float(rng.choice([165, 200, 240, 290, 350])), float(rng.uniform(.10, .19)), float(rng.uniform(-.7, .7))) for k in spots]
    perc = [(int(k), float(f), float(g), float(p)) for k, f, g, p in zip(
        np.sort(rng.choice([1, 3, 5, 6, 7, 9, 10, 11, 13, 14, 15], 5, False)),
        rng.choice([200, 240, 290, 350], 5), rng.uniform(.10, .16, 5), rng.uniform(-.6, .6, 5))]

    # ---- instruments
    def keys(m, d, br):
        kind = style["keys"]
        if kind == "piano":
            t = tt(.95)
            f = hz(m)
            x = sum(np.sin(2 * np.pi * f * h * (1 + .0004 * h * h) * t) * np.exp(-t * (3 + 1.6 * h)) / h ** (1.55 - .4 * br)
                    for h in range(1, 9))
            return edge(x * .8, .002, .1)
        if kind == "organ":
            t = tt(min(.30, d))
            return edge(sum(np.sin(2 * np.pi * hz(m) * h * t) * g for h, g in ((1, .8), (2, .55), (3, .3 * br + .1), (4, .2 * br))), .003, .05)
        if kind == "rhodes":
            t = tt(1.0)
            f = hz(m)
            return edge(np.sin(2 * np.pi * f * t + (.5 + 1.1 * br) * np.exp(-t * 7) * np.sin(2 * np.pi * f * t)
                               + .25 * np.exp(-t * 25) * np.sin(2 * np.pi * f * 7 * t)) * np.exp(-t * 3.2), .003, .12)
        t = tt(.42)                          # pluck
        w = saw(hz(m), .42) * .5 + np.sin(2 * np.pi * hz(m) * t) * .8
        lo, hi = filt(w, 900 + br * 900), filt(w, 3300 + br * 2500)
        e = np.exp(-t * 26)
        return edge((lo * (1 - e) + hi * e) * np.exp(-t * 8.5), .002, .04)

    def lead(m, d):
        kind = style["lead"]
        L = d * b
        if kind in ("bell", "marimba"):
            dec, r = (3.2, 3.5) if kind == "bell" else (8.5, 4.0)
            t = tt(1.4 if kind == "bell" else .5)
            f = hz(m)
            return edge(np.sin(2 * np.pi * f * t + (1.0 if kind == "bell" else .5) * np.exp(-t * 11) * np.sin(2 * np.pi * f * r * t))
                        * np.exp(-t * dec), .002, .1)
        if kind == "cowbell":
            t = tt(.42)
            sq = sum(np.sin(2 * np.pi * hz(m) * h * q * t) / h * g for h in (1, 3, 5) for q, g in ((1, 1), (1.4983, .55)))
            return edge(filt(np.tanh(1.8 * sq), [400, 6000], "band", 1) * (np.exp(-t * 7) * .6 + np.exp(-t * 32)), .001, .06) * .8
        t = tt(L + .22)
        vib = .12 * np.clip((t - .2) * 4, 0, 1) * np.sin(2 * np.pi * 5.1 * t)
        ph = 2 * np.pi * np.cumsum(hz(m + vib)) / SR
        if kind == "saw":
            x = sum(np.sin(h * ph * q) / h ** 1.25 for h in range(1, 8) for q in (.9975, 1.0025)) * .55
        elif kind == "whistle":
            x = np.sin(ph) + .06 * np.sin(2 * ph)
        else:
            x = np.sin(ph) + .32 * np.sin(2 * ph) + .16 * np.sin(3 * ph)
        return edge(x * (.6 + .4 * np.exp(-t * 5)), .012, .2)

    # ---- a melody: one short idea, answered, repeated and resolved
    scale = [12 * o + p + key for o in range(4, 9) for p in PENTA]
    top = style.get("range", 76)
    rhythms = [[(0, 1.5), (1.5, .5), (2, 1), (3.5, .5)], [(0, 1), (1, .5), (1.5, 1), (3, 1)], [(.5, .5), (1, 1), (2, .5), (2.5, 1)],
               [(0, .5), (.5, .5), (1.5, 1), (2.5, .5), (3, 1)], [(0, 2), (2.5, .5), (3, 1)], [(0, .75), (.75, .75), (1.5, 1), (3, .5), (3.5, .5)]]

    def phrase(center, call, answer):
        steps = [list(rng.choice([-2, -1, -1, 1, 1, 2], 6)) for _ in range(2)]
        out, pos = [], min(range(len(scale)), key=lambda i: abs(scale[i] - center))
        home = pos
        for bar in range(4):
            shape = [call, answer, call, [(0, 1), (1.5, .5), (2, 2)]][bar]
            chord = {c % 12 for c in chords[bar % nc]}
            for j, (p, d) in enumerate(shape):
                pos += int(steps[bar % 2][j % 6])
                pos += int(np.sign(home - pos)) if abs(home - pos) > 3 else 0
                pos = max(0, min(len(scale) - 1, pos))
                if p == int(p) and (d >= 1 or p == 0):      # long and strong notes sit on the chord
                    near = [i for i in range(max(0, pos - 3), min(len(scale), pos + 4)) if scale[i] % 12 in chord]
                    if near:
                        pos = min(near, key=lambda i: abs(i - pos))
                out.append((bar * 4 + p, scale[pos], d))
        return out

    if style.get("busy"):
        rhythms = [[(0, .5), (.75, .5), (1.5, .5), (2, .5), (2.75, .5), (3.5, .5)], [(0, .5), (.5, .5), (1, .5), (1.75, .5), (2.5, .5), (3, .5)],
                   [(0, .75), (.75, .75), (1.5, .5), (2, .75), (2.75, .5), (3.25, .5)], [(0, .5), (1, .5), (1.5, .5), (2.25, .5), (3, .5), (3.5, .5)]]
    pick = rng.permutation(len(rhythms))
    mel_a = phrase(top, rhythms[pick[0]], rhythms[pick[1]])
    mel_b = phrase(top + 5, rhythms[pick[2]], rhythms[pick[0]])

    comp = {"piano": [(0, 3, 6, 10, 13), (0, 3, 6, 9, 12, 14)], "organ": [(2, 6, 10, 14), (2, 6, 10, 13, 14)],
            "rhodes": [(0, 7), (0, 6, 11)], "pluck": [(0, 3, 6, 10, 13), (2, 5, 8, 11, 14)]}[style["keys"]]
    comp = {"garage": [(3, 6, 11), (0, 3, 9, 14)], "dembow": [(0, 3, 6, 8, 11, 14)] * 2, "piano": [(0, 6, 9), (2, 7, 12)],
            "afro": [(0, 3, 6, 9, 12), (0, 3, 6, 10, 14)], "techno": [(0, 3, 6, 9, 12, 15), (2, 5, 8, 11, 14)]}.get(style["drums"], comp)
    lines = {"off": [(2, 0, .9), (6, 0, .9), (10, 0, .9), (14, 0, .9)],
             "roll": [(2, 0, .8), (3, 0, .6), (6, 0, .9), (7, 12, .5), (10, 0, .9), (11, 0, .5), (13, 7, .6), (14, 0, .9)],
             "disco": [(0, 0, .8), (2, 12, .6), (4, 0, .8), (6, 12, .6), (8, 0, .8), (10, 12, .6), (12, 7, .8), (14, 12, .6)],
             "long": [(0, 0, 5), (6, 0, 1.5), (10, 0, 3), (14, 7, 1.5)],
             "log": [(3, 0, 1.6), (6, 0, 1.2), (7, 12, .8), (10, 0, 1.6), (12, 7, 1), (14, 0, 1.4)],
             "garage": [(0, 0, 1.6), (3, 12, .6), (6, 0, 1.), (10, 0, 1.6), (13, 7, .6)],
             "eight": [(0, 0, 2.4), (3, 0, 1.4), (6, 0, 1.4), (8, 0, 2.4), (11, 0, 1.4), (14, 12, 1.2)],
             "sixteen": [(k, 0, .8) for k in range(16) if k % 4],
             "dembow": [(0, 0, 2.), (3, 0, 1.), (6, 0, 1.4), (8, 0, 2.), (11, 0, 1.), (14, 7, 1.)],
             "reese": [(0, 0, 4.2), (7, 0, 1.6), (10, 0, 2.6), (14, 7, 1.2)],
             "dub": [(0, 0, 2.5), (3, 0, 1), (6, 7, 1.5), (11, 12, .8), (12, 0, 2.5)]}[style["bass"]]

    # ---- arrange
    run = 0
    for bar, name in enumerate(plan):
        run = run + 1 if bar and plan[bar - 1] == name else 0
        E, t0, c = ENERGY[name], bar * B, chords[bar // hold % nc]
        length = sum(1 for p in plan[bar - run:] if p == name) if run == 0 else length
        fill = run % 8 == 7
        if E["drum"]:
            for k in kicks:
                if fill and k >= 12 or bar >= bars - 1:
                    continue
                at = t0 + step(k)
                add("drum", kick, at, .55)
                i = int(at * SR)
                n = int(b * SR)
                duck[i:i + n] = np.minimum(duck[i:i + n], 1 - style.get("pump", .72) * np.exp(-np.arange(min(n, N - i)) / SR * 8.5))
            if style["drums"] == "dnb":
                full = name != "intro" and bar < bars - 2
                for k in (4, 12) if full else ():
                    add("drum", crack, t0 + step(k), .46)
                for k, g in ((7, .10), (9, .13), (15, .08)) if full and bar % 2 == 0 else ((2, .07), (7, .12), (14, .11), (15, .15)) if full else ():
                    add("drum", ghost, t0 + step(k), g, .1)
                if full and bar % 4 == 3:
                    add("drum", kick, t0 + step(8), .40)
                for k in range(16):
                    if k % 2 == 0 and (full or run >= 2):
                        add("drum", hat, t0 + step(k), .20 if k % 4 else .12, .15)
                    add("drum", shaker, t0 + step(k), (.09, .035, .12, .05)[k % 4], -.35)
                for k in (0, 4, 8, 12) if name == "drop" else ():
                    add("drum", ride, t0 + step(k), .15, .3)
            elif beat:
                full = name != "intro" and bar < bars - 2
                for k in beat["snares"] if full else ():
                    add("drum", clap * (.8 if style["drums"] == "dembow" else 1) if style["drums"] != "lofi" else rim * .9 + filt(clap, 2600)[:len(rim)] * .8, t0 + step(k), .30)
                for k in beat["rims"] if full else ():
                    add("drum", rim, t0 + step(k), .34, .3)
                for k in beat["hats"] if full or name == "intro" and run >= 2 else ():
                    add("drum", ohat if k % 4 == 2 and style["drums"] in ("techno", "phonk", "garage") else hat * 1.3, t0 + step(k), .13, .12)
                for k in range(16) if beat["shaker"] else ():
                    add("drum", shaker, t0 + step(k), (.10, .045, .13, .055)[k % 4] * beat["shaker"], -.35)
                if full:
                    for k, f, g, p in tuned if beat["congas"] else ():
                        add("drum", conga(f), t0 + step(k), g, p)
            else:
                if name != "intro" and bar < bars - 2:
                    for k in ((4, 12)):
                        add("drum", snare, t0 + step(k), .30)
                    for k in ((2, 6, 10, 14) if style["drums"] in ("four", "tropical") else (2, 6, 11, 14)):
                        add("drum", ohat if style["drums"] == "four" else hat * 1.4, t0 + step(k), .16, .12)
                if name in ("verse", "hook", "drop") or style["drums"] == "chill":
                    for k in range(16):
                        add("drum", shaker, t0 + step(k), (.10, .045, .13, .055)[k % 4], -.35)
                if name in ("groove", "verse", "hook", "drop") and style["drums"] != "chill":
                    for k, f, g, p in perc:
                        add("drum", conga(f), t0 + step(k), g, p)
        # pad
        d = B + .12
        st = np.zeros((int(d * SR), 2))
        for m in c:
            for dt, p in ((-.0045, 0), (.0045, 1)):
                st[:, p] += saw(hz(m) * (1 + dt), d, rng.random())
            st += np.sin(2 * np.pi * hz(m) * tt(d))[:, None] * .7
        st = filt(st, 450 + 2100 * E["bright"] * style.get("bright", 1))
        i = np.arange(len(st))
        st *= (np.minimum(1, i / (.09 * SR)) * np.minimum(1, (len(st) - i) / (.12 * SR)))[:, None]
        add("pad", st, t0, .05 * (1.5 if name in ("break", "build") else .7 + .3 * E["bright"]))
        if E["bass"] and bar < bars - 3:
            for k, o, l in lines:
                dd = b / 4 * l * 1.4
                m = roots[bar // hold % nc] + o
                w = np.sin(2 * np.pi * hz(m) * tt(dd)) * .9 + filt(saw(hz(m), dd), 480 + 260 * E["bright"]) * .5
                sound = style.get("bass_sound", "sub")
                if sound == "log":                          # a hollow, falling log drum
                    t = tt(dd + .12)
                    fall = hz(m) * (t + .035 * (1 - np.exp(-t * 28)))
                    w = np.tanh(2.2 * np.sin(2 * np.pi * fall) * np.exp(-t * 5.5)) + .25 * np.sin(6 * np.pi * fall) * np.exp(-t * 26)
                elif sound == "808":                        # long, driven and gritty
                    t = tt(dd)
                    w = np.tanh(3.4 * np.sin(2 * np.pi * hz(m) * (t + .02 * (1 - np.exp(-t * 40)))) * np.exp(-t * 2.2))
                elif sound == "wobble":
                    t = tt(dd)
                    q = .5 + .5 * np.cos(2 * np.pi * t / (b / 2))
                    raw = saw(hz(m), dd) + saw(hz(m) * 1.007, dd)
                    w = np.sin(2 * np.pi * hz(m) * t) + (filt(raw, 280) * (1 - q) + filt(raw, 900) * q) * .4
                elif sound == "reese":                      # detuned saws under a slow filter, over a clean sub
                    t = tt(dd)
                    raw = sum(saw(hz(m + 12) * q, dd, u) for q, u in ((.993, .1), (1., .55), (1.0075, .8)))
                    move = .5 + .5 * np.sin(2 * np.pi * (t0 + step(k) + t) / (B * 2))
                    w = np.sin(2 * np.pi * hz(m) * t) * 1.1 + (filt(raw, 260) * (1 - move) + filt(raw, 620 + 500 * E["bright"]) * move) * .22
                add("bass", edge(np.tanh(w), .005, .03), t0 + step(k), .36 * E["bass"])
        if E["keys"] and bar < bars - 2:
            for k in comp[bar % 2]:
                for j, m in enumerate(c[1:]):
                    add("keys", keys(m + 12, b, E["bright"]), t0 + step(k) + j * .004, .06 * E["keys"], (-.5, .5, -.2, .3)[j])
        if E["arp"] and style.get("arp", True):
            seq = [c[0], c[2], c[3], c[4], c[2] + 12, c[4], c[3], c[2]]
            for k in range(0, 16, 1 if 104 < style["bpm"] < 150 else 2):
                m = seq[k % 8] + 12
                t = tt(.3)
                f = hz(m)
                add("arp", edge(np.sin(2 * np.pi * f * t + 1.1 * np.exp(-t * 18) * np.sin(4 * np.pi * f * t)) * np.exp(-t * 11)),
                    t0 + step(k), .05, .6 * np.sin(k * 1.1))
        if E["lead"] and run % (4 * hold) == 0 and not style.get("no_lead"):
            for p, m, d in (mel_a if (run // (4 * hold)) % 2 == 0 else mel_b):
                p, d = p * hold, d * hold
                add("lead", lead(m, d), t0 + p * b, .12 * E["lead"], -.08)
                if name == "drop":
                    add("lead", lead(m - 12, d), t0 + p * b, .05, .25)
        if name == "build":
            for k in range(16):
                q = (run + k / 16) / length
                if k % 2 == 0 or q > .5:
                    add("drum", snare, t0 + k * B / 16, .04 + .18 * q ** 1.5)
            if run == 0:
                r = tt(length * B)
                up = rng.standard_normal(len(r))
                rise = sum(filt(up, [f, f * 1.8], "band") * np.exp(-((r / r[-1] - u) / .16) ** 2)
                           for u, f in zip(np.linspace(0, 1, 8), np.geomspace(500, 9000, 8)))
                add("fx", edge(rise * (r / r[-1]) ** 1.5, .01, .02), t0, .16)
        if bar and run == 0 and name not in ("build",) and not style.get("calm"):
            n = int(2.6 * SR)
            add("fx", filt(rng.standard_normal((n, 2)), 5000, "high") * np.exp(-tt(2.6)[:n] * 1.9)[:, None], t0, .09)

    if style.get("rails"):                    # wheels over the joints, in time with the song
        for bar, name in enumerate(plan):
            loud = {"intro": 1., "outro": .9, "break": .75, "build": .5}.get(name, .16)
            for beat_ in (0, 2):
                for k, dt in enumerate((0, .085)):
                    t = tt(.16)
                    clack = filt(nz[k * 900:k * 900 + len(t)], [140, 1500], "band") * np.exp(-t * 42) + .55 * np.sin(2 * np.pi * (92 - 9 * k) * t) * np.exp(-t * 30)
                    add("fx", edge(clack, .001, .03), (bar * 4 + beat_) * b + dt, style["rails"] * loud * (.30 - .07 * k), (-.35, .35)[k])
    # ---- waves on the shore, or whatever the place sounds like
    pos = np.arange(N) / SR / B
    quiet = np.array([1. if p in ("intro", "break", "outro") else .12 for p in plan] + [1.])
    swell = np.interp(pos, np.arange(len(quiet)), quiet) * (.4 + .6 * np.sin(np.pi * np.arange(N) / SR / style.get("wave", 5)) ** 2)
    bus["fx"] += (filt(rng.standard_normal((N, 2)), style.get("air", [250, 2600]), "band", 1) * swell[:, None] * .08 * style.get("waves", 1)).astype(np.float32)

    # ---- balance by measuring each part while it plays
    for k, x in bus.items():
        power = np.sqrt(np.convolve((x ** 2).mean(1)[::64], np.ones(690) / 690, "same"))
        on = power[power > power.max() * .15]
        x *= LEVELS[k] * style.get("mix", {}).get(k, 1) / (np.median(on) + 1e-9) if len(on) else 1

    n = int(style.get("room", 2.2) * SR)
    ir = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR * 6.6 / style.get("room", 2.2))[:, None]
    ir = filt(filt(ir, 350, "high"), 6500)
    ir /= np.sqrt((ir ** 2).sum(0))

    def echo(x, g):
        o = x.copy()
        n = int(.75 * b * SR)
        for k in range(1, 5):
            o[n * k:] += (x[:, ::-1] if k % 2 else x)[:-n * k] * g ** k
        return o

    lead_, keys_ = echo(bus["lead"], .36) + echo(bus["arp"], .4), echo(bus["keys"], .25)
    send = lead_ * .34 + keys_ * .28 + bus["pad"] * .25 + bus["fx"] * .3 + filt(bus["drum"], 900, "high") * .10
    wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in (0, 1)], 1)
    D = duck[:, None]
    mix = (bus["drum"] + bus["bass"] * (.25 + .75 * D) + (filt(bus["pad"], 160, "high") + wet) * (.35 + .65 * D)
           + (keys_ + lead_) * (.6 + .4 * D) + bus["fx"])
    if style.get("tunnel"):                   # the break is heard from inside a tunnel; the drop opens it up
        a, z = plan.index("break"), plan.index("drop")
        at = np.arange(N) / SR / B
        inside = np.interp(at, [a - .02, a + .25, (a + z) / 2, z - .15, z], [0, 1, .85, .35, 0])[:, None] * style["tunnel"]
        n = int(3.4 * SR)
        ir2 = filt(rng.standard_normal((n, 2)), [180, 2600], "band") * np.exp(-tt(3.4)[:n] * 2.3)[:, None]
        ir2 /= np.sqrt((ir2 ** 2).sum(0))
        hall = np.stack([fftconvolve((mix * inside)[:, c], ir2[:, c])[:N] for c in (0, 1)], 1)
        mix = mix * (1 - inside) + filt(mix, 1500) * inside + hall * .55 * np.minimum(1, inside * 3)
    if style.get("tone"):                                     # a worn, warm top end
        mix = filt(mix, style["tone"])
    if style.get("crackle"):
        dust = np.zeros((N, 2))
        at = rng.integers(0, N, int(N / SR * 9))
        dust[at, rng.integers(0, 2, len(at))] = rng.exponential(1, len(at))
        mix = mix + (filt(dust, [900, 7000], "band", 1) * .16 + filt(rng.standard_normal((N, 2)), [500, 5000], "band", 1) * .0022) * style["crackle"]
    mix = filt(mix, 28, "high")
    mix /= np.percentile(abs(mix), 99.85)
    mix = np.tanh(mix * .95)
    mix *= np.minimum(1, (N - np.arange(N)) / (5 * SR))[:, None]
    return mix * .84 / abs(mix).max()


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    catalog = json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))
    entry = next((e for e in catalog if e["title"].lower() == sys.argv[1].lower()), None)
    if not entry:
        sys.exit("No such title in catalog.json. Try: " + ", ".join(e["title"] for e in catalog))
    audio = make(entry["music"], entry["seed"])
    wavfile.write(sys.argv[2], SR, (audio * 32767).astype(np.int16))
    print(f"{entry['title']}: {len(audio) / SR:.0f} seconds")


if __name__ == "__main__":
    main()
