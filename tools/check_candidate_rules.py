"""只读星宝候选预检/全库审计。标准库+仓库现有星宝取码函数，不写词库。

形码唯一来源是单字库真实字根（xingbao_roots），不再用笔画反查码推算。
全量扫描所有普通词的基础码、形码与合法飞键变体；证据确凿的错误阻止推送。

例：python tools/check_candidate_rules.py --base origin/main
    python tools/check_candidate_rules.py --audit --report candidate-audit.csv
    python tools/check_candidate_rules.py --base 9e9dce67c9c14d0a6b493760e1e41c29b1304380 --head HEAD
"""
from __future__ import annotations
import argparse
import csv
import json
import re
import subprocess
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from suggest_common_phrases import encode, double_codes  # noqa: E402
import xingbao_roots  # noqa: E402

GIT = "git"
CIZU = "xingbao.cizu.dict.yaml"
BIAOQING = "xingbao.biaoqing.dict.yaml"
HAN = re.compile(r"^[\u3400-\u9fff\U00020000-\U0003134f]{2,4}$")
ALL_HAN = re.compile(r"^[\u3400-\u9fff\U00020000-\U0003134f]+$")
CODE = re.compile("[a-z]+")
ROOT_LETTERS = set("viuoa")
PROTECTED_REGIONS = ("核心词库", "口语功能词", "日常高频短语", "日常语气与应答",
                     "聊天高频短词", "五笔词库补拼音码", "国家，来源")
FUNCTION_CODES = {"dje", "jnr", "rq", "nl", "eo", "ej", "xq", "nylk"}
# 词频只用于同码组内谁保留基础码的排序判断，不用来给没有冲突的词加形码。
MIN_FREQ = 1000
RATIO = 2


@dataclass(frozen=True)
class Row:
    word: str
    code: str
    file: str
    line: int
    region: str = ""


class Snapshot:
    def __init__(self, root: Path, ref: str | None = None):
        self.root, self.ref = root, ref
        if ref:
            subprocess.run([GIT, "-C", str(root), "rev-parse", "--verify", ref + "^{commit}"],
                           check=True, capture_output=True)

    def read(self, path, optional=False):
        if not self.ref:
            f = self.root / path
            if optional and not f.exists():
                return ""
            return f.read_text(encoding="utf-8-sig")
        p = subprocess.run([GIT, "-C", str(self.root), "show", self.ref + ":" + path],
                           capture_output=True)
        if p.returncode:
            if optional:
                err = p.stderr.decode("utf-8", "replace")
                if "does not exist in" in err or "exists on disk, but not in" in err:
                    return ""
            raise RuntimeError(f"Cannot read {path} at {self.ref}")
        return p.stdout.decode("utf-8-sig")


def parse_rows(text, name):
    region = ""
    for n, line in enumerate(text.splitlines(), 1):
        if line.startswith("#region"):
            region = line
        elif line.startswith("#endregion"):
            region = ""
        elif line.strip() and not line.lstrip().startswith("#") and "\t" in line:
            a, b, *_ = line.split("\t")
            if a and CODE.fullmatch(b):
                yield Row(a, b, name, n, region)


def load(snap):
    ext = snap.read("xingbao.extended.dict.yaml")
    section = ext.split("import_tables:", 1)[1].split("...", 1)[0]
    tables = [m + ".dict.yaml" for m in re.findall(r"^\s*-\s*([\w.]+)\s*(?:#.*)?$", section, re.M)]
    if not tables or CIZU not in tables or len(tables) != len(set(tables)):
        raise ValueError("无效的普通候选表列表")
    groups = defaultdict(list)
    rows = []
    for name in tables:
        for row in parse_rows(snap.read(name), name):
            rows.append(row)
            groups[row.code].append(row)
    # 形码索引只来自单字库真实字根，不做笔画兜底。
    shapes = {}
    per_char = defaultdict(set)
    for row in parse_rows(snap.read("xingbao.danzi.dict.yaml"), "danzi"):
        if len(row.word) == 1 and len(row.code) >= 3 and row.code[2] in ROOT_LETTERS:
            shapes.setdefault((row.word, row.code[:2]), row.code[2])
            per_char[row.word].add(row.code[2])
    for word, letters in per_char.items():
        if len(letters) == 1:
            shapes[(word, None)] = next(iter(letters))
    return tables, groups, rows, shapes


