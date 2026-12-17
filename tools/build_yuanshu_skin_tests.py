from __future__ import annotations

import json
import re
import zipfile
from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]
DESKTOP = Path.home() / "Desktop"
OUTPUT = ROOT / "发布" / "元书测试"

INPUTS = (
    (DESKTOP / "Cat - 4.hskin", OUTPUT / "星宝键道-元书测试-Cat-双击大写.hskin", "Cat", "星宝键道-Cat-双击大写"),
    (
        DESKTOP / "最默认-橙-4(3).cskin",
        ROOT / "发布" / "手机部署" / "星宝键道-元书-双击大写.cskin",
        "最默认-橙",
        "星宝键道-橙色-双击大写",
    ),
)

UP = {
    **dict(zip("qwertyuiop", "1234567890")),
    "a": "`",
    "s": "+",
    "d": "÷",
    "f": "[",
    "g": "<",
    "h": "{",
    "j": "/",
    "k": ";",
    "l": '"',
    "z": "_",
    "x": "?",
    "c": ",",
    "v": ".",
    "b": "'",
    "n": "^",
}

DOWN = {
    **dict(zip("qwertyuiop", "!@#$%^&*()")),
    "a": "~",
    "s": "-",
    "d": "=",
    "f": "]",
    "g": ">",
    "h": "}",
    "j": "\\",
    "k": ":",
    "l": '"',
    "z": "_",
    "x": "?",
    "c": ",",
    "v": ".",
    "b": "'",
    "n": "|",
}

LABEL_UP = {**UP, "d": "÷", "z": "——", "x": "？", "c": "，", "v": "。", "n": "……"}
LABEL_DOWN = {**DOWN, "z": "——", "x": "？", "c": "，", "v": "。", "n": "｜"}

NOTICE = """# 星宝键道 · 元书双击大写测试皮肤

这是独立的元书（Hamster 3）皮肤测试包，不包含、覆盖或修改星宝键道的词库、Rime 方案、学习数据和电脑配置。

按键规则：

- Shift 键单击：临时大写。
- Shift 键双击：使用元书原生 Caps Lock，持续大写；再点一次 Shift 退出。
- Shift 键上滑：切换中英文。
- Shift 键下滑：打开符号键盘。
- 字母键上下滑：沿用星宝键道当前的数字和标点规则。
- 空格上滑／下滑：次选／三选上屏。

重要：元书的双击大写由原生 `action: shift` 识别，不存在单独的 `doubleTapAction` 配置。若元书当前版本没有响应双击，说明应用版本或系统设置不支持，不能靠皮肤伪造该手势。
"""


def character_action(value: str) -> dict:
    if value == "÷":
        return {"symbol": "÷"}
    return {"character": value}


def set_label(data: dict, key: str, direction: str, text: str) -> None:
    style = data.get(f"{key}Button{direction}ForegroundStyle")
    if isinstance(style, dict) and "text" in style:
        style["text"] = text


def patch_keyboard(data: dict) -> dict:
    for key in "abcdefghijklmnopqrstuvwxyz":
        button = data.get(f"{key}Button")
        if not isinstance(button, dict):
            continue
        if key in UP:
            button["swipeUpAction"] = character_action(UP[key])
            set_label(data, key, "Up", LABEL_UP[key])
        if key in DOWN:
            button["swipeDownAction"] = character_action(DOWN[key])
            set_label(data, key, "Down", LABEL_DOWN[key])

    for key in ("m",):
        button = data.get(f"{key}Button")
        if isinstance(button, dict):
            button["swipeUpAction"] = {"shortcutCommand": "#左移"}
            button["swipeDownAction"] = {"shortcutCommand": "#右移"}

    for key in ("shiftButton", "leftShiftButton", "rightShiftButton"):
        button = data.get(key)
        if isinstance(button, dict):
            button["action"] = "shift"
            button["swipeUpAction"] = {"shortcutCommand": "#中英切换"}
            button["swipeDownAction"] = {"keyboardType": "symbolic"}

    backspace = data.get("backspaceButton")
    if isinstance(backspace, dict):
        backspace["action"] = "backspace"
        backspace["repeatAction"] = "backspace"
        backspace["swipeUpAction"] = {"shortcutCommand": "#清空"}
        backspace["swipeDownAction"] = {"shortcutCommand": "#换行"}
        backspace["swipeLeftAction"] = {"shortcutCommand": "#重输"}
        backspace["swipeRightAction"] = {"shortcutCommand": "#重输"}

    space = data.get("spaceButton")
    if isinstance(space, dict):
        space["action"] = "space"
        space["swipeUpAction"] = {"shortcutCommand": "#次选上屏"}
        space["swipeDownAction"] = {"shortcutCommand": "#三选上屏"}

    enter = data.get("enterButton")
    if isinstance(enter, dict):
        enter["action"] = "enter"
        enter["swipeUpAction"] = {"shortcutCommand": "#换行"}
        enter["swipeDownAction"] = {"keyboardType": "emoji"}

    symbol = data.get("symbolButton")
    if isinstance(symbol, dict):
        symbol["action"] = {"keyboardType": "symbolic"}

    return data


