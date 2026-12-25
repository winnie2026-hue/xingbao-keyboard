"""校验 same_code_first.txt（同码候选优先表）与当前词库是否一致。

检查项：
1. 每行必须是「码<TAB>词」两个字段，码只能是小写字母；
2. 该词必须在 cizu 里存在；
3. 该词必须真的有这个码（否则优先表挂空）；
4. 该码下必须不止这一个词（单打独斗的码不需要优先表）；
5. 同一个码里同一个词不能重复登记；
6. 与 candidate_order.txt 冲突时提示（优先表要求该词留在此码，调频记录却把它搬走）；
7. **行序必须已经按表排好**（表内词得是该码段最前面的几行、且顺序与表一致），
   否则说明跑完 reorder_* 后忘了跑 tools/apply_same_code_first.py。

用法：python tools/verify_same_code_first.py
退出码：0 全部通过（或没有记录）；1 发现不一致。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PINS = ROOT / "same_code_first.txt"
ORDER = ROOT / "candidate_order.txt"
CIZU = ROOT / "xingbao.cizu.dict.yaml"


def load_cizu():
    codes = {}
    word_codes = {}
    order = {}
    for line in CIZU.read_text(encoding="utf-8-sig").splitlines():
        if "\t" in line and not line.startswith("#"):
            parts = line.split("\t")
            word, code = parts[0], parts[1]
            codes.setdefault(code, set()).add(word)
            word_codes.setdefault(word, set()).add(code)
            order.setdefault(code, []).append(word)
    return codes, word_codes, order


def load_pins():
    rows = []
    if not PINS.exists():
        return rows
    for no, line in enumerate(PINS.read_text(encoding="utf-8-sig").splitlines(), 1):
        line = line.rstrip("\r")
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        rows.append((no, line))
    return rows


def load_orders():
    """candidate_order.txt 的 (词, 原码) 对，用于冲突提示。"""
    out = set()
    if not ORDER.exists():
        return out
    for line in ORDER.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) >= 2:
            out.add((parts[0], parts[1]))
    return out


def main() -> int:
    codes, word_codes, order = load_cizu()
    orders = load_orders()
    problems, warnings = [], []
    seen = set()
    pinned_by_code = {}
    checked = 0

    for no, line in load_pins():
        parts = line.split("\t")
        if len(parts) != 2 or not parts[0] or not parts[1]:
            problems.append((no, line, "字段不是「码<TAB>词」两个"))
            continue
        checked += 1
        code, word = parts[0].strip(), parts[1].strip()
        if not re.fullmatch(r"[a-z]+", code):
            problems.append((no, word, f"码 {code} 含非小写字母"))
            continue
        if word not in word_codes:
            problems.append((no, word, "词库里没有这个词"))
            continue
        if code not in word_codes[word]:
            problems.append((no, word, f"该词的码里没有 {code}（是 {sorted(word_codes[word])}）"))
            continue
        others = {w for w in codes.get(code, set()) if w != word}
        if not others:
            # 新口径：同基码的兄弟词可能已加形码（如 tyms 同码 / tymso 痛骂）
            siblings = {w for c2, ws in codes.items() for w in ws
                        if c2[:len(code)] == code and c2 != code}
            if not siblings:
                problems.append((no, word, f"{code} 上只有它自己，不需要优先表"))
        if (code, word) in seen:
            problems.append((no, word, f"{code} 重复登记"))
        seen.add((code, word))
        pinned_by_code.setdefault(code, []).append((no, word))
        if (word, code) in orders:
            warnings.append((no, word, f"candidate_order.txt 正把 {word} 从 {code} 搬走，两表冲突"))

    for code, pins in pinned_by_code.items():
        want = [w for _, w in pins]
        actual = order.get(code, [])[:len(want)]
        if actual != want:
            problems.append((pins[0][0], "/".join(want),
                             f"{code} 行序未按表排（当前段首是 {'/'.join(actual)}）；"
                             f"跑 python tools/apply_same_code_first.py --write"))

    print(f"记录 {checked} 条；问题 {len(problems)} 条；冲突提示 {len(warnings)} 条")
    for no, word, msg in problems[:40]:
        print(f"  第{no}行 {word}：{msg}")
    for no, word, msg in warnings[:20]:
        print(f"  提示 第{no}行 {word}：{msg}")
    if problems:
        return 1
    print("PASS: 同码优先表与词库一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
