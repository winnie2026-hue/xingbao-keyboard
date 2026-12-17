"""Build one first-install bundle for Xingbao on Yuanshu/Hamster 3."""
from pathlib import Path
import zipfile

from build_mobile_full import build as build_rime
from build_yuanshu_skin_tests import INPUTS, build_one, validate


ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "发布" / "手机部署"
RIME = OUT / "1-星宝方案与词库.zip"
SKIN = OUT / "2-星宝双击大写皮肤.cskin"
BUNDLE = OUT / "星宝键道-元书首次安装包-20261216.zip"

GUIDE = """星宝键道 · 元书首次安装

说明：这是配置安装包，不包含“元书输入法”App。请先在 App Store 安装元书输入法。

安装顺序：
1. 在 iPhone“文件”App 中解压最外层的“星宝键道-元书首次安装包-20261216.zip”。
2. 打开元书，在“Rime／方案／配置”一类的导入入口选择“1-星宝方案与词库.zip”。如果当前版本不接受 ZIP，就解压这个 ZIP，把里面全部文件复制到元书的 Rime 用户目录。
3. 回到元书执行“重新部署”，等待完成，然后在输入方案中选择“星宝键道”。第一次部署词库较大，请不要中途关闭 App。
4. 在元书“皮肤／键盘皮肤”入口导入“2-星宝双击大写皮肤.cskin”，并启用“星宝键道-橙色-双击大写”。
5. 若系统还没有启用元书键盘：iOS 设置 → 通用 → 键盘 → 键盘 → 添加新键盘 → 元书输入法。

装好后测试：
- 输入 b、r、w，首选应为“不、 人、 我”（候选显示可能无空格）。
- 单击 Shift：临时大写；双击 Shift：锁定持续大写；再点 Shift 退出。
- Shift 上滑：切换中英文；Shift 下滑：打开符号键盘。
- Q 到 P 上滑：数字 1 到 0；D 上滑：÷；M 上／下滑：左右移动光标。

注意：元书不同版本的菜单名称可能略有不同。最外层 ZIP 需要先解压，不能直接当皮肤导入。
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    # Universal build keeps phrase_usage.lua because manual_phrase requires it;
    # its built-in host guard makes the recorder a no-op on iOS.
    build_rime(RIME, Path(), universal=True)

    source, _, old_root, new_root = INPUTS[1]
    build_one(source, SKIN, old_root, new_root)
    validate(SKIN, new_root)

    with zipfile.ZipFile(BUNDLE, "w", zipfile.ZIP_STORED) as archive:
        archive.write(RIME, RIME.name)
        archive.write(SKIN, SKIN.name)
        archive.writestr("0-先看这里-安装步骤.txt", GUIDE.encode("utf-8"))

    with zipfile.ZipFile(BUNDLE) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {
            "0-先看这里-安装步骤.txt",
            RIME.name,
            SKIN.name,
        }
        with zipfile.ZipFile(archive.open(RIME.name)) as nested:
            assert nested.testzip() is None
            assert "xingbao.schema.yaml" in nested.namelist()
            assert "hamster.yaml" in nested.namelist()
        with zipfile.ZipFile(archive.open(SKIN.name)) as nested:
            assert nested.testzip() is None

    print(f"PASS\t{BUNDLE}\t{BUNDLE.stat().st_size}")


if __name__ == "__main__":
    main()
