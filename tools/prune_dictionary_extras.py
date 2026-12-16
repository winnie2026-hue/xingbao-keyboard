"""Disable agreed dictionary extras; check exact output against a pre-change backup.
Never deploys or changes learning data. Bulk rewrites preserve untouched line bytes.
"""
from pathlib import Path
from collections import Counter
import argparse
import json
import re
import zipfile

FILES = ("xingbao.cizu.dict.yaml", "xingbao.chaojizici.dict.yaml",
         "xingbao.same_code_short_first.dict.yaml")
KEEP = {"", "核心词库", "核心四字", "水果", "常用"}
PREFIX = "# [词库去杂停用] "


def entries(data):
    started = False
    for line in data.decode("utf-8-sig").splitlines():
        if line.strip() == "...":
            started = True
            continue
        if started and line.strip() and not line.lstrip().startswith("#"):
            parts = line.split("\t")
            assert len(parts) >= 2, repr(line)
            yield parts


def singles(data):
    return [parts for parts in entries(data) if len(parts[0]) == 1]


def prune(name, data):
    out = []
    disabled = Counter()
    region = ""
    started = False
    for raw in data.splitlines(keepends=True):
        line = raw.decode("utf-8-sig")
        if line.strip() == "...":
            started = True
        elif started and line.startswith("#region"):
            region = line.removeprefix("#region").strip().strip(" ()（）")
        elif started and line.startswith("#endregion"):
            region = ""
        elif started and line.strip() and not line.lstrip().startswith("#"):
            text, *_ = line.rstrip("\r\n").split("\t")
            if len(text) > 1 and (name != FILES[0] or region not in KEEP):
                raw = PREFIX.encode("utf-8") + raw
                disabled[region or "散项"] += 1
        if not started and line.startswith("version:"):
            ending = "\r\n" if raw.endswith(b"\r\n") else "\n"
            raw = ('version: "2026.12.12.2"' + ending).encode("utf-8")
        out.append(raw)
    result = b"".join(out)
    assert singles(data) == singles(result), name
    assert sum(disabled.values()) == len(list(entries(data))) - len(list(entries(result)))
    if name == FILES[0]:
        assert set(disabled) and not set(disabled).intersection(KEEP)
    else:
        assert all(len(row[0]) == 1 for row in entries(result))
    return result, dict(disabled)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("backup", type=Path)
    parser.add_argument("--scope", choices=("live", "source"), default="live")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    with zipfile.ZipFile(args.backup) as archive:
        for name in FILES:
            original = archive.read(args.scope + "/" + name)
            expected, removed = prune(name, original)
            path = args.root / name
            actual = path.read_bytes()
            if args.apply and actual == original:
                path.write_bytes(expected)  # Mechanical filtering of dictionary rows.
            assert path.read_bytes() == expected, name
            print(json.dumps({"file": name, "disabled_rows": sum(removed.values()),
                              "regions": removed, "preserved_single_rows": len(singles(original)),
                              "remaining_word_rows": sum(len(p[0]) > 1 for p in entries(expected))},
                             ensure_ascii=False))
        # Import order must stay identical except the explicitly disabled fjcy table.
        name = "xingbao.extended.dict.yaml"
        before = archive.read(args.scope + "/" + name).decode("utf-8-sig")
        after = (args.root / name).read_text(encoding="utf-8-sig")
        imports = lambda s: re.findall(r"^  - (xingbao\.[\w_]+)", s, re.M)
        assert imports(after) == [item for item in imports(before) if item != "xingbao.fjcy"]
        # fjcy contains no single characters, so disabling it cannot remove one.
        assert not singles((args.root / "xingbao.fjcy.dict.yaml").read_bytes())
    print("PASS: exact pruned output, all single-character rows/order, import order, fjcy contains no singles")


if __name__ == "__main__":
    main()

