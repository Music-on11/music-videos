#!/usr/bin/env python3
"""Write slow music with no drums, for scenery: soft piano, strings, and the sound of the place.

    python make_calm.py water out_folder
"""
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

from make_track import MAJOR, SR, edge, filt, hz, tt

# Each part: name, chords (scale degrees), bars per chord, how the piano plays, how full the strings are, shift in key
PIECES = {
    "water": dict(title="Falling Water", bpm=58, key=2, seed=9101, place="stream", place_gain=.050, parts=[
        ("Moss", [0, 5, 3, 4], 2, "sparse", .5, 0), ("The Pool", [3, 0, 4, 5], 2, "ripple", .7, 0), ("Under the Leaves", [5, 3, 0, 4], 2, "song", .8, 0),
        ("Slow Current", [1, 4, 0, 3], 2, "ripple", .9, 5), ("Long Drop", [3, 4, 5, 0], 2, "song", 1., 5), ("Still Again", [0, 3, 0, 4], 2, "sparse", .6, 0)]),
    "snow": dict(title="Thin Air", bpm=50, key=9, seed=9202, place="wind", place_gain=.040, parts=[
        ("Base Camp", [5, 3, 0, 4], 2, "none", .9, 0), ("First Ridge", [5, 0, 3, 1], 2, "sparse", 1., 0), ("Cloud Below", [3, 5, 4, 0], 2, "glass", 1.1, 0),
        ("North Face", [5, 3, 1, 4], 2, "song", 1.2, 3), ("Summit", [3, 4, 5, 0], 2, "glass", 1.4, 3), ("The Way Down", [0, 3, 5, 4], 2, "sparse", .8, 0)]),
    "shore": dict(title="Last Sun", bpm=46, key=5, seed=9303, place="waves", place_gain=.060, parts=[
        ("Going Gold", [0, 3, 5, 4], 2, "sparse", .9, 0), ("Tide Turning", [3, 0, 1, 4], 2, "none", 1.2, 0), ("Half Asleep", [0, 5, 3, 3], 2, "glass", 1., 0),
        ("Under the Line", [5, 3, 0, 0], 2, "none", 1.3, -5), ("Afterglow", [3, 3, 0, 5], 2, "sparse", 1., -5), ("Dark Water", [0, 3, 0, 3], 2, "none", 1., 0)]),
}


def soft_piano(m, d, v):
    t = tt(min(d, 5.5))
    f = hz(m)
    x = sum(np.sin(2 * np.pi * f * h * (1 + .00035 * h * h) * t + h) * np.exp(-t * (.75 + .5 * h) * (f / 260) ** .4) / h ** (2.3 - .5 * v) for h in range(1, 8))
    return edge(x, .009, .5)


def glass(m, d, v):
    t = tt(4.2)
    f = hz(m)
    return edge((np.sin(2 * np.pi * f * t + .8 * np.exp(-t * 3) * np.sin(2 * np.pi * f * 3.01 * t)) + .3 * np.sin(4 * np.pi * f * 1.002 * t)) * np.exp(-t * 1.3), .02, .6) * .7