def overrides(snap):
    """人工定音表：pinyin_simp 缺词级读音或读音不对时以此为准（与重建工具同源）。"""
    table = {}
    for line in snap.read("tools/data/duoyin_override.txt", optional=True).splitlines():
        if "\t" not in line or line.lstrip().startswith("#"):
            continue
        word, pinyin = line.split("\t")[:2]
        parts = pinyin.split()
        if word and len(parts) == len(word):
            table[word] = tuple(parts)
    return table


def corpus(snap):
    weights = defaultdict(int)
    readings = defaultdict(set)
    for line in snap.read("pinyin_simp.dict.yaml").splitlines():
        f = line.split("\t")
        if len(f) < 3 or not ALL_HAN.fullmatch(f[0]) or not f[2].isdigit():
            continue
        if len(f[0]) != len(f[1].split()):
            continue
        weights[f[0]] = max(weights[f[0]], int(f[2]))
        readings[f[0]].add(tuple(f[1].split()))
    for word, parts in overrides(snap).items():
        readings[word] = {parts}
    usage = Counter()
    for line in snap.read("personal/phrase_usage.tsv", optional=True).splitlines():
        if line and not line.startswith("#"):
            f = line.split("\t")
            if len(f) == 3 and HAN.fullmatch(f[1]) and CODE.fullmatch(f[2]):
                usage[(f[1], f[2])] += 1
    return weights, readings, usage


def char_readings(snap):
    result = {}
    for line in snap.read("pinyin_simp.dict.yaml").splitlines():
        f = line.split("\t")
        if len(f) < 2 or len(f[0]) != 1:
            continue
        weight = int(f[2]) if len(f) > 2 and f[2].isdigit() else 0
        if f[0] not in result or weight > result[f[0]][1]:
            result[f[0]] = (f[1].split()[0], weight)
    for word, parts in overrides(snap).items():
        if len(word) == 1:
            result[word] = (parts[0], 10 ** 9)
    return result


def word_readings(word, readings, chars):
    options = set(readings.get(word, ()))
    if not options and all(ch in chars for ch in word):
        options.add(tuple(chars[ch][0] for ch in word))
    return options


def base_and_shapes(word, reading):
    """返回 (基础码集合, 合法形码后缀集合)。形码只取首字根，最多两位。"""
    sounds = [double_codes(s) for s in reading]
    if len(word) == 2:
        bases = {a + b for a in sounds[0] for b in sounds[1]}
    elif len(word) == 3:
        bases = {a[0] + b[0] + c[0] for a in sounds[0] for b in sounds[1] for c in sounds[2]}
    elif len(word) == 4:
        bases = {a[0] + b[0] + c[0] + d[0] for a in sounds[0] for b in sounds[1]
                 for c in sounds[2] for d in sounds[3]}
    else:
        return set(), set()
    allowed = set()
    for a in sounds[0]:
        s0 = xingbao_roots.letter(word[0], a)
        if not s0:
            continue
        allowed.add(s0)
        for b in sounds[1]:
            s1 = xingbao_roots.letter(word[1], b)
            if s1:
                allowed.add(s0 + s1)
    return bases, allowed


def classify(word, code, readings, chars, groups, weights):
    """返回 (分类, 说明)。分类为空串表示通过。"""
    n = 4 if len(word) == 2 else len(word)
    if len(code) < n:
        return "", ""
    base, tail = code[:n], code[n:]
    options = word_readings(word, readings, chars)
    if not options:
        return "无读音证据", ""
    bases, allowed = set(), set()
    for reading in options:
        try:
            b, a = base_and_shapes(word, reading)
        except (KeyError, IndexError):
            continue
        bases |= b
        allowed |= a
    if base not in bases:
        return "基础码/读音待核", "/".join(sorted(bases)[:3])
    if not tail:
        return "", ""
    if not allowed:
        return "缺字根证据", ""
    if tail in allowed:
        return "", ""
    expect = "/".join(sorted((base + s for s in allowed), key=lambda x: (len(x), x))[:3])
    return "形码与字根不符", expect


