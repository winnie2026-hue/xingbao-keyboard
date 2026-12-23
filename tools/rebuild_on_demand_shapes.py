"""Rebuild xingbao.cizu so shape suffixes appear only on real code conflicts."""

from collections import defaultdict
from pathlib import Path
import argparse
import re

import openpyxl

from import_hgcha_idioms import PINYIN_FIXES, plain_pinyin
from suggest_common_phrases import ACTIVE_TABLES, ROOT, double_codes, entries, shape_index
import xingbao_roots


CIZU = ROOT / "xingbao.cizu.dict.yaml"
SOURCE = ROOT / "词库来源"
HAN_PHRASE = re.compile(r"[\u3400-\u9fff]{2,}")
# 同码组让位门槛（与 check_candidate_rules.py 对齐）：最高频 ≥1000 且 ≥2 倍次高频，
# 且两边都有词频证据，才判悬殊、高频保基础码；否则频率相近或证据不足，整组共存。
MIN_FREQ = 1000
RATIO = 2


def han_text(text):
    """去掉标点等非汉字，只保留汉字（国家条目如 刚果（金））。"""
    return "".join(ch for ch in text if "\u3400" <= ch <= "\u9fff")
READING_FIXES = {
    "快㨗键": ("kuai", "jie", "jian"),
    "你真好": ("ni", "zhen", "hao"),
    "不支持": ("bu", "zhi", "chi"),
    "上滑": ("shang", "hua"),
    "太难受了": ("tai", "nan", "shou", "le"),
    "习惯了": ("xi", "guan", "le"),
    "改了": ("gai", "le"),
    "吃瓜": ("chi", "gua"),
    "笨死": ("ben", "si"),
    "蠢货": ("chun", "huo"),
    "蠢蛋": ("chun", "dan"),
    "更新包": ("geng", "xin", "bao"),
    "形码": ("xing", "ma"),
    "吃相": ("chi", "xiang"),
    "鸿蒙": ("hong", "meng"),
    "煮饭了": ("zhu", "fan", "le"),
    "不煮饭了": ("bu", "zhu", "fan", "le"),
    "嗯呢": ("en", "ne"),
    "嗯哼": ("en", "heng"),
    "嗯嗯嗯": ("en", "en", "en"),
    "嗯好的": ("en", "hao", "de"),
    "和面": ("huo", "mian"),
    "软和": ("ruan", "huo"),
    "得要": ("dei", "yao"),
    "幸运咖": ("xing", "yun", "ka"),
    "呲牙咧嘴": ("ci", "ya", "lie", "zui"),
    "银行帐号": ("yin", "hang", "zhang", "hao"),
}


def current_words():
    codes, order = defaultdict(list), []
    for fields in entries(CIZU):
        text, code = fields[:2]
        if text not in codes:
            order.append(text)
        if code not in codes[text]:
            codes[text].append(code)
    return codes, order


def reading_index():
    """Return readings and pinyin_simp weights; spreadsheet readings win later."""
    readings, weights = defaultdict(list), defaultdict(int)
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 2:
            continue
        text, syllables = fields[0], tuple(fields[1].split())
        if len(syllables) != len(text):
            continue
        weight = int(fields[2]) if len(fields) > 2 and fields[2].isdigit() else 0
        if syllables not in readings[text]:
            readings[text].append(syllables)
        weights[(text, syllables)] = max(weights[(text, syllables)], weight)

    spreadsheet = defaultdict(list)
    for path in sorted(SOURCE.glob("*.xlsx")):
        sheet = openpyxl.load_workbook(path, read_only=True, data_only=True).active
        for values in sheet.iter_rows(min_row=2, values_only=True):
            text = str(values[0] or "").strip()
            if not HAN_PHRASE.fullmatch(text):
                continue
            source = PINYIN_FIXES.get(text, values[2] if len(values) > 2 else "")
            syllables = tuple(plain_pinyin(source))
            if len(syllables) == len(text) and syllables not in spreadsheet[text]:
                spreadsheet[text].append(syllables)
                if syllables not in readings[text]:
                    readings[text].append(syllables)
    for text, syllables in READING_FIXES.items():
        if syllables not in readings[text]:
            readings[text].insert(0, syllables)
    return readings, spreadsheet, weights


def code_parts(text, syllables, shapes):
    text = han_text(text)
    sounds = [double_codes(syllable) for syllable in syllables]
    if len(text) == 2:
        bases = [a + b for a in sounds[0] for b in sounds[1]]
    elif len(text) == 3:
        bases = [a + b + c for a in dict.fromkeys(x[0] for x in sounds[0])
                 for b in dict.fromkeys(x[0] for x in sounds[1])
                 for c in dict.fromkeys(x[0] for x in sounds[2])]
    else:
        selected = sounds[:3] + sounds[-1:]
        bases = [""]
        for item in selected:
            bases = [prefix + initial for prefix in bases
                     for initial in dict.fromkeys(code[0] for code in item)]

    suffixes = xingbao_roots.suffixes(text, sounds)
    return list(dict.fromkeys(bases)), suffixes


