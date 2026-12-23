"""Read-only probe: verify given codes for new phrases against Xingbao rules.

For each (text, given) row:
  - look up readings + weight in pinyin_simp;
  - compute the standard base code(s) via encode();
  - check whether given matches a base code, or base + shape suffix;
  - list every phrase sharing the base code in the 7 active tables,
    including already-shaped (longer-code) phrases, with pinyin weight.
No file is written.
"""
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import ACTIVE_TABLES, ROOT, entries, encode, double_codes

ROWS = [
    ("简约", "jmyhu"),
    ("耐脏", "nhzp"),
    ("那倒是", "nde"),
    ("你这里", "nfl"),
    ("上墙", "epqx"),
    ("打眼", "dsyfi"),
    ("膨胀钉", "pqd"),
    ("钻孔", "zrky"),
    ("打入", "dsrj"),
    ("墙中", "qxfy"),
    ("装上", "fxep"),
    ("原状", "ytfxv"),
    ("待机", "dhjk"),
    ("售卖", "edmh"),
    ("发消息", "fxxa"),
    ("那你", "nsnk"),
    ("快被", "kgbw"),
    ("枪毙", "qxbkv"),
    ("等待", "drgh"),
    ("住一起", "qyqi"),
    ("浅聊", "qmlc"),
    ("分享欲", "fxyu"),
    ("聊得", "lcde"),
    ("告了", "gzle"),
    ("前司", "qmsk"),
    ("拿回来", "nhli"),
    ("这一年", "fyn"),
    ("房租水电", "fzed"),
    ("互不打扰", "hbdr"),
    ("做吧", "zlbs"),
    ("不适合", "behv"),
    ("染色体", "rsta"),
    ("母系社会", "mxeh"),
    ("大只", "dsfkv"),
    ("做家务", "zjwi"),
]

# 人工定拼音（pinyin_simp 查不到的口语/私人词），标准普通话读音。
MANUAL_PINYIN = {
    "耐脏": ["nai", "zang"],
    "那倒是": ["na", "dao", "shi"],
    "你这里": ["ni", "zhe", "li"],
    "上墙": ["shang", "qiang"],
    "打眼": ["da", "yan"],
    "膨胀钉": ["peng", "zhang", "ding"],
    "墙中": ["qiang", "zhong"],
    "那你": ["na", "ni"],
    "快被": ["kuai", "bei"],
    "浅聊": ["qian", "liao"],
    "告了": ["gao", "le"],
    "前司": ["qian", "si"],
    "互不打扰": ["hu", "bu", "da", "rao"],
    "母系社会": ["mu", "xi", "she", "hui"],
    "原状": ["yuan", "zhuang"],
    "大只": ["da", "zhi"],
    "住一起": ["zhu", "yi", "qi"],
    "分享欲": ["fen", "xiang", "yu"],
    "拿回来": ["na", "hui", "lai"],
    "房租水电": ["fang", "zu", "shui", "dian"],
    "做吧": ["zuo", "ba"],
    "不适合": ["bu", "shi", "he"],
}


def readings():
    table = {}
    for f in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(f) < 2:
            continue
        text, syl = f[0], tuple(f[1].split())
        weight = int(f[2]) if len(f) > 2 and f[2].isdigit() else 0
        if len(syl) == len(text):
            table.setdefault(text, [])
            if (syl, weight) not in table[text]:
                table[text].append((syl, weight))
    return table


def occupied():
    result = {}
    for name in ACTIVE_TABLES:
        for f in entries(ROOT / name):
            if len(f) < 2:
                continue
            result.setdefault(f[1], set()).add(f[0])
    return result


def base_len(text):
    if len(text) == 2:
        return 4
    if len(text) == 3:
        return 3
    return 4


def main():
    rd, used = readings(), occupied()
    for text, given in ROWS:
        bl = base_len(text)
        opts = rd.get(text, [])
        if not opts and text in MANUAL_PINYIN:
            opts = [(tuple(MANUAL_PINYIN[text]), 0)]
        print(f"\n=== {text}  given={given}  ({len(text)}字) ===")
        if not opts:
            print("  读音: 查不到，需人工定拼音")
        for syl, w in opts:
            try:
                bases = encode(text, list(syl))
            except Exception as e:
                print(f"  读音 {' '.join(syl)} 权重{w} 编码失败: {e}")
                continue
            print(f"  读音 {' '.join(syl)} 权重{w} 基础码={bases}")
        # given vs base
        if opts:
            syl = opts[0][0]
            bases = encode(text, list(syl))
            gbase, gsuf = given[:bl], given[bl:]
            if given in bases:
                print(f"  判定: given 即基础码，无后缀")
            elif gbase in bases:
                print(f"  判定: 基础码 {gbase} + 形码后缀 '{gsuf}'")
            else:
                print(f"  判定: 基础码不符！标准 {bases}，given 前缀 {gbase}")
        # same-code group under the given base
        gbase = given[:bl]
        group = sorted(used.get(gbase, set()))
        if group:
            print(f"  基础码 {gbase} 现有占用 {len(group)} 词:")
            for w in group:
                ww = next((x[1] for x in rd.get(w, [])), 0)
                # show that word's actual code in tables
                codes = sorted(c for c, ss in used.items() if w in ss)
                print(f"    - {w}  词频{ww}  编码={codes}")
        else:
            print(f"  基础码 {gbase} 无占用")


if __name__ == "__main__":
    main()
