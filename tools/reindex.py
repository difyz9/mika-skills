#!/usr/bin/env python3
"""从 skills/*/SKILL.md 重新生成 index.json（name/display/description 取头部，sha256 取文件字节）。"""
import hashlib
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
FRONT = re.compile(r"^---\n(.*?)\n---\n", re.S)


def field(front: str, key: str) -> str:
    m = re.search(rf"^{key}:\s*(.+)$", front, re.M)
    if not m:
        raise SystemExit(f"{key} missing in front matter")
    return m.group(1).strip()


def main() -> int:
    skills = []
    for f in sorted((ROOT / "skills").glob("*/SKILL.md")):
        raw = f.read_bytes()
        text = raw.decode("utf-8")
        m = FRONT.match(text)
        if not m:
            raise SystemExit(f"{f}: no front matter")
        skills.append(
            {
                "name": field(m.group(1), "name"),
                "display": field(m.group(1), "display"),
                "description": field(m.group(1), "description"),
                "sha256": hashlib.sha256(raw).hexdigest(),
            }
        )
        if skills[-1]["name"] != f.parent.name:
            raise SystemExit(f"{f}: name {skills[-1]['name']!r} != directory {f.parent.name!r}")
    (ROOT / "index.json").write_text(
        json.dumps({"version": 1, "skills": skills}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"index.json: {len(skills)} skill(s)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