def repair_generated_json(text: str) -> str:
    # 原橙色包的已生成 YAML 把两个提示符号写坏了，其中 √ 还缺少结尾引号。
    text = re.sub(
        r'("123ButtonHintSymbolsForegroundStyleOf4"\s*:\s*\{.*?"text"\s*:\s*")[^"]*(")',
        r'\1÷\2',
        text,
        count=1,
    )
    text = re.sub(
        r'("123ButtonHintSymbolsForegroundStyleOf5"\s*:\s*\{.*?"text"\s*:\s*")[^"}]*\},',
        r'\1√"},',
        text,
        count=1,
    )
    text = re.sub(
        r'("123ButtonHintSymbolsStyleOf4"\s*:\s*\{\s*"action"\s*:\s*\{\s*"symbol"\s*:\s*")[^"]*(")',
        r'\1÷\2',
        text,
        count=1,
    )
    return re.sub(
        r'("123ButtonHintSymbolsStyleOf5"\s*:\s*\{\s*"action"\s*:\s*\{\s*"symbol"\s*:\s*")[^"}]*\},',
        r'\1√"},',
        text,
        count=1,
    )


def patch_jsonnet(path: str, text: str, new_name: str) -> str:
    if path.endswith("jsonnet/main.jsonnet"):
        text = re.sub(r"name:\s*'[^']+'", f"name: '{new_name}'", text, count=1)
    if path.endswith("jsonnet/lib/swipeData.libsonnet"):
        replacements = {
            "d: { action: { character: '/' }, label: { text: '/' } },": "d: { action: { symbol: '÷' }, label: { text: '÷' } },",
            "j: { action: { character: '\\\\' }, label: { text: '\\\\' } },": "j: { action: { character: '/' }, label: { text: '、' } },",
            "z: { action: { symbol: '——' }, label: { text: '——' } },": "z: { action: { character: '_' }, label: { text: '——' } },",
            "x: { action: { symbol: '？' }, label: { text: '？' } },": "x: { action: { character: '?' }, label: { text: '？' } },",
            "c: { action: { symbol: '，' }, label: { text: '，' } },": "c: { action: { character: ',' }, label: { text: '，' } },",
            "v: { action: { symbol: '。' }, label: { text: '。' } },": "v: { action: { character: '.' }, label: { text: '。' } },",
            "b: { action: { symbol: '→' }, label: { text: '→' } },": "b: { action: { character: \"'\" }, label: { text: \"'\" } },",
            "n: { action: { symbol: '·' }, label: { text: '·' } },": "n: { action: { character: '^' }, label: { text: '……' } },",
            "m: { action: { symbol: '「' }, label: { text: '「' } },": "m: { action: { shortcutCommand: '#左移' } },",
            "y: { action: { symbol: '……' }, label: { text: '^' } },": "y: { action: { character: '^' }, label: { text: '……' } },",
            "h: { action: { character: '｝' }, label: { text: '}' } },": "h: { action: { character: '}' }, label: { text: '}' } },",
            "j: { action: { character: '·' }, label: { text: '·' } },": "j: { action: { character: '\\\\' }, label: { text: '、' } },",
            "z: { action: { symbol: '-' }, label: { text: '-' } },": "z: { action: { character: '_' }, label: { text: '——' } },",
            "c: { action: { symbol: ',' }, label: { text: ',' } },": "c: { action: { character: ',' }, label: { text: '，' } },",
            "v: { action: { symbol: '.' }, label: { text: '.' } },": "v: { action: { character: '.' }, label: { text: '。' } },",
            "b: { action: { symbol: '←' }, label: { text: '←' } },": "b: { action: { character: \"'\" }, label: { text: \"'\" } },",
            "m: { action: { symbol: '」' }, label: { text: '」' } },": "m: { action: { shortcutCommand: '#右移' } },",
            "shift: { action: 'tab' },": "shift: { action: { shortcutCommand: '#中英切换' } },",
            "shift: { action: { shortcutCommand: '#capsLocked' } },": "shift: { action: { keyboardType: 'symbolic' } },",
        }
        for old, new in replacements.items():
            text = text.replace(old, new)
    return text


