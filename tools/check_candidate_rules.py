"""只读星宝候选预检/全库审计。标准库+仓库现有星宝取码函数，不写词库。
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
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from suggest_common_phrases import encode, double_codes

GIT = "git"
CIZU = "xingbao.cizu.dict.yaml"
HAN = re.compile(r"^[\u3400-\u9fff\U00020000-\U0003134f]{2,4}$")
ALL_HAN = re.compile(r"^[\u3400-\u9fff\U00020000-\U0003134f]+$")
CODE = re.compile("[a-z]+")
STROKES = set("viuoa")
PROTECTED_REGIONS = ("核心词库", "口语功能词", "日常高频短语", "日常语气与应答",
                     "聊天高频短词", "五笔词库补拼音码", "国家，来源")
FUNCTION_CODES = {"dje", "jnr", "rq", "nl", "eo", "ej", "xq", "nylk"}
# 保守的审核阈值，非自动改码算法。未知频率绝不当零；有个人反证转人工。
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
                # 缺失可选记录不视为频率为零；其他读取失败不能静默通过。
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
    shapes = {}
    for row in parse_rows(snap.read("xingbao.danzi.dict.yaml"), "danzi"):
        if len(row.word) == 1 and len(row.code) >= 3 and row.code[2] in STROKES:
            shapes.setdefault((row.word, row.code[:2]), row.code[2])
    for row in parse_rows(snap.read("xingbao.cx.dict.yaml"), "cx"):
        if len(row.word) == 1 and row.code.startswith("o") and len(row.code) >= 4 and row.code[3] in STROKES:
            shapes.setdefault((row.word, row.code[1:3]), row.code[3])
            shapes.setdefault((row.word, None), row.code[3])
    return tables, groups, rows, shapes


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
    # 共享记录只在内存统计，绝不输出原始记录或个人词频原文。
    usage = Counter()
    for line in snap.read("personal/phrase_usage.tsv", optional=True).splitlines():
        if line and not line.startswith("#"):
            f = line.split("\t")
            if len(f) == 3 and HAN.fullmatch(f[1]) and CODE.fullmatch(f[2]):
                usage[(f[1], f[2])] += 1
    return weights, readings, usage


def shape_options(word, base, readings, shapes):
    result = set()
    matched = False
    for reading in readings.get(word, ()):
        try:
            if base not in encode(word, reading):
                continue
            matched = True
            for d0 in double_codes(reading[0]):
                for d1 in double_codes(reading[1]):
                    if len(word) == 2 and d0 + d1 != base:
                        continue
                    if len(word) > 2 and not base.startswith(d0[0] + d1[0]):
                        continue
                    s0 = shapes.get((word[0], d0), shapes.get((word[0], None)))
                    s1 = shapes.get((word[1], d1), shapes.get((word[1], None)))
                    if s0 in STROKES:
                        result.add(s0)
                        if s1 in STROKES:
                            result.add(s0 + s1)
        except (KeyError, IndexError):
            pass
    return matched, sorted(result, key=lambda x: (len(x), x))


def protected(row):
    return (row.file != CIZU or len(row.code) <= 2 or row.code in FUNCTION_CODES
            or row.code.startswith(("a", "u", "v", "hhh", "sss"))
            or any(k in row.region for k in PROTECTED_REGIONS))


def cizu_rows(rows):
    return [r for r in rows if r.file == CIZU]


def analyze(data, weights, readings, usage):
    tables, groups, rows, shapes = data
    hard = set()
    report = []
    exact = Counter((r.word, r.code) for r in cizu_rows(rows))
    for (word, code), n in exact.items():
        for repeat in range(1, n):
            hard.add(("重复词码", code, word, str(repeat)))
        if ALL_HAN.fullmatch(word) and len(word) > 4:
            # 新的国家/地区条目须另走已有国家导入及白名单流程。
            if not any("国家，来源" in r.region for r in groups[code] if r.word == word and r.file == CIZU):
                hard.add(("超长静态词", code, word, ""))
    for code, group in sorted(groups.items()):
        distinct = list(dict.fromkeys(r.word for r in group))
        phrases = list(dict.fromkeys(r.word for r in group if r.file == CIZU and HAN.fullmatch(r.word)))
        if len(distinct) < 2 or not phrases:
            continue
        selected = {r.word: r for r in reversed(group) if r.file == CIZU and r.word in phrases}
        tags = set()
        suggestions = []
        if any(r.file != CIZU for r in group) or any(protected(selected[w]) for w in phrases):
            tags.add("跨层/固定码保护")
        if len(phrases) >= 2:
            known = [w for w in phrases if weights.get(w, 0) > 0]
            if len(known) != len(phrases):
                tags.add("词频证据不足")
            if known:
                high = max(known, key=lambda w: weights[w])
                if high != phrases[0] and weights.get(phrases[0], 0) and weights[high] >= 3 * weights[phrases[0]]:
                    tags.add("首选倒序待审")
                for low in known:
                    if low == high or weights[high] < MIN_FREQ or weights[high] < RATIO * weights[low]:
                        continue
                    tags.add("频率差明显")
                    if any(r.file != CIZU for r in group) or protected(selected[low]):
                        continue
                    if usage.get((low, code), 0) > usage.get((high, code), 0):
                        tags.add("实际使用反证")
                        continue
                    highbase, _ = shape_options(high, code, readings, shapes)
                    lowbase, options = shape_options(low, code, readings, shapes)
                    if not highbase or not lowbase:
                        tags.add("编码/读音需人工核对")
                        continue
                    possible = [code+s for s in options if not any(r.word != low for r in groups.get(code+s, ()))]
                    if not possible:
                        tags.add("形码不足/碰撞")
                        continue
                    tags.add("明显应补形码")
                    hard.add(("明显同码应补形码", code, high, low))
                    shortest = min(map(len, possible))
                    suggestions.append(low + "→" + "/".join(x for x in possible if len(x) == shortest))
            if not tags:
                tags.add("频率相近/允许共存")
        report.append({
            "编码":code, "词组数":len(phrases), "普通静态候选数":len(distinct),
            "静态候选行序":" | ".join(distinct), "词组通用词频":" | ".join(f"{w}:{weights[w] if weights.get(w) else '未知'}" for w in phrases),
            "分类":"；".join(sorted(tags)), "形码建议（待确认）":"；".join(suggestions)
        })
    return hard, report


def new_coding_findings(before, after, readings):
    _, oldgroups, oldrows, _ = before
    _, groups, rows, shapes = after
    old = set((r.word, r.code) for r in cizu_rows(oldrows))
    findings, review = set(), []
    for r in cizu_rows(rows):
        if (r.word, r.code) in old or not HAN.fullmatch(r.word):
            continue
        if protected(r):
            review.append((r.code, r.word, "固定/特殊码新增，人工核对"))
            continue
        n = 4 if len(r.word) == 2 else len(r.word)
        base = r.code[:n]
        matched, options = shape_options(r.word, base, readings, shapes)
        tail = r.code[n:]
        if not matched or (tail and tail not in options):
            review.append((r.code, r.word, "读音/码型不确定，人工核对，不自动判错"))
            continue
        if tail and not any(x.word != r.word for x in groups.get(base, ())):
            findings.add(("新增无真实同码却加形码", r.code, r.word, base))
        elif len(tail) == 2 and not any(x.word != r.word for x in groups.get(base+tail[0], ())):
            findings.add(("新增第二形码不必要", r.code, r.word, base+tail[0]))
    return findings, review


def check_rule_integrity(snap):
    """旧设备不能覆盖中央维护规则或推送预检后仍继续发布。"""
    stroke_map = "横 "+chr(96)+"v"+chr(96)+"、竖 "+chr(96)+"i"+chr(96)+"、撇 "+chr(96)+"u"+chr(96)+"、点 "+chr(96)+"o"+chr(96)+"、折 "+chr(96)+"a"+chr(96)
    markers = {
        "AGENTS.md": ("首笔横 v、竖 i、撇 u、点 o、折 a", "tools/check_candidate_rules.py", "至少是低项的 2 倍"),
        "词库维护规则.md": (stroke_map, "至少是低项的 2 倍"),
        "AI交接说明-星宝键道当前规则.md": (stroke_map, "至少是低项的 2 倍"),
        "tools/push_github.py": ("check_candidate_rules.py", "ls-remote", "merge-base", "remote_head"),
        "tools/sync_repo.py": ("REPO_CONTROLLED", "tools/check_candidate_rules.py", "AGENTS.md",
                              ".github/workflows/release-full.yml"),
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
    issues, report = analyze(current, weights, readings, usage)
    if args.report:
        with args.report.open("w", encoding="utf-8-sig", newline="") as out:
            fieldnames = list(report[0]) if report else ["编码","词组数","普通静态候选数","静态候选行序","词组通用词频","分类","形码建议（待确认）"]
            wr = csv.DictWriter(out, fieldnames=fieldnames)
            wr.writeheader()
            wr.writerows(report)
    stats = Counter(tag for row in report for tag in row["分类"].split("；") if tag)
    print(json.dumps({"普通候选表":current[0],"词组词码行":len(cizu_rows(current[2])),
                      "同码组":len(report),"分类计数（可重叠）":stats,
                      "当前明确问题项":len(issues)}, ensure_ascii=False))
    if args.base:
        before = load(Snapshot(args.root, args.base))
        old, _ = analyze(before, weights, readings, usage)
        findings, review = new_coding_findings(before, current, readings)
        regressions = (issues - old) | findings
        for item in sorted(regressions):
            print("新增明确问题:", *item, sep="\t")
        for code, word, why in review[:50]:
            print("人工审查:", code, word, why, sep="\t")
        if len(review) > 50:
            print(f"其他人工审查项 {len(review)-50}，请在词库中复核。")
        integrity = check_rule_integrity(head)
        for path in integrity:
            print("规则/预检被旧副本覆盖或缺失:", path)
        print(f"历史问题 {len(old)}；新增明确问题 {len(regressions)}；新增人工审查项 {len(review)}；规则完整性异常 {len(integrity)}")
        return 1 if regressions or integrity else 0
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