def choose_readings(words, old_codes, readings, spreadsheet, weights, shapes):
    chosen, missing = {}, []
    for text in words:
        options = spreadsheet.get(text) or readings.get(text, [])
        if not options:
            missing.append(text)
            continue
        scored = []
        for syllables in options:
            try:
                bases, suffixes = code_parts(text, syllables, shapes)
            except (KeyError, IndexError):
                continue
            generated = set(bases)
            generated.update(base + suffix for base in bases for suffix in suffixes)
            matches = sum(code in generated for code in old_codes[text])
            scored.append((matches, weights[(text, syllables)], syllables, bases, suffixes))
        if not scored:
            missing.append(text)
            continue
        chosen[text] = max(scored, key=lambda item: (item[0], item[1]))
    return chosen, missing


def external_phrase_codes():
    result = defaultdict(set)
    for name in ACTIVE_TABLES:
        if name == CIZU.name:
            continue
        for fields in entries(ROOT / name):
            if len(fields) >= 2 and HAN_PHRASE.fullmatch(fields[0]):
                result[fields[1]].add(fields[0])
    return result


def char_readings():
    """单字读音兜底：整词在词频表和 xlsx 里都查不到时，按字拼。"""
    result = {}
    for fields in entries(ROOT / "pinyin_simp.dict.yaml"):
        if len(fields) < 2 or len(fields[0]) != 1:
            continue
        weight = int(fields[2]) if len(fields) > 2 and fields[2].isdigit() else 0
        current = result.get(fields[0])
        if current is None or weight > current[1]:
            result[fields[0]] = (fields[1].split()[0], weight)
    return result


DAILY_REGIONS = ("口语功能词", "日常高频短语", "日常语气与应答", "聊天高频短词", "五笔词库补拼音码")


def daily_region_words():
    """收口语/日常类 region 里的词，这些词必须保留基础码。"""
    result, inside = set(), False
    for line in CIZU.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("#region"):
            inside = any(key in line for key in DAILY_REGIONS)
            continue
        if line.startswith("#") or "\t" not in line:
            continue
        if inside:
            result.add(line.split("\t", 1)[0])
    return result


