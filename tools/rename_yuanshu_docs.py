"""把手机端称呼从「仓」统一改为「元书」，并同步版本号与仓库地址。幂等：可重复运行。"""
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent.parent

FILES = [
    "README.md", "INSTALL.md", "通用安装说明.md", "星宝键道-功能说明.md",
    "手机完整安装说明.md", "手机固定标点说明.md", "词库维护规则.md",
    "AI交接说明-星宝键道当前规则.md", "AI交接总览-星宝键道与所有聊天窗口.md",
    "给下一位AI的接手提示词.txt", "hamster.yaml", "hamster.custom.yaml",
    "xingbao.schema.yaml",
]

OLD_VERSION = "2026.12.16.2"
NEW_VERSION = "2026.12.17.1"


def convert(text: str) -> str:
    # 仓颉是汉字输入法专名，不是客户端名，必须保留。
    text = re.sub(r"仓(?!颉)", "元书", text)
    text = text.replace("元书元书", "元书")
    text = text.replace("winnie2026-hue/xingbao-personal", "winnie2026-hue/xingbao-keyboard")
    text = text.replace("winnie2026-hue/元书-personal", "winnie2026-hue/xingbao-keyboard")
    text = text.replace("winnie2026-hue/xmjd6-personal", "winnie2026-hue/xingbao-keyboard")
    text = text.replace(OLD_VERSION, NEW_VERSION)
    return text


def main() -> None:
    for name in FILES:
        path = ROOT / name
        before = path.read_text(encoding="utf-8")
        after = convert(before)
        if after != before:
            path.write_text(after, encoding="utf-8", newline="")
            print(f"updated {name}")
        else:
            print(f"unchanged {name}")


if __name__ == "__main__":
    main()