def protected(row):
    return (row.file != CIZU or len(row.code) <= 2 or row.code in FUNCTION_CODES
            or row.code.startswith(("a", "u", "v", "hhh", "sss"))
            or any(k in row.region for k in PROTECTED_REGIONS))


def cizu_rows(rows):
    return [r for r in rows if r.file == CIZU]


def analyze(data, weights, readings, chars):
    tables, groups, rows, shapes = data
    hard = set()
    report = []
    exact = Counter((r.word, r.code) for r in cizu_rows(rows))
    for (word, code), n in exact.items():
        for repeat in range(1, n):
            hard.add(("重复词码", code, word, str(repeat)))
        if ALL_HAN.fullmatch(word) and len(word) > 4:
            if not any("国家，来源" in r.region for r in groups[code] if r.word == word and r.file == CIZU):
                hard.add(("超长静态词", code, word, ""))

    for row in cizu_rows(rows):
        word, code = row.word, row.code
        if not HAN.fullmatch(word) or protected(row):
            continue
        kind, why = classify(word, code, readings, chars, groups, weights)
        if not kind:
            continue
        if kind == "形码与字根不符":
            hard.add((kind, code, word, why))
        report.append({"词": word, "编码": code, "分类": kind, "按字根应为": why,
                       "词组通用词频": weights.get(word, "未知"), "region": row.region})

    # 同码组排序审查：谁更常用该留基础码（只提示，不自动加形码）
    for code, group in groups.items():
        phrases = list(dict.fromkeys(r.word for r in group if r.file == CIZU and HAN.fullmatch(r.word)))
        if len(phrases) < 2:
            continue
        n = 4 if len(phrases[0]) == 2 else len(phrases[0])
        if len(code) != n:
            continue
        known = [w for w in phrases if weights.get(w, 0) > 0]
        if len(known) != len(phrases) or not known:
            continue
        high = max(known, key=lambda w: weights[w])
        if high != phrases[0] and weights[high] >= RATIO * max(weights.get(phrases[0], 0), 1):
            report.append({"词": phrases[0], "编码": code, "分类": "高频词未排首位",
                           "按字根应为": high, "词组通用词频": weights[high], "region": ""})
    return hard, report


def new_coding_findings(before, after, readings, chars):
    _, oldgroups, oldrows, _ = before
    _, groups, rows, _ = after
    old = set((r.word, r.code) for r in cizu_rows(oldrows))
    old_words = {r.word for r in cizu_rows(oldrows)}
    findings, review = set(), []
    for r in cizu_rows(rows):
        if (r.word, r.code) in old or not HAN.fullmatch(r.word):
            continue
        # 只审真正新收的词；已有词改码由全量扫描负责。
        if r.word in old_words:
            continue
        if protected(r):
            review.append((r.code, r.word, "固定/特殊码新增，人工核对"))
            continue
        kind, why = classify(r.word, r.code, readings, chars, groups, {})
        if kind:
            if kind == "形码与字根不符":
                findings.add((kind, r.code, r.word, why))
            else:
                review.append((r.code, r.word, f"{kind}，人工核对，不自动判错"))
            continue
        n = 4 if len(r.word) == 2 else len(r.word)
        base, tail = r.code[:n], r.code[n:]
        if tail and not any(x.word != r.word for x in groups.get(base, ())):
            findings.add(("新增无真实同码却加形码", r.code, r.word, base))
        elif len(tail) == 2 and not any(x.word != r.word for x in groups.get(base + tail[0], ())):
            findings.add(("新增第二形码不必要", r.code, r.word, base + tail[0]))
    return findings, review


