"""把仓库工作副本对齐到本机 D:\\Rime 的当前源码。

用法：python sync_repo.py <仓库工作副本路径>

规则：
- 仓库已有的同名文件：用本地内容覆盖。
- 本地新增的当前源文件：按白名单补入。
- 仓库里已停用的历史文件（xmjd6／xkjd6 系列、旧仓皮肤与 mobile_shift 模块）：删除。
- 不入库：用户数据库、日志、动态词、installation.yaml、366 MB 万象模型（超过 GitHub 单文件 100 MB 限制）。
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
]

ADD_TOOLS = [
    "build_mobile_full.py", "build_mobile_punctuation.py",
    "build_yuanshu_first_install.py", "build_yuanshu_skin_tests.py",
    "import_country_flag_emoji.py", "prune_emoji_text_outputs.py",
    "promote_pending.py", "suggest_common_phrases.py", "update_fx_rates.py",
    "check_phrase_features.py", "check_phrase_features.ps1",
    "rebuild_on_demand_shapes.py", "rename_yuanshu_docs.py", "fix_yuanshu_wording.py",
    "sync_repo.py", "push_github.py", "open_queue.vbs",
]

ADD_LUA = ["lua/xingbao/country_names.lua", "lua/xingbao/fx.lua"]

ADD_SOURCES = [
    "词库来源/emojiall.xlsx",
]

SKIP_NAMES = {
    "installation.yaml", "user.yaml", "candidate_order.txt",
    "new_phrase_pending.tsv", "phrase_usage.tsv", "dynamic_phrases.txt",
    "phrase_promotion_log.txt",
}

SKIP_SUFFIX = (".gram", ".userdb", ".bak")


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
                "anniversaries.txt",
                "AI交接说明-星猫键道当前规则.md",
                "lua/xingbao/mobile_shift.lua",
                "tools/check_mobile_shift.lua",
                "tools/build_hamster_skin.py"}:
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
        if not target.exists() and (SRC / name).is_file():
            shutil.copy2(SRC / name, target)
            added += 1
    for name in ADD_TOOLS:
        src, dst = SRC / "tools" / name, repo / "tools" / name
        if src.is_file() and not dst.exists():
            shutil.copy2(src, dst)
            added += 1
    for name in ADD_LUA + ADD_SOURCES:
        src, dst = SRC / name, repo / name
        if src.is_file() and not dst.exists():
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            added += 1

    for path in sorted(repo.rglob("*")):
        if ".git" in path.parts or not path.is_file():
            continue
        rel = path.relative_to(repo).as_posix()
        if path.name in SKIP_NAMES or path.name.endswith(SKIP_SUFFIX):
            continue
        source = SRC / rel
        if source.is_file() and source.read_bytes() != path.read_bytes():
            shutil.copy2(source, path)
            copied += 1

    print(f"覆盖 {copied} 个文件，补入 {added} 个文件，删除 {deleted} 个历史文件")


if __name__ == "__main__":
    main()
