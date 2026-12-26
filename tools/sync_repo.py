"""把仓库工作副本对齐到本机 D:\\Rime 的当前源码。

用法：python sync_repo.py <仓库工作副本路径>

规则：
- 仓库已有的同名文件：用本地内容覆盖。
- 本地新增的当前源文件：按白名单补入。
- 仓库里已停用的历史文件（xmjd6／xkjd6 系列、旧仓皮肤与 mobile_shift 模块）：删除。
- 不入库：用户数据库、日志、动态词、installation.yaml、366 MB 万象模型（超过 GitHub 单文件 100 MB 限制）。

隐私铁律（仓库 = 初始方案，个人改动只留本地）：
- dynamic_phrases.txt：直接删除，绝不入库。
- xingbao.user.dict.yaml：仓库版只留注释模板，不被本地覆盖。
- days.txt：上传前脱敏——「自定义」段里的有效行全部注释掉，只保留写法示例；
  公共节日、节气照常保留（不含个人信息）。
- xingbao.cizu.dict.yaml：个人词不得写进核心词库，本机能删就删，词改放动态词库。
"""

from pathlib import Path
import shutil
import sys

SRC = Path(__file__).resolve().parent.parent

ADD_ROOT = [
    "给下一位AI的接手提示词.txt",
    "AI交接总览-星宝键道与所有聊天窗口.md",
    "fx_rates.tsv",
    "days.txt",
    "xingbao.emoji.dict.yaml",
]

ADD_TOOLS = [
    "build_mobile_full.py", "build_mobile_punctuation.py",
    "build_mobile_bundle.py",
    "import_country_flag_emoji.py", "prune_emoji_text_outputs.py",
    "promote_pending.py", "suggest_common_phrases.py", "update_fx_rates.py",
    "check_phrase_features.py", "check_phrase_features.ps1",
    "rebuild_on_demand_shapes.py", "rename_yuanshu_docs.py", "fix_yuanshu_wording.py",
    "probe_new_phrases.py", "review_new_phrases.py", "import_new_phrases.py",
    "regroup_emoji_flags.py", "clean_biaoqing.py", "probe_emoji_dead.py",
    "verify_biaoqing.py",
    "sync_repo.py", "push_github.py", "open_queue.vbs", "keytao6-reverse.html",
]

ADD_LUA = ["lua/xingbao/country_names.lua", "lua/xingbao/fx.lua",
           "lua/xingbao/xingbao_math_star.lua"]

ADD_SOURCES = [
    "词库来源/emojiall.xlsx",
]

# 取音数据：人工定音表必须随仓库走，否则换机重算会退回错音（如 暖和 nuan huo）
ADD_DATA = [
    "tools/data/duoyin_override.txt",
]

SKIP_NAMES = {
    "installation.yaml", "user.yaml", "candidate_order.txt",
    "new_phrase_pending.tsv", "phrase_usage.tsv", "dynamic_phrases.txt",
    "phrase_promotion_log.txt",
    # 隐私：个人词表只留本地；days.txt 由 anonymize_days() 单独写脱敏版
    "xingbao.user.dict.yaml", "days.txt",
    # The repository homepage and permanent download URL are maintained in GitHub.
    "README.md",
}

SKIP_SUFFIX = (".gram", ".userdb", ".bak")
# 仓库是跨设备规则及门禁的唯一来源，旧本地副本不得覆盖这些文件。
REPO_CONTROLLED = {
    "AGENTS.md", "词库维护规则.md", "AI交接说明-星宝键道当前规则.md",
    "tools/check_candidate_rules.py", "tools/push_github.py", "tools/sync_repo.py",
    "tools/import_country_flag_emoji.py", "xingbao.emoji.dict.yaml",
    ".github/workflows/release-full.yml",
}



def has_emoji_entries(path: Path) -> bool:
    """Do not replace the released name-to-emoji table with an empty local placeholder."""
    if not path.is_file():
        return False
    text = path.read_text(encoding="utf-8-sig")
    if "..." not in text:
        return False
    return any(line.strip() and not line.lstrip().startswith("#") and "\t" in line
               for line in text.split("...", 1)[1].splitlines())

def entry_count(path: Path) -> int:
    """词表有效条目数（跳过注释与表头）。"""
    if not path.is_file():
        return 0
    return sum(1 for line in path.read_text(encoding="utf-8-sig").splitlines()
               if "\t" in line and not line.lstrip().startswith("#"))


def would_shrink(source: Path, target: Path) -> bool:
    """本地词表比仓库版更少时不覆盖，避免把已发布的大表砍成残本。"""
    return entry_count(target) > entry_count(source)


def is_older_than(source: Path, target: Path) -> bool:
    """本地文件比仓库副本旧时不覆盖：说明仓库侧被另一台设备改过。"""
    try:
        return source.stat().st_mtime < target.stat().st_mtime - 1
    except OSError:
        return False


# 两台设备都会改、需按新旧让路的文件（lua 脚本、功能说明）
SHARED_WITH_REMOTE_SUFFIX = (".lua",)
SHARED_WITH_REMOTE_NAMES = ("星宝键道-功能说明.md",)


