#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""核对 lua/xingbao/repeated_char.lua 的 blocked 表。

规则：同键连打的「4 个字及以上」只在对应长度没有被真词占用时才流水上屏。
真词 = 词库里的条目（文本不是「同一个字重复 N 次」）。本脚本全库复算占用长度，
与 lua 里的 blocked 表逐项比对；改动词库（加词、删词、改码）后跑一次即可核对。

用法：python tools/check_repeated_char_blocked.py
退出码：0 一致；1 不一致（打印差异）。
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LUA = ROOT / "lua" / "xingbao" / "repeated_char.lua"
DICTS = [
    "xingbao.danzi.dict.yaml",
    "xingbao.wxw.dict.yaml",
    "xingbao.cizu.dict.yaml",
    "xingbao.chaojizici.dict.yaml",
]

DIRECT = {
    "b": "叭", "c": "嚓", "d": "咚", "e": "是", "f": "吱", "g": "嘎", "h": "哈", "j": "嚼", "k": "咔",
    "l": "啦", "m": "喵", "p": "啪", "s": "嗖", "w": "呜", "x": "嘻", "y": "哟", "z": "啧",
}
PREFIXED = {"s": "啊", "l": "噢", "e": "呃", "h": "唉", "w": "诶", "z": "嗷", "n": "嗯", "r": "嗯"}


def load_entries():
    rows = []
    for name in DICTS:
        path = ROOT / name
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line or line.startswith("#") or line.startswith("---"):
                continue
            parts = line.split("\t")
            if len(parts) >= 2 and re.fullmatch(r"[a-z]+", parts[1]):
                rows.append((parts[1], parts[0], name))
    return rows


def scan_blocked(rows):
    """返回 {键: {长度: [占用词...]}}，只算 4 个字及以上。"""
    result = {}
    for key, ch in DIRECT.items():
        occ = {}
        for code, text, _ in rows:
            if len(code) >= 4 and re.fullmatch(key + "+", code) and text != ch * len(code):
                occ.setdefault(len(code), []).append(f"{code}={text}")
        if occ:
            result[key] = occ
    for vowel, ch in PREFIXED.items():
        occ = {}
        for code, text, _ in rows:
            if len(code) >= 5 and re.fullmatch("x" + vowel + "+", code) and text != ch * (len(code) - 1):
                occ.setdefault(len(code) - 1, []).append(f"{code}={text}")
        if occ:
            result["x" + vowel] = occ
    return result


def parse_lua_blocked():
    text = LUA.read_text(encoding="utf-8")
    block = re.search(r"local blocked = \{(.*?)\n\}", text, re.S)
    if not block:
        print("FAIL: lua 里找不到 blocked 表")
        sys.exit(1)
    result = {}
    for line in block.group(1).splitlines():
        m = re.match(r"\s*([a-z]) = \{(.*?)\},", line)
        if not m:
            continue
        key = m.group(1)
        lengths = [int(n) for n in re.findall(r"\[(\d+)\] = true", m.group(2))]
        if lengths:
            result[key] = lengths
    return result


def main():
    rows = load_entries()
    real = {k: sorted(v) for k, v in scan_blocked(rows).items()}
    declared = parse_lua_blocked()

    print(f"词库条目 {len(rows)} 条；真词占用（4 个字及以上）的键：")
    for key in sorted(real):
        detail = "; ".join(f"{n}连:" + ",".join(v) for n, v in sorted(scan_blocked(rows)[key].items()))
        print(f"  {key}: {detail}")

    problems = []
    for key in sorted(set(real) | set(declared)):
        r = real.get(key, [])
        d = declared.get(key, [])
        if r != d:
            problems.append(f"{key}: 真词占用 {r} ≠ lua 声明 {d}")

    if problems:
        print("\nFAIL: blocked 表与词库不一致，请更新 lua/xingbao/repeated_char.lua：")
        for p in problems:
            print("  - " + p)
        sys.exit(1)
    print("\nPASS: blocked 表与词库一致")


if __name__ == "__main__":
    main()