def check_emoji_codes(before, after):
    """表情条目不得沿用本次改动后已经没人使用的旧词码。"""
    _, _, oldrows, _ = before
    _, _, rows, _ = after
    old = defaultdict(set)
    for r in cizu_rows(oldrows):
        old[r.word].add(r.code)
    new = defaultdict(set)
    for r in cizu_rows(rows):
        new[r.word].add(r.code)
    alive = {r.code for r in rows if r.file != BIAOQING}
    dropped = {}
    for word, codes in old.items():
        target = new.get(word, set())
        for code in codes - target:
            if code in alive:
                continue
            dropped[code] = next(iter(target)) if len(target) == 1 else ""
    findings = set()
    for row in rows:
        if row.file == BIAOQING and row.code in dropped:
            findings.add(("表情沿用已废弃旧码", row.code, row.word, dropped[row.code] or "待人工定码"))
    return findings


def check_rule_integrity(snap):
    """旧设备不能覆盖中央维护规则或推送预检后仍继续发布。"""
    root_rule = "形码取字根，不是实际笔画"
    markers = {
        "AGENTS.md": (root_rule, "tools/check_candidate_rules.py", "没有真实同码冲突时，不补形码"),
        "词库维护规则.md": (root_rule, "扌=iu", "日=oi"),
        "AI交接说明-星宝键道当前规则.md": (root_rule, "扌=iu", "禁止用笔画反查码"),
        "tools/push_github.py": ("check_candidate_rules.py", "ls-remote", "merge-base", "remote_head"),
        "tools/sync_repo.py": ("REPO_CONTROLLED", "tools/check_candidate_rules.py", "AGENTS.md",
                              ".github/workflows/release-full.yml"),
        "tools/xingbao_roots.py": (root_rule, "xingbao.cx.dict.yaml"),
    }
    failures = []
    for path, required in markers.items():
        try:
            text = snap.read(path)
        except (OSError, RuntimeError):
            failures.append(path)
            continue
        if not all(m in text for m in required):
            failures.append(path)
    return failures


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parent.parent)
    ap.add_argument("--git", default="git", help="Git 可执行文件路径")
    ap.add_argument("--base", help="已存在的 Git 基准提交，例如 origin/main")
    ap.add_argument("--head", help="待检查的 Git 提交；默认检查工作树")
    ap.add_argument("--audit", action="store_true", help="只读全量审计；不将历史问题视为失败")
    ap.add_argument("--report", type=Path, help="显式指定 CSV 报告输出位置，不写词库")
    args = ap.parse_args()
    global GIT
    GIT = args.git
    if not args.audit and not args.base:
        ap.error("预检必须提供 --base；全量报告用 --audit")
    head = Snapshot(args.root, args.head)
    current = load(head)
    weights, readings, usage = corpus(head)
    chars = char_readings(head)
    issues, report = analyze(current, weights, readings, chars)
    if args.report:
        with args.report.open("w", encoding="utf-8-sig", newline="") as out:
            fieldnames = ["词", "编码", "分类", "按字根应为", "词组通用词频", "region"]
            wr = csv.DictWriter(out, fieldnames=fieldnames)
            wr.writeheader()
            wr.writerows(sorted(report, key=lambda r: (r["分类"], -len(r["编码"]))))
    stats = Counter(row["分类"] for row in report)
    print(json.dumps({"普通候选表": current[0], "词组词码行": len(cizu_rows(current[2])),
                      "全库扫描问题分类": stats, "当前明确问题项": len(issues)},
                     ensure_ascii=False))
    if args.base:
        before = load(Snapshot(args.root, args.base))
        old, _ = analyze(before, weights, readings, char_readings(Snapshot(args.root, args.base)))
        findings, review = new_coding_findings(before, current, readings, chars)
        emoji = check_emoji_codes(before, current)
        regressions = (issues - old) | findings | emoji
        for item in sorted(regressions):
            print("新增明确问题:", *item, sep="\t")
        for code, word, why in review[:50]:
            print("人工审查:", code, word, why, sep="\t")
        if len(review) > 50:
            print(f"其他人工审查项 {len(review)-50}，请在词库中复核。")
        integrity = check_rule_integrity(head)
        for path in integrity:
            print("规则/预检被旧副本覆盖或缺失:", path)
        print(f"历史问题 {len(old)}；新增明确问题 {len(regressions)}；"
              f"其中表情沿用废弃旧码 {len(emoji)}；"
              f"新增人工审查项 {len(review)}；规则完整性异常 {len(integrity)}")
        return 1 if regressions or integrity else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
