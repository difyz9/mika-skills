#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把多个片段拼成一条，自动裁掉后段的首帧（与上一段尾帧重复）。

用法:
  python3 concat_clips.py --out 连播.mp4 C1.mp4 C2.mp4 C3.mp4
  python3 concat_clips.py --out out.mp4 C1.mp4 C2.mp4 --fade 0.12

不加 --fade 就是硬接（尾帧接首帧的正确做法）；--fade 只在前景遮挡/甩镜接不上时才用。
"""
import argparse, json, os, subprocess, sys


def probe(p):
    r = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                        "-show_entries", "stream=width,height,r_frame_rate:format=duration",
                        "-of", "json", p], capture_output=True, text=True)
    d = json.loads(r.stdout)
    st = d["streams"][0]
    num, den = st["r_frame_rate"].split("/")
    fps = float(num) / float(den) if float(den) else 24.0
    has_a = bool(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a",
                                 "-show_entries", "stream=index", "-of", "csv=p=0", p],
                                capture_output=True, text=True).stdout.strip())
    return int(st["width"]), int(st["height"]), fps, has_a, float(d["format"]["duration"])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("clips", nargs="+")
    ap.add_argument("--out", required=True)
    ap.add_argument("--fade", type=float, default=0.0)
    a = ap.parse_args()

    inputs, filters, pads = [], [], []
    for i, p in enumerate(a.clips):
        if not os.path.exists(p):
            sys.exit(f"缺文件: {p}")
        w, h, fps, has_a, dur = probe(p)
        head = 0.0 if i == 0 else 1.0 / fps  # 后段裁掉 1 帧
        inputs += ["-i", p]
        filters.append(f"[{i}:v]trim=start={head:.4f},setpts=PTS-STARTPTS,fps={fps:.3f},"
                       f"scale={w}:{h}:flags=lanczos,setsar=1[v{i}]")
        if has_a:
            filters.append(f"[{i}:a]atrim=start={head:.4f},asetpts=PTS-STARTPTS,"
                           f"aresample=48000,aformat=channel_layouts=stereo[a{i}]")
        else:
            filters.append(f"anullsrc=r=48000:cl=stereo,atrim=0:{dur - head:.4f},"
                           f"asetpts=PTS-STARTPTS[a{i}]")
        pads.append(f"[v{i}][a{i}]")
    n = len(a.clips)
    filters.append("".join(pads) + f"concat=n={n}:v=1:a=1[vcat][acat]")
    tail = "[vcat]"
    if a.fade > 0:
        filters.append(f"[vcat]fade=t=in:st=0:d={a.fade:.2f}[vout]")
        tail = "[vout]"

    cmd = ["ffmpeg", "-y", "-v", "error"] + inputs + [
        "-filter_complex", ";".join(filters), "-map", tail, "-map", "[acat]",
        "-c:v", "libx264", "-crf", "18", "-preset", "medium", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", a.out]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        sys.exit("拼接失败：" + r.stderr[-500:])
    w, h, fps, has_a, dur = probe(a.out)
    print(json.dumps({"out": a.out, "duration": round(dur, 3), "size": os.path.getsize(a.out),
                      "w": w, "h": h, "clips": n}, ensure_ascii=False))


if __name__ == "__main__":
    main()
