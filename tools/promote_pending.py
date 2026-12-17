"""把待加清单里「上屏满 N 次」的动态词提升进 xingbao.cizu 核心词库区。

流程（2026-12-17 起）：
  new_phrase_pending.tsv → 取读音 → 按星宝规则算基础码（含飞键、uang 左右互击）
  → 在 7 份普通候选词库查同码 → 无冲突则写入 xingbao.cizu 核心词库区、
  从 dynamic_phrases.txt 删同名条目、从待加清单移除；
  有冲突或读音不唯一的留在清单里，日志记「待人工加形码」。
  写完后按现有流程整表重建 xingbao.cizu（rebuild_on_demand_shapes.py），
  保持「词组形码按需添加」的口径。

结果只写 phrase_promotion_log.txt，不弹提示、不改候选顺序。
"""

from pathlib import Path
import argparse
import datetime
import re

from suggest_common_phrases import ACTIVE_TABLES, ROOT, double_codes, encode, entries

PENDING = ROOT / "new_phrase_pending.tsv"
DYNAMIC = ROOT / "dynamic_phrases.txt"
CIZU = ROOT / "xingbao.cizu.dict.yaml"
LOG = ROOT / "phrase_promotion_log.txt"
CORE_PREFIX = "#region 核心词库"
REGION_PREFIX = "#region "

MIN_COUNT = 3
RESERVED = {"rq", "eo", "ej", "xq", "nl", "nylk", "dje"}
BLOCKED = {"刘晓眼", "劉曉眼", "劉曉", "怪新", "牛上脑", "瞻玩", "研院", "到私人"}
HAN = re.compile(r"^[\u3400-\u9fff]+$")
CODE = re.compile(r"^[a-z]+$")


def read_rows():
    rows = []
    if not PENDING.is_file():
        return rows
    for line in PENDING.read_text(encoding="utf-8-sig").splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split("\t")
        if len(fields) < 2:
            continue
        text, code = fields[0].strip(), fields[1].strip()
        count = int(fields[2]) if len(fields) > 2 and fields[2].strip().isdigit() else 0
        rows.append({"text": text, "code": code, "count": count, "raw": line})
    return rows


def readings():
    table = {}
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 2:
            continue
        text, syllables = fields[0], tuple(fields[1].split())
        if len(syllables) != len(text):
            continue
        table.setdefault(text, [])
        if syllables not in table[text]:
            table[text].append(syllables)
    return table


def occupied():
    """7 份普通候选词库里已被占用的编码，cizu 也算（词本身除外）。"""
    result = {}
    for name in ACTIVE_TABLES:
        for fields in entries(ROOT / name):
            if len(fields) < 2 or not HAN.match(fields[0]):
                continue
            result.setdefault(fields[1], set()).add(fields[0])
    return result


def code_is_safe(code):
    if not CODE.match(code) or len(code) < 2:
        return False, "编码须为至少两个小写字母"
    if code[0] in "auv":
        return False, "该编码已有功能入口"
    if code in RESERVED or re.match(r"^hhh+$", code) or re.match(r"^sss+$", code):
        return False, "该编码已被功能占用"
    return True, ""


def cizu_insert(rows):
    """把新词写进核心词库区末尾（下一处 #region 之前）。"""
    text = CIZU.read_text(encoding="utf-8-sig")
    start = text.find(CORE_PREFIX)
    if start < 0:
        raise ValueError("xingbao.cizu 缺少「#region 核心词库」标记")
    end = text.find("\n" + REGION_PREFIX, start + len(CORE_PREFIX))
    head, tail = (text[:end], text[end:]) if end >= 0 else (text, "")
    block = "\n".join(f"{row['text']}\t{row['code']}" for row in rows)
    head = head.rstrip("\n") + "\n" + block + "\n"
    return head + tail, head, tail


def drop_dynamic(texts):
    if not DYNAMIC.is_file() or not texts:
        return 0
    kept, removed = [], 0
    for line in DYNAMIC.read_text(encoding="utf-8-sig").splitlines():
        if line and not line.startswith("#") and "\t" in line:
            if line.split("\t", 1)[0].strip() in texts:
                removed += 1
                continue
        kept.append(line)
    DYNAMIC.write_text("\n".join(kept) + "\n", encoding="utf-8")
    return removed


