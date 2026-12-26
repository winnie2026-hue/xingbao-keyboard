# -*- coding: utf-8 -*-
"""只读校验清理后的 biaoqing：残留类别、重复行、分类计数。"""
from pathlib import Path
import re, emoji
from collections import Counter

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "xingbao.emoji.dict.yaml"
FLAG_RE = re.compile("[\U0001F1E6-\U0001F1FF]{2}")

text = SRC.read_text(encoding="utf-8-sig")
body = text.split("...", 1)[1]
rows = []
for line in body.splitlines():
    if "\t" in line and not line.lstrip().startswith("#"):
        rows.append(tuple(line.split("\t")[:2]))

print(f"词条行: {len(rows)}")
print(f"完全重复行组: {sum(n-1 for n in Counter(rows).values() if n>1)}")

abbr = [r for r in rows if FLAG_RE.search(r[0]) and re.match(r"^[A-Za-z]{2}", r[0])]
print(f"残留缩写+旗: {len(abbr)}")
flags = [r for r in rows if FLAG_RE.search(r[0])]
print(f"裸旗条目: {len(flags)}")

def bad(text):
    cps = [ord(c) for c in text]
    drops = [0x1F000,0x1F02F,0x1F0A0,0x1F0FF,0x1F200,0x1F2FF,
             0x2648,0x2653,0x265F,0x2660,0x2667]
    for lo,hi in [(0x1F000,0x1F02F),(0x1F0A0,0x1F0FF),(0x1F200,0x1F2FF)]:
        if any(lo<=c<=hi for c in cps): return f"区块{lo:X}"
    if any(0x2648<=c<=0x2653 or c==0x265F or 0x2660<=c<=0x2667 for c in cps): return "花色/星座"
    return None

bad_rows = [(v,c,bad(v)) for v,c in rows if bad(v)]
print(f"应删区块残留: {len(bad_rows)}")
for v,c,r in bad_rows[:30]:
    print("   ", r, repr(v), c)

# 颜文字（非 emoji、含部件）
KAO = set("()[]（）〔〕【】^´｀ω▽∀ノ・*°≥≤─╯╰╮╭зεзлﻌ◉Дᴗᴥ⊃˘ᴛ⊙ϖ")
kao = [v for v,c in rows if not emoji.emoji_list(v) and any(x in KAO for x in v) and not re.search(r"[一-鿿]", v)]
print(f"颜文字条目: {len(kao)}")
