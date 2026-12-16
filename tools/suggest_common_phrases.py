"""List frequent 2-4 character phrases missing from the active Xingbao tables."""

from pathlib import Path
import argparse
import itertools
import re


ROOT = Path(__file__).resolve().parent.parent
ACTIVE_TABLES = (
    "xingbao.user.dict.yaml",
    "xingbao.fuhao.dict.yaml",
    "xingbao.danzi.dict.yaml",
    "xingbao.wxw.dict.yaml",
    "xingbao.cizu.dict.yaml",
    "xingbao.chaojizici.dict.yaml",
    "xingbao.yingwen.dict.yaml",
)
CORPUS_NOISE = {"回复日期"}
BATCH_PREFIX = "#region 高频通用词"
REGION_PREFIX = "#region "
FINAL_KEYS = {
    "ua": "q", "iu": "q", "ei": "w", "un": "w", "e": "e", "eh": "e",
    "eng": "r", "uan": "t", "van": "t", "ong": "y", "iong": "y",
    "ang": "p", "a": "s", "ia": "s", "ou": "d", "ie": "d", "an": "f",
    "uai": "g", "ing": "g", "ai": "h", "ue": "h", "ve": "h", "u": "j",
    "er": "j", "i": "k", "uo": "l", "v": "l", "o": "l", "in": "b",
    "ui": "b", "en": "n", "ian": "m", "uang": "m", "iang": "x",
    "iao": "c", "ao": "z",
}


def entries(path):
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if not line or line.startswith("#") or "\t" not in line:
            continue
        yield line.split("\t")


def double_codes(syllable):
    if syllable in {"ju", "qu", "xu", "yu"}:
        return [syllable[0] + "l"]
    if syllable[0] in "aeo":
        initials, final = ["x"], syllable
    elif syllable.startswith("sh"):
        initials, final = ["e"], syllable[2:]
    elif syllable.startswith("zh"):
        final = syllable[2:]
        initials = ["f", "q"] if final in {"ai", "ao", "e"} else (["q"] if final in {"an", "ang", "ei", "en", "eng", "u", "un"} else ["f"])
    elif syllable.startswith("ch"):
        final = syllable[2:]
        initials = ["w", "j"] if final in {"ao", "e"} else (["j"] if final in {"ai", "an", "ang", "en", "eng", "u", "un"} else ["w"])
    else:
        initials, final = [syllable[0]], syllable[1:]
    finals = [FINAL_KEYS[final]]
    if final == "uang":
        finals.append("x")
    return [initial + key for initial, key in itertools.product(initials, finals)]


def shape_index():
    result = {}
    for fields in entries(ROOT / "xingbao.danzi.dict.yaml"):
        if len(fields) < 2 or len(fields[1]) < 3:
            continue
        result.setdefault((fields[0], fields[1][:2]), fields[1][2])
    for fields in entries(ROOT / "xingbao.cx.dict.yaml"):
        if len(fields) < 2 or len(fields[1]) < 4 or not fields[1].startswith("o"):
            continue
        result.setdefault((fields[0], fields[1][1:3]), fields[1][3])
        result.setdefault((fields[0], None), fields[1][3])
    return result


def encode(text, pinyin, _shapes=None):
    sounds = [double_codes(syllable) for syllable in pinyin]
    choices = []
    if len(text) == 2:
        choices = itertools.product(*sounds)
        codes = ["".join(parts) for parts in choices]
    elif len(text) == 3:
        choices = itertools.product(*(list(dict.fromkeys(code[0] for code in item)) for item in sounds))
        codes = ["".join(parts) for parts in choices]
    else:
        selected = sounds[:3] + sounds[-1:]
        choices = itertools.product(*(list(dict.fromkeys(code[0] for code in item)) for item in selected))
        codes = ["".join(parts) for parts in choices]
    return list(dict.fromkeys(codes))


