"""Import country names, two-letter codes and flag Emoji from emojiall.xlsx."""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import argparse
import json
import re

import openpyxl

from suggest_common_phrases import ACTIVE_TABLES, ROOT, encode, entries, shape_index


DEFAULT_SOURCE = ROOT / "词库来源" / "emojiall.xlsx"
ENGLISH_DICT = ROOT / "xingbao.yingwen.dict.yaml"
CIZU = ROOT / "xingbao.cizu.dict.yaml"
DATA = ROOT / "opencc" / "Data"
AGGREGATE = DATA / "xingbao_emoji_phrases.lua"
INDEX = DATA / "xingbao_emoji_phrases_index.lua"
COUNTRY_NAMES_LUA = ROOT / "lua" / "xingbao" / "country_names.lua"
SHARD_TEMPLATE = "xingbao_emoji_phrases_{}.lua"
CODE_START = "# BEGIN 国家/地区两位代码 Emoji（自动生成，请勿手改）"
CODE_END = "# END 国家/地区两位代码 Emoji"
COUNTRY_MARKER_PREFIX = "#region 分类词库（国家，来源：emojiall.xlsx"
COUNTRY_MARKER = f"{COUNTRY_MARKER_PREFIX}，2026-12-16）"
VOWEL_KEYS = str.maketrans({"a": "s", "i": "k", "o": "l", "u": "j"})
ENTRY = re.compile(r'^  \["((?:[^"\\]|\\.)*)"\] = .*,\s*$')
QUOTED = re.compile(r'"((?:[^"\\]|\\.)*)"')
HAN = re.compile(r"[\u3400-\u9fff]")


def country_code(flag: str) -> str:
    if not isinstance(flag, str) or len(flag) != 2:
        raise ValueError(f"not a two-regional-indicator flag: {flag!r}")
    letters = []
    for char in flag:
        value = ord(char) - 0x1F1E6
        if not 0 <= value < 26:
            raise ValueError(f"not a regional indicator: {flag!r}")
        letters.append(chr(ord("A") + value))
    return "".join(letters)


def input_code(code: str) -> str:
    return code.lower().translate(VOWEL_KEYS)


def han_text(text: str) -> str:
    return "".join(HAN.findall(text))


def load_rows(source: Path) -> list[tuple[str, str, str]]:
    sheet = openpyxl.load_workbook(source, read_only=True, data_only=True).active
    headers = tuple(cell.value for cell in sheet[1])
    expected = ("emoji_font", "emoji_font href", "emoji_name")
    if headers != expected:
        raise ValueError(f"unexpected workbook headers: {headers!r}")
    rows = []
    for row_number, (flag, _href, label) in enumerate(
        sheet.iter_rows(min_row=2, values_only=True), start=2
    ):
        code = country_code(flag)
        if not isinstance(label, str) or not label.startswith("旗:"):
            raise ValueError(f"row {row_number}: unexpected name {label!r}")
        name = label.split(":", 1)[1].strip()
        if not name:
            raise ValueError(f"row {row_number}: empty country/region name")
        rows.append((code, flag, name))
    if len(rows) != 258 or len({code for code, _, _ in rows}) != 258:
        raise ValueError(f"expected 258 unique codes, got {len(rows)} rows")
    if len({flag for _, flag, _ in rows}) != 258:
        raise ValueError("duplicate flag Emoji in source workbook")
    if len({name for _, _, name in rows}) != 258:
        raise ValueError("duplicate country/region name in source workbook")
    return rows


def pinyin_index() -> dict[str, list[tuple[tuple[str, ...], int]]]:
    result = defaultdict(list)
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 2:
            continue
        syllables = tuple(fields[1].split())
        if len(syllables) != len(fields[0]):
            continue
        weight = int(fields[2]) if len(fields) > 2 and fields[2].isdigit() else 0
        item = (syllables, weight)
        if item not in result[fields[0]]:
            result[fields[0]].append(item)
    return result


def segmented_reading(text: str, index) -> tuple[str, ...]:
    """Prefer the fewest pinyin_simp segments, then the highest total weight."""
    text = han_text(text)
    best = [None] * (len(text) + 1)
    best[0] = (0, 0, ())
    for start in range(len(text)):
        if best[start] is None:
            continue
        for end in range(start + 1, len(text) + 1):
            for syllables, weight in index.get(text[start:end], []):
                candidate = (
                    best[start][0] + 1,
                    best[start][1] - weight,
                    best[start][2] + syllables,
                )
                if best[end] is None or candidate < best[end]:
                    best[end] = candidate
    if best[-1] is None:
        raise ValueError(f"missing pinyin_simp reading: {text}")
    return best[-1][2]


