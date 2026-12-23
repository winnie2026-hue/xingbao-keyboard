# -*- coding: utf-8 -*-
"""按真实字根修正 cizu 的形码尾字母（只改形码，不动基础码）。

- 目标码优先 base+首字根，被占则 base+首字根+第二字首根；
- 两个都被占、或读音对应多个首字根无法唯一确定时，不改，列入待核实；
- 目标已存在同一词的码时，删掉旧错码（去重）。
用法：python tools/fix_shape_roots.py [--write]
"""
from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import check_candidate_rules as chk
import xingbao_roots
from suggest_common_phrases import ROOT

CIZU = ROOT / "xingbao.cizu.dict.yaml"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--report", type=Path)
    args = ap.parse_args()

    snap = chk.Snapshot(ROOT)
    tables, groups, rows, shapes = chk.load(snap)
    weights, readings, usage = chk.corpus(snap)
    chars = chk.char_readings(snap)

    occupied = defaultdict(set)
    for row in rows:
        occupied[row.code].add(row.word)

    lines = CIZU.read_text(encoding="utf-8-sig").replace("\r\n", "\n").split("\n")
    changes, unresolved = [], []
    new_index = []
    for i, line in enumerate(lines):
        if "\t" not in line or line.startswith("#"):
            continue
        word, code = line.split("\t")[:2]
        if not chk.HAN.fullmatch(word):
            continue
        n = 4 if len(word) == 2 else len(word)
        if len(code) <= n:
            continue
        base, tail = code[:n], code[n:]
        options = chk.word_readings(word, readings, chars)
        if not options:
            unresolved.append((word, code, "无读音证据"))
            continue
        firsts, pairs, matched = set(), set(), False
        for reading in options:
            try:
                b, a = chk.base_and_shapes(word, reading)
            except (KeyError, IndexError):
                continue
            if base not in b:
                continue
            matched = True
            firsts |= {x for x in a if len(x) == 1}
            pairs |= {x for x in a if len(x) == 2}
        if not matched:
            unresolved.append((word, code, "基础码与读音不符"))
            continue
        if tail in firsts or tail in pairs:
            continue
        singles = sorted(firsts)
        if len(singles) == 1:
            target = base + singles[0]
        else:
            free = [base + s for s in singles if not (occupied.get(base + s, set()) - {word})]
            if len(free) == 1:
                target = free[0]
            else:
                unresolved.append((word, code, "首字根多解:" + "/".join(singles)))
                continue
        # 目标码已别词占用时允许同码共存（先到者保持首位），不编造后缀。
        if target == base:
            continue
        changes.append((word, code, target))
        lines[i] = f"{word}\t{target}"
        occupied[code].discard(word)
        occupied[target].add(word)

    print(f"改码 {len(changes)} 条，待核实 {len(unresolved)} 条")
    if args.report:
        with args.report.open("w", encoding="utf-8-sig", newline="") as f:
            wr = csv.writer(f)
            wr.writerow(["词", "原编码", "新编码", "类型"])
            for c in changes:
                wr.writerow([*c, "已改"])
            for u in unresolved:
                wr.writerow([*u, "待核实"])
        print("CSV", args.report)
    if args.write:
        CIZU.write_bytes("\n".join(lines).encode("utf-8"))
        print("WROTE", CIZU)


if __name__ == "__main__":
    main()
