# -*- coding: utf-8 -*-
"""落库前校验：34 条核定新词。dry-run 不写文件。

每条 (词, 最终码)。规则：
- 查重：词不在 7 张静态/动态表；
- 基础码长度与字数匹配（2→4, 3→3, 4→4）；
- 基础码 ∈ encode 标准结果；
- 形码后缀必须是单字库真实首根（合法）；
- 给定码与现有占用共存允许，单列出来。
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import ACTIVE_TABLES, ROOT, entries, encode
import xingbao_roots as roots

# (词, 最终码) —— 按 review_new_phrases.py 核定结论
ROWS = [
    # 二字词（裸码 / 共存退裸码 / 改码）
    ("耐脏", "nhzp"), ("上墙", "epqx"), ("打眼", "dsyf"), ("打入", "dsrj"),
    ("装上", "fxep"), ("原状", "ytfx"), ("待机", "dhjk"), ("售卖", "edmh"),
    ("那你", "nsnk"), ("快被", "kgbw"), ("浅聊", "qmlc"), ("聊得", "lcde"),
    ("告了", "gzle"), ("前司", "qmsk"), ("做吧", "zlbs"), ("大只", "dsfk"),
    ("钻孔", "ztky"), ("枪毙", "qxbkv"), ("简约", "jmyh"),
    # 三字词
    ("那倒是", "nde"), ("你这里", "nfl"), ("膨胀钉", "pqd"), ("墙中", "qxfy"),
    ("住一起", "qyq"), ("分享欲", "fxy"), ("拿回来", "nhl"), ("不适合", "beh"),
    ("染色体", "rst"), ("做家务", "zjw"), ("发消息", "fxx"), ("这一年", "fyn"),
    # 四字词
    ("互不打扰", "hbdr"), ("房租水电", "fzed"), ("母系社会", "mxeh"),
]

# 人工拼音（pinyin_simp 查不到的口语/私人词）
MANUAL_PINYIN = {
    "耐脏": ["nai", "zang"], "那倒是": ["na", "dao", "shi"], "你这里": ["ni", "zhe", "li"],
    "上墙": ["shang", "qiang"], "打眼": ["da", "yan"], "膨胀钉": ["peng", "zhang", "ding"],
    "墙中": ["qiang", "zhong"], "那你": ["na", "ni"], "快被": ["kuai", "bei"],
    "浅聊": ["qian", "liao"], "告了": ["gao", "le"], "前司": ["qian", "si"],
    "互不打扰": ["hu", "bu", "da", "rao"], "原状": ["yuan", "zhuang"],
    "大只": ["da", "zhi"], "住一起": ["zhu", "yi", "qi"], "分享欲": ["fen", "xiang", "yu"],
    "拿回来": ["na", "hui", "lai"], "房租水电": ["fang", "zu", "shui", "dian"],
    "做吧": ["zuo", "ba"], "不适合": ["bu", "shi", "he"], "做家务": ["zuo", "jia", "wu"],
    "发消息": ["fa", "xiao", "xi"], "这一年": ["zhe", "yi", "nian"], "母系社会": ["mu", "xi", "she", "hui"],
}


def base_len(text):
    return 4 if len(text) == 2 else (3 if len(text) == 3 else 4)


def main():
    existing_words, existing_codes = {}, {}
    for name in ACTIVE_TABLES:
        for f in entries(ROOT / name):
            if len(f) >= 2:
                existing_words.setdefault(f[0], []).append(f[1])
                existing_codes.setdefault(f[1], set()).add(f[0])

    pinyin = {}
    for f in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(f) >= 2:
            pinyin.setdefault(f[0], f[1].split())

    problems = []
    for text, code in ROWS:
        bl = base_len(text)
        base, suf = code[:bl], code[bl:]
        if text in existing_words:
            problems.append(f"重复 {text} 已存在 {existing_words[text]}")
            continue
        syl = pinyin.get(text) or MANUAL_PINYIN.get(text)
        if not syl:
            problems.append(f"无读音 {text}")
            continue
        bases = encode(text, syl)
        if base not in bases:
            problems.append(f"基础码不符 {text} 给 {base} 标准 {bases}")
            continue
        if suf:
            s0 = roots.letter(text[0])
            if suf[0] != s0:
                problems.append(f"后缀首根不符 {text} 后缀 {suf[0]} 首根 {s0}")
        clash = sorted(existing_codes.get(code, set()))
        if clash:
            print(f"共存 {text} {code} 与现有 {clash} 同码")
        print(f"OK   {text}\t{code}\tbase={base} suf='{suf}'")

    print("\n==== 问题 ====")
    for p in problems:
        print("!", p)
    print(f"共 {len(ROWS)} 条；问题 {len(problems)} 条")


LABEL = {2: "两字", 3: "三字", 4: "四字"}


def _pair_regions(lines):
    """按 #region 标签顺序配对，返回 {字数: (header_idx, endregion_idx)}（0 基）。"""
    pairs, open_header = {}, None
    for i, l in enumerate(lines):
        if l.startswith("#region 两字"):
            open_header = (2, i)
        elif l.startswith("#region 三字"):
            open_header = (3, i)
        elif l.startswith("#region 四字"):
            open_header = (4, i)
        elif l.startswith("#endregion") and open_header:
            n, h = open_header
            pairs[n] = (h, i)
            open_header = None
    return pairs


def _entry_count(lines, h, e):
    return sum(1 for l in lines[h + 1:e] if l.strip() and not l.startswith("#") and "\t" in l)


def write():
    path = ROOT / "xingbao.cizu.dict.yaml"
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    pairs = _pair_regions(lines)
    groups = {2: [], 3: [], 4: []}
    for text, code in ROWS:
        groups[len(text)].append(f"{text}\t{code}")

    # 从后往前插，避免行号位移；每条都插到该 region 的 endregion 前
    for n in (4, 3, 2):
        _, end = pairs[n]
        for row in reversed(groups[n]):
            lines.insert(end, row)

    # 插入后重新统计并更新 region 条数注释
    pairs = _pair_regions(lines)
    for n, (h, e) in pairs.items():
        if n in LABEL:
            lines[h] = f"#region {LABEL[n]}词（{_entry_count(lines, h, e)} 条）"

    # bump 版本号
    for i, l in enumerate(lines):
        if l.startswith("version:"):
            lines[i] = 'version: "2026.12.23.2"'
            break

    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"WROTE 二字 {len(groups[2])} 三字 {len(groups[3])} 四字 {len(groups[4])}")


if __name__ == "__main__":
    if "--write" in sys.argv:
        write()
    else:
        main()