def country_readings(rows: list[tuple[str, str, str]]) -> dict[str, tuple[str, ...]]:
    index = pinyin_index()
    result = {name: segmented_reading(name, index) for _, _, name in rows}
    expected = {
        "中国": ("zhong", "guo"),
        "朝鲜": ("chao", "xian"),
        "秘鲁": ("bi", "lu"),
        "阿塞拜疆": ("a", "sai", "bai", "jiang"),
        "佛得角": ("fo", "de", "jiao"),
        "几内亚": ("ji", "nei", "ya"),
        "刚果（金）": ("gang", "guo", "jin"),
    }
    for name, syllables in expected.items():
        if result.get(name) != syllables:
            raise ValueError(f"unexpected country reading: {name}={result.get(name)}")
    return result


def decode_key(raw: str) -> str:
    return json.loads('"' + raw + '"')


def quote(value: str) -> str:
    return json.dumps(value, ensure_ascii=False)


def parse_lua_values(line: str, aggregate: bool) -> tuple[str, list[str]]:
    strings = [decode_key(value) for value in QUOTED.findall(line)]
    if len(strings) < 2:
        raise ValueError(f"unexpected Lua entry: {line!r}")
    return strings[0], strings[1:] if aggregate else strings[1].split()


def render_lua_entry(key: str, values: list[str], aggregate: bool) -> str:
    if aggregate:
        return f"  [{quote(key)}] = {{ {', '.join(quote(value) for value in values)} }},"
    return f"  [{quote(key)}] = {quote(' '.join(values))},"


def update_lua_table(
    path: Path,
    code_flags: dict[str, str],
    name_outputs: dict[str, tuple[str, str]],
    aggregate: bool,
) -> bool:
    original = path.read_text(encoding="utf-8")
    lines = original.splitlines()
    if not lines or lines[0] != "return {" or lines[-1] != "}":
        raise ValueError(f"unexpected Lua table layout: {path}")
    existing = {}
    for line in lines[1:-1]:
        match = ENTRY.match(line)
        if not match:
            raise ValueError(f"unexpected Lua entry in {path}: {line!r}")
        existing[decode_key(match.group(1))] = line

    for key, flag in code_flags.items():
        values = parse_lua_values(existing[key], aggregate)[1] if key in existing else []
        if flag not in values:
            values.append(flag)
            existing[key] = render_lua_entry(key, values, aggregate)

    for name, (code, flag) in name_outputs.items():
        combined = code + flag
        values = parse_lua_values(existing[name], aggregate)[1] if name in existing else []
        values = [value for value in values if value not in {flag, combined}]
        values.insert(0, combined)
        existing[name] = render_lua_entry(name, values, aggregate)

    rendered = "\n".join(["return {"] + [existing[k] for k in sorted(existing)] + ["}"]) + "\n"
    if rendered == original:
        return False
    path.write_text(rendered, encoding="utf-8")
    return True


def update_english_dictionary(rows: list[tuple[str, str, str]]) -> bool:
    original = ENGLISH_DICT.read_text(encoding="utf-8")
    lines = original.splitlines()
    if CODE_START in lines:
        start = lines.index(CODE_START)
        end = lines.index(CODE_END, start)
        del lines[start : end + 1]
        while start < len(lines) and not lines[start]:
            del lines[start]
    codes = {code for code, _, _ in rows}
    body = []
    for line in lines:
        fields = line.split("\t")
        if len(fields) >= 2 and fields[0] in codes:
            continue
        body.append(line)
    insert_at = body.index("...") + 1
    section = [
        CODE_START,
        "# 来源：词库来源/emojiall.xlsx；编码按英文元音移键 a→s、i→k、o→l、u→j。",
    ]
    section.extend(f"{code}\t{input_code(code)}" for code, _, _ in sorted(rows))
    section.extend((CODE_END, ""))
    body[insert_at:insert_at] = section
    rendered = "\n".join(body) + "\n"
    if rendered == original:
        return False
    ENGLISH_DICT.write_text(rendered, encoding="utf-8")
    return True


