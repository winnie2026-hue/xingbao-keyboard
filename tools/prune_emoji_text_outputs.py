"""Remove Chinese prose/text outputs from the Unicode Emoji phrase data.

Keys remain Chinese trigger words. Only mapped output values containing Han
characters are removed. Real Emoji, symbols, kaomoji and flag mappings remain.
The aggregate table, runtime shards and first-character index stay in sync.
"""

from __future__ import annotations

from pathlib import Path
import argparse
import json
import re


ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "opencc" / "Data"
AGGREGATE = DATA / "xingbao_emoji_phrases.lua"
INDEX = DATA / "xingbao_emoji_phrases_index.lua"
SHARD = "xingbao_emoji_phrases_{}.lua"
AGGREGATE_ENTRY = re.compile(r'^  (\["(?:[^"\\]|\\.)*"\]) = \{ (.*) \},$')
SHARD_ENTRY = re.compile(r'^  (\["(?:[^"\\]|\\.)*"\]) = "((?:[^"\\]|\\.)*)",$')
INDEX_ENTRY = re.compile(r'^  (\["(?:[^"\\]|\\.)*"\]) = "([0-9a-f])",$')


def has_han(text: str) -> bool:
    return any(
        "\u3400" <= char <= "\u4dbf"
        or "\u4e00" <= char <= "\u9fff"
        or "\uf900" <= char <= "\ufaff"
        or "\U00020000" <= char <= "\U0002fa1f"
        for char in text
    )


def decode_lua_string(token: str) -> str:
    return json.loads(token)


def encode_lua_string(text: str) -> str:
    return json.dumps(text, ensure_ascii=False)


def load_and_filter() -> tuple[dict[str, list[str]], set[str], int, int]:
    mappings: dict[str, list[str]] = {}
    affected: set[str] = set()
    removed_values = 0
    removed_mappings = 0
    for line in AGGREGATE.read_text(encoding="utf-8").splitlines()[1:-1]:
        match = AGGREGATE_ENTRY.match(line)
        if not match:
            raise ValueError(f"unexpected aggregate entry: {line!r}")
        key = decode_lua_string(match.group(1)[1:-1])
        values = json.loads("[" + match.group(2) + "]")
        kept = [value for value in values if not has_han(value)]
        removed_values += len(values) - len(kept)
        if kept != values:
            affected.add(key)
        if kept:
            mappings[key] = kept
        else:
            removed_mappings += 1
    return mappings, affected, removed_values, removed_mappings


def render_aggregate(mappings: dict[str, list[str]]) -> str:
    lines = ["return {"]
    for key in sorted(mappings):
        values = ", ".join(encode_lua_string(value) for value in mappings[key])
        lines.append(f"  [{encode_lua_string(key)}] = {{ {values} }},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def render_shard(bucket: str, mappings: dict[str, list[str]]) -> str:
    items = {
        key: values
        for key, values in mappings.items()
        if format(ord(key[0]) & 0xF, "x") == bucket
    }
    lines = ["return {"]
    for key in sorted(items):
        joined = " ".join(items[key])
        lines.append(f"  [{encode_lua_string(key)}] = {encode_lua_string(joined)},")
    lines.append("}")
    return "\n".join(lines) + "\n"


def render_index(mappings: dict[str, list[str]]) -> str:
    first_chars = sorted({key[0] for key in mappings})
    lines = ["return {"]
    for char in first_chars:
        bucket = format(ord(char) & 0xF, "x")
        lines.append(f"  [{encode_lua_string(char)}] = " + encode_lua_string(bucket) + ",")
    lines.append("}")
    return "\n".join(lines) + "\n"


def expected_files(mappings: dict[str, list[str]]) -> dict[Path, str]:
    files = {AGGREGATE: render_aggregate(mappings), INDEX: render_index(mappings)}
    for bucket in "0123456789abcdef":
        files[DATA / SHARD.format(bucket)] = render_shard(bucket, mappings)
    return files


def verify(mappings: dict[str, list[str]]) -> None:
    assert all(not has_han(value) for values in mappings.values() for value in values)
    for path, expected in expected_files(mappings).items():
        actual = path.read_text(encoding="utf-8")
        if actual != expected:
            raise AssertionError(f"out of sync: {path}")
    for removed in ("键道", "公司", "三字经", "网恋"):
        assert removed not in mappings, removed
    assert mappings.get("诈骗") == ["💸"]
    assert mappings.get("18禁") == ["🔞", "🔞"]
    assert mappings.get("AC") == ["🇦🇨"]
    print(f"PASS: {len(mappings)} phrase mappings contain no Chinese output values")
    print("PASS: aggregate table, 16 runtime shards and index are identical in meaning")
    print("PASS: Emoji/symbol survivors include 💸, 🔞 and country flags")


def run(check_only: bool) -> None:
    mappings, affected, removed_values, removed_mappings = load_and_filter()
    files = expected_files(mappings)
    if check_only:
        changed = [str(path.relative_to(ROOT)) for path, expected in files.items()
                   if path.read_text(encoding="utf-8") != expected]
        if changed:
            raise AssertionError("files need pruning/sync: " + ", ".join(changed))
    else:
        for path, expected in files.items():
            if path.read_text(encoding="utf-8") != expected:
                path.write_text(expected, encoding="utf-8")
    print(
        f"Removed {removed_values} Chinese text value(s) from {len(affected)} mapping(s); "
        f"deleted {removed_mappings} empty mapping(s)"
    )
    verify(mappings)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify without writing")
    args = parser.parse_args()
    run(args.check)
