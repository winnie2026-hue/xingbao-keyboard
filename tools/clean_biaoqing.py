# -*- coding: utf-8 -*-
"""清理 biaoqing：只留常用聊天表情 emoji + 裸旗 + 颜文字；清死码。默认 dry-run。

口径（用户已确认）：
- 只留常用聊天表情：人脸/手势/人物/家庭/动物/食物/物品/交通/天气/自然/旗帜(裸旗)。
- 删：箭头、扑克花色、星座、几何方块、标识、麻将/扑克/花牌、文字方块、区域字母、圈号单位、
  数学/标点/货币/字母符号/谚文拼音假名等一切非表情符号。
- 国家缩写+旗(CN🇨🇳)整串删，只留裸旗。
- 同一表情挂的废弃旧码/死码：码不在中文词占用集合即删；有效活码保留。
"""
from __future__ import annotations
import argparse
import re
from pathlib import Path
from collections import defaultdict
import emoji

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "xingbao.emoji.dict.yaml"
ALIVE_TABLES = ("user", "danzi", "wxw", "cizu", "chaojizici", "yingwen", "fuhao")
FLAG_RE = re.compile("[\U0001F1E6-\U0001F1FF]{2}")

# ---- 区块白名单：保留聊天表情 ----
def keep_block(cp: int) -> bool:
    if 0x1F600 <= cp <= 0x1F64F: return True   # 人脸表情
    if 0x1F680 <= cp <= 0x1F6FF: return True   # 交通
    if 0x1F900 <= cp <= 0x1F9FF: return True   # 手势/人物/动物
    if 0x1FA00 <= cp <= 0x1FAFF: return True   # 物品/动物/身体
    if 0x1F300 <= cp <= 0x1F5FF: return True   # 自然/动物/食物/物品/庆祝/服饰
    if 0x1F1E6 <= cp <= 0x1F1FF: return True   # 裸旗
    # 2600-26FF / 2700-27BF 逐字符再筛
    return False

def keep_misc(cp: int) -> bool:
    # 2600-26FF：剔星座 2648-2653、棋子 265F、扑克花色 2660-2663
    if 0x2648 <= cp <= 0x2653: return False
    if cp == 0x265F: return False
    if 0x2660 <= cp <= 0x2663: return False
    if 0x2600 <= cp <= 0x26FF: return True
    # 2700-27BF：剔宗教十字架 271D 2721、符号 2733 2734
    if cp in (0x271D, 0x2721, 0x2733, 0x2734): return False
    if 0x2700 <= cp <= 0x27BF: return True
    return False

DROP_BLOCKS = [
    (0x1F000, 0x1F02F, "麻将"), (0x1F0A0, 0x1F0FF, "扑克花牌"),
    (0x1F100, 0x1F1DD, "区域字母方块"), (0x1F200, 0x1F2FF, "文字方块"),
    (0x2190, 0x21FF, "箭头"), (0x2934, 0x2935, "箭头"),
    (0x2B00, 0x2BFF, "箭头几何"), (0x25A0, 0x25FF, "几何"),
    (0x2580, 0x259F, "块"), (0x1F700, 0x1F77F, "色块"),
]

def drop_reason(cp: int) -> str | None:
    for lo, hi, name in DROP_BLOCKS:
        if lo <= cp <= hi: return name
    return None

# 明确非表情：扑克花色、宗教信仰符号、几何/方块、字母数字方块
DROP_CP = {    0x2660, 0x2663, 0x2665, 0x2666,          # 花色 ♠♣♥♦
    0x2626, 0x262A, 0x262E, 0x262F, 0x2638,  # ☦☪☮☯☸
    0x1F549, 0x1F54B, 0x1F54C, 0x1F54D, 0x1F54E, 0x1F6D0,
    0x26AA, 0x26AB, 0x1F4A0,
    0x1F532, 0x1F533, 0x1F536, 0x1F537, 0x1F538, 0x1F539, 0x1F53C, 0x1F53D,
    0x1F51F, 0x1F520, 0x1F521, 0x1F522, 0x1F523, 0x1F524,
}

KAOMOJI_PARTS = set("()[]（）〔〕【】^´｀ω▽∀ノ・*°≥≤―~￣ﾟﾛ┐└┌┘├┤─╯╰╮╭зεзлㄟﻌ◉ө͝ႪДᴗᴥ⊃˘ᴛ⊙ϖ")
EMPTY_BRACKETS = {"[]", "【】", "〔〕", "（）", "()", "〈〉", "《》", "「」", "『』", "〖〗", "﹙﹚", "﹛﹜", "﹝﹞", "﹤﹥", "［］", "｛｝", "＜＞", "〈〉"}
LATIN_WORD = re.compile(r"[a-zA-Z]{2,}")