def update_cizu_dictionary(rows: list[tuple[str, str, str]]) -> list[str]:
    terms = {name for _, _, name in rows}
    readings = country_readings(rows)
    shapes = shape_index()
    old_codes = defaultdict(list)
    rendered_files = {}

    for dictionary in ACTIVE_TABLES:
        path = ROOT / dictionary
        lines = path.read_text(encoding="utf-8-sig").splitlines()
        kept = []
        for line in lines:
            if dictionary == CIZU.name and line.startswith(COUNTRY_MARKER_PREFIX):
                continue
            fields = line.split("\t")
            if len(fields) >= 2 and fields[0] in terms:
                if fields[1] not in old_codes[fields[0]]:
                    old_codes[fields[0]].append(fields[1])
                continue
            kept.append(line)
        rendered_files[dictionary] = "\n".join(kept).rstrip() + "\n"

    section = [COUNTRY_MARKER]
    for _, _, name in rows:
        generated = encode(han_text(name), readings[name], shapes)
        codes = list(dict.fromkeys(old_codes[name] + generated))
        if not codes:
            raise ValueError(f"cannot encode country/region name: {name}")
        section.extend(f"{name}\t{code}" for code in codes)
    rendered_files[CIZU.name] = (
        rendered_files[CIZU.name].rstrip() + "\n" + "\n".join(section) + "\n"
    )

    changed = []
    for dictionary, rendered in rendered_files.items():
        path = ROOT / dictionary
        if path.read_text(encoding="utf-8-sig") != rendered:
            path.write_text(rendered, encoding="utf-8")
            changed.append(dictionary)
    return changed


def update_country_names_lua(rows: list[tuple[str, str, str]]) -> bool:
    rendered = "\n".join(
        ["return {"]
        + [f"  [{quote(name)}] = true," for _, _, name in sorted(rows, key=lambda row: row[2])]
        + ["}", ""]
    )
    original = COUNTRY_NAMES_LUA.read_text(encoding="utf-8") if COUNTRY_NAMES_LUA.exists() else ""
    if rendered == original:
        return False
    COUNTRY_NAMES_LUA.write_text(rendered, encoding="utf-8")
    return True


def candidate_reachability(rows: list[tuple[str, str, str]]) -> tuple[int, list[tuple[str, str, int]]]:
    counts = defaultdict(int)
    for name in ACTIVE_TABLES:
        if name == ENGLISH_DICT.name:
            continue
        for fields in entries(ROOT / name):
            if len(fields) >= 2:
                counts[re.sub(r"[0-9]+$", "", fields[1])] += 1
    positions = []
    same_input_seen = defaultdict(int)
    for code, _, _ in sorted(rows):
        key = input_code(code)
        same_input_seen[key] += 1
        position = counts[key] + same_input_seen[key]
        positions.append((code, key, position))
    return max(position for _, _, position in positions), [item for item in positions if item[2] > 5]


def lua_table(path: Path, aggregate: bool) -> dict[str, list[str]]:
    result = {}
    for line in path.read_text(encoding="utf-8").splitlines()[1:-1]:
        key, values = parse_lua_values(line, aggregate)
        result[key] = values
    return result


