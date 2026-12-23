"""Produce a review table (no writes) for the new phrases to be固化 into cizu."""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import ACTIVE_TABLES, ROOT, entries, encode
from probe_new_phrases import ROWS, MANUAL_PINYIN
import xingbao_roots as roots

MIN_FREQ, RATIO = 1000, 2


def readings():
    table = {}
    for f in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(f) < 2:
            continue
        text, syl = f[0], tuple(f[1].split())
        w = int(f[2]) if len(f) > 2 and f[2].isdigit() else 0
        if len(syl) == len(text):
            table.setdefault(text, [])
            if (syl, w) not in table[text]:
                table[text].append((syl, w))
    return table


def occupied():
    result = {}
    for name in ACTIVE_TABLES:
        for f in entries(ROOT / name):
            if len(f) < 2:
                continue
            result.setdefault(f[1], set()).add(f[0])
    return result


def main():
    rd, used = readings(), occupied()
    existing = {}
    for name in ACTIVE_TABLES:
        for f in entries(ROOT / name):
            if len(f) >= 2:
                existing.setdefault(f[0], []).append(f[1])

    for text, given in ROWS:
        bl = 4 if len(text) == 2 else (3 if len(text) == 3 else 4)
        opts = rd.get(text) or ([(tuple(MANUAL_PINYIN[text]), 0)] if text in MANUAL_PINYIN else [])
        print(f"\n### {text}  given={given}")
        if text in existing:
            print(f"  静态库已有：{existing[text]} → 跳过，不重复加")
            continue
        if not opts:
            print("  无读音，待人工定拼音")
            continue
        syl, w = opts[0]
        bases = encode(text, list(syl))
        gbase, gsuf = given[:bl], given[bl:]
        if gbase not in bases:
            print(f"  ✗ 基础码错误：标准 {bases}，given={given}（前缀 {gbase}）")
            continue
        group = sorted(used.get(gbase, set()))
        if not group:
            print(f"  ✓ 无占用 → 基础码 {bases}（后缀去除）")
            continue
        # 词频证据
        gw = {g: next((x[1] for x in rd.get(g, [])), 0) for g in group}
        ev = {g: v for g, v in gw.items() if v > 0}
        top = sorted(gw.values(), reverse=True)
        # 悬殊：新词自身有词频证据，现有最高频≥1000 且≥2倍新词权重；两边都有证据
        strong = (w > 0 and bool(ev) and top[0] >= MIN_FREQ
                  and top[0] >= RATIO * w)
        # 组内现有编码
        codes = {g: sorted(c for c, ss in used.items() if g in ss) for g in group}
        detail = "；".join(f"{g}({gw[g]}){codes[g]}" for g in group)
        if strong:
            # 高频保码，新词（低频）补一位首根
            s0 = roots.letter(text[0])
            suggest = gbase + s0 if s0 else gbase + "（缺首根证据，待核）"
            print(f"  ⚠ 悬殊冲突 → 组：{detail}")
            print(f"    高频保基础码；新词补一位首根 → {suggest}（given 后缀 '{gsuf}'）")
        else:
            print(f"  ≈ 共存 → 组：{detail}")
            print(f"    未达悬殊门槛/证据不足，共存保基础码 {gbase}，given 后缀 '{gsuf}' 去除")


if __name__ == "__main__":
    main()
