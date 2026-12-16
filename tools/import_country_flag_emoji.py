"""Import two-letter country/region codes and their flag Emoji from emojiall.xlsx.

The ordinary scheme first emits an uppercase code from xingbao.yingwen, then
lazy_simplifier appends the matching flag from the sharded Emoji tables.
"""

from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import argparse
import json
import re

import openpyxl


ROOT = Path(__file__).resolve().parent.parent
DEFAULT_SOURCE = ROOT / "词库来源" / "emojiall.xlsx"
ENGLISH_DICT = ROOT / "xingbao.yingwen.dict.yaml"
DATA = ROOT / "opencc" / "Data"
AGGREGATE = DATA / "xingbao_emoji_phrases.lua"
INDEX = DATA / "xingbao_emoji_phrases_index.lua"
SHARD_TEMPLATE = "xingbao_emoji_phrases_{}.lua"
START = "# BEGIN 国家/地区两位代码 Emoji（自动生成，请勿手改）"
END = "# END 国家/地区两位代码 Emoji"
VOWEL_KEYS = str.maketrans({"a": "s", "i": "k", "o": "l", "u": "j"})
ENTRY = re.compile(r'^  \["((?:[^"\\]|\\.)*)"\] = .*,\s*$')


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
    return rows


def decode_key(raw: str) -> str:
    return json.loads('"' + raw + '"')


def update_lua_table(path: Path, additions: dict[str, str], aggregate: bool) -> bool:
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
    for key, flag in additions.items():
        if key in existing:
            if flag not in existing[key]:
                raise ValueError(f"existing {key!r} mapping must be merged manually: {existing[key]}")
            continue
        if aggregate:
            existing[key] = f'  ["{key}"] = {{ "{flag}" }},'
        else:
            existing[key] = f'  ["{key}"] = "{flag}",'
    rendered = "\n".join(["return {"] + [existing[k] for k in sorted(existing)] + ["}"]) + "\n"
    if rendered == original:
        return False
    path.write_text(rendered, encoding="utf-8")
    return True


def update_english_dictionary(rows: list[tuple[str, str, str]]) -> bool:
    original = ENGLISH_DICT.read_text(encoding="utf-8")
    lines = original.splitlines()
    if START in lines:
        start = lines.index(START)
        end = lines.index(END, start)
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
        START,
        "# 来源：词库来源/emojiall.xlsx；编码按英文元音移键 a→s、i→k、o→l、u→j。",
    ]
    section.extend(f"{code}\t{input_code(code)}" for code, _, _ in sorted(rows))
    section.append(END)
    section.append("")
    body[insert_at:insert_at] = section
    rendered = "\n".join(body) + "\n"
    if rendered == original:
        return False
    ENGLISH_DICT.write_text(rendered, encoding="utf-8")
    return True


def candidate_reachability(rows: list[tuple[str, str, str]]) -> tuple[int, list[tuple[str, str, int]]]:
    tables = [
        "xingbao.user.dict.yaml",
        "xingbao.fuhao.dict.yaml",
        "xingbao.danzi.dict.yaml",
        "xingbao.wxw.dict.yaml",
        "xingbao.cizu.dict.yaml",
        "xingbao.chaojizici.dict.yaml",
    ]
    counts = defaultdict(int)
    for name in tables:
        for line in (ROOT / name).read_text(encoding="utf-8-sig").splitlines():
            fields = line.split("\t")
            if len(fields) >= 2:
                normalized = re.sub(r"[0-9]+$", "", fields[1])
                counts[normalized] += 1
    positions = []
    same_input_seen = defaultdict(int)
    for code, _, _ in sorted(rows):
        key = input_code(code)
        same_input_seen[key] += 1
        position = counts[key] + same_input_seen[key]
        positions.append((code, key, position))
    return max(position for _, _, position in positions), [item for item in positions if item[2] > 5]


def verify(rows: list[tuple[str, str, str]]) -> None:
    english = ENGLISH_DICT.read_text(encoding="utf-8").splitlines()
    english_pairs = {tuple(line.split("\t")[:2]) for line in english if "\t" in line}
    missing_english = [code for code, _, _ in rows if (code, input_code(code)) not in english_pairs]
    if missing_english:
        raise AssertionError(f"missing English candidates: {missing_english[:10]}")

    aggregate = AGGREGATE.read_text(encoding="utf-8")
    missing_aggregate = [code for code, flag, _ in rows if f'["{code}"] = {{ "{flag}" }}' not in aggregate]
    if missing_aggregate:
        raise AssertionError(f"missing aggregate mappings: {missing_aggregate[:10]}")

    index = INDEX.read_text(encoding="utf-8")
    shards = {}
    for code, flag, _ in rows:
        bucket = format(ord(code[0]) & 0xF, "x")
        if f'["{code[0]}"] = "{bucket}"' not in index:
            raise AssertionError(f"missing index for {code[0]}")
        if bucket not in shards:
            shards[bucket] = (DATA / SHARD_TEMPLATE.format(bucket)).read_text(encoding="utf-8")
        if f'["{code}"] = "{flag}"' not in shards[bucket]:
            raise AssertionError(f"missing shard mapping: {code}")

    maximum, crowded = candidate_reachability(rows)
    if crowded:
        raise AssertionError(f"country code would fall beyond Emoji scan page: {crowded[:10]}")
    print(f"PASS: {len(rows)} unique country/region codes and flags")
    print("PASS: English candidates, aggregate Emoji table, index and runtime shards agree")
    print(f"PASS: every country code is within the first Emoji scan page (latest position: {maximum})")


def run(source: Path, check_only: bool) -> None:
    rows = load_rows(source)
    if not check_only:
        changed = []
        if update_english_dictionary(rows):
            changed.append(ENGLISH_DICT.name)
        additions = {code: flag for code, flag, _ in rows}
        if update_lua_table(AGGREGATE, additions, aggregate=True):
            changed.append(AGGREGATE.name)
        by_bucket = defaultdict(dict)
        for code, flag, _ in rows:
            by_bucket[format(ord(code[0]) & 0xF, "x")][code] = flag
        for bucket, items in sorted(by_bucket.items()):
            path = DATA / SHARD_TEMPLATE.format(bucket)
            if update_lua_table(path, items, aggregate=False):
                changed.append(path.name)
        first_letters = {code[0] for code, _, _ in rows}
        index_entries = {letter: format(ord(letter) & 0xF, "x") for letter in first_letters}
        if update_lua_table(INDEX, index_entries, aggregate=False):
            changed.append(INDEX.name)
        print("Updated: " + (", ".join(changed) if changed else "nothing (already current)"))
    verify(rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", nargs="?", type=Path, default=DEFAULT_SOURCE)
    parser.add_argument("--check", action="store_true", help="verify current files without writing")
    args = parser.parse_args()
    run(args.source, args.check)