def verify(rows: list[tuple[str, str, str]]) -> None:
    english_pairs = {
        tuple(line.split("\t")[:2])
        for line in ENGLISH_DICT.read_text(encoding="utf-8").splitlines()
        if "\t" in line
    }
    missing_english = [code for code, _, _ in rows if (code, input_code(code)) not in english_pairs]
    if missing_english:
        raise AssertionError(f"missing English candidates: {missing_english[:10]}")

    cizu = CIZU.read_text(encoding="utf-8-sig")
    if cizu.count(COUNTRY_MARKER) != 1:
        raise AssertionError("country category marker is missing or duplicated")
    country_body = cizu.split(COUNTRY_MARKER, 1)[1]
    actual_names = {
        line.split("\t", 1)[0]
        for line in country_body.splitlines()
        if line and not line.startswith("#") and "\t" in line
    }
    expected_names = {name for _, _, name in rows}
    if actual_names != expected_names:
        raise AssertionError(f"country category mismatch: {len(actual_names)} != {len(expected_names)}")
    for dictionary in ACTIVE_TABLES:
        text = (ROOT / dictionary).read_text(encoding="utf-8-sig")
        before = text.split(COUNTRY_MARKER, 1)[0] if dictionary == CIZU.name else text
        misplaced = [
            line.split("\t", 1)[0]
            for line in before.splitlines()
            if "\t" in line and line.split("\t", 1)[0] in expected_names
        ]
        if misplaced:
            raise AssertionError(f"country names remain outside the country category in {dictionary}: {misplaced[:5]}")

    aggregate = lua_table(AGGREGATE, aggregate=True)
    shards = {}
    index = lua_table(INDEX, aggregate=False)
    for code, flag, name in rows:
        combined = code + flag
        if aggregate.get(code) != [flag]:
            raise AssertionError(f"bad aggregate code mapping: {code}={aggregate.get(code)}")
        if combined not in aggregate.get(name, []) or flag in aggregate.get(name, []):
            raise AssertionError(f"bad aggregate country mapping: {name}={aggregate.get(name)}")
        bucket = format(ord(code[0]) & 0xF, "x")
        shards.setdefault(bucket, lua_table(DATA / SHARD_TEMPLATE.format(bucket), aggregate=False))
        if flag not in shards[bucket].get(code, []):
            raise AssertionError(f"missing shard code mapping: {code}")
        name_bucket = format(ord(name[0]) & 0xF, "x")
        shards.setdefault(name_bucket, lua_table(DATA / SHARD_TEMPLATE.format(name_bucket), aggregate=False))
        if combined not in shards[name_bucket].get(name, []) or flag in shards[name_bucket].get(name, []):
            raise AssertionError(f"bad shard country mapping: {name}")
        if index.get(code[0]) != [bucket] or index.get(name[0]) != [name_bucket]:
            raise AssertionError(f"missing index mapping: {code}/{name}")

    raw_names = {
        decode_key(match.group(1))
        for line in COUNTRY_NAMES_LUA.read_text(encoding="utf-8").splitlines()[1:-1]
        if (match := ENTRY.match(line))
    }
    if raw_names != expected_names:
        raise AssertionError("country-name runtime allowlist does not match the workbook")

    from rebuild_on_demand_shapes import rebuild

    rendered, _, _ = rebuild()
    if rendered != cizu:
        raise AssertionError("country entries are not stable under on-demand shape rebuilding")
    maximum, crowded = candidate_reachability(rows)
    if crowded:
        raise AssertionError(f"country code would fall beyond Emoji scan page: {crowded[:10]}")
    print(f"PASS: {len(rows)} unique country/region names are in the 国家 category")
    print("PASS: each country name maps to one combined code+flag candidate; bare duplicate flags are absent")
    print("PASS: English codes, aggregate Emoji table, index, runtime shards and long-name allowlist agree")
    print(f"PASS: every direct country code is within the first Emoji scan page (latest position: {maximum})")


def run(source: Path, check_only: bool) -> None:
    rows = load_rows(source)
    if not check_only:
        changed = []
        if update_english_dictionary(rows):
            changed.append(ENGLISH_DICT.name)
        changed.extend(update_cizu_dictionary(rows))
        code_flags = {code: flag for code, flag, _ in rows}
        name_outputs = {name: (code, flag) for code, flag, name in rows}
        if update_lua_table(AGGREGATE, code_flags, name_outputs, aggregate=True):
            changed.append(AGGREGATE.name)
        by_bucket_codes = defaultdict(dict)
        by_bucket_names = defaultdict(dict)
        for code, flag, name in rows:
            by_bucket_codes[format(ord(code[0]) & 0xF, "x")][code] = flag
            by_bucket_names[format(ord(name[0]) & 0xF, "x")][name] = (code, flag)
        for bucket in sorted(set(by_bucket_codes) | set(by_bucket_names)):
            path = DATA / SHARD_TEMPLATE.format(bucket)
            if update_lua_table(
                path,
                by_bucket_codes.get(bucket, {}),
                by_bucket_names.get(bucket, {}),
                aggregate=False,
            ):
                changed.append(path.name)
        index_entries = {
            key: format(ord(key) & 0xF, "x")
            for key in {code[0] for code, _, _ in rows} | {name[0] for _, _, name in rows}
        }
        if update_lua_table(INDEX, index_entries, {}, aggregate=False):
            changed.append(INDEX.name)
        if update_country_names_lua(rows):
            changed.append(COUNTRY_NAMES_LUA.relative_to(ROOT).as_posix())
        from rebuild_on_demand_shapes import main as rebuild

        rebuild(True)
        print("Updated: " + (", ".join(dict.fromkeys(changed)) if changed else "nothing (already current)"))
    verify(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--check", action="store_true", help="verify current files without writing")
    args = parser.parse_args()
    run(args.source, args.check)
