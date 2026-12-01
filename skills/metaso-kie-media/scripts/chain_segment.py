#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""尾帧承接：取上一段最后一帧 → 上传 → 当下一段首帧生成 → 下载。

用法：
  python3 chain_segment.py PREV.mp4 PROMPT.txt OUT.mp4 [--model seedance-2.5]
      [--resolution 720p] [--duration 5] [--keep-frame FRAME.png]

为何不用 --ratio 16:9：Seedance 首尾帧模式只收 adaptive，画幅由首帧图自带。
为何 --duration 默认 5：5 秒一节是默认颗粒，错了只赔一节。
"""
import argparse, json, os, re, subprocess, sys

CLI_DIR = "/Users/apple/opt/guan/autodl_api"
UPLOAD = "https://kieai.redpandaai.co/api/file-stream-upload"


def kie_key():
    """从 ~/.zshrc 抽 key。不要用 `zsh -ic`：用户的 .zshrc 有 conda init，会抛错并污染 stdout。"""
    for line in open(os.path.expanduser("~/.zshrc"), encoding="utf-8", errors="ignore"):
        if line.startswith("export KIE_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    sys.exit("KIE_API_KEY not found in ~/.zshrc")


def load_env():
    """CLI 自己不读 .env，必须显式写进环境变量。"""
    p = os.path.join(CLI_DIR, ".env")
    for line in open(p, encoding="utf-8"):
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("prev")
    ap.add_argument("prompt_file")
    ap.add_argument("out")
    ap.add_argument("--model", default="seedance-2.5")
    ap.add_argument("--resolution", default="720p")
    ap.add_argument("--duration", default="5")
    ap.add_argument("--keep-frame", default=None, help="尾帧保存路径（默认放 out 同目录）")
    a = ap.parse_args()

    key = kie_key()
    load_env()

    frame = a.keep_frame or os.path.join(
        os.path.dirname(os.path.abspath(a.out)),
        os.path.splitext(os.path.basename(a.prev))[0] + "-尾帧.png")

    # 1 取尾帧（-sseof 取最后 ~0.08s 的第一帧，稳过 -s 直接给片尾）
    r = run(["ffmpeg", "-v", "error", "-y", "-sseof", "-0.08", "-i", a.prev,
             "-frames:v", "1", frame])
    if r.returncode or not os.path.exists(frame):
        sys.exit("extract last frame failed: " + r.stderr[-300:])
    print("tail frame:", frame)

    # 2 上传换公开 URL（i2i / 首帧只收公开 HTTPS，域名不是 api.kie.ai）
    up = run(["curl", "-s", "-X", "POST", UPLOAD, "-H", f"Authorization: Bearer {key}",
              "-F", f"file=@{frame}", "-F", "uploadPath=images/user-uploads",
              "-F", f"fileName={os.path.basename(frame)}"])
    try:
        url = json.loads(up.stdout)["data"]["downloadUrl"]
    except Exception:
        sys.exit("upload failed: " + up.stdout[:300])

    # 3 生成（--wait 一体完成；失败不要重提，复用 task id）
    before = json.loads(run(["python3", "-m", "metaso_h3", "balance"], cwd=CLI_DIR).stdout)["balance"]
    prompt = open(a.prompt_file, encoding="utf-8").read().strip()
    r = run(["python3", "-m", "metaso_h3", "create", "--model", a.model,
             "--prompt", prompt, "--first-frame", url,
             "--resolution", a.resolution, "--duration", a.duration,
             "--ratio", "adaptive", "--wait", "--output", a.out], cwd=CLI_DIR)
    if not os.path.exists(a.out):
        sys.exit("create failed: " + (r.stderr or r.stdout)[-600:])

    after = json.loads(run(["python3", "-m", "metaso_h3", "balance"], cwd=CLI_DIR).stdout)["balance"]
    print("saved:", a.out, os.path.getsize(a.out))
    print(f"credits: {before - after:.1f}  balance: {after}")


if __name__ == "__main__":
    main()
