"""Assemble the Yuanshu first-install bundle for a brand-new device.

- Scheme/dictionary package: built by the tested universal builder, then the
  internal maintenance docs are trimmed (deploy-required docs stay).
- Personal dynamic phrases are kept (user decision).
- Skin: the ready-made xingbao.cskin shipped next to the scheme.
- Does not modify the controlled builders; output only.
"""
from pathlib import Path
import tempfile
import zipfile

from build_mobile_full import build as build_rime

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "发布" / "手机部署"

INTERNAL_DOCS = {"AI交接说明-星宝键道当前规则.md", "词库维护规则.md"}
KEEP_DOCS = {"INSTALL.md", "星宝键道-功能说明.md"}

RIME = OUT / "1-星宝方案与词库.zip"
SKIN_SRC = ROOT / "xingbao.cskin"
SKIN = OUT / "2-星宝皮肤.cskin"
GUIDE = OUT / "0-先看这里-安装步骤.txt"
BUNDLE = OUT / "星宝键道-元书首次安装包-20261223.zip"

GUIDE_TEXT = """星宝键道 · 元书首次安装（全新设备）

说明：这是配置安装包，不包含“元书输入法”App。请先在 App Store 安装元书输入法。

本外层包内共有三样东西：
1. 1-星宝方案与词库.zip：方案、键位、词库、标点、运行依赖（核心）
2. 2-星宝皮肤.cskin：键盘外观皮肤
3. 本步骤说明

安装顺序：
1. 在 iPhone“文件”App 中解压最外层的“星宝键道-元书首次安装包-20261223.zip”。
2. 方案入口：打开元书，在“Rime／方案／配置”一类的导入入口选择“1-星宝方案与词库.zip”。
   如果当前版本不接受 ZIP，就解压这个 ZIP，把里面全部文件复制到元书的 Rime 用户目录
   （RimeUserData）根目录；方案文件必须直接放在根目录，不能再套一层文件夹。
3. 回到元书执行“重新部署”，等待完成（词库较大，首次加载较慢，不要中途关闭 App），
   然后在输入方案中选择“星宝键道”。
4. 键位入口：元书 → 键盘设置 → 键盘布局 → ＋，从“1-星宝方案与词库.zip”里取出
   hamster.yaml 导入，选择“自定义-xingbao”。方案、键位、皮肤是三个不同入口，不要混。
5. 皮肤入口：元书 → 键盘设置 → 皮肤 → ＋，导入“2-星宝皮肤.cskin”，启用“星宝”。
6. 若系统还没有启用元书键盘：iOS 设置 → 通用 → 键盘 → 键盘 → 添加新键盘 → 元书输入法。

装好后测试：
- 输入 b、r、w，首选应为“不、人、我”（候选显示可能无空格）。
- 输入 nkhz，应能找到“你好”。
- 单击 Shift：临时大写；双击 Shift：锁定持续大写；再点 Shift 退出。
- Shift 上滑：切换中英文；Shift 下滑：打开符号键盘。
- Q 到 P 上滑：数字 1 到 0；D 上滑：÷；M 上／下滑：左右移动光标。

注意：
- 元书不同版本的菜单名称可能略有不同。最外层 ZIP 需要先解压，不能直接当皮肤导入。
- 本包不带电脑上的学习记录、用户数据库、实际上屏日志；动态词表已随包带入。
- 若导入时遇到同名文件不要直接覆盖，先在新设备上确认没有旧配置，再放置包内文件。
"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. Build the verified universal scheme package into a temp file.
    with tempfile.TemporaryDirectory(prefix="xingbao-bundle-") as temp:
        full = Path(temp) / "full.zip"
        build_rime(full, Path(), universal=True)

        # 2. Copy to the deliverable scheme zip, trimming internal docs only.
        with zipfile.ZipFile(full) as zin, \
                zipfile.ZipFile(RIME, "w", zipfile.ZIP_DEFLATED) as zout:
            names = zin.namelist()
            assert not (INTERNAL_DOCS & set(names)) == set()  # docs exist to trim
            for name in names:
                if name in INTERNAL_DOCS:
                    continue
                zout.writestr(name, zin.read(name))

    # 3. Re-check the trimmed scheme package.
    with zipfile.ZipFile(RIME) as z:
        names = set(z.namelist())
        assert z.testzip() is None
        assert not (INTERNAL_DOCS & names), "internal doc leaked"
        assert KEEP_DOCS <= names, KEEP_DOCS - names
        for required in ("xingbao.schema.yaml", "xingbao.cizu.dict.yaml",
                         "hamster.yaml", "hamster.custom.yaml",
                         "xingbao_punctuation.yaml", "dynamic_phrases.txt",
                         "lua/xingbao/manual_phrase.lua",
                         "wanxiang-lts-zh-hans.gram"):
            assert required in names, required
        assert "xingbao.user.dict.yaml" in names
        cizu = z.read("xingbao.cizu.dict.yaml").decode("utf-8-sig")
        assert 'version: "2026.12.23.1"' in cizu

    # 4. Skin (ready-made; no double-tap orange rebuild source on this machine).
    assert SKIN_SRC.exists(), SKIN_SRC
    shutil_copy = __import__("shutil").copyfile
    shutil_copy(SKIN_SRC, SKIN)

    # 5. Guide.
    GUIDE.write_text(GUIDE_TEXT, encoding="utf-8")

    # 6. Outer bundle.
    with zipfile.ZipFile(BUNDLE, "w", zipfile.ZIP_STORED) as archive:
        archive.write(RIME, RIME.name)
        archive.write(SKIN, SKIN.name)
        archive.write(GUIDE, GUIDE.name)

    with zipfile.ZipFile(BUNDLE) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == {GUIDE.name, RIME.name, SKIN.name}
        with zipfile.ZipFile(archive.open(RIME.name)) as nested:
            assert nested.testzip() is None
            assert "xingbao.schema.yaml" in nested.namelist()
            assert "hamster.yaml" in nested.namelist()

    print(f"PASS\t{BUNDLE}\t{BUNDLE.stat().st_size:,} bytes")
    print(f"  scheme: {RIME.stat().st_size:,} bytes")
    print(f"  skin:   {SKIN.stat().st_size:,} bytes")


if __name__ == "__main__":
    main()
