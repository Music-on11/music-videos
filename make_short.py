#!/usr/bin/env python3
"""Make a vertical YouTube Short from a song in catalog.json, starting on the drop.

    python make_short.py song.wav [more.wav ...] --out shorts [--preview]

The scene is drawn again at 1080x1920 rather than cropped from the wide video.
"""
import argparse
import json
import multiprocessing as mp
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_music_video as mv

TALL, WIDE, HORIZON = 1920, 1080, 1090
HOOKS = json.loads((Path(__file__).parent / "shorts.json").read_text(encoding="utf-8"))


def go_vertical():
    mv.H, mv.HY = TALL, HORIZON              # same width inside, much taller; we keep the middle


def text_card(hook, title, genre):
    im = Image.new("RGBA", (WIDE, TALL), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    size, words = 112, hook.split()
    while True:
        f = mv.find_font(None, size)
        if d.textlength(hook, font=f) <= 900:
            lines = [hook]
        else:                                # two lines, as even as the words allow
            splits = [(" ".join(words[:k]), " ".join(words[k:])) for k in range(1, len(words))]
            lines = list(min(splits, key=lambda q: max(d.textlength(v, font=f) for v in q)))
        if all(d.textlength(q, font=f) <= 900 for q in lines):
            break
        size -= 4
    y = 300
    for q in lines:
        d.text((WIDE / 2, y), q, font=f, fill=(255, 250, 238, 255), anchor="mm")
        y += int(size * 1.12)
    d.text((WIDE / 2, y + 4), f"{title}  ·  {genre}", font=mv.find_font(None, 42), fill=(255, 250, 238, 255), anchor="mm")
    glow = Image.new("RGBA", im.size, (24, 12, 40, 0))
    glow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(16)).point(lambda v: min(255, int(v * 1.25))))
    glow.alpha_composite(im)
    return np.array(glow)[200:640]


class Short:
    def __init__(self, info, entry):
        go_vertical()
        look = {**mv.DEFAULT_LOOK, **entry["look"]}
        self.scene = mv.scene_for(info, entry["title"], "", None, entry["look"])
        h = HOOKS[entry["title"]]
        self.card = text_card(h["hook"], entry["title"], h["genre"])
        middle = 960 if look["scene"] == "train" else 905 if look["scene"] == "sail" else 840 if look.get("land") == "city" else 750
        self.left = (mv.W - middle if look.get("mirror") else middle) - WIDE // 2

    def draw(self, f):
        frame = self.scene.draw(f)[:, self.left:self.left + WIDE].copy()
        a = self.card[..., 3:].astype(np.float32) / 255
        roi = frame[200:640]
        roi[:] = (roi * (1 - a) + self.card[..., :3] * a).astype(np.uint8)
        return frame


def work(job):
    info, entry, start, stop, out = job
    cv2.setNumThreads(1)
    short = Short(info, entry)
    enc = subprocess.Popen(
        [mv.ffmpeg_path(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDE}x{TALL}", "-r", str(mv.FPS), "-i", "-",
         "-vf", "scale=out_color_matrix=bt709:out_range=tv,format=yuv420p", "-c:v", "libx264", "-preset", "faster", "-crf", "20",
         "-maxrate", "9M", "-bufsize", "18M", "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", str(out)],
        stdin=subprocess.PIPE)
    for f in range(start, stop):
        enc.stdin.write(short.draw(f).tobytes())
    enc.stdin.close()
    if enc.wait():
        raise RuntimeError("ffmpeg could not write the short")


def prepare(song, entry):
    m = entry["music"]
    bar = 240 / m["bpm"]
    at, marks = 0.0, []
    for name, n in m["plan"]:
        marks.append((at, name))
        at += n * bar
    info = mv.analyse(mv.load_audio(song))
    info.update(bpm=float(m["bpm"]), phase=0.0, sections=marks)
    start = next(a for a, n in marks if n == "drop")
    return info, start, (16 if m["bpm"] > 150 else 12 if m["bpm"] > 104 else 8) * bar      # whole bars, so it loops cleanly


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("songs", nargs="+", type=Path)
    ap.add_argument("--out", type=Path, default=Path("shorts"))
    ap.add_argument("--preview", action="store_true")
    a = ap.parse_args()
    catalog = {e["title"]: e for e in json.loads((Path(__file__).parent / "catalog.json").read_text(encoding="utf-8"))}
    a.out.mkdir(parents=True, exist_ok=True)
    for song in a.songs:
        entry = catalog[song.stem]
        final = a.out / f"{song.stem}.mp4"
        h = HOOKS[entry["title"]]
        tags = entry["tags"][:3] + ["instrumental"]
        (a.out / f"{song.stem}.json").write_text(json.dumps(dict(
            title=f"{h['hook']} | {h['genre']} #shorts", tags=tags,
            description=f"Song: {entry['title']}. Full version on the channel.\n\n"
                        + " ".join("#" + t.replace(" ", "") for t in tags[:2]) + " #shorts"), indent=1), encoding="utf-8")
        if final.exists():
            continue
        info, start, length = prepare(song, entry)
        f0, f1 = round(start * mv.FPS), round((start + length) * mv.FPS)
        if a.preview:
            s = Short(info, entry)
            Image.fromarray(s.draw(f0 + 100)).save(a.out / f"{song.stem}.jpg", quality=90)
            continue
        with tempfile.TemporaryDirectory(dir=a.out) as tmp:
            tmp = Path(tmp)
            mid = (f0 + f1) // 2
            jobs = [(info, entry, f0, mid, tmp / "a.mp4"), (info, entry, mid, f1, tmp / "b.mp4")]
            with mp.get_context("spawn").Pool(2) as pool:
                pool.map(work, jobs, chunksize=1)
            (tmp / "list.txt").write_text("file 'a.mp4'\nfile 'b.mp4'\n")
            d = (f1 - f0) / mv.FPS
            subprocess.run([mv.ffmpeg_path(), "-v", "error", "-y", "-f", "concat", "-i", str(tmp / "list.txt"), "-ss", str(f0 / mv.FPS), "-t", str(d), "-i", str(song),
                            "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-af", f"afade=t=in:d=0.01,afade=t=out:st={d - 0.03}:d=0.03",
                            "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-movflags", "+faststart", str(tmp / "out.mp4")], check=True)
            (tmp / "out.mp4").replace(final)
        print("Done", song.stem, f"{length:.0f}s", flush=True)


if __name__ == "__main__":
    main()
