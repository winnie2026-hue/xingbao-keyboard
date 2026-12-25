# -*- coding: utf-8 -*-
r"""同码基础码收敛（2026-12-25 维护者新口径）：
同编码下（不看拼音），两字词／三字词／四字词各只留词频最高的一个基础码，
其余词补形码（形码=依次各字的首字根，一位不够两位，两位仍撞则共存）；
单字、简码（码长不足）、国家块、超长词一律不动。

用法：python restructure_base_codes.py [--write]
"""
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(r'D:\Rime')
sys.path.insert(0, str(ROOT / 'tools'))
import xingbao_roots as R

CIZU = ROOT / 'xingbao.cizu.dict.yaml'
freq = defaultdict(int)
for l in (ROOT / 'pinyin_simp.dict.yaml').read_text(encoding='utf-8-sig').splitlines():
    f = l.split('\t')
    if len(f) >= 3 and f[2].strip().isdigit():
        freq[f[0]] = max(freq[f[0]], int(f[2]))
for l in (ROOT / 'essay.txt').read_text(encoding='utf-8', errors='ignore').split('\n'):
    p = l.strip().split('\t')
    if len(p) == 2 and p[1].isdigit():
        freq[p[0]] = max(freq[p[0]], int(p[1]))



# same_code_first.txt：维护者指定「这个词保基础码」，等价于给它最高优先级
PINS = {}
_pin = ROOT / 'same_code_first.txt'
if _pin.exists():
    for _l in _pin.read_text(encoding='utf-8-sig').splitlines():
        _l = _l.rstrip('\r')
        if _l.strip() and not _l.lstrip().startswith('#') and '\t' in _l:
            _c, _w = _l.split('\t')[:2]
            PINS[(_c.strip(), _w.strip())] = True


def bl(w):
    return 4 if len(w) in (2, 4) else 3


def suffixes(w):
    """依次各字首字根：L1, L1L2, L1L2L3（缺字根就到此为止）。"""
    letters = []
    for ch in w[:3]:
        x = R.letter(ch)
        if not x:
            break
        letters.append(x)
    out = []
    for k in range(1, min(len(letters), 2) + 1):   # 形码最多两位
        out.append(''.join(letters[:k]))
    return out


lines = CIZU.read_text(encoding='utf-8').split('\n')
region, cur = {}, ''
for i, l in enumerate(lines):
    if l.startswith('#region'):
        cur = l
    elif l.startswith('#endregion'):
        cur = ''
    else:
        region[i] = cur

rows = []
for i, l in enumerate(lines):
    if '\t' in l and not l.startswith('#'):
        f = l.split('\t')
        w, c = f[0], f[1]
        rows.append({'i': i, 'w': w, 'c': c, 'reg': region.get(i, ''),
                     'f': freq[w], 'old': c})

fixed = []          # 码不动：单字、简码、国家、超长
normal = []
for r in rows:
    w, c = r['w'], r['c']
    if len(w) == 1 or len(w) > 4 or '国家' in r['reg'] or len(c) < bl(w):
        fixed.append(r)
        continue
    r['base'] = c[:bl(w)]
    r['n'] = len(w)
    normal.append(r)

for r in normal:
    if (r['base'], r['w']) in PINS:
        r['f'] = 10 ** 9

groups = defaultdict(list)
for r in normal:
    groups[(r['base'], r['n'])].append(r)

occupied = {r['c'] for r in fixed} | {r['base'] for r in normal}
stat = {'组': len(groups), '多词组': 0, '保基础码': 0, '补一位': 0, '补两位': 0, '共存': 0}
for key in sorted(groups, key=lambda k: (k[0], k[1])):
    mem = sorted(groups[key], key=lambda r: (-r['f'], r['w'], r['old']))
    base = key[0]
    if len(mem) == 1:
        mem[0]['new'] = base
        stat['保基础码'] += 1
        continue
    stat['多词组'] += 1
    mem[0]['new'] = base
    stat['保基础码'] += 1
    for r in mem[1:]:
        pick = None
        for s in suffixes(r['w']):
            code = base + s
            if code not in occupied:
                pick = code
                break
        if pick:
            occupied.add(pick)
            r['new'] = pick
            stat['补一位' if len(pick) - len(base) == 1 else '补两位'] += 1
        else:
            r['new'] = base
            stat['共存'] += 1

changed = [r for r in normal if r['new'] != r['old']]
print('分组', stat['组'], '多词组', stat['多词组'], '保基础码', stat['保基础码'],
      '补一位', stat['补一位'], '补两位', stat['补两位'], '仍共存', stat['共存'],
      '改码行', len(changed))
for r in changed[:8]:
    print(f"  {r['w']}\t{r['old']} -> {r['new']}\t词频={r['f']}")
if '--write' not in sys.argv:
    print('dry-run')
    raise SystemExit

# 重排：分区内同码归拢成段，段内按词频降序（行序=候选序）
newcode = {r['i']: r['new'] for r in normal}
out = []
i = 0
while i < len(lines):
    l = lines[i]
    if l.startswith('#region'):
        j = i + 1
        block = []
        while j < len(lines) and not lines[j].startswith('#endregion'):
            block.append(j)
            j += 1
        idx = [k for k in block if k in newcode]
        others = [lines[k] for k in block if k not in newcode]
        head = l
        if '（' in head and head.rstrip().endswith('条）'):
            head = head[:head.rindex('（')] + f'（{len(idx)} 条）'
        out.append(head)
        codeseen = defaultdict(list)
        for k in idx:
            codeseen[newcode[k]].append(k)
        for k in idx:
            code = newcode[k]
            if not codeseen[code]:
                continue
            mem = sorted(codeseen[code], key=lambda x: (-freq[lines[x].split('\t')[0]], len(newcode[x]), lines[x].split('\t')[0]))
            for x in mem:
                f = lines[x].split('\t')
                out.append('\t'.join([f[0], newcode[x]] + f[2:]))
            codeseen[code] = []
        out.extend(others)
        i = j
        continue
    if i in newcode:
        i += 1
        continue
    out.append(l)
    i += 1

CIZU.write_text('\n'.join(out), encoding='utf-8', newline='\n')
print('WROTE', CIZU, '行数', len([1 for x in out if "\t" in x and not x.startswith('#')]))
