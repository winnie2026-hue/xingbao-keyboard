# -*- coding: utf-8 -*-
"""星宝形码唯一来源：单字库 xingbao.danzi.dict.yaml 的真实字根。

规则（2026-12-23 维护者确认）：
- 单字用完整字根；词组补形码只取该字首字根的第一个字母。
- 形码取字根，不是实际笔画。例：扌=iu→i，艹=ii→i，钅=io→i，
  土=vo→v，十=uo→u，日=oi→o，贝=ao→a。
- xingbao.cx.dict.yaml 是笔画反查，与字根码不是同一套，禁止用来推算形码。
- 没有证据的字不给形码（返回 None），绝不猜。
"""
from __future__ import annotations

from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DANZI = ROOT / "xingbao.danzi.dict.yaml"
ROOT_LETTERS = set("viuoa")

_cache = None


def _entries(path):
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        if line and not line.startswith("#") and "\t" in line:
            yield line.split("\t")


def load(force=False):
    """返回 (按读音索引, 按字索引, 越界样本)。

    按读音索引：{(字, 双拼前两位): 首字根首字母}
    按字索引：{字: 字母}（仅当该字所有读音的首字根一致才收录）
    """
    global _cache
    if _cache is not None and not force:
        return _cache
    per_reading, per_char, outliers = {}, defaultdict(set), []
    for fields in _entries(DANZI):
        word, code = fields[0], fields[1]
        if len(word) != 1 or len(code) < 3:
            continue
        letter = code[2]
        if letter not in ROOT_LETTERS:
            outliers.append((word, code))
            continue
        per_reading.setdefault((word, code[:2]), letter)
        per_char[word].add(letter)
    per_char_single = {w: next(iter(v)) for w, v in per_char.items() if len(v) == 1}
    _cache = (per_reading, per_char_single, outliers)
    return _cache


def letter(char, double=None):
    """单字首字根首字母；无证据返回 None。"""
    per_reading, per_char, _ = load()
    if double is not None:
        found = per_reading.get((char, double))
        if found:
            return found
    return per_char.get(char)


def suffixes(word, sounds):
    """按读音给出合法形码后缀，短的在前：s0、s0+s1。sounds 为双拼码列表的列表。"""
    result = []
    for first in sounds[0]:
        s0 = letter(word[0], first)
        if not s0:
            continue
        if s0 not in result:
            result.append(s0)
    pairs = []
    for first in sounds[0]:
        s0 = letter(word[0], first)
        if not s0:
            continue
        for second in sounds[1]:
            s1 = letter(word[1], second)
            if s1:
                pairs.append(s0 + s1)
    for item in dict.fromkeys(pairs):
        if item not in result:
            result.append(item)
    return result


if __name__ == "__main__":
    per_reading, per_char, outliers = load()
    print("读音索引", len(per_reading), "单字索引", len(per_char), "异常", len(outliers))
    for ch in "报七打花钉地时财明河松你好的不":
        print(ch, per_char.get(ch), [c for (w, _), c in per_reading.items() if w == ch][:6])
