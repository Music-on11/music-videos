#!/usr/bin/env python3
"""Join finished videos into one longer mix, with chapters.

    python make_mix.py "Night Drive Mix" "one line about it" out_folder song1.mp4 song2.mp4 ...

Each part keeps its own title card. The result stays under 95 MB so it fits on GitHub.
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image

import make_music_video as mv

LIMIT_MB = 94


def length(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True)
    return float(out.stdout)


def main():
    name, line, folder, *parts = sys.argv[1:]
    parts = [Path(p) for p in parts]
    if len(parts) < 2:
        sys.exit(__doc__)
    folder = Path(folder) / mv.slug(name)
    folder.mkdir(parents=True, exist_ok=True)
    times = [length(p) for p in parts]
    total = sum(times)
    if total > 14.8 * 60:
        sys.exit("Over 15 minutes: YouTube only takes that from verified channels.")
    audio_k = 160
    video_k = int(LIMIT_MB * 8000 / total - audio_k - 12)
    print(f"{name}: {total / 60:.1f} minutes at {video_k} kb/s", flush=True)

    at, chapters = 0.0, []
    for p, t in zip(parts, times):
        chapters.append(f"{int(at // 60)}:{int(at % 60):02d} {p.stem}")
        at += t
    text = f"{name}\n\n{line}\n\n" + "\n".join(chapters) + "\n\n#mix #instrumental #visualizer"
    (folder / "youtube.json").write_text(json.dumps(dict(
        title=f"{name} | {len(parts)} Songs, {round(total / 60)} Minutes", description=text,
        tags=["mix", "playlist", "instrumental mix", "driving music", "visualizer"]), indent=1), encoding="utf-8")

    # thumbnail: a slice of every song behind the mix title
    slices, w = [], 1920 // len(parts)
    for p, t in zip(parts, times):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", str(t * 0.42), "-i", str(p), "-frames:v", "1", "-f", "rawvideo",
                              "-pix_fmt", "rgb24", "-"], capture_output=True, check=True).stdout
        im = np.frombuffer(raw, np.uint8).reshape(1080, 1920, 3)
        x = 960 - w // 2 - (0 if len(parts) < 3 else 120)
        slices.append(im[:, x:x + w].copy())
        slices[-1][:, -5:] = 250
    sheet = np.hstack(slices)
    sheet = np.pad(sheet, ((0, 0), (0, 1920 - sheet.shape[1]), (0, 0)), mode="edge")
    mv.Scene.overlay(sheet, mv.title_card(name, f"{len(parts)} songs", None, big=True), 1)
    Image.fromarray(sheet).resize((1280, 720), Image.LANCZOS).save(folder / "thumbnail.jpg", quality=92)

    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        src = []
        for p in parts:
            src += ["-i", str(p.resolve())]
        n = len(parts)
        small = "scale=1280:720:flags=lanczos,hqdn3d=2:1:3:3"      # clean at this size, blocky at 1080p
        graph = "".join(f"[{i}:v][{i}:a]" for i in range(n)) + f"concat=n={n}:v=1:a=1[j][a];[j]{small}[v]"
        common = ["ffmpeg", "-v", "error", "-y", *src, "-filter_complex"]
        x264 = ["-c:v", "libx264", "-preset", "medium", "-b:v", f"{video_k}k", "-maxrate", f"{video_k * 2}k", "-bufsize", f"{video_k * 4}k",
                "-g", "150", "-pix_fmt", "yuv420p", "-passlogfile", f"{tmp}/log"]
        only = "".join(f"[{i}:v]" for i in range(n)) + f"concat=n={n}:v=1:a=0[j];[j]{small}[v]"
        subprocess.run([*common, only, "-map", "[v]", *x264, "-pass", "1", "-f", "null", "-"], check=True)
        out = Path(tmp) / "mix.mp4"
        subprocess.run([*common, graph, "-map", "[v]", "-map", "[a]", *x264, "-pass", "2", "-c:a", "aac", "-b:a", f"{audio_k}k",
                        "-movflags", "+faststart", str(out)], check=True)
        out.replace(folder / f"{mv.slug(name)}.mp4")
    print("Done", folder, flush=True)


if __name__ == "__main__":
    main()
