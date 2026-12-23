"""Maintain the active Chinese-name country/region emoji dictionary.

The old OpenCC Lua tables are reference data only. Do not regenerate direct
English abbreviation triggers or change ordinary word dictionaries here.
"""
from pathlib import Path
import argparse
import re
import xml.etree.ElementTree as ET
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "词库来源" / "emojiall.xlsx"
EMOJI = ROOT / "xingbao.biaoqing.dict.yaml"
ENGLISH = ROOT / "xingbao.yingwen.dict.yaml"
TABLES = ("user", "danzi", "wxw", "cizu", "chaojizici", "yingwen")
KEYS = str.maketrans("aiou", "sklj")
NS = {"x": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}

def pairs(path):
    body = path.read_text(encoding="utf-8-sig").split("...", 1)[1]
    return [tuple(line.split("\t")[:2]) for line in body.splitlines()
            if "\t" in line and not line.lstrip().startswith("#")]

def countries(source):
    with ZipFile(source) as archive:
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
    result = []
    for row in sheet.findall("x:sheetData/x:row", NS)[1:]:
        values = [c.findtext("x:v", namespaces=NS) for c in row.findall("x:c", NS)]
        flag, _, label = values
        assert label.startswith("旗:") and len(flag) == 2
        iso = "".join(chr(ord(c) - 0x1F1E6 + ord("A")) for c in flag)
        assert re.fullmatch("[A-Z]{2}", iso)
        result.append((label.split(":", 1)[1].strip(), iso, flag))
    assert len(result) == len({r[0] for r in result}) == len({r[1] for r in result}) == 258
    return result

def rules(source):
    index = {}
    for table in TABLES:
        for name, code in pairs(ROOT / f"xingbao.{table}.dict.yaml"):
            if re.fullmatch("[a-z]{2,8}", code):
                index.setdefault(name, set()).add(code)
    # No ordinary entry for Zambia in current dictionary. Confirmed three
    # initials from 赞(zf), 比(bk), 亚(ys). Only the emoji trigger is added.
    index.setdefault("赞比亚", {"zby"})
    required, obsolete = set(), set()
    for name, iso, flag in countries(source):
        if name not in index:
            raise ValueError(f"Missing existing code for country: {name}")
        for code in index[name]:
            required.update(((iso + flag, code), (flag, code)))
        obsolete.add((flag, iso.lower().translate(KEYS)))
    return required, obsolete - required

def check(source):
    required, obsolete = rules(source)
    rows = pairs(EMOJI)
    present = set(rows)
    assert len(rows) == len(present), "Duplicate emoji entries"
    assert not (required - present), f"Missing country-name candidates: {sorted(required-present)[:12]}"
    assert not (obsolete & present), f"Old direct abbreviation flag codes: {sorted(obsolete&present)[:12]}"
    assert "# BEGIN 国家/地区两位代码 Emoji" not in ENGLISH.read_text(encoding="utf-8-sig")
    samples = {("🚗", "we"), ("🚗", "je"), ("🚗", "qkwe"),
               ("🐱", "mzu"), ("🐶", "gdu"), ("🌸", "hqii"), ("🐟", "ylu")}
    assert samples <= present, f"Missing common emoji: {sorted(samples-present)}"
    print(f"PASS: 258 country names, {len(required)} flag/name code pairs; {len(rows)} emoji rows")

def apply(source):
    required, obsolete = rules(source)
    text = EMOJI.read_text(encoding="utf-8-sig")
    header, body = text.split("...", 1)
    kept, seen = [], set()
    for line in body.splitlines():
        if not line.strip():
            continue
        pair = tuple(line.split("\t")[:2])
        if pair in obsolete or pair in seen:
            continue
        kept.append(line)
        seen.add(pair)
    # Combined code+flag before a bare flag when adding a new country pair.
    for value, code in sorted(required - seen, key=lambda pair: (pair[1], not pair[0][:2].isascii(), pair[0])):
        kept.append(f"{value}\t{code}")
    english = ENGLISH.read_text(encoding="utf-8-sig")
    english = re.sub(r"(?ms)^# BEGIN 国家/地区两位代码 Emoji[^\n]*\n.*?^# END 国家/地区两位代码 Emoji[^\n]*\n", "", english)
    EMOJI.write_text(header + "...\n" + "\n".join(kept) + "\n", encoding="utf-8", newline="\n")
    if english != ENGLISH.read_text(encoding="utf-8-sig"):
        ENGLISH.write_text(english, encoding="utf-8", newline="\n")
    check(source)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=SOURCE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    (check if args.check else apply)(args.source)

