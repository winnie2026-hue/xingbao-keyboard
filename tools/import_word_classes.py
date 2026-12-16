"""Import the categorized XLSX word lists into xingbao.cizu."""

from pathlib import Path
from collections import Counter
import argparse
import re

import openpyxl

from import_hgcha_idioms import plain_pinyin
from suggest_common_phrases import ACTIVE_TABLES, ROOT, encode, entries, shape_index


ORDER = ("名词", "动词", "形容词", "副词", "量词", "拟声词", "助词",
         "连词", "介词", "代词", "疑问词", "数词", "数量词")
MARKER_PREFIX = "#region 分类词库（"
CIZU = ROOT / "xingbao.cizu.dict.yaml"


def base_cizu():
    text = CIZU.read_text(encoding="utf-8-sig")
    position = text.find(MARKER_PREFIX)
    return text if position < 0 else text[:position]


def extract(source):
    shapes, seen = shape_index(), set()
    groups, totals, errors = [], Counter(), []
    for category in ORDER:
        path = source / f"{category}.xlsx"
        if not path.is_file():
            raise FileNotFoundError(path)
        sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).active
        rows, stats = [], Counter()
        for values in sheet.iter_rows(min_row=2, values_only=True):
            stats["rows"] += 1
            text = str(values[0] or "").strip()
            if text in seen:
                stats["duplicate"] += 1
                continue
            seen.add(text)
            if not re.fullmatch(r"[\u3400-\u9fff]{2,}", text):
                stats["text"] += 1
                errors.append((category, text, "非二字以上汉字词"))
                continue
            syllables = plain_pinyin(values[2] if len(values) > 2 else "")
            if len(syllables) != len(text):
                stats["pinyin"] += 1
                errors.append((category, text, f"拼音数量不符：{' '.join(syllables)}"))
                continue
            reason = ""
            try:
                codes = encode(text, syllables, shapes)
            except (KeyError, IndexError) as error:
                codes = []
                reason = str(error)
            if not codes:
                stats["uncodable"] += 1
                errors.append((category, text, f"无法编码：{reason}"))
                continue
            rows.append((text, codes))
            stats["words"] += 1
            stats["generated_codes"] += len(codes)
        groups.append((category, rows, stats))
        totals.update(stats)
    return groups, totals, errors


def codes_and_locations(terms):
    codes = {text: [] for text in terms}
    locations = Counter()
    for name in ACTIVE_TABLES:
        texts = [(name, (ROOT / name).read_text(encoding="utf-8-sig"))]
        if name == CIZU.name:
            whole = texts[0][1]
            position = whole.find(MARKER_PREFIX)
            texts = [(name + "（原区域）", whole if position < 0 else whole[:position]),
                     (name + "（分类区）", "" if position < 0 else whole[position:])]
        for location, content in texts:
            for line in content.splitlines():
                if not line or line.startswith("#") or "\t" not in line:
                    continue
                fields = line.split("\t")
                if fields[0] in terms:
                    locations[location] += 1
                    if len(fields) > 1 and fields[1] not in codes[fields[0]]:
                        codes[fields[0]].append(fields[1])
    return codes, locations


def prepared(source):
    groups, totals, errors = extract(source)
    terms = {text for _, rows, _ in groups for text, _ in rows}
    old_codes, locations = codes_and_locations(terms)
    merged = []
    totals["codes"] = 0
    for category, rows, stats in groups:
        merged_rows = []
        for text, generated in rows:
            codes = list(dict.fromkeys(old_codes[text] + generated))
            merged_rows.append((text, codes))
            totals["codes"] += len(codes)
        merged.append((category, merged_rows, stats))
    return merged, totals, errors, terms, locations


def render(groups):
    lines = []
    for category, rows, _ in groups:
        lines.append(f"{MARKER_PREFIX}{category}，来源：{category}.xlsx，2026-12-16）")
        for text, codes in rows:
            lines.extend(f"{text}\t{code}" for code in codes)
    return "\n".join(lines) + "\n"


def report(groups, totals, errors):
    for category, _, stats in groups:
        print(category, dict(stats))
    print("TOTAL", dict(totals))
    for category, text, reason in errors:
        print("ERROR", category, text, reason, sep="\t")


def without_terms(content, terms):
    kept, removed = [], 0
    for line in content.splitlines():
        if line and not line.startswith("#") and "\t" in line and line.split("\t", 1)[0] in terms:
            removed += 1
        else:
            kept.append(line)
    return "\n".join(kept).rstrip() + "\n", removed


def write(source):
    groups, totals, errors, terms, locations = prepared(source)
    if errors:
        report(groups, totals, errors)
        raise SystemExit("Source contains unimportable rows; nothing was written")
    removed = Counter()
    for name in ACTIVE_TABLES:
        if name == CIZU.name:
            continue
        path = ROOT / name
        filtered, count = without_terms(path.read_text(encoding="utf-8-sig"), terms)
        if count:
            path.write_text(filtered, encoding="utf-8")
            removed[name] = count
    filtered_base, count = without_terms(base_cizu(), terms)
    removed[CIZU.name + "（原区域）"] = count
    CIZU.write_text(filtered_base.rstrip() + "\n" + render(groups), encoding="utf-8")
    print(f"WROTE: {totals['words']} categorized words, {totals['codes']} code rows")
    print("REMOVED_FROM_OLD_LOCATIONS", dict(removed))
    print("PREVIOUS_LOCATIONS", dict(locations))
    report(groups, totals, errors)
    from rebuild_on_demand_shapes import main as rebuild
    rebuild(True)


def check(source):
    groups, totals, errors = extract(source)
    terms = {text for _, rows, _ in groups for text, _ in rows}
    _, locations = codes_and_locations(terms)
    assert not errors, errors[:3]
    text = CIZU.read_text(encoding="utf-8-sig")
    position = text.find(MARKER_PREFIX)
    assert position >= 0, "categorized section is missing"
    actual = {}
    category = None
    for line in text[position:].splitlines():
        if line.startswith(MARKER_PREFIX):
            category = line[len(MARKER_PREFIX):].split("，", 1)[0]
        elif category and line and not line.startswith("#") and "\t" in line:
            actual.setdefault(line.split("\t", 1)[0], category)
    expected = {word: category for category, rows, _ in groups for word, _ in rows}
    assert set(actual) >= set(expected), "categorized section is missing XLSX source words"
    assert all(actual[word] == category for word, category in expected.items()), \
        "categorized words are in the wrong source category"
    for name in ACTIVE_TABLES:
        content = base_cizu() if name == CIZU.name else (ROOT / name).read_text(encoding="utf-8-sig")
        assert not any(line.split("\t", 1)[0] in terms for line in content.splitlines()
                       if line and not line.startswith("#") and "\t" in line), name
    assert set(locations) <= {CIZU.name + "（分类区）"}, locations
    from rebuild_on_demand_shapes import rebuild
    rendered, _, _ = rebuild()
    assert rendered == CIZU.read_text(encoding="utf-8-sig")
    print(f"PASS: {totals['words']} source words live only in all 13 categories")
    report(groups, totals, errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.write:
        write(args.source)
    elif args.check:
        check(args.source)
    else:
        groups, totals, errors, _, locations = prepared(args.source)
        print("CURRENT_LOCATIONS", dict(locations))
        report(groups, totals, errors)
