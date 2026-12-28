#!/usr/bin/env python3
"""Write an hour of continuous original music for a mood in sets.json.

    python make_set.py beach out_folder

Every track has its own chords, key, instruments, melody and arrangement. House sets share a
tempo and are mixed bar on bar; study music simply crossfades.
"""
import json
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
from scipy.io import wavfile

import make_track as mt

SR = mt.SR
PROGS = [[3, 4, 5, 2], [5, 3, 0, 4], [1, 4, 0, 5], [3, 2, 1, 0], [5, 2, 3, 4], [0, 5, 3, 4], [1, 2, 3, 0], [3, 0, 4, 5],
         [5, 1, 3, 4], [0, 3, 1, 4], [3, 5, 4, 2], [5, 4, 3, 1], [1, 0, 3, 5], [0, 2, 3, 4], [5, 0, 1, 3], [3, 1, 5, 4], [2, 5, 1, 4], [0, 4, 1, 3]]
MOODS = {
    "study": dict(drums=["lofi"], bass=["long", "dub"], sound=["sub"], keys=["rhodes", "rhodes", "piano"], lead=["bell", "whistle", "marimba", "soft"],
                  range=(69, 74), fixed=dict(calm=True, pump=.18, tone=5200, crackle=1, swing=.24, kick=13, waves=.25, room=2.4, bright=.7),
                  mix=dict(drum=.62, lead=.62, arp=.5, bass=.95), arp=.4),
    "drive": dict(drums=["four", "techno", "four"], bass=["roll", "off", "sixteen", "disco"], sound=["sub", "sub", "wobble"], keys=["pluck", "organ", "piano"],
                  lead=["saw", "soft", "bell"], range=(73, 78), fixed=dict(waves=.25, air=[150, 900], room=2.8), mix=dict(lead=.85), arp=.85),
    "beach": dict(drums=["organic", "afro", "tropical", "organic"], bass=["off", "dub", "long", "roll"], sound=["sub", "sub", "log"], keys=["pluck", "piano", "rhodes"],
                  lead=["marimba", "whistle", "bell", "marimba"], range=(74, 79), fixed=dict(calm=True, pump=.55, room=2.6, swing=.14, waves=.8), mix=dict(drum=.92), arp=.5),
    "island": dict(drums=["dembow", "chill", "tropical"], bass=["long", "dub", "dembow"], sound=["sub", "sub", "log"], keys=["pluck", "rhodes", "piano"], lead=["marimba", "whistle", "bell"],
                   range=(72, 77), fixed=dict(calm=True, pump=.35, room=2.2, swing=.16, waves=1.1, kick=11), mix=dict(drum=.8, lead=.85), arp=.5),
    "night": dict(drums=["four", "broken", "four"], bass=["disco", "dub", "roll", "disco"], sound=["sub", "wobble", "sub"], keys=["rhodes", "organ", "piano"],
                  lead=["bell", "soft", "saw", "whistle"], range=(70, 75), fixed=dict(waves=.1, bright=.85, swing=.18, room=2.4), mix=dict(bass=1.15, lead=.75), arp=.4),
}


def plan_for(mood, bars, rng):
    """Arrange sections to fill the time. Background music avoids big builds and drops."""
    if mood == "study":
        body = [("verse", 8), ("hook", 8), ("groove", 8), ("hook", 8), ("break", 8), ("verse", 8), ("hook", 8)]
        start, end = [("intro", 4)], [("outro", 4)]
    elif mood in ("beach", "island"):
        body = [("groove", 16), ("verse", 16), ("hook", 16), ("break", 8), ("verse", 8), ("hook", 16), ("groove", 8), ("break", 8), ("hook", 16)]
        start, end = [("intro", 8)], [("outro", 16)]
    else:
        body = [("groove", 16), ("verse", 16), ("hook", 16), ("break", 8), ("build", 4), ("drop", 16), ("verse", 8), ("hook", 16), ("break", 8), ("build", 4), ("drop", 16)]
        start, end = [("intro", 8)], [("outro", 16)]
    if rng.random() < .5 and mood != "study":
        body[1], body[2] = body[2], body[1]
    left = bars - sum(n for _, n in start + end)
    out = []
    i = 0
    while left > 0:
        name, n = body[i % len(body)]
        n = min(n, left)
        if n < 8 and name not in ("build",):
            name = "groove" if mood != "study" else "verse"
        out.append((name, n))
        left -= n
        i += 1
    if out[-1][0] == "build":                       # never end on a rise that goes nowhere
        out[-1] = ("groove", out[-1][1])
    return start + out + end


