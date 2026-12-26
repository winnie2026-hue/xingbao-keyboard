# -*- coding: utf-8 -*-
"""只读：列出表情库里码不在中文词占用集合的条目，供人工判定是否废弃旧码。"""
from pathlib import Path
from collections import defaultdict
import re

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "xingbao.emoji.dict.yaml"
ALIVE_TABLES = ("user", "danzi", "wxw", "cizu", "chaojizici", "yingwen", "fuhao")
FLAG_RE = re.compile("[\U0001F1E6-\U0001F1FF]{2}")

alive = set()
for table in ALIVE_TABLES:
    f = ROOT / f"xingbao.{table}.dict.yaml"
    if not f.exists(): continue
    body = f.read_text(encoding="utf-8-sig").split("...", 1)[1]
    for line in body.splitlines():
        if "\t" in line and not line.lstrip().startswith("#"):
            alive.add(line.split("\t")[1])

body = SRC.read_text(encoding="utf-8-sig").split("...", 1)[1]
not_alive = defaultdict(list)
for line in body.splitlines():
    if "\t" not in line or line.lstrip().startswith("#"): continue
    v, c = line.split("\t")[:2]
    if FLAG_RE.search(v): continue
    if c not in alive:
        not_alive[c].append(v)

print(f"不在 alive 的表情码: {len(not_alive)} 个，条目 {sum(len(v) for v in not_alive.values())}\n")
for c, vs in sorted(not_alive.items(), key=lambda kv: -len(kv[1])):
    print(f"  {c}: {vs}")
