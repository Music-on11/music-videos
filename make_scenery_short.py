#!/usr/bin/env python3
"""Make a vertical Short from real scenery clips, cutting on the beat.

    python make_scenery_short.py clips_folder song.wav out.mp4 --hook "Turn the volume up" --line "Falling Water" --at 330 --cut 4.5 [--shots 5] [--order 08,05,07]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import make_music_video as mv
from make_scenery import VIDEO, probe

W, H = 1080, 1920


def card(hook, line, path):
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    words, size = hook.split(), 118
    while True:
        f = mv.find_font(None, size)
        splits = [[hook]] + [[" ".join(words[:k]), " ".join(words[k:])] for k in range(1, len(words))]
        rows = min(splits[1:] if d.textlength(hook, font=f) > 900 and len(splits) > 1 else splits[:1], key=lambda q: max(d.textlength(v, font=f) for v in q))
        if max(d.textlength(q, font=f) for q in rows) <= 900:
            break
        size -= 4
    y = 420
    for q in rows:
        d.text((W / 2, y), q, font=f, fill=(255, 252, 244, 255), anchor="mm")
        y += int(size * 1.14)
    d.text((W / 2, y + 6), line, font=mv.find_font(None, 46), fill=(255, 252, 244, 255), anchor="mm")
    glow = Image.new("RGBA", im.size, (0, 0, 0, 0))
    glow.putalpha(im.getchannel("A").filter(ImageFilter.GaussianBlur(18)).point(lambda v: min(255, int(v * 1.3))))
    glow.alpha_composite(im)
    glow.save(path)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("clips", type=Path)
    ap.add_argument("song", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--hook", required=True)
    ap.add_argument("--line", required=True)
    ap.add_argument("--at", type=float, required=True)
    ap.add_argument("--cut", type=float, required=True)
    ap.add_argument("--order", required=True, help="clip numbers, optionally with where to crop: 08:.4,05,07")
    a = ap.parse_args()
    a.out.parent.mkdir(parents=True, exist_ok=True)
    files = sorted(p for p in a.clips.iterdir() if p.suffix.lower() in VIDEO)
    picks = [(q.split(":")[0], float((q.split(":") + [".5"])[1])) for q in a.order.split(",")]
    n = round(a.cut * 30)
    total = n * len(picks) / 30
    with tempfile.TemporaryDirectory(dir=a.out.parent) as tmp:
        tmp = Path(tmp)
        card(a.hook, a.line, tmp / "card.png")
        inputs, graph = [], []
        for k, (num, side) in enumerate(picks):
            clip = next(p for p in files if p.name.startswith(num))
            d, _, _ = probe(clip)
            need = n / 30 + .1
            if d < need:
                raise SystemExit(f"{clip.name} is only {d:.1f} s")
            inputs += ["-ss", f"{(d - need) / 2:.3f}", "-t", f"{need:.3f}", "-i", str(clip)]
            graph.append(f"[{k}:v]fps=30,scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos,crop={W}:{H}:(iw-{W})*{side}:(ih-{H})/2,setsar=1,format=yuv420p,"
                         f"tpad=stop=-1:stop_mode=clone,trim=end_frame={n},setpts=PTS-STARTPTS[v{k}]")
        m = len(picks)
        graph.append("".join(f"[v{k}]" for k in range(m)) + f"concat=n={m}:v=1[base]")
        graph.append(f"[base][{m}:v]overlay=0:0:shortest=1,format=yuv420p[out]")
        subprocess.run([mv.ffmpeg_path(), "-v", "error", "-y", *inputs, "-loop", "1", "-framerate", "30", "-i", str(tmp / "card.png"), "-ss", str(a.at), "-t", f"{total:.3f}", "-i", str(a.song),
                        "-filter_complex", ";".join(graph), "-map", "[out]", "-map", f"{m + 1}:a", "-frames:v", str(n * m), "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-maxrate", "9M", "-bufsize", "18M",
                        "-g", "60", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-af", f"afade=t=in:d=0.05,afade=t=out:st={total - .4:.3f}:d=0.4", "-c:a", "aac", "-b:a", "256k", "-ar", "48000",
                        "-movflags", "+faststart", str(tmp / "o.mp4")], check=True)
        (tmp / "o.mp4").replace(a.out)
    print("Done", a.out.name, f"{total:.1f}s")


if __name__ == "__main__":
    main()