def recipe(mood, spec, k, base):
    rng = np.random.default_rng(base + k * 17)
    m = MOODS[mood]
    lo, hi = spec["bpm"]
    bpm = int(rng.integers(lo, hi + 1))
    count = len(spec["tracks"])
    bar = 240 / bpm
    lap = 8 * bar if spec["mix"] == "beat" else 5
    each = (spec["minutes"] * 60 + lap * (count - 1)) / count
    bars = int(round(each / bar / 4) * 4)
    style = dict(m["fixed"], bpm=bpm, key=(base + k * 7) % 12, chords=PROGS[(base + k * 5) % len(PROGS)],
                 drums=m["drums"][k % len(m["drums"])], bass=m["bass"][(k + k // 4) % len(m["bass"])], bass_sound=m["sound"][k % len(m["sound"])],
                 keys=m["keys"][(k + k // 3) % len(m["keys"])], lead=m["lead"][(k + k // 5) % len(m["lead"])],
                 range=int(rng.integers(m["range"][0], m["range"][1] + 1)), arp=bool(rng.random() < m["arp"]), mix=m["mix"],
                 plan=plan_for(mood, bars, rng))
    return style, base + k * 101


def render(job):
    style, seed, path = job
    x = mt.make(style, seed).astype(np.float32)
    x *= .10 / np.sqrt((x[len(x) // 4: len(x) // 4 * 3] ** 2).mean())        # every track equally loud
    np.save(path, x)
    return path


def main():
    mood, out = sys.argv[1], Path(sys.argv[2])
    spec = json.loads((Path(__file__).parent / "sets.json").read_text(encoding="utf-8"))[mood]
    out.mkdir(parents=True, exist_ok=True)
    base = {"study": 5000, "drive": 6001, "beach": 7002, "night": 8003, "island": 9303}[mood]
    recipes = [recipe(mood, spec, k, base) for k in range(len(spec["tracks"]))]
    jobs = [(st, seed, str(out / f".{mood}{k:02d}.npy")) for k, (st, seed) in enumerate(recipes)]
    with ProcessPoolExecutor(2, max_tasks_per_child=1) as ex:
        for k, _ in enumerate(ex.map(render, jobs)):
            print(f"{mood} {k + 1}/{len(jobs)}", flush=True)
    total, starts, at = 0, [], 0
    for st, _, path in jobs and [(r[0], r[1], j[2]) for r, j in zip(recipes, jobs)]:
        n = np.load(path, mmap_mode="r").shape[0]
        bar = 240 / st["bpm"] * SR
        music = int(round(sum(q for _, q in st["plan"]) * bar))
        starts.append(at)
        total = max(total, at + n)
        at += music - int(round(8 * bar)) if spec["mix"] == "beat" else music - 3 * SR
    mix = np.zeros((total, 2), np.float32)
    for (st, _), job, a in zip(recipes, jobs, starts):
        x = np.load(job[2])
        lap = int(round(8 * 240 / st["bpm"] * SR)) if spec["mix"] == "beat" else 4 * SR
        env = np.ones(len(x), np.float32)
        if a:
            env[:lap] = np.sin(np.linspace(0, np.pi / 2, lap)) ** .8
        if a != starts[-1]:
            stop = starts[starts.index(a) + 1] - a
            fall = np.cos(np.linspace(0, np.pi / 2, lap)) ** .8
            env[stop:] = 0
            n = min(lap, len(x) - stop)
            env[stop:stop + n] = fall[:n]
        mix[a:a + len(x)] += x * env[:, None]
        Path(job[2]).unlink()
    mix = np.tanh(mix * (1.9 if mood != "study" else 1.35)) * .9
    wavfile.write(out / f"{spec['title']}.wav", SR, (mix * 32767).astype(np.int16))
    marks = [f"{int(a / SR // 60)}:{int(a / SR % 60):02d} {t}" for a, t in zip(starts, spec["tracks"])]
    (out / f"{spec['title']} tracks.txt").write_text("\n".join(marks) + "\n", encoding="utf-8")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / f"{spec['title']}.wav"), "-b:a", "192k", str(out / f"{spec['title']}.mp3")], check=True)
    print(f"DONE {spec['title']} {total / SR / 60:.1f} minutes", flush=True)


if __name__ == "__main__":
    main()
