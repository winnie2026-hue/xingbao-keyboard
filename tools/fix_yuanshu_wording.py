"""修正「仓库」被误替换成「元书库」，并把历史章节里的版本号还原。幂等。"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

RESTORE = {
    "AI交接说明-星宝键道当前规则.md": [
        ("## 2026-12-16 手机大写键帽同步（2026.12.17.1，当前有效）",
         "## 2026-12-16 手机大写键帽同步（2026.12.16.2，历史记录）"),
        ("主方案版本升至 `2026.12.17.1`。README、功能指南、通用安装说明、手机说明、维护规则和打包检查已同步；GitHub更新包构建器会从旧包清单中排除已删除模块。",
         "主方案版本升至 `2026.12.16.2`。README、功能指南、通用安装说明、手机说明、维护规则和打包检查已同步；GitHub更新包构建器会从旧包清单中排除已删除模块。"),
    ],
    "词库维护规则.md": [
        ("2026-12-16 已按此规则删除旧 `mobile_shift` processor和Lua文件，方案升至 `2026.12.17.1`；",
         "2026-12-16 已按此规则删除旧 `mobile_shift` processor和Lua文件，方案升至 `2026.12.16.2`；"),
    ],
}

FILES = [
    "README.md", "INSTALL.md", "通用安装说明.md", "星宝键道-功能说明.md",
    "手机完整安装说明.md", "手机固定标点说明.md", "词库维护规则.md",
    "AI交接说明-星宝键道当前规则.md", "AI交接总览-星宝键道与所有聊天窗口.md",
    "给下一位AI的接手提示词.txt", "hamster.yaml", "hamster.custom.yaml",
    "xingbao.schema.yaml",
]


def main() -> None:
    for name in FILES:
        path = ROOT / name
        text = path.read_text(encoding="utf-8")
        fixed = text.replace("元书库", "仓库")
        for old, new in RESTORE.get(name, []):
            if old in fixed:
                fixed = fixed.replace(old, new)
        if fixed != text:
            path.write_text(fixed, encoding="utf-8", newline="")
            print(f"fixed {name}")
        else:
            print(f"clean {name}")


if __name__ == "__main__":
    main()