# 常用时间/物品表情（2300 区段里只保留这些，其余控制符号删）
KEEP_CP = {0x231A, 0x231B, 0x23F0, 0x23F1, 0x23F2, 0x23F3}

def classify(text: str) -> tuple[str, str]:
    """返回 (类别, 原因)。类别: keep_emoji / keep_flag / keep_kaomoji / drop。"""
    em = [m["emoji"][0] for m in emoji.emoji_list(text)]
    cps = [ord(c) for c in em]
    # 旗帜：区域旗
    if FLAG_RE.search(text):
        if text[:2].isascii() and re.match(r"^[A-Za-z]{2}", text):
            return "drop", "缩写+旗"
        return "keep_flag", "裸旗"
    if em:
        reasons = {drop_reason(c) for c in cps}
        reasons.discard(None)
        if reasons:
            return "drop", "/".join(sorted(reasons))
        if any(c in DROP_CP for c in cps):
            return "drop", "花色/宗教/方块"
        if any(c in KEEP_CP for c in cps):
            return "keep_emoji", "时间表情"
        for c in cps:
            if keep_block(c) or keep_misc(c):
                return "keep_emoji", "表情"
        return "drop", "符号类"
    # 颜文字判定
    han = re.findall(r"[一-鿿]", text)
    if text in EMPTY_BRACKETS:
        return "drop", "空括号"
    if LATIN_WORD.search(text):
        return "drop", "字母单词"
    has_part = any(c in KAOMOJI_PARTS for c in text)
    if len(text) >= 2 and has_part and not han:
        return "keep_kaomoji", "颜文字"
    return "drop", "其他符号"

def load_alive() -> set[str]:
    alive = set()
    for table in ALIVE_TABLES:
        f = ROOT / f"xingbao.{table}.dict.yaml"
        if not f.exists(): continue
        body = f.read_text(encoding="utf-8-sig").split("...", 1)[1]
        for line in body.splitlines():
            if "\t" in line and not line.lstrip().startswith("#"):
                alive.add(line.split("\t")[1])
    return alive

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--dump", action="store_true", help="导出 dry-run 清单到发布目录")
    args = ap.parse_args()

    alive = load_alive()
    text = SRC.read_text(encoding="utf-8-sig")
    header, body = text.split("...", 1)
    out, stat, dead = [], defaultdict(int), []
    kept = defaultdict(set)
    dropped = defaultdict(set)
    for line in body.splitlines():
        if not line.strip(): continue
        p = line.split("\t")
        value, code = p[0], p[1]
        cat, reason = classify(value)
        if cat == "keep_flag":
            out.append(line); stat["keep_flag"] += 1; kept["keep_flag"].add(value); continue
        if cat == "keep_kaomoji":
            out.append(line); stat["keep_kaomoji"] += 1; kept["keep_kaomoji"].add(value); continue
        if cat == "keep_emoji":
            # 死码清理另走 sync_emoji_codes 基准对比；此处不武断按 alive 删专用码
            out.append(line); stat["keep_emoji"] += 1; kept["keep_emoji"].add(value); continue
        stat[cat] += 1; stat["drop_" + reason] = stat.get("drop_" + reason, 0) + 1
        dropped[reason].add(value)

    print("== 统计 ==")
    for k, v in sorted(stat.items()):
        print(f"  {k}: {v}")
    print(f"  死码样本: {dead[:15]}")

    if args.dump:
        od = ROOT / "发布" / "清理清单"
        od.mkdir(parents=True, exist_ok=True)
        for k, ts in kept.items():
            (od / f"保留-{k}.txt").write_text("\n".join(sorted(repr(t) for t in ts)), encoding="utf-8")
        for k, ts in dropped.items():
            safe = k.replace("/", "-")
            (od / f"删除-{safe}.txt").write_text("\n".join(sorted(repr(t) for t in ts)), encoding="utf-8")
        print(f"清单已导出: {od}")

    if args.write:
        SRC.write_text(header + "...\n" + "\n".join(out) + "\n", encoding="utf-8", newline="\n")
        print(f"已写入 {SRC}，保留 {len(out)} 行")

if __name__ == "__main__":
    main()
