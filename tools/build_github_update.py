"""Refresh a GitHub update ZIP from the previous package's curated file list."""

from pathlib import Path
import argparse
import zipfile


ROOT = Path(__file__).resolve().parent.parent
EXTRA = (
    "AI交接说明-星宝键道当前规则.md",
    "词库维护规则.md",
    "tools/build_github_update.py",
    "tools/import_country_flag_emoji.py",
    "tools/prune_emoji_text_outputs.py",
    "tools/rebuild_on_demand_shapes.py",
    "tools/update_fx_rates.py",
    "fx_rates.tsv",
    "tools/promote_pending.py",
    "tools/suggest_common_phrases.py",
    "lua/xingbao/country_names.lua",
    "lua/xingbao/fx.lua",
    "词库来源/emojiall.xlsx",
)

REMOVED = {
    "lua/xingbao/mobile_shift.lua",
    "tools/check_mobile_shift.lua",
    "lua/xingbao/quick_day.lua",
    # 2026-12-23 移除独立 O 辅助层微信文字表情词典
    "xingbao.oemoji.dict.yaml",
    # 2026-12-17 清理：这些 lua 没有挂进任何方案，也没有被 require
    # 注意 mem_cleaner / candidate_order 不能删：分别被 lua/eng/english.lua 和
    # auto_fallback、dynamic_phrase、xingbao_topup_processor 通过 pcall(require) 引用
    "lua/xingbao/backtick_handler.lua",
    "lua/xingbao/candidate_order_processor.lua",
    "lua/xingbao/eng_quick.lua",
    "lua/xingbao/input_statistics.lua",
    "lua/xingbao/key_counter.lua",
    # mem_cleaner 不能删：lua/eng/english.lua 通过 pcall(require, "xingbao.mem_cleaner") 用它
    "lua/xingbao/o_number_select.lua",
    "lua/xingbao/quick_symbol.lua",
    "lua/xingbao/sentence_buffer.lua",
    "lua/xingbao/single_char_first.lua",
    "lua/xingbao/xingbao_select_character.lua",
}


def build(template, destination):
    with zipfile.ZipFile(template) as old:
        names = (set(old.namelist()) | set(EXTRA)) - REMOVED
    # 离线查词的分桶词典整目录随包走：桶数量会随词表变化，旧的先清干净再整体重建
    names = {name for name in names if not name.startswith("cidian/")}
    if (ROOT / "cidian").is_dir():
        names |= {path.relative_to(ROOT).as_posix()
                  for path in (ROOT / "cidian").rglob("*.tsv")}
    missing = [name for name in names if not (ROOT / name).is_file()]
    if missing:
        raise FileNotFoundError("package source files are missing: " + ", ".join(sorted(missing)))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(names):
            archive.write(ROOT / name, name)
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == names
    print(f"{destination}\n{destination.stat().st_size:,} bytes\n{len(names)} files")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("template", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    build(args.template, args.destination)
