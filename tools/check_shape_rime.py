# -*- coding: utf-8 -*-
"""用真实 librime（隔离夹具）逐条验收形码改码：新码出词、旧码不再出词。

用法：python tools/check_shape_rime.py [--limit N]
读 backups 里修正前快照与当前 cizu 的差异，自动生成用例。
"""
from __future__ import annotations

import argparse
import csv
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import ROOT  # noqa: E402

TABLES = ("xingbao.user.dict.yaml", "xingbao.danzi.dict.yaml", "xingbao.wxw.dict.yaml",
          "xingbao.cizu.dict.yaml", "xingbao.fuhao.dict.yaml", "xingbao.biaoqing.dict.yaml",
          "xingbao.chaojizici.dict.yaml", "xingbao.yingwen.dict.yaml")

SCHEMA = """schema:
  schema_id: shapecheck
  name: shapecheck
  version: "1"
switches:
  - name: ascii_mode
    reset: 0
    states: [中文, 西文]
  - name: full_shape
    reset: 0
engine:
  processors:
    - ascii_composer
    - recognizer
    - key_binder
    - speller
    - punctuator
    - selector
    - navigator
    - express_editor
  segmentors:
    - ascii_segmentor
    - abc_segmentor
    - fallback_segmentor
  translators:
    - table_translator
menu:
  page_size: 9
speller:
  alphabet: zyxwvutsrqponmlkjihgfedcba
  initials: zyxwvutsrqponmlkjihgfedcba
  delimiter: " '"
translator:
  dictionary: xingbao.extended
  enable_completion: false
  enable_sentence: false
  enable_user_dict: false
"""


def changes(csv_path):
    rows = []
    with open(csv_path, encoding="utf-8-sig") as f:
        for r in csv.reader(f):
            if len(r) >= 4 and r[3] == "已改":
                rows.append((r[0], r[2], r[1]))
    return rows


def build_fixture(fixture: Path):
    (fixture / "ISOLATED_TEST_ONLY").touch()
    for name in TABLES + ("xingbao.extended.dict.yaml",):
        shutil.copy2(ROOT / name, fixture / name)
    (fixture / "shapecheck.schema.yaml").write_text(SCHEMA, encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--changes", type=Path,
                    default=Path(r"C:\Users\Administrator\Doubao\chats\2026-12-18\new-chat\形码修正-20261223.csv"))
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args()
    rows = changes(args.changes)
    if args.limit:
        rows = rows[:args.limit]
    fixture = Path(tempfile.mkdtemp(prefix="xingbao-shape-rime-"))
    build_fixture(fixture)
    cases = fixture / "cases.tsv"
    cases.write_text("\n".join("\t".join(r) for r in rows) + "\n", encoding="utf-8")
    # 原首位词验证：改码词落入的码组里，空格仍应上屏原首位词
    groups = defaultdict(list)
    for line in (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig").splitlines():
        if "\t" in line and not line.startswith("#"):
            w, code = line.split("\t")[:2]
            groups[code].append(w)
    first = []
    for word, fresh, _ in rows:
        group = groups.get(fresh, [])
        if len(group) > 1 and group[0] != word:
            first.append((fresh, group[0]))
    (fixture / "first.tsv").write_text("\n".join("\t".join(x) for x in dict.fromkeys(first)) + "\n",
                                       encoding="utf-8")
    shell = shutil.which("pwsh") or r"C:\Program Files\PowerShell\7\pwsh.exe"
    result = subprocess.run([shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
                             str(Path(__file__).with_suffix(".ps1")),
                             "-FixtureRoot", str(fixture), "-Cases", str(cases)],
                            capture_output=True)
    print(result.stdout.decode("utf-8", errors="replace"))
    if result.returncode:
        print(result.stderr.decode("utf-8", errors="replace"))
        print("夹具保留：", fixture)
        raise SystemExit(result.returncode)
    shutil.rmtree(fixture, ignore_errors=True)


if __name__ == "__main__":
    main()
