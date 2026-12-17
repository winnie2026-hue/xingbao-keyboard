# -*- coding: utf-8 -*-
"""把用户自己的电子词典转成输入法查词用的分桶表。

用法：
    python tools/build_dict_buckets.py --src "D:\\词典\\ecdict.csv" --out "D:\\Rime\\cidian"
    python tools/build_dict_buckets.py --src a.tsv b.tsv --out out

支持的源格式（自动判断，不必指定）：
  1) ECDICT 风格 CSV：word,phonetic,definition,translation,...（有表头就行，按列名取）
  2) 任意两列文本：英文<TAB 或 逗号 或 空格>中文释义；无表头的 tsv/csv 也能吃
  3) 已经是 word<TAB>gloss 的纯文本

产出（--out 目录下）：
  ec/<前两字母>.tsv    英→中： word<TAB>释义
  ce/<首字码位%64>.tsv  中→英： 中文词<TAB>english1, english2, ...
  index.tsv            哨兵 + 统计，输入法靠它判断"词典装没装"

版权提醒：剑桥、牛津等商业词典只能生成到自己的用户目录，不要提交到仓库。
"""

import argparse
import csv
import os
import re
import sys
import time

CE_BUCKETS = 64

# 释义里这些尾巴多半是助词或词性残留，做中→英反查时没有意义
TAIL_NOISE = ("的", "了", "地", "得", "着", "把", "被", "使", "让", "来", "去")
# 释义开头的词性/领域标记
POS_RE = re.compile(
    r"^\s*(?:\[[^\]]{1,8}\]|\([^)]{1,8}\)|"
    r"(?:n|v|vt|vi|adj|adv|prep|conj|pron|num|art|int|aux|abbr|pl)\s*\.)\s*",
    re.I,
)
# 切分释义的分隔符
SPLIT_RE = re.compile(r"[；;，,、/|]+")
# 中文词块：2~6 个汉字（含少量常见非汉字词，如「○」不做要求）
ZH_CHUNK_RE = re.compile(r"^[\u4e00-\u9fff]{2,6}$")


def read_rows(path):
    """返回 (word, gloss) 迭代器。"""
    lower = path.lower()
    if lower.endswith(".csv"):
        with open(path, "r", encoding="utf-8-sig", errors="replace", newline="") as f:
            reader = csv.reader(f)
            rows = list(reader)
    else:
        with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
            rows = [line.rstrip("\r\n").split("\t") for line in f if line.strip()]

    if not rows:
        return

    header = [c.strip().lower() for c in rows[0]]
    start = 0
    w_idx, g_idx = 0, 1
    if "word" in header:
        w_idx = header.index("word")
        for name in ("translation", "gloss", "meaning", "释义"):
            if name in header:
                g_idx = header.index(name)
                break
        else:
            g_idx = w_idx + 1
        start = 1

    for row in rows[start:]:
        if len(row) <= max(w_idx, g_idx):
            continue
        word = (row[w_idx] or "").strip()
        gloss = (row[g_idx] or "").strip()
        if not word or not gloss:
            continue
        # Rime 词典的头部（---、name: english、version: "0.1"）没有 Tab，走到这里已被跳过
        if word in ("---", "...") or word.startswith("#"):
            continue
        if not re.match(r"^[A-Za-z][A-Za-z' -]*$", word):
            continue
        yield word, gloss


# ECDICT 派生的词库把音标写在最前面，例如 ['bilit] n. 兵舍 —— 音标里没有汉字，据此和 [计]／[医] 区分
PHONETIC_RE = re.compile(r"^\s*\[([^\]\n]{1,40})\]\s*")
# 括号里的补充说明对查词没用，还会切出一堆假词条
PAREN_RE = re.compile(r"[（(\[][^）)\]]{0,40}[）)\]]")


def clean_gloss(gloss):
    """压成一行、去掉音标与括号解释，长释义截断。"""
    # ECDICT 把多条义项用字面 \n 连在一起，先换成中文分号再整体压平
    text = gloss.replace("\\n", "；").replace("\n", "；")
    # 开头的音标（[ˈbilitɪŋ]）不含汉字，删掉；[计]／[医] 这种领域标记含汉字，留给后面过滤
    match = PHONETIC_RE.match(text)
    if match and not re.search(r"[\u4e00-\u9fff]", match.group(1)):
        text = text[match.end():]
    text = PAREN_RE.sub("", text)
    text = re.sub(r"\s+", " ", text).strip(" ；;，,")
    if len(text) > 120:
        text = text[:120].rstrip("；;，, ") + "…"
    return text


