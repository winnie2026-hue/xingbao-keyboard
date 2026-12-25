"""校验名句库 quotations.txt（发布前门禁）。

用法：
    python tools/verify_quotations.py            # 校验，出问题返回 1
    python tools/verify_quotations.py <file>     # 校验指定文件

检查项：
  1. 行格式：整句<TAB>全码，全码只能是 a-z；
  2. 整句 5~10 字、全是汉字；
  3. 码长 = 2 × 字数，且每两字母一段；
  4. 每一段必须是该字某个合法读音的双拼码（含飞键孪生 zh=f/q、ch=w/j、uang=m/x）；
  5. 同一句允许对应多条码（飞键孪生），但同一码不得指向两句不同的句子；
  6. 文件必须带说明头（# 开头行）。

本脚本只查「结构与编码合法性」，不判断多音字读得对不对——读音取舍由维护者在
生成时确认（多音字读错时用户实机打字会对不上，届时改那一行即可）。
"""
from __future__ import annotations

import io
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

INITIAL = {
    'zh': 'f', 'ch': 'w', 'sh': 'e',
    'b': 'b', 'p': 'p', 'm': 'm', 'f': 'f', 'd': 'd', 't': 't', 'n': 'n', 'l': 'l',
    'g': 'g', 'k': 'k', 'h': 'h', 'j': 'j', 'q': 'q', 'x': 'x', 'r': 'r',
    'z': 'z', 'c': 'c', 's': 's', 'y': 'y', 'w': 'w',
}
FINAL = {
    'a': 's', 'ia': 's', 'ua': 'q', 'o': 'l', 'uo': 'l', 'e': 'e', 'i': 'k',
    'ai': 'h', 'uai': 'g', 'ei': 'w', 'ui': 'b', 'ao': 'z', 'iao': 'c', 'ou': 'd',
    'iu': 'q', 'ie': 'd', 'ue': 'h', 've': 'h', 'an': 'f', 'ian': 'm', 'uan': 't',
    'van': 't', 'en': 'n', 'in': 'b', 'un': 'w', 'vn': 'w', 'ang': 'p', 'iang': 'x',
    'uang': 'm', 'eng': 'r', 'ing': 'g', 'ong': 'y', 'iong': 'y', 'er': 'j',
    'u': 'j', 'v': 'l',
}
TITLE = sorted(INITIAL, key=len, reverse=True)


def encode_all(syllable: str):
    s = syllable.strip().lower().replace('ü', 'v')
    if not s:
        return []
    for ini in TITLE:
        if s.startswith(ini):
            rest = s[len(ini):]
            if ini in ('j', 'q', 'x', 'y') and rest.startswith('u'):
                rest = 'v' + rest[1:]
            if rest not in FINAL:
                return []
            inis = ['f', 'q'] if ini == 'zh' else (['w', 'j'] if ini == 'ch' else [INITIAL[ini]])
            fins = ['m', 'x'] if rest == 'uang' else [FINAL[rest]]
            return [a + b for a in inis for b in fins]
    if s in FINAL:
        return ['x' + FINAL[s]]
    return []


def legal_codes() -> dict:
    """字 → 该字可接受的两位码集合（所有读音，含飞键孪生）。"""
    table = defaultdict(set)
    path = ROOT / 'pinyin_simp.dict.yaml'
    for line in io.open(path, encoding='utf-8').read().split('\n'):
        if '\t' not in line or line.startswith('#'):
            continue
        f = line.split('\t')
        if len(f) < 2 or len(f[0]) != 1:
            continue
        py = f[1].strip()
        if ' ' in py:
            continue
        for code in encode_all(py):
            table[f[0]].add(code)
    return table


def is_cjk(text: str) -> bool:
    for cp in map(ord, text):
        if not (0x3400 <= cp <= 0x4DBF or 0x4E00 <= cp <= 0x9FFF
                or 0xF900 <= cp <= 0xFAFF or 0x20000 <= cp <= 0x3134F):
            return False
    return True


def verify(path: Path) -> int:
    if not path.exists():
        print('缺文件：%s' % path)
        return 1
    lines = io.open(path, encoding='utf-8').read().split('\n')
    table = legal_codes()
    errors = []
    code_owner = {}
    texts = set()
    rows = 0
    head_ok = any(l.startswith('#') for l in lines[:6])
    if not head_ok:
        errors.append('文件开头缺少 # 说明头')
    for no, line in enumerate(lines, 1):
        if not line.strip() or line.startswith('#'):
            continue
        rows += 1
        if '\t' not in line:
            errors.append('第 %d 行：缺少 TAB —— %r' % (no, line))
            continue
        text, code = line.split('\t', 1)
        text, code = text.strip(), code.strip()
        if not 5 <= len(text) <= 10:
            errors.append('第 %d 行：字数 %d 不在 5~10 —— %s' % (no, len(text), text))
        if not is_cjk(text):
            errors.append('第 %d 行：含非汉字 —— %s' % (no, text))
        if code != code.lower() or not code.isalpha():
            errors.append('第 %d 行：全码必须是小写字母 —— %s' % (no, code))
        if len(code) != 2 * len(text):
            errors.append('第 %d 行：码长 %d ≠ 2×%d —— %s' % (no, len(code), len(text), text))
            continue
        for i, ch in enumerate(text):
            seg = code[2 * i:2 * i + 2]
            allowed = table.get(ch)
            if not allowed:
                errors.append('第 %d 行：字「%s」在 pinyin_simp 里查不到读音' % (no, ch))
            elif seg not in allowed:
                errors.append('第 %d 行：字「%s」的段 %s 不是合法双拼（可用 %s）'
                              % (no, ch, seg, '/'.join(sorted(allowed))))
        texts.add(text)
        owner = code_owner.get(code)
        if owner is None:
            code_owner[code] = text
        elif owner != text:
            errors.append('第 %d 行：全码 %s 已分配给「%s」' % (no, code, owner))
    if rows == 0:
        errors.append('没有任何名句条目')
    for e in errors[:40]:
        print('ERROR', e)
    if len(errors) > 40:
        print('…… 另有 %d 条' % (len(errors) - 40))
    print('%s：%d 行，%d 句，问题 %d 条' % (path.name, rows, len(texts), len(errors)))
    if errors:
        return 1
    print('PASS: 名句库结构与编码全部合法')
    return 0


if __name__ == '__main__':
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / 'quotations.txt'
    sys.exit(verify(target))
