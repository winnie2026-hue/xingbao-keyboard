"""把表情库里沿用旧词码的条目同步到该中文词的新编码，并删掉废弃旧码。

只处理普通表情行；国家/地区旗帜由 import_country_flag_emoji.py 维护。
旧码判定与门禁一致：基准提交里某个词用过、当前全库已经没人用的码。

例：python tools/sync_emoji_codes.py --base 055efb9
    python tools/sync_emoji_codes.py --base 055efb9 --write
"""
from __future__ import annotations
import argparse
import re
import subprocess
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CIZU = "xingbao.cizu.dict.yaml"
EMOJI = ROOT / "xingbao.biaoqing.dict.yaml"
TABLES = ("user", "danzi", "wxw", "cizu", "chaojizici", "yingwen", "fuhao")
FLAG = re.compile("[\U0001F1E6-\U0001F1FF]{2}")


def rows(text):
    body = text.split("...", 1)[1]
    return [line.split("\t")[:2] for line in body.splitlines()
            if "\t" in line and not line.lstrip().startswith("#")]


def word_codes(text):
    index = defaultdict(set)
    for name, code in rows(text):
        index[name].add(code)
    return index


def alive_codes(ref_root=ROOT):
    result = set()
    for table in TABLES:
        for _, code in rows((ref_root / f"xingbao.{table}.dict.yaml").read_text(encoding="utf-8-sig")):
            result.add(code)
    return result


def dropped_codes(old, new, alive):
    """{已废弃旧码: 该词当前唯一新码或 None}"""
    result = {}
    for word, codes in old.items():
        target = new.get(word, set())
        for code in codes - target:
            if code in alive:
                continue
            result[code] = next(iter(target)) if len(target) == 1 else None
    return result


def is_flag(value):
    return bool(FLAG.search(value))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--base", required=True, help="改码前的基准提交，例如 055efb9")
    ap.add_argument("--git", default="git")
    ap.add_argument("--write", action="store_true", help="写回表情库；不加则只预览")
    args = ap.parse_args()

    show = subprocess.run([args.git, "-C", str(ROOT), "show", f"{args.base}:{CIZU}"],
                          capture_output=True)
    if show.returncode:
        raise SystemExit(f"无法读取 {args.base}:{CIZU}")
    old = word_codes(show.stdout.decode("utf-8-sig"))
    new = word_codes((ROOT / CIZU).read_text(encoding="utf-8-sig"))
    mapping = dropped_codes(old, new, alive_codes())

    text = EMOJI.read_text(encoding="utf-8-sig")
    header, body = text.split("...", 1)
    lines = [line for line in body.splitlines() if line.strip()]
    pairs = {tuple(line.split("\t")[:2]) for line in lines}
    changes, manual = [], []
    for line in lines:
        value, code = line.split("\t")[:2]
        if code not in mapping or is_flag(value):
            continue
        target = mapping[code]
        if target is None:
            manual.append((value, code))
        else:
            changes.append((value, code, target))

    for value, code, target in sorted(changes, key=lambda x: (x[2], x[0])):
        print(f"改码\t{value}\t{code}\t{target}")
    for value, code in sorted(manual):
        print(f"待人工\t{value}\t{code}\t该词新旧码不唯一，未自动改")
    print(f"共 {len(changes)} 条改码，{len(manual)} 条待人工；表情库 {len(lines)} 行")

    if not args.write:
        return 0
    out = []
    for line in lines:
        value, code = line.split("\t")[:2]
        if code in mapping and not is_flag(value) and mapping[code]:
            target = mapping[code]
            rest = line.split("\t")[2:]
            pair = (value, target)
            if pair in pairs:
                continue  # 已有同文本新码，直接去掉旧码行
            pairs.discard((value, code))
            pairs.add(pair)
            out.append("\t".join([value, target] + rest))
            continue
        out.append(line)
    EMOJI.write_text(header + "...\n" + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"已写入 {EMOJI}，现有 {len(out)} 行")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