def rewrite_pending(done_texts):
    lines = PENDING.read_text(encoding="utf-8-sig").splitlines() if PENDING.is_file() else []
    kept = []
    for line in lines:
        if line.strip() and not line.startswith("#") and "\t" in line:
            if line.split("\t", 1)[0].strip() in done_texts:
                continue
        kept.append(line)
    PENDING.write_text("\n".join(kept).rstrip("\n") + "\n", encoding="utf-8")
    return len(lines) - len(kept)


def plan(min_count):
    table, used = readings(), occupied()
    promote, keep = [], []
    for row in read_rows():
        text, code = row["text"], row["code"]
        if row["count"] < min_count:
            keep.append((text, code, f"次数 {row['count']} 未达 {min_count}"))
            continue
        if not HAN.match(text) or len(text) < 2:
            keep.append((text, code, "不是两字以上的纯汉字"))
            continue
        if text in BLOCKED:
            keep.append((text, code, "此词已被永久禁止"))
            continue
        if text in used.get(code, set()):
            keep.append((text, code, "词库里已有同词同码"))
            continue
        options = table.get(text, [])
        if not options:
            keep.append((text, code, "待人工加形码（取不到读音）"))
            continue
        distinct = {tuple(item) for item in options}
        if len(distinct) > 1:
            keep.append((text, code, "待人工加形码（读音不唯一：" + "/".join(" ".join(x) for x in distinct) + "）"))
            continue
        safe, reason = code_is_safe(code)
        if not safe:
            keep.append((text, code, "待人工加形码（" + reason + "）"))
            continue
        try:
            generated = encode(text, list(distinct.pop()))
        except (KeyError, IndexError):
            keep.append((text, code, "待人工加形码（读音无法编码）"))
            continue
        codes = list(dict.fromkeys([code] + generated))
        if any(text in used.get(item, set()) for item in [code]):
            owner = "、".join(sorted(used[code] - {text}))
            keep.append((text, code, f"待人工加形码（{code} 已被「{owner}」占用）"))
            continue
        free = [item for item in codes if not (used.get(item, set()) - {text})]
        if not free:
            keep.append((text, code, "待人工加形码（全部同码被占用）"))
            continue
        row = {"text": text, "code": free[0], "codes": free, "count": row["count"]}
        promote.append(row)
        if len(free) > 1:
            row["note"] = "补齐 " + "/".join(free[1:])
    return promote, keep


def write_log(lines):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    header = f"# {stamp} promote_pending\n"
    with LOG.open("a", encoding="utf-8") as handle:
        handle.write(header)
        for line in lines:
            handle.write(line + "\n")


def main(write, min_count):
    promote, keep = plan(min_count)
    lines = [f"提升 {row['text']} {row['code']}（次数 {row['count']}）" +
             ("；" + row.get("note", "") if row.get("note") else "") for row in promote]
    lines += [f"保留 {text} {code}：{reason}" for text, code, reason in keep]
    if not lines:
        print("NOTHING: 待加清单没有可处理的行")
        return
    print("\n".join(lines))
    if not write:
        print(f"DRY-RUN: 将提升 {len(promote)} 词、保留 {len(keep)} 条；加 --write 落盘")
        return

    rows = []
    for row in promote:
        for code in row["codes"]:
            rows.append({"text": row["text"], "code": code})
    if rows:
        rendered, _, _ = cizu_insert(rows)
        CIZU.write_text(rendered, encoding="utf-8")
        done = {row["text"] for row in promote}
        removed = drop_dynamic(done)
        dropped = rewrite_pending(done)
        lines.append(f"动态词库删除 {removed} 条；待加清单移除 {dropped} 行")
        from rebuild_on_demand_shapes import main as rebuild
        rebuild(True)
    write_log(lines)
    print(f"WROTE: 提升 {len(promote)} 词；日志 {LOG.name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="真正落盘并整表重建 xingbao.cizu")
    parser.add_argument("--min-count", type=int, default=MIN_COUNT, help="上屏次数阈值，默认 3")
    args = parser.parse_args()
    assert double_codes("zhe") == ["fe", "qe"]
    assert encode("吃相", ["chi", "xiang"]) == ["wkxx"]
    main(args.write, args.min_count)
