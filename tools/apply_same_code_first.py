# -*- coding: utf-8 -*-
"""把 same_code_first.txt 的置顶顺序落到 cizu 行序上。

为什么需要这一步：星宝 `sort: original`，候选顺序只看行序；
同码段里想让某个词排最前，除了词频就只能靠行序。
本脚本按表把登记词搬到该码段段首（表中顺序），其余行保持原相对顺序。

- 只动「码段内的行序」，不改码、不改词频、不删词。
- 幂等：已排好的段不会被再次改动。
- 必须在 reorder_samecode_block.py / reorder_family.py / normalize_shape.py
  之后运行（那几个脚本按词频排，会把置顶词挪回去）。

用法：python tools/apply_same_code_first.py [--write]
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CIZU = ROOT / "xingbao.cizu.dict.yaml"
PINS = ROOT / "same_code_first.txt"


def load_pins():
    pins = {}
    if not PINS.exists():
        return pins
    for line in PINS.read_text(encoding="utf-8-sig").splitlines():
        line = line.rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) == 2 and parts[0] and parts[1]:
            pins.setdefault(parts[0].strip(), []).append(parts[1].strip())
    return pins


def main() -> int:
    write = "--write" in sys.argv
    pins = load_pins()
    if not pins:
        print("优先表为空，无需处理")
        return 0

    lines = CIZU.read_text(encoding="utf-8").split("\n")
    moved = []
    problems = []

    i = 0
    while i < len(lines):
        line = lines[i]
        if line.startswith("#") or "\t" not in line:
            i += 1
            continue
        code = line.split("\t")[1]
        j = i
        while j < len(lines) and not lines[j].startswith("#") and "\t" in lines[j] \
                and lines[j].split("\t")[1] == code:
            j += 1
        seg = lines[i:j]
        want = pins.get(code)
        if want:
            words = [s.split("\t")[0] for s in seg]
            missing = [w for w in want if w not in words]
            if missing:
                problems.append((code, missing, "该码段里找不到这些词"))
            else:
                head = [next(s for s in seg if s.split("\t")[0] == w) for w in want]
                rest = [s for s in seg if s.split("\t")[0] not in want]
                new = head + rest
                if new != seg:
                    moved.append((code, [s.split("\t")[0] for s in new],
                                  [s.split("\t")[0] for s in seg]))
                    lines[i:j] = new
        i = j

    print(f"优先表 {sum(len(v) for v in pins.values())} 条 / {len(pins)} 个码；本次需要移动 {len(moved)} 个码段")
    for code, new, old in moved:
        print(f"  {code}: {' → '.join(old[:4])}  ⇒  {' → '.join(new[:4])}")
    for code, miss, msg in problems:
        print(f"  !! {code}: {msg} {miss}")

    if problems:
        print("有词在码段里找不到，先跑 tools/verify_same_code_first.py 查表")
        return 1

    if not moved:
        print("已是目标顺序，无需写盘")
        return 0
    if not write:
        print("dry-run（加 --write 落盘）")
        return 0
    CIZU.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print("WROTE", CIZU)
    return 0


if __name__ == "__main__":
    sys.exit(main())