def zh_chunks(gloss):
    """从一条中文释义里切出可用于反查的中文词块。"""
    out = []
    for part in SPLIT_RE.split(gloss):
        chunk = POS_RE.sub("", part).strip()
        chunk = re.sub(r"^[…·\-\s]+|[…·\-\s]+$", "", chunk)
        if not chunk:
            continue
        if chunk.endswith(TAIL_NOISE):
            chunk = chunk[:-1]
        if ZH_CHUNK_RE.match(chunk):
            out.append(chunk)
    return out


def bucket_en(word):
    key = word.lower()[:2]
    if len(key) < 2 or not key.isalpha() or not key.isascii():
        return None
    return key


def bucket_ce(word):
    return "%02d" % (ord(word[0]) % CE_BUCKETS)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", nargs="+", required=True, help="源词典文件，可多个")
    ap.add_argument("--out", required=True, help="输出目录，通常是 RimeUserData/cidian")
    ap.add_argument("--max-en", type=int, default=0, help="英→中最多收多少词，0 为不限")
    ap.add_argument("--max-zh", type=int, default=0, help="中→英最多收多少词，0 为不限")
    args = ap.parse_args()

    ec = {}          # 前两字母 -> {word: gloss}
    ce = {}          # 中文词 -> {english: 义项位置}（用 dict 保序）

    total = 0
    for path in args.src:
        if not os.path.exists(path):
            print("跳过（不存在）：%s" % path)
            continue
        n = 0
        for word, gloss in read_rows(path):
            gloss = clean_gloss(gloss)
            if not gloss:
                continue
            low = word.lower()
            key = bucket_en(low)
            if key:
                ec.setdefault(key, {})[low] = gloss
            for idx, chunk in enumerate(zh_chunks(gloss)):
                slot = ce.setdefault(chunk, {})
                # 记下这个中文词在该英文词释义里的位置：第 0 个义项才是正解，
                # environment 的“环境”排第一，而 milestone 释义里顺带提到的“环境”排靠后
                old = slot.get(low)
                if old is None or idx < old:
                    slot[low] = idx
            n += 1
            total += 1
        print("读入 %-50s %7d 条" % (os.path.basename(path), n))

    # 英文词按长度优先（短词更可能是用户想打的那个），再按字母序截断
    en_count = sum(len(v) for v in ec.values())
    if args.max_en and en_count > args.max_en:
        pass  # 英→中按文件天然分桶，不做全局截断，保留完整词典

    zh_items = list(ce.items())
    zh_items.sort(key=lambda kv: (len(kv[0]), kv[0]))
    if args.max_zh and len(zh_items) > args.max_zh:
        zh_items = zh_items[: args.max_zh]

    os.makedirs(args.out, exist_ok=True)
    ec_dir = os.path.join(args.out, "ec")
    ce_dir = os.path.join(args.out, "ce")
    os.makedirs(ec_dir, exist_ok=True)
    os.makedirs(ce_dir, exist_ok=True)

    for key, table in ec.items():
        with open(os.path.join(ec_dir, key + ".tsv"), "w", encoding="utf-8", newline="\n") as f:
            for word in sorted(table):
                f.write("%s\t%s\n" % (word, table[word]))

    ce_tables = {}
    for chunk, engs in zh_items:
        # 先看义项位置（正解优先），再看词长、再看字母序
        ranked = sorted(engs.items(), key=lambda kv: (kv[1], len(kv[0]), kv[0]))
        words = [w for w, _ in ranked][:3]
        if not words:
            continue
        ce_tables.setdefault(bucket_ce(chunk), {})[chunk] = ", ".join(words)

    for key, table in ce_tables.items():
        with open(os.path.join(ce_dir, key + ".tsv"), "w", encoding="utf-8", newline="\n") as f:
            for chunk in sorted(table):
                f.write("%s\t%s\n" % (chunk, table[chunk]))

    zh_count = sum(len(v) for v in ce_tables.values())

    with open(os.path.join(args.out, "index.tsv"), "w", encoding="utf-8", newline="\n") as f:
        f.write("en_words\t%d\n" % en_count)
        f.write("zh_words\t%d\n" % zh_count)
        f.write("en_buckets\t%d\n" % len(ec))
        f.write("zh_buckets\t%d\n" % len(ce_tables))
        f.write("built\t%s\n" % time.strftime("%Y-%m-%d"))
        f.write("source\t%s\n" % ", ".join(os.path.basename(p) for p in args.src))

    print("")
    print("完成：英→中 %d 词（%d 个桶），中→英 %d 词（%d 个桶）" % (en_count, len(ec), zh_count, len(ce_tables)))
    print("输出目录：%s" % os.path.abspath(args.out))
    print("提醒：商业词典（剑桥/牛津等）只能放自己的用户目录，不要提交到仓库。")


if __name__ == "__main__":
    sys.exit(main())
