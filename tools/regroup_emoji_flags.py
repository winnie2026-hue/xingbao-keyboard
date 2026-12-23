# -*- coding: utf-8 -*-
"""把 emoji 词库里的国家/地区裸旗单独成块，放到文件最后。

- 非旗帜表情/颜文字保持原顺序在前；
- 裸旗（含中文名别名）单独 #region 块置末，块内按编码、字符排序；
- 不改任何编码，只调整行序。dry-run 不写文件。
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import import_country_flag_emoji as m

ROOT = m.ROOT
EMOJI = ROOT / "xingbao.emoji.dict.yaml"
SOURCES = [ROOT / "词库来源" / "emojiall.xlsx",
           Path(r"C:\Users\Administrator\Documents\GitHub\xmjd6-personal\词库来源\emojiall.xlsx")]


def source():
    for s in SOURCES:
        if s.exists():
            return s
    raise FileNotFoundError("emojiall.xlsx 未找到")


def main(write=False):
    req, obsolete, flags, iso_of, alive = m.rules(source())
    text = EMOJI.read_text(encoding="utf-8-sig")
    header, body = text.split("...", 1)
    non_flag, flag, comments = [], [], []
    for line in body.splitlines():
        if not line.strip():
            continue
        if line.lstrip().startswith("#"):
            comments.append(line)
            continue
        pair = tuple(line.split("\t")[:2])
        if m.flag_of(pair[0], flags, iso_of):
            flag.append(line)
        else:
            non_flag.append(line)

    flag.sort(key=lambda ln: (ln.split("\t")[1], ln.split("\t")[0]))
    print(f"非旗帜 {len(non_flag)} 行；旗帜 {len(flag)} 行；注释 {len(comments)} 行")

    if not write:
        print("dry-run，未写文件。加 --write 落库。")
        return

    out = [header.rstrip(), "..."]
    out.extend(non_flag)
    out.append(f"#region 国家/地区裸旗（{len(flag)} 条）")
    out.extend(flag)
    out.append("#endregion")
    EMOJI.write_text("\n".join(out) + "\n", encoding="utf-8", newline="\n")
    print(f"WROTE {len(non_flag)} + {len(flag)}")


if __name__ == "__main__":
    main(write="--write" in sys.argv)