def build_one(source: Path, target: Path, old_root: str, new_root: str) -> None:
    if not source.exists():
        raise FileNotFoundError(source)
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as zin, zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zout:
        source_names = set(zin.namelist())
        for info in zin.infolist():
            name = info.filename
            if name.startswith("__MACOSX/") or name.endswith("/"):
                continue
            raw = zin.read(info)
            if name.startswith(old_root + "/"):
                rel = name[len(old_root) + 1 :]
            else:
                continue
            out_name = f"{new_root}/{rel}"

            if rel == "config.yaml":
                config = yaml.safe_load(raw)
                config["name"] = new_root
                raw = yaml.safe_dump(config, allow_unicode=True, sort_keys=False).encode("utf-8")
            elif ("pinyin_26" in rel or "alphabetic_26" in rel) and rel.endswith((".yaml", ".keyboard")):
                text = raw.decode("utf-8-sig")
                if rel.endswith(".yaml"):
                    folder, filename = rel.rsplit("/", 1)
                    cache_name = f"{old_root}/{folder}/.{filename[:-5]}.keyboard"
                    if cache_name in source_names:
                        text = zin.read(cache_name).decode("utf-8-sig")
                text = repair_generated_json(text)
                data = yaml.safe_load(text)
                raw = yaml.safe_dump(patch_keyboard(data), allow_unicode=True, sort_keys=False).encode("utf-8")
            elif rel.startswith("jsonnet/") and rel.endswith((".jsonnet", ".libsonnet")):
                text = raw.decode("utf-8-sig")
                raw = patch_jsonnet(rel, text, new_root).encode("utf-8")
            elif rel == "README.md":
                raw = (raw.decode("utf-8-sig") + "\n\n" + NOTICE).encode("utf-8")

            zout.writestr(out_name, raw)
        zout.writestr(f"{new_root}/星宝元书测试说明.md", NOTICE.encode("utf-8"))


def validate(path: Path, root: str) -> None:
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert names and len(names) == len(set(names))
        assert all(name.startswith(root + "/") for name in names)
        config = yaml.safe_load(z.read(f"{root}/config.yaml"))
        assert config["name"] == root
        tested = 0
        for name in names:
            if ("pinyin_26" not in name and "alphabetic_26" not in name) or not name.endswith((".yaml", ".keyboard")):
                continue
            data = yaml.safe_load(z.read(name))
            for key, value in UP.items():
                button = data.get(f"{key}Button")
                if isinstance(button, dict):
                    assert button["swipeUpAction"] == character_action(value)
            for key, value in DOWN.items():
                button = data.get(f"{key}Button")
                if isinstance(button, dict):
                    assert button["swipeDownAction"] == character_action(value)
            if "mButton" in data:
                assert data["mButton"]["swipeUpAction"] == {"shortcutCommand": "#左移"}
                assert data["mButton"]["swipeDownAction"] == {"shortcutCommand": "#右移"}
            shift_keys = [key for key in ("shiftButton", "leftShiftButton", "rightShiftButton") if key in data]
            for key in shift_keys:
                button = data[key]
                assert button["action"] == "shift"
                assert button["swipeUpAction"] == {"shortcutCommand": "#中英切换"}
                assert button["swipeDownAction"] == {"keyboardType": "symbolic"}
                assert "doubleTapAction" not in button
                tested += 1
            if "spaceButton" in data:
                assert data["spaceButton"]["swipeUpAction"] == {"shortcutCommand": "#次选上屏"}
                assert data["spaceButton"]["swipeDownAction"] == {"shortcutCommand": "#三选上屏"}
            if "backspaceButton" in data:
                assert data["backspaceButton"]["swipeUpAction"] == {"shortcutCommand": "#清空"}
        assert tested > 0
        assert z.testzip() is None


def main() -> None:
    for source, target, old_root, new_root in INPUTS:
        build_one(source, target, old_root, new_root)
        validate(target, new_root)
        print(f"OK\t{target}\t{target.stat().st_size}")


if __name__ == "__main__":
    main()
