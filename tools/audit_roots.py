"""只读全库形码/基础码审计：形码来源只取单字库真实字根，不用笔画反查码。

用法：
    python tools/audit_roots.py                 # 汇总
    python tools/audit_roots.py --csv out.csv   # 明细
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import ROOT, double_codes, entries  # noqa: E402

HAN = re.compile(r"^[\u3400-\u9fff]+$")
ROOT_LETTERS = set("viuoa")
TABLES = ("xingbao.user.dict.yaml", "xingbao.danzi.dict.yaml", "xingbao.wxw.dict.yaml",
          "xingbao.cizu.dict.yaml", "xingbao.fuhao.dict.yaml", "xingbao.biaoqing.dict.yaml",
          "xingbao.chaojizici.dict.yaml", "xingbao.yingwen.dict.yaml")
PROTECTED_REGIONS = ("核心词库", "口语功能词", "日常高频短语", "日常语气与应答",
                     "聊天高频短词", "五笔词库补拼音码", "国家，来源")
FUNCTION_CODES = {"dje", "jnr", "rq", "nl", "eo", "ej", "xq", "nylk"}


def root_table():
    """(字, 双拼2位) -> 首字根首字母；只有单字库真实字根，不做任何兜底。"""
    per_reading, per_char = {}, defaultdict(set)
    outliers = []
    for word, code in entries(ROOT / "xingbao.danzi.dict.yaml"):
        if len(word) != 1 or len(code) < 3:
            continue
        letter = code[2]
        if letter not in ROOT_LETTERS:
            outliers.append((word, code))
            continue
        per_reading.setdefault((word, code[:2]), letter)
        per_char[word].add(letter)
    for word, letters in per_char.items():
        if len(letters) == 1:
            per_reading.setdefault((word, None), next(iter(letters)))
    return per_reading, outliers


def readings_table():
    words, chars = defaultdict(list), {}
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 2:
            continue
        text, syl = fields[0], tuple(fields[1].split())
        weight = int(fields[2]) if len(fields) > 2 and fields[2].isdigit() else 0
        if len(syl) != len(text):
            continue
        if len(text) == 1:
            if text not in chars or weight > chars[text][1]:
                chars[text] = (syl[0], weight)
        elif HAN.fullmatch(text):
            if syl not in words[text]:
                words[text].append(syl)
    return words, chars


def shape_letters(ch, dbl, roots):
    s = roots.get((ch, dbl))
    return s if s else roots.get((ch, None))


def analyse_word(word, roots, word_ready, char_ready):
    options = word_ready.get(word)
    if not options and all(ch in char_ready for ch in word):
        options = [tuple(char_ready[ch][0] for ch in word)]
    bases, shapes = set(), set()
    for syl in options or ():
        try:
            sounds = [double_codes(s) for s in syl]
        except KeyError:
            continue
        if len(word) == 2:
            cand = [a + b for a in sounds[0] for b in sounds[1]]
        elif len(word) == 3:
            cand = [a[0] + b[0] + c[0] for a in sounds[0] for b in sounds[1] for c in sounds[2]]
        else:
            cand = [a[0] + b[0] + c[0] + d[0] for a in sounds[0] for b in sounds[1]
                    for c in sounds[2] for d in sounds[3]]
        bases.update(cand)
        s0 = {shape_letters(word[0], a, roots) for a in sounds[0]} - {None}
        s1 = {shape_letters(word[1], b, roots) for b in sounds[1]} - {None}
        for x in s0:
            shapes.add(x)
            for y in s1:
                shapes.add(x + y)
    return bases, shapes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", type=Path)
    args = ap.parse_args()

    roots, outliers = root_table()
    word_ready, char_ready = readings_table()

    groups = defaultdict(list)
    rows = []
    region = ""
    for line in (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("#region"):
            region = line
        elif line.startswith("#endregion"):
            region = ""
        elif "\t" in line and not line.startswith("#"):
            w, c = line.split("\t")[:2]
            groups[c].append(w)
            rows.append((w, c, region))

    stats = Counter()
    detail = []
    for word, code, reg in rows:
        if not HAN.fullmatch(word):
            stats["非汉字跳过"] += 1
            continue
        n = 4 if len(word) == 2 else len(word)
        if len(code) < n:
            stats["短于基础码(固定/特殊码)"] += 1
            detail.append((word, code, "特殊码", "", reg))
            continue
        base, tail = code[:n], code[n:]
        bases, shapes = analyse_word(word, roots, word_ready, char_ready)
        if not bases:
            stats["无读音证据"] += 1
            detail.append((word, code, "无读音证据", "", reg))
            continue
        if base not in bases:
            stats["基础码不符"] += 1
            detail.append((word, code, "基础码不符", "/".join(sorted(bases)[:4]), reg))
            continue
        if not tail:
            others = {x for x in groups[base] if x != word}
            if others:
                stats["同码共存(未补形码)"] += 1
                detail.append((word, code, "同码共存", "、".join(sorted(others)[:4]), reg))
            else:
                stats["基础码正确"] += 1
            continue
        if not shapes:
            stats["缺字根证据(有尾码)"] += 1
            detail.append((word, code, "缺字根证据", "", reg))
            continue
        if tail in shapes:
            stats["形码正确"] += 1
        else:
            expect = sorted(shapes, key=lambda x: (len(x), x))
            stats["形码不符"] += 1
            detail.append((word, code, "形码不符", "/".join(base + s for s in expect[:4]), reg))

    print("单字字根异常(不在 viuoa):", len(outliers))
    for item in outliers[:10]:
        print("  ", item)
    for k, v in stats.most_common():
        print(f"{k}\t{v}")
    if args.csv:
        with args.csv.open("w", encoding="utf-8-sig", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["词", "现编码", "分类", "按字根应为", "region"])
            wr.writerows(detail)
        print("CSV", args.csv)


if __name__ == "__main__":
    main()
