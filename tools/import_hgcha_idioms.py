"""Import 3-4 character common idioms exported from hgcha.xlsx."""

from pathlib import Path
import argparse
import re
import unicodedata

import openpyxl

from suggest_common_phrases import ACTIVE_TABLES, ROOT, double_codes, encode, entries, shape_index


MARKER = "#region 常用成语（hgcha 导出，2026-12-16）"
MARKER_PREFIX = "#region 常用成语（hgcha"
CATEGORY_MARKER = "#region 分类词库（"
PINYIN_FIXES = {
    "天花乱坠": "tian hua luan zhui",
    "惊天动地": "jing tian dong di",
    "油嘴滑舌": "you zui hua she",
    "开怀畅饮": "kai huai chang yin",
    "物美价廉": "wu mei jia lian",
}


def plain_pinyin(value):
    value = str(value or "").lower().translate(str.maketrans({
        "ü": "v", "ǖ": "v", "ǘ": "v", "ǚ": "v", "ǜ": "v",
    }))
    value = "".join(char for char in unicodedata.normalize("NFD", value)
                    if not unicodedata.combining(char))
    return re.findall(r"[a-zv]+", value.replace("u:", "v"))


def cizu_parts():
    text = (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    start = text.find(MARKER_PREFIX)
    if start < 0:
        return text, ""
    end = text.find(CATEGORY_MARKER, start)
    return text[:start], "" if end < 0 else text[end:]


def cizu_without_web_section():
    before, after = cizu_parts()
    return before.rstrip() + ("\n" + after.lstrip() if after else "")


def existing_texts():
    result = set()
    for name in ACTIVE_TABLES:
        if name == "xingbao.cizu.dict.yaml":
            lines = cizu_without_web_section().splitlines()
            result.update(line.split("\t", 1)[0] for line in lines
                          if "\t" in line and not line.startswith("#"))
        else:
            result.update(fields[0] for fields in entries(ROOT / name))
    return result


def extract(workbook):
    sheet = openpyxl.load_workbook(workbook, read_only=True, data_only=True).active
    existing = existing_texts()
    shapes = shape_index()
    seen = set()
    result = []
    stats = {"rows": 0, "duplicate": 0, "length": 0, "existing": 0,
             "pinyin": 0, "uncodable": 0}
    for text, _, pinyin, *_ in sheet.iter_rows(min_row=2, values_only=True):
        stats["rows"] += 1
        text = str(text or "").strip()
        if text in seen:
            stats["duplicate"] += 1
            continue
        seen.add(text)
        if not re.fullmatch(r"[\u3400-\u9fff]{3,4}", text):
            stats["length"] += 1
            continue
        if text in existing:
            stats["existing"] += 1
            continue
        syllables = plain_pinyin(PINYIN_FIXES.get(text, pinyin))
        if len(syllables) != len(text):
            stats["pinyin"] += 1
            continue
        try:
            codes = encode(text, syllables, shapes)
        except (KeyError, IndexError):
            codes = []
        if not codes:
            stats["uncodable"] += 1
            continue
        result.append((text, codes, " ".join(syllables)))
    return result, stats


def write(workbook):
    result, stats = extract(workbook)
    before, after = cizu_parts()
    lines = [before.rstrip(), MARKER]
    for text, codes, _ in result:
        lines.extend(f"{text}\t{code}" for code in codes)
    if after:
        lines.append(after.strip())
    lines.append("")
    (ROOT / "xingbao.cizu.dict.yaml").write_text("\n".join(lines), encoding="utf-8")
    print(f"WROTE: {len(result)} idioms, {sum(len(codes) for _, codes, _ in result)} code rows; {stats}")
    from rebuild_on_demand_shapes import main as rebuild
    rebuild(True)


def check(workbook):
    expected, stats = extract(workbook)
    text = (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    start = text.index(MARKER)
    end = text.find(CATEGORY_MARKER, start)
    body = text[start:] if end < 0 else text[start:end]
    actual = {}
    for line in body.splitlines()[1:]:
        if line and not line.startswith("#") and "\t" in line:
            phrase, code = line.split("\t", 1)[:2]
            actual.setdefault(phrase, []).append(code)
    wanted = {phrase for phrase, _, _ in expected}
    assert set(actual) == wanted, (len(actual), len(wanted))
    from rebuild_on_demand_shapes import rebuild
    rendered, _, _ = rebuild()
    assert rendered == (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    print(f"PASS: {len(actual)} idioms and {sum(map(len, actual.values()))} code rows match the workbook and are stable under on-demand shape rebuilding; {stats}")


def diagnose(workbook):
    sheet = openpyxl.load_workbook(workbook, read_only=True, data_only=True).active
    existing = existing_texts()
    shapes = shape_index()
    for text, _, pinyin, *_ in sheet.iter_rows(min_row=2, values_only=True):
        text = str(text or "").strip()
        syllables = plain_pinyin(PINYIN_FIXES.get(text, pinyin))
        if text in existing or not re.fullmatch(r"[\u3400-\u9fff]{3,4}", text) or len(syllables) != len(text):
            continue
        try:
            codes = encode(text, syllables, shapes)
        except (KeyError, IndexError):
            codes = []
        if not codes:
            detail = []
            for char, syllable in zip(text, syllables):
                try:
                    sounds = double_codes(syllable)
                    detail.append(f"{char}:{syllable}:{'/'.join(sounds)}:{'/'.join(str(shapes.get((char, sound), shapes.get((char, None), '-'))) for sound in sounds)}")
                except (KeyError, IndexError) as error:
                    detail.append(f"{char}:{syllable}:ERROR:{error}")
            print(text + "\t" + " ".join(detail))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("workbook", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    parser.add_argument("--diagnose", action="store_true")
    args = parser.parse_args()
    if args.diagnose:
        diagnose(args.workbook)
    elif args.write:
        write(args.workbook)
    elif args.check:
        check(args.workbook)
    else:
        result, stats = extract(args.workbook)
        print(f"READY: {len(result)} idioms, {sum(len(codes) for _, codes, _ in result)} code rows; {stats}")
        for phrase, codes, pinyin in result[:20]:
            print(f"{phrase}\t{','.join(codes)}\t{pinyin}")
