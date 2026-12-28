"""校验 candidate_order.txt（0 键调频记录）与当前词库是否一致。

检查项：
0. 自指记录（promoted == displaced）＝「就地落定／整族重排」写出来的行：
   只要求原码仍是该词的码、目标码与它原有的码不同，不要求「目标码比原码短」，
   也不要求目标码上有别的词（它本来就是把这个词搬到新码上）；
1. 置顶词在 cizu 里仍是原码（记录里的 原码）；
2. 目标码属于被挤词（被挤词必须仍在目标码上；允许该码还有别的共存词）；
3. 目标码确实比原码短（是「前移一位」而不是乱写）；
4. 置顶词本身不已经在目标码上（重复记录）；
5. 第五列的被挤词新码没有被别的词占用；
6. 头部 # cizu-version 与词库版本不一致时提示（不判错，仅提醒核对）。

用法：python tools/verify_candidate_order.py
退出码：0 全部通过（或没有记录）；1 发现不一致。
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ORDER = ROOT / "candidate_order.txt"
CIZU = ROOT / "xingbao.cizu.dict.yaml"
# 0 键调频可作用于 xingbao.extended.dict.yaml 的 import_tables 导入的全部候选表，
# 这里必须与该清单保持一致；漏加载 wxw/fuhao/chaojizici/yingwen 时，在这些表候选上
# 按 0 写出的记录会被误判成「原码不是该词的码」（如 wxw 表的「巛 aaa」）。
OTHER_DICTS = [
    ROOT / "xingbao.danzi.dict.yaml",
    ROOT / "xingbao.wxw.dict.yaml",
    ROOT / "xingbao.fuhao.dict.yaml",
    ROOT / "xingbao.emoji.dict.yaml",
    ROOT / "xingbao.chaojizici.dict.yaml",
    ROOT / "xingbao.yingwen.dict.yaml",
]


def load_rows():
    rows = []
    for src in [CIZU] + [p for p in OTHER_DICTS if p.exists()]:
        for line in src.read_text(encoding="utf-8-sig").splitlines():
            if "\t" in line and not line.startswith("#"):
                parts = line.split("\t")
                rows.append((parts[0], parts[1]))
    return rows


def cizu_version():
    for line in CIZU.read_text(encoding="utf-8-sig").splitlines()[:20]:
        if line.startswith("version:"):
            return line.split(":", 1)[1].strip().strip('"')
    return ""


def load_records(path):
    records = []
    if not path.exists():
        return records
    for no, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        parts = line.split("\t")
        if len(parts) < 4:
            records.append((no, parts + [""] * (4 - len(parts)), "字段不足 4 个"))
            continue
        records.append((no, parts, None))
    return records


def main() -> int:
    rows = load_rows()
    codes = {}
    word_codes = {}
    for word, code in rows:
        codes.setdefault(code, set()).add(word)
        word_codes.setdefault(word, set()).add(code)

    records = load_records(ORDER)
    broken = [(no, rec[0] if rec else "", reason) for no, rec, reason in records if reason]
    checked = 0
    problems = []

    header_version = ""
    if ORDER.exists():
        m = re.search(r"#\s*cizu-version:\s*(\S+)", ORDER.read_text(encoding="utf-8-sig"))
        if m:
            header_version = m.group(1)

    for no, rec, reason in records:
        if reason:
            continue
        checked += 1
        promoted, old_code, displaced, target_code = rec[0], rec[1], rec[2], rec[3]
        new_code = rec[4] if len(rec) > 4 else ""

        self_record = displaced == promoted
        if old_code not in word_codes.get(promoted, set()):
            problems.append((no, promoted, f"原码 {old_code} 在词库里已不是该词的码"))
        elif self_record:
            # 自指记录：promoted == displaced，只是「把这个词就地搬到 target_code」。
            # 「0 键整族重排」（lua apply_family_promotion）给每个落点变了的词都写一条
            # 这样的行：被挤出 base 的词落到自己的形码上（target 比 old 长），
            # 置顶词落到 base 上（target 比 old 短），两种方向都合法。
            if target_code == old_code:
                problems.append((no, promoted, f"自指记录的目标码与原码相同 {target_code}"))
            elif target_code in word_codes.get(promoted, set()):
                problems.append((no, promoted, f"该词已经在 {target_code} 上，记录重复"))
        else:
            if target_code in word_codes.get(promoted, set()):
                problems.append((no, promoted, f"该词已经在 {target_code} 上，记录重复"))
            owners = codes.get(target_code, set()) - {promoted}
            # 目标码允许多个共存词（如 fkbf 上同时有 值班 与 置办）：
            # 被挤者只是「该码原本的首位词」，其余共存词不动，所以只要求被挤者仍在码上。
            if displaced and displaced not in owners:
                problems.append(
                    (no, promoted, f"目标码 {target_code} 现在是 {sorted(owners) or '空码'}，里面没有被挤词 {displaced}")
                )
            if len(target_code) >= len(old_code):
                problems.append((no, promoted, f"目标码 {target_code} 不比原码 {old_code} 短"))
            if new_code:
                # 被挤词新码通常就是置顶词的原码（0 键＝置顶词前移一位、被挤者落到它空出的位置），
                # 所以置顶词自己出现在该码上是设计使然，不算占用。
                others = codes.get(new_code, set()) - {displaced, promoted}
                if others:
                    problems.append((no, displaced, f"被挤词新码 {new_code} 被 {sorted(others)} 占用"))

    version = cizu_version()
    if header_version and version and header_version != version:
        print(f"提示：记录头标注 cizu-version {header_version}，当前词库 {version}，记录可能未同步")

    print(f"记录 {checked} 条；格式错误 {len(broken)} 条；不一致 {len(problems)} 条")
    for no, word, msg in broken[:20]:
        print(f"  第{no}行 字段格式错误：{msg}")
    for no, word, msg in problems[:40]:
        print(f"  第{no}行 {word}：{msg}")
    if broken or problems:
        return 1
    print("PASS: 调频记录与词库一致")
    return 0


if __name__ == "__main__":
    sys.exit(main())
