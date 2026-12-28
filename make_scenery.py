#!/usr/bin/env python3
"""Turn a folder of real scenery clips and a long mix into a YouTube video.

    python make_scenery.py clips_folder "Sunset Bar.mp3" out_folder --title "Sunset Bar" --line "Beach house for golden hour"

Clips are cropped to 16:9, silenced and dissolved into one another. The order changes on every pass,
so a small number of clips doesn't feel like one short loop. Every shot and dissolve is encoded once
and reused, so an hour takes minutes to build. If "<mix> tracks.txt" sits beside the
music, each song's name appears as it begins and becomes a chapter.
"""
import argparse
import json
import random
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import make_music_video as mv

FF = mv.ffmpeg_path()
DEBUG = bool(__import__("os").environ.get("DEBUG"))
FPS, FADE = 30, 45            # dissolve length in frames
LONGEST = 24                  # seconds; longer clips are split so the picture keeps changing
VIDEO = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi"}


def run(args):
    import time
    t = time.time()
    subprocess.run([FF, "-v", "error", "-y", *map(str, args)], check=True)
    if DEBUG:
        print(f"    {time.time() - t:.1f}s {Path(str(args[-1])).name}", flush=True)


def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                          "stream=width,height,avg_frame_rate,color_transfer:format=duration", "-of", "json", str(path)],
                         capture_output=True, text=True, check=True).stdout
    d = json.loads(out)
    s = d["streams"][0]
    a, b = map(float, s["avg_frame_rate"].split("/"))
    return float(d["format"]["duration"]), a / b if b else 30, s.get("color_transfer", "")