def cizu_parts():
    text = (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    start = text.find(BATCH_PREFIX)
    if start < 0:
        return text, ""
    end = text.find(REGION_PREFIX, start + len(BATCH_PREFIX))
    return text[:start], "" if end < 0 else text[end:]


def candidates(min_weight=0, limit=None):
    existing = set()
    for name in ACTIVE_TABLES:
        if name == "xingbao.cizu.dict.yaml":
            before, after = cizu_parts()
            lines = (before + after).splitlines()
            existing.update(line.split("\t", 1)[0] for line in lines if "\t" in line and not line.startswith("#"))
        else:
            existing.update(fields[0] for fields in entries(ROOT / name))
    shapes = shape_index()
    best = {}
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 3 or not fields[2].isdigit():
            continue
        text, syllables, weight = fields[0], fields[1].split(), int(fields[2])
        if weight < min_weight:
            continue
        if not 2 <= len(text) <= 4 or len(syllables) != len(text):
            continue
        if text in existing or text in CORPUS_NOISE or not re.fullmatch(r"[\u3400-\u9fff]+", text):
            continue
        try:
            codes = encode(text, syllables, shapes)
        except (KeyError, IndexError):
            continue
        if codes and (text not in best or weight > best[text][0]):
            best[text] = (weight, codes, " ".join(syllables))
    ranked = sorted(best.items(), key=lambda item: (-item[1][0], item[0]))
    return ranked if limit is None else ranked[:limit]


def suggestions(limit, min_weight):
    ranked = candidates(min_weight, limit)
    for text, (weight, codes, pinyin) in ranked:
        print(f"{text}\t{','.join(codes)}\t{weight}\t{pinyin}")


def write_batch(min_weight):
    ranked = candidates(min_weight)
    before, after = cizu_parts()
    lines = [before.rstrip(), f"{BATCH_PREFIX}（pinyin_simp 词频不低于{min_weight}，2026-12-16）"]
    for text, (_, codes, _) in ranked:
        lines.extend(f"{text}\t{code}" for code in codes)
    if after:
        lines.append(after.strip())
    lines.append("")
    (ROOT / "xingbao.cizu.dict.yaml").write_text("\n".join(lines), encoding="utf-8")
    print(f"WROTE: {len(ranked)} phrases, {sum(len(item[1][1]) for item in ranked)} code rows")
    from rebuild_on_demand_shapes import main as rebuild
    rebuild(True)


def check_batch(min_weight):
    text = (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    start = text.index(BATCH_PREFIX)
    end = text.find(REGION_PREFIX, start + len(BATCH_PREFIX))
    body = text[start:] if end < 0 else text[start:end]
    actual = {}
    for line in body.splitlines():
        if line and not line.startswith("#") and "\t" in line:
            text, code = line.split("\t", 1)[:2]
            actual.setdefault(text, []).append(code)
    expected = {item[0] for item in candidates(min_weight)}
    assert set(actual) <= expected, (len(actual), len(expected))
    assert not CORPUS_NOISE.intersection(actual)
    from rebuild_on_demand_shapes import rebuild
    rendered, _, _ = rebuild()
    assert rendered == (ROOT / "xingbao.cizu.dict.yaml").read_text(encoding="utf-8-sig")
    print(f"PASS: {len(actual)} eligible frequent phrases and {sum(map(len, actual.values()))} code rows; codes are stable under on-demand shape rebuilding")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=int, default=200)
    parser.add_argument("--min-weight", type=int, default=0)
    parser.add_argument("--check-batch", action="store_true")
    parser.add_argument("--write-batch", action="store_true")
    args = parser.parse_args()
    shapes = shape_index()
    assert encode("正数", ["zheng", "shu"], shapes) == ["qrej"]
    assert encode("主菜", ["zhu", "cai"], shapes) == ["qjch"]
    assert encode("棒棒的", ["bang", "bang", "de"], shapes) == ["bbd"]
    assert double_codes("zhe") == ["fe", "qe"]
    assert [double_codes(item)[0] for item in ("ju", "qu", "xu", "yu")] == ["jl", "ql", "xl", "yl"]
    if args.write_batch:
        write_batch(args.min_weight)
    elif args.check_batch:
        check_batch(args.min_weight)
    else:
        suggestions(args.limit, args.min_weight)