def rebuild():
    old_codes, words = current_words()
    word_position = {text: index for index, text in enumerate(words)}
    readings, spreadsheet, weights = reading_index()
    shapes = shape_index()
    chosen, missing = choose_readings(words, old_codes, readings, spreadsheet, weights, shapes)
    if missing:
        # 新导入的词（搜狗 A 级、动态词固化）大多不在 pinyin_simp 的多字条目里，
        # 按单字读音拼出候选读音再判一次，避免整表重建被卡住。
        chars = char_readings()
        for text in list(missing):
            if any(ch not in chars for ch in text):
                continue
            syllables = tuple(chars[ch][0] for ch in text)
            if len(syllables) == len(text) and syllables not in readings[text]:
                readings[text].append(syllables)
        chosen_retry, missing = choose_readings(missing, old_codes, readings, spreadsheet, weights, shapes)
        chosen.update(chosen_retry)
    if missing:
        # 没有读音证据的词：保留原码原序，不猜码，列入待核实，不阻断整表重建。
        kept_original = set(missing)
        print(f"WARN 无读音证据保留原码 {len(kept_original)} 词：",
              "、".join(missing[:20]))
        words = [text for text in words if text not in kept_original]
    else:
        kept_original = set()

    claims = defaultdict(list)
    for index, text in enumerate(words):
        score, weight, syllables, bases, suffixes = chosen[text]
        for base in bases:
            if text not in claims[base]:
                claims[base].append(text)

    external = external_phrase_codes()
    winners = {}
    coexist = set()
    for base, texts in claims.items():
        foreign = set(external[base]) - set(texts)
        if foreign:
            # 外部表占用该基础码：组内词在 pending 阶段避让，本族不设 winner。
            continue
        if len(texts) == 1:
            winners[base] = texts[0]
            continue
        ranked = sorted(texts, key=lambda t: (-chosen[t][1], word_position[t]))
        known = [t for t in ranked if chosen[t][1] > 0]
        if (len(known) >= 2 and chosen[known[0]][1] >= MIN_FREQ
                and chosen[known[0]][1] >= RATIO * chosen[known[1]][1]):
            # 悬殊：最高频保基础码，其余进 pending 补形码避让。
            winners[base] = known[0]
        else:
            # 频率相近或证据不足：整组共存，保留基础码，不补形码。
            coexist.add(base)

    final_codes, kept_specials, shape_rows = {}, 0, 0
    generated_shape_codes = set()
    unresolved = []
    forced = []
    taken = set(external.keys())
    for base in winners:
        taken.add(base)
    pending = []
    for text in words:
        _, _, syllables, bases, suffixes = chosen[text]
        all_generated = set()
        for option in readings.get(text, []):
            try:
                option_bases, option_suffixes = code_parts(text, option, shapes)
            except (KeyError, IndexError):
                continue
            all_generated.update(option_bases)
            all_generated.update(base + suffix for base in option_bases for suffix in option_suffixes)
        specials = [code for code in old_codes[text] if code not in all_generated]
        kept_specials += len(specials)
        resolved = list(specials)
        for code in specials:
            taken.add(code)
        for base in bases:
            if base in coexist:
                resolved.append(base)
            elif winners.get(base) == text:
                resolved.append(base)
            else:
                pending.append((text, base))
        final_codes[text] = resolved
    # 形码最小化：按使用频率从高到低分配，一位形码够用就不取两位。
    pending.sort(key=lambda item: (-chosen[item[0]][1], word_position[item[0]]))
    for text, base in pending:
        _, _, _, bases, suffixes = chosen[text]
        others = (set(claims[base]) | set(external.get(base, []))) - {text}
        resolved_code = None
        if not others:
            resolved_code = base
        else:
            for suffix in suffixes:
                candidate = base + suffix
                if candidate not in taken:
                    resolved_code = candidate
                    break
        if resolved_code is None and suffixes:
            # 两位形码也被占：仍写最长的形码，交给 SHAPED_COLLISION 报告，不阻断整表重建。
            resolved_code = base + suffixes[-1]
            forced.append((text, resolved_code))
        if resolved_code is None:
            unresolved.append((text, base, sorted(others)))
            continue
        if resolved_code != base:
            shape_rows += 1
            generated_shape_codes.add((text, resolved_code))
        if resolved_code not in final_codes[text]:
            final_codes[text].append(resolved_code)
        taken.add(resolved_code)
    for text in final_codes:
        final_codes[text] = list(dict.fromkeys(final_codes[text]))

    # 口语类词强制保留基础码：形码只是加一条长码，不能把短码让给别人，
    # 否则「在吗」会被「在马」挤成 zhmsv，打四键根本看不到。
    daily = daily_region_words()
    forced_base = 0
    for text in list(final_codes):
        if text not in daily:
            continue
        for base in chosen[text][3]:
            if base not in final_codes[text]:
                final_codes[text].append(base)
                forced_base += 1

    if unresolved:
        # 没有字根证据的词：保留原码并列入待核实，不猜形码，不阻断整表重建。
        for text, base, _ in unresolved:
            final_codes.setdefault(text, list(old_codes[text]))
        print(f"WARN 无字根证据保留原码 {len(unresolved)} 词：",
              "、".join(f"{t}:{b}" for t, b, _ in unresolved[:20]))

    final_collisions = defaultdict(set)
    for text, codes in final_codes.items():
        for code in codes:
            final_collisions[code].add(text)
    generated_shaped_values = {code for _, code in generated_shape_codes}
    shaped_collisions = {code: texts for code, texts in final_collisions.items()
                         if len(texts) > 1 and code in generated_shaped_values}

    original = CIZU.read_text(encoding="utf-8-sig").splitlines()
    output, emitted = [], set()
    for line in original:
        if not line or line.startswith("#") or "\t" not in line:
            output.append(line)
            continue
        text = line.split("\t", 1)[0]
        if text in emitted:
            continue
        emitted.add(text)
        output.extend(f"{text}\t{code}" for code in (final_codes.get(text) or old_codes[text]))

    stats = {
        "words": len(words),
        "old_rows": sum(map(len, old_codes.values())),
        "new_rows": sum(map(len, final_codes.values())),
        "special_rows": kept_specials,
        "conflicting_base_codes": sum(1 for code, texts in claims.items()
                                      if len(set(texts) | external[code]) > 1),
        "shape_rows": shape_rows,
        "remaining_shaped_collisions": len(shaped_collisions),
        "forced_long_shape": len(forced),
    }
    return "\n".join(output) + "\n", stats, shaped_collisions


def main(write):
    rendered, stats, shaped_collisions = rebuild()
    sample_codes = defaultdict(set)
    for line in rendered.splitlines():
        if line and not line.startswith("#") and "\t" in line:
            text, code = line.split("\t", 1)
            sample_codes[text].add(code)
    assert sample_codes["重新"] == {"wov", "wyxb"}
    assert sample_codes["状况"] == {"fmkm", "fmkx", "fxkm", "fxkx"}
    assert sample_codes["超过"] == {"wzgl", "jzgl"}
    if write:
        CIZU.write_text(rendered, encoding="utf-8")
        print("WROTE", CIZU)
    print("STATS", stats)
    for code, texts in list(shaped_collisions.items())[:20]:
        print("SHAPED_COLLISION", code, "、".join(sorted(texts)), sep="\t")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    assert code_parts("重新", ("chong", "xin"), shape_index())[0] == ["wyxb"]
    assert set(code_parts("八八折", ("ba", "ba", "zhe"), shape_index())[0]) == {"bbf", "bbq"}
    assert code_parts("刚果（金）", ("gang", "guo", "jin"), shape_index())[0] == ["ggj"]
    main(args.write)
