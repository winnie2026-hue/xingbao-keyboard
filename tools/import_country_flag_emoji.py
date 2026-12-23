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
EMOJI = ROOT / "xingbao.emoji.dict.yaml"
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
    alive = {code for codes in index.values() for code in codes}
    required, obsolete, flags, iso_of = set(), set(), {}, {}
    for name, iso, flag in countries(source):
        if name not in index:
            raise ValueError(f"Missing existing code for country: {name}")
        for code in index[name]:
            # 2026-12-23 起只保留裸国旗候选；两位字母缩写+旗形式已废止，不再要求。
            required.add((flag, code))
            flags.setdefault(flag, set()).add(code)
        obsolete.add((flag, iso.lower().translate(KEYS)))
        iso_of[iso] = flag
    return required, obsolete - required, flags, iso_of, alive


# 2026-12-23 形码改字根后这五国旧码已被别的词占用，旗帜码只允许等于中文名编码。
STRICT_FLAGS = {"🇧🇸", "🇧🇿", "🇬🇬", "🇯🇪", "🇱🇾"}


def flag_of(value, flags, iso_of):
    """行文本属于国家/地区旗帜时返回该旗帜，否则返回 None。"""
    if value in flags:
        return value
    if len(value) > 2 and value[2:] in flags:
        return iso_of.get(value[:2])
    return None


def stale_flag_pair(value, code, flags, iso_of, alive):
    """旗帜行的编码既不是中文名编码、也不对应任何在用中文词时，就是过期旧码。"""
    flag = flag_of(value, flags, iso_of)
    if not flag:
        return False
    if code in flags[flag]:
        return False
    # 别名（中国大陆/香港/澳门/英格兰/澳洲等）只要编码仍是真实中文词码就保留。
    return flag in STRICT_FLAGS or code not in alive


def stale_country_codes(rows, flags, iso_of, alive):
    return [(v, c) for v, c in rows if stale_flag_pair(v, c, flags, iso_of, alive)]

def check(source):
    required, obsolete, flags, iso_of, alive = rules(source)
    rows = pairs(EMOJI)
    present = set(rows)
    assert len(rows) == len(present), "Duplicate emoji entries"
    assert not (required - present), f"Missing country-name candidates: {sorted(required-present)[:12]}"
    assert not (obsolete & present), f"Old direct abbreviation flag codes: {sorted(obsolete&present)[:12]}"
    stale = stale_country_codes(rows, flags, iso_of, alive)
    assert not stale, f"Stale country flag codes: {sorted(stale)[:12]}"
    assert "# BEGIN 国家/地区两位代码 Emoji" not in ENGLISH.read_text(encoding="utf-8-sig")
    samples = {("🚗", "we"), ("🚗", "je"), ("🚗", "qkwe"),
               ("🐱", "mzu"), ("🐶", "gdu"), ("🌸", "hqii"), ("🐟", "ylu")}
    assert samples <= present, f"Missing common emoji: {sorted(samples-present)}"
    print(f"PASS: 258 country names, {len(required)} flag/name code pairs; {len(rows)} emoji rows")

def apply(source):
    required, obsolete, flags, iso_of, alive = rules(source)
    text = EMOJI.read_text(encoding="utf-8-sig")
    header, body = text.split("...", 1)
    kept, seen = [], set()
    for line in body.splitlines():
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        pair = tuple(line.split("\t")[:2])
        # 旧缩写直码、重复行、中文名改码后遗留的废弃旗帜码一律移除。
        if pair in obsolete or pair in seen or stale_flag_pair(pair[0], pair[1], flags, iso_of, alive):
            continue
        kept.append(line)
        seen.add(pair)
    # 只补缺失的裸旗候选。
    for value, code in sorted(required - seen, key=lambda pair: (pair[1], pair[0])):
        kept.append(f"{value}\t{code}")
    # 分区：非旗帜表情/颜文字在前，国家/地区裸旗单独成块置末，块内按编码排序。
    non_flag, flag = [], []
    for line in kept:
        if line.lstrip().startswith("#"):
            continue
        pair = tuple(line.split("\t")[:2])
        if flag_of(pair[0], flags, iso_of):
            flag.append(line)
        else:
            non_flag.append(line)
    flag.sort(key=lambda ln: (ln.split("\t")[1], ln.split("\t")[0]))
    body_out = (non_flag + [f"#region 国家/地区裸旗（{len(flag)} 条）"]
                + flag + ["#endregion"])
    english = ENGLISH.read_text(encoding="utf-8-sig")
    english = re.sub(r"(?ms)^# BEGIN 国家/地区两位代码 Emoji[^\n]*\n.*?^# END 国家/地区两位代码 Emoji[^\n]*\n", "", english)
    EMOJI.write_text(header + "...\n" + "\n".join(body_out) + "\n", encoding="utf-8", newline="\n")
    if english != ENGLISH.read_text(encoding="utf-8-sig"):
        ENGLISH.write_text(english, encoding="utf-8", newline="\n")
    check(source)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, nargs="?", default=SOURCE)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    (check if args.check else apply)(args.source)