def anonymize_days(text: str) -> str:
    """days.txt 脱敏：把「自定义」段整段换成示例，绝不带出真实日期。

    公共节日、节气不含个人信息，原样保留。
    """
    out = []
    skip = False
    for line in text.splitlines():
        if line.startswith("#") and "=====" in line:
            if "自定义" in line:
                out.append(line)
                if "dje" in line:
                    out.append("# 格式：名称<Tab>公历或农历<Tab>月日(MMDD)，也可用空格")
                    out.append("# 示例：生日🎂\t公历\t0101")
                    out.append("")
                else:
                    out.append("# 格式：名称<Tab>纪念<Tab>YYYYMMDD")
                    out.append("# 示例：在一起\t纪念\t20200520")
                skip = True
                continue
            skip = False
        if skip:
            continue
        out.append(line)
    return "\n".join(out).rstrip("\n") + "\n"



def legacy(path: str) -> bool:
    name = Path(path).name
    if path.startswith("lua/xmjd6/") or path.startswith("opencc/Data/xmjd6_"):
        return True
    if name.startswith(("xmjd6", "xkjd6")):
        return True
    if path.endswith(".gram"):
        # 语法模型不进仓库：旧的 bgw 已停用，新的万象模型 366 MB 超过 GitHub 单文件 100 MB 限制，
        # 统一随安装包（Releases 附件）分发。
        return True
    if path in {"symbols.yaml", "手机英文切换说明.md",
                "anniversaries.txt", "dynamic_phrases.txt",
                "AI交接说明-星猫键道当前规则.md",
                "lua/xingbao/mobile_shift.lua",
                "tools/check_mobile_shift.lua",
                "tools/build_hamster_skin.py",
                "tools/build_yuanshu_first_install.py",
                "tools/build_yuanshu_skin_tests.py"}:
        return True
    return False


def main() -> None:
    repo = Path(sys.argv[1]).resolve()
    assert (repo / ".git").is_dir(), repo

    copied = added = deleted = 0

    for path in sorted(repo.rglob("*")):
        if ".git" in path.parts or not path.is_file():
            continue
        rel = path.relative_to(repo).as_posix()
        if legacy(rel):
            path.unlink()
            deleted += 1

    for name in ADD_ROOT:
        target = repo / name
        if name == "xingbao.emoji.dict.yaml" and not has_emoji_entries(SRC / name):
            continue
        if not target.exists() and (SRC / name).is_file():
            shutil.copy2(SRC / name, target)
            added += 1
    for name in ADD_TOOLS:
        src, dst = SRC / "tools" / name, repo / "tools" / name
        if src.is_file() and not dst.exists():
            shutil.copy2(src, dst)
            added += 1
    for name in ADD_LUA + ADD_SOURCES + ADD_DATA:
        src, dst = SRC / name, repo / name
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            added += 1

    for path in sorted(repo.rglob("*")):
        if ".git" in path.parts or not path.is_file():
            continue
        rel = path.relative_to(repo).as_posix()
        if rel in REPO_CONTROLLED or path.name in SKIP_NAMES or path.name.endswith(SKIP_SUFFIX):
            continue
        source = SRC / rel
        if path.name == "xingbao.emoji.dict.yaml" and not has_emoji_entries(source):
            continue
        if path.name == "xingbao.emoji.dict.yaml" and would_shrink(source, path):
            continue
        if (path.suffix in SHARED_WITH_REMOTE_SUFFIX or path.name in SHARED_WITH_REMOTE_NAMES) \
                and source.is_file() and is_older_than(source, path):
            continue
        if source.is_file() and source.read_bytes() != path.read_bytes():
            shutil.copy2(source, path)
            copied += 1

    # days.txt：用本机版本生成脱敏版写入仓库（自定义段整段注释）
    local_days = SRC / "days.txt"
    if local_days.is_file():
        text = local_days.read_text(encoding="utf-8")
        clean = anonymize_days(text)
        target = repo / "days.txt"
        if not target.is_file() or target.read_text(encoding="utf-8") != clean:
            target.write_text(clean, encoding="utf-8", newline="\n")
            copied += 1

    # xingbao.user.dict.yaml：仓库版只留注释模板，把有效词行去掉
    user_dict = repo / "xingbao.user.dict.yaml"
    if user_dict.is_file():
        raw = user_dict.read_text(encoding="utf-8")
        kept = [l for l in raw.splitlines()
                if not l.strip() or l.startswith("#")]
        cleaned = "\n".join(kept).rstrip("\n") + "\n\n" + (
            '---\nname: xingbao.user\nversion: "1.0"\nsort: original\n'
            'use_preset_vocabulary: false\ncolumns:\n  - text\n  - code\n...\n'
        )
        if cleaned != raw:
            user_dict.write_text(cleaned, encoding="utf-8", newline="\n")

    print(f"覆盖 {copied} 个文件，补入 {added} 个文件，删除 {deleted} 个历史文件")


if __name__ == "__main__":
    main()