def label(text, small, path):
    im = Image.new("RGBA", (1920, 1080), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    if small:
        d.text((96, 976), text, font=mv.find_font(None, 40), fill=(255, 252, 244, 235), anchor="lm")
    else:
        big, line = text
        size = 150
        while d.textlength(big, font=mv.find_font(None, size)) > 1600:
            size -= 6
        d.text((960, 500), big, font=mv.find_font(None, size), fill=(255, 252, 244, 255), anchor="mm")
        d.text((960, 500 + size * .5 + 60), line, font=mv.find_font(None, 46), fill=(255, 252, 244, 255), anchor="mm")
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    glow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(12)).point(lambda v: int(v * .75)))
    glow.alpha_composite(im)
    glow.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", type=Path)
    ap.add_argument("music", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--title", required=True)
    ap.add_argument("--line", default="")
    ap.add_argument("--crf", default="24")
    ap.add_argument("--maxrate", type=int, default=3200, help="kb/s")
    ap.add_argument("--small", action="store_true", help="720p HEVC, under 400 MB an hour")
    ap.add_argument("--fit", type=float, help="with --small: keep the file under this many MB")
    ap.add_argument("--open", default="", help="number of the clip to begin with")
    ap.add_argument("--zoom", default="", help='clips to enlarge past black bars, as "name:1.2,name:1.2"')
    ap.add_argument("--seconds", type=float, help="stop early, for a test")
    a = ap.parse_args()
    clips = sorted(p for p in a.clips.iterdir() if p.suffix.lower() in VIDEO)
    zoom = dict((q.split(":")[0], float(q.split(":")[1])) for q in a.zoom.split(",") if q)
    a.out.mkdir(parents=True, exist_ok=True)
    total = probe_audio(a.music)
    total = min(total, a.seconds or total)
    frames = int(total * FPS)
    list_file = a.music.with_name(a.music.stem + " tracks.txt")
    marks = []
    if list_file.exists():
        for row in list_file.read_text(encoding="utf-8").splitlines():
            t, name = row.split(" ", 1)
            m, sec = t.split(":")
            marks.append((int(m) * 60 + int(sec), name))
    rate = min(2600, int(a.fit * 8000 / total * .985 - 165)) if a.fit else 750
    enc = ["-c:v", "libx264", "-preset", "veryfast", "-crf", a.crf, "-maxrate", f"{a.maxrate}k", "-bufsize", f"{a.maxrate * 2}k", "-bf", "0", "-g", "90",
           "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-video_track_timescale", "15360"]
    if a.small:
        enc = ["-c:v", "libx265", "-preset", "fast", "-tag:v", "hvc1", "-crf", "22" if a.fit else "26", "-g", "90", "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709",
               "-color_trc", "bt709", "-video_track_timescale", "15360", "-x265-params", f"log-level=error:bframes=0:vbv-maxrate={rate}:vbv-bufsize={int(rate * 1.3)}:open-gop=0"]
    with tempfile.TemporaryDirectory(dir=a.out) as tmp:
        tmp = Path(tmp)
        cache = a.out / ".clips"
        cache.mkdir(exist_ok=True)
        shots = []                                              # (file, frames, source clip)
        for k, c in enumerate(clips):
            d, _, transfer = probe(c)
            z = next((v for q, v in zoom.items() if q in c.name), 1.0)
            pre = "zscale=t=linear:npl=100,tonemap=hable:desat=0,zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p," if transfer in ("arib-std-b67", "smpte2084") else ""
            pieces = max(1, int(np.ceil(d / LONGEST)))
            for q in range(pieces):
                f = cache / f"{c.stem.split('-', 1)[-1]}_{q}of{pieces}_{z}.mp4"
                if f.exists():
                    n = count(f)
                    if n > 2 * FADE + 15:
                        shots.append((f, n, k))
                    continue
                run(["-ss", f"{d / pieces * q:.3f}", "-t", f"{d / pieces:.3f}", "-i", c, "-an", "-vf",
                     f"{pre}fps={FPS},scale={int(1920 * z)}:{int(1080 * z)}:force_original_aspect_ratio=increase:flags=bicubic,crop=1920:1080,setsar=1,format=yuv420p",
                     "-c:v", "libx264", "-preset", "ultrafast", "-crf", "15", "-g", "15", tmp / "new.mp4"])
                (tmp / "new.mp4").replace(f)
                n = count(f)
                if n > 2 * FADE + 15:
                    shots.append((f, n, k))
        if not shots:
            raise SystemExit("No clip was long enough (at least 4 seconds).")
        rng = random.Random(5)
        run_of = []                                             # four different shuffles, never the same place twice in a row
        for _ in range(4):
            bag = shots[:]
            rng.shuffle(bag)
            if a.open and not run_of:                           # begin with the best shot
                run_of.append(bag.pop(next(x for x in range(len(bag)) if clips[bag[x][2]].name.startswith(a.open))))
            while bag:
                spot = next((x for x in range(len(bag)) if not run_of or bag[x][2] != run_of[-1][2]), 0)
                run_of.append(bag.pop(spot))
        order, length = [], 0
        while length < frames + 100:                            # then round again, so every dissolve is reused
            for item in run_of:
                order.append(item)
                length += item[1] - FADE
        pieces, at = [], 0                                      # (kind, first, second, start, frames)
        for x, (f, n, _) in enumerate(order[:-1]):
            head = 0 if x == 0 else FADE
            pieces.append(("body", x, None, at, n - FADE - head, head))
            at += n - FADE - head
            pieces.append(("mix", x, x + 1, at, FADE, 0))
            at += FADE
            if at >= frames:
                break
        notes = [((a.title, a.line), False, 1.0, 9.0)]
        notes += [(nm, True, max(t, 10) + 1.0, max(t, 10) + 8.0) for t, nm in marks if t < total - 10]
        cards = []
        for x, (text, small, s0, s1) in enumerate(notes):
            label(text, small, tmp / f"n{x}.png")
            cards.append((tmp / f"n{x}.png", s0 * FPS, s1 * FPS))
        made, names = {}, []
        for x, (kind, p, q, start, n, head) in enumerate(pieces):
            n = min(n, frames - start)
            if n <= 0:
                break
            over = [c for c in cards if c[1] < start + n and c[2] > start]
            plain = not over and start > 0 and start + n < frames - 4 * FPS
            key = (kind, order[p][0], order[q][0] if q is not None else None, n, head)
            if plain and key in made:
                names.append(made[key])
                continue
            f = tmp / f"p{x:04d}.mp4"
            if kind == "body":
                inputs = ["-i", order[p][0]]
                graph = [f"[0:v]trim=start_frame={head}:end_frame={head + n},setpts=PTS-STARTPTS[v]"]
            else:
                total_a = order[p][1]
                inputs = ["-i", order[p][0], "-i", order[q][0]]
                graph = [f"[0:v]trim=start_frame={total_a - FADE}:end_frame={total_a},setpts=PTS-STARTPTS,settb=AVTB,fps={FPS}[a]",
                         f"[1:v]trim=start_frame=0:end_frame={FADE},setpts=PTS-STARTPTS,settb=AVTB,fps={FPS}[b]",
                         f"[a][b]xfade=transition=fade:duration={FADE / FPS}:offset=0[v]"]
            cur = "v"
            for y, (png, c0, c1) in enumerate(over):
                idx = len([v for v in inputs if v == "-i"])
                long = int(c1 - c0)
                y0, tall = (300, 460) if long > 7.5 * FPS else (916, 120)
                inputs += ["-loop", "1", "-framerate", str(FPS), "-t", str(long / FPS), "-i", png]
                graph.append(f"[{idx}:v]crop=1920:{tall}:0:{y0},format=yuva420p,fade=in:st=0:d=1:alpha=1,fade=out:st={long / FPS - 1}:d=1:alpha=1,"
                             f"trim=start_frame={max(0, int(start - c0))},setpts=PTS-STARTPTS+{max(0, int(c0 - start)) / FPS:.4f}/TB[c{y}]")
                graph.append(f"[{cur}][c{y}]overlay=0:{y0}:eof_action=pass[o{y}]")
                cur = f"o{y}"
            tail = ["format=yuv420p"]
            if start < 45:
                tail.insert(0, "fade=in:0:45")
            if start + n > frames - 4 * FPS:
                late = 10 + (frames - 4 * FPS - start) / FPS     # shifted by 10 s, because this fade can begin in an earlier piece
                tail.insert(0, f"setpts=PTS+10/TB,fade=t=out:st={late:.4f}:d=4,setpts=PTS-10/TB")
            if a.small:
                tail.append("scale=1280:720:flags=lanczos,hqdn3d=1:0.7:2:2")
            graph.append(f"[{cur}]{','.join(tail)}[out]")
            run([*inputs, "-filter_complex", ";".join(graph), "-map", "[out]", "-frames:v", n, "-r", FPS, *enc, f])
            if plain:
                made[key] = f
            names.append(f)
            if x % 40 == 0:
                print(f"  {start / FPS / 60:.0f} of {total / 60:.0f} minutes", flush=True)
        (tmp / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in names))
        final = a.out / f"{mv.slug(a.title)}.mp4"
        run(["-f", "concat", "-i", tmp / "list.txt", "-i", a.music, "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", ("160k" if a.fit else "128k") if a.small else "256k",
             "-t", f"{total:.3f}", "-movflags", "+faststart", tmp / "done.mp4"])
        (tmp / "done.mp4").replace(final)
    chapters = "\n".join(f"{t // 60}:{t % 60:02d} {n}" for t, n in marks if t < total)
    (a.out / f"{mv.slug(a.title)} details.txt").write_text(f"{a.title}\n\n{a.line}\n\n{chapters}\n", encoding="utf-8")
    print("Done", final, flush=True)


def probe_audio(path):
    return float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                                capture_output=True, text=True, check=True).stdout)


def count(path):
    return int(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries", "stream=nb_read_packets", "-of", "csv=p=0", str(path)],
                              capture_output=True, text=True, check=True).stdout.strip().strip(","))


if __name__ == "__main__":
    main()