def main():
    p = PIECES[sys.argv[1]]
    out = Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(p["seed"])
    bar = 240 / p["bpm"]
    each = 3                                        # times round the chords in each part
    bars = sum(len(c) * n * each for _, c, n, *_ in p["parts"])
    N = int((bars * bar + 9) * SR)
    dry, strings = np.zeros((N, 2), np.float32), np.zeros((N, 2), np.float32)

    def add(bus, x, t, g, pan):
        i = int(max(0, t) * SR)
        x = x[:max(0, N - i)]
        bus[i:i + len(x)] += (x[:, None] * np.array([np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)]) * g).astype(np.float32)

    at, marks, voice = 0.0, [], None
    for name, chords, hold, play, full, shift in p["parts"]:
        marks.append(f"{int(at // 60)}:{int(at % 60):02d} {name}")
        key = p["key"] + shift
        motif = [int(v) for v in rng.choice([-2, -1, 1, 2, 3], 6)]
        rhythm = [[0, 1.5, 3], [0, 2, 3.5], [.5, 2], [0, 1, 2.5]]
        spot = 3
        for turn in range(each):
            for j, deg in enumerate(chords):
                T = hold * bar
                tones = [MAJOR[(deg + q) % 7] + 12 * ((deg + q) // 7) + key for q in (0, 2, 4, 8 if deg not in (2, 6) else 7)]
                pcs = [v % 12 for v in tones]
                if voice is None:
                    voice = sorted(48 + v for v in pcs)
                else:                               # move each string line to the nearest note, so chords melt together
                    used = []
                    for v in voice:
                        best = min((abs(12 * o + q - v), 12 * o + q) for q in pcs for o in range(3, 7) if 12 * o + q not in used)[1]
                        used.append(best)
                    voice = sorted(used)
                    if np.mean(voice) > 63:
                        voice[-1] -= 12
                    if np.mean(voice) < 54:
                        voice[0] += 12
                    voice = sorted(set(voice))
                L = T + 2.6
                t = tt(L)
                swell = np.sin(np.pi * np.clip(t / L, 0, 1)) ** .7
                for q, m in enumerate(voice):
                    for side in (-1, 1):
                        ph = 2 * np.pi * np.cumsum(hz(m + side * .05 + .06 * np.sin(2 * np.pi * (4.3 + .3 * q) * t + q))) / SR
                        x = sum(np.sin(h * ph + q * h) / h ** 1.7 for h in range(1, 7))
                        add(strings, x * swell, at - 1.0, .034 * full, side * (.35 + .12 * q))
                root = 36 + (tones[0] % 12)
                root -= 12 if root > 43 else 0
                add(strings, (np.sin(2 * np.pi * hz(root) * t) + .35 * np.sin(4 * np.pi * hz(root) * t)) * swell, at - .8, .085 * full ** .5, 0)
                hum = lambda: float(rng.normal(0, .018))
                sound = glass if play == "glass" else soft_piano
                high = [m for o in range(5, 8) for m in sorted(12 * o + q for q in pcs)]
                beat = bar / 4
                if play in ("sparse", "song"):
                    add(dry, soft_piano(root + 12, 5, .3), at + hum(), .10, -.25)
                    add(dry, soft_piano(voice[-1], 5, .3), at + beat + hum(), .07, -.1)
                if play in ("sparse", "song", "glass"):
                    for b in range(hold):
                        if play == "sparse" and (b + j) % 2:
                            continue
                        for k, r in enumerate(rhythm[(b + j) % 4] if play != "glass" else [0, 2.5]):
                            spot = int(np.clip(spot + motif[(k + 3 * b) % 6] * (1 if (turn + b) % 2 == 0 else -1), 1, 8))
                            add(dry, sound(high[spot], 5, .5), at + b * bar + r * beat + hum(), .105 * float(rng.uniform(.75, 1)), .25)
                if play == "ripple":
                    shape = [0, 1, 2, 3, 4, 3, 2, 1] if turn % 2 == 0 else [0, 2, 1, 3, 2, 4, 3, 5]
                    for k in range(hold * 8):
                        if k >= hold * 8 - 2 and j % 2:
                            continue
                        add(dry, soft_piano(high[shape[k % 8]] - (12 if k % 8 == 0 else 0), 4, .4), at + k * beat / 2 + hum(),
                            .062 * (1.25 if k % 8 == 0 else 1) * float(rng.uniform(.8, 1)), .5 * np.sin(k * .8))
                    if turn:
                        spot = int(np.clip(spot + motif[j % 6], 3, 9))
                        add(dry, soft_piano(high[min(spot + 1, len(high) - 1)], 5, .7), at + 2 * beat + hum(), .10, .1)
                at += T
    # the sound of the place
    pos = np.arange(N) / SR
    slow = lambda rate: np.interp(pos, np.arange(0, pos[-1] + 2 / rate, 1 / rate), rng.uniform(0, 1, int((pos[-1] + 2 / rate) * rate) + 1)[:len(np.arange(0, pos[-1] + 2 / rate, 1 / rate))])
    air = np.zeros((N, 2))
    if p["place"] == "stream":
        for lo, hi, g, rate in ((180, 700, .8, .4), (600, 2200, 1, 3), (1800, 5200, .55, 9)):
            for c in (0, 1):
                air[:, c] += filt(rng.standard_normal(N), [lo, hi], "band", 1) * g * (.55 + .45 * slow(rate))
        drops = np.zeros((N, 2))                     # small rising notes, like water turning over
        for _ in range(int(N / SR * 7)):
            f, d, i = rng.uniform(450, 1500), rng.uniform(.02, .06), int(rng.uniform(0, N - SR))
            t = tt(d)
            drops[i:i + len(t), rng.integers(0, 2)] += np.sin(2 * np.pi * f * (t + 3.2 * t * t)) * np.sin(np.pi * t / d) ** 2 * rng.uniform(.1, .5)
        air += drops * .6
    elif p["place"] == "waves":                      # each wave gathers, breaks and drains away
        for c in (0, 1):
            low, high = filt(rng.standard_normal(N), [90, 500], "band", 1), filt(rng.standard_normal(N), [500, 3600], "band", 1)
            env_l, env_h = np.full(N, .25), np.full(N, .10)
            at_w = -4.0
            wave = np.random.default_rng(p["seed"] + 1)     # same waves on both sides, slightly apart
            while at_w < N / SR:
                size, rise, fall = wave.uniform(.55, 1), wave.uniform(2.5, 4), wave.uniform(4, 7)
                i = int((at_w + c * .12) * SR)
                shape = np.concatenate([np.linspace(0, 1, int(rise * SR)) ** 2, np.exp(-np.linspace(0, 4, int(fall * SR)))]) * size
                a0, a1 = max(0, i), min(N, i + len(shape))
                env_l[a0:a1] += shape[a0 - i:a1 - i]
                late = np.roll(shape, int(.5 * SR))
                late[:int(.5 * SR)] = 0
                env_h[a0:a1] += late[a0 - i:a1 - i] ** 1.4
                at_w += wave.uniform(8, 12)
            air[:, c] = low * env_l + high * env_h * .8
    else:
        gust = slow(.13) ** 1.6
        for lo, hi, g in ((120, 420, 1.), (400, 1100, .5)):
            for c in (0, 1):
                air[:, c] += filt(rng.standard_normal(N), [lo, hi], "band", 1) * g * (.25 + .75 * np.roll(gust, c * SR // 2))
    air *= p["place_gain"] / np.sqrt((air ** 2).mean())
    n = int(5.5 * SR)
    ir = rng.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR * 1.25)[:, None]
    ir = filt(filt(ir, 220, "high"), 4200)
    ir[:int(.02 * SR)] = 0
    ir /= np.sqrt((ir ** 2).sum(0))
    strings = filt(strings, 2600)
    send = dry * .55 + strings * .30
    wet = np.stack([fftconvolve(send[:, c], ir[:, c])[:N] for c in (0, 1)], 1)
    mix = filt(dry * .8 + strings + wet, 32, "high")
    mix *= .115 / np.sqrt((mix ** 2).mean()) 
    mix += air
    mix *= np.minimum(1, pos / 3)[:, None] * np.minimum(1, (pos[-1] - pos) / 7)[:, None]
    mix = np.tanh(mix * 1.25) * .85
    wavfile.write(out / f"{p['title']}.wav", SR, (mix * 32767).astype(np.int16))
    (out / f"{p['title']} tracks.txt").write_text("\n".join(marks) + "\n", encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{p['title']}.wav"), "-b:a", "192k", str(out / f"{p['title']}.mp3")], check=True)
    print("DONE", p["title"], f"{N / SR / 60:.1f} minutes", *marks, sep="\n  ")


if __name__ == "__main__":
    main()
