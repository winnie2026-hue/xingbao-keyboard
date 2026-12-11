"""Build an opt-in Hamster skin. Never deploy or modify Rime dictionaries.

Requires the already installed PyYAML. Run from any directory with Python.
Reference: https://ihsiao.com/apps/hamster/docs/guides/keyboard_skins/
"""

import argparse
import io
import json
import math
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED

import yaml


ROOT = Path(__file__).resolve().parents[1]
SKIN_NAME = "星猫中英切换-v3"
MODE_SCRIPT = '''// JavaScript
function getText() {
  if (typeof $getShiftState === "function" && $getShiftState()) {
    return "⇧";
  }
  return $getRimeOptionState("ascii_mode") ? "英" : "中";
}'''
UNSUPPORTED = {"#左手模式", "#右手模式", "#全选"}
NOTES = set()


def action(value, process=True):
    if isinstance(value, str):
        return value
    if "characterMargin" in value:
        return None
    if "character" in value or "symbol" in value:
        kind = "character" if "character" in value else "symbol"
        char = value[kind]["char"]
        if not char:
            return None
        # Skin character accepts a single ASCII character; other text is literal.
        if not process or len(char) != 1 or not char.isascii():
            kind = "symbol"
        return {kind: char}
    if "keyboardType" in value:
        name = value["keyboardType"]
        if name == "emojis":
            NOTES.add("皮肤接口不支持原回车下划 Emoji 入口，请使用 iOS 的 Emoji 键盘。")
            return None
        if name == "xingmao":
            return "returnPrimaryKeyboard"
        return {"keyboardType": {"123": "numeric", "classifySymbolic": "symbolic"}[name]}
    command = value["shortcutCommand"]
    if isinstance(command, dict):
        return {"sendKeys": command["sendKeys"]["keys"]}
    if command in UNSUPPORTED:
        NOTES.add("皮肤版未迁移旧手势：" + command + "（官方接口未列为可用）。")
        return None
    if command == "#清空":
        command = "#重输"
    return {"shortcutCommand": command}


def label(key, converted):
    lab = key.get("label", "")
    if isinstance(lab, dict):
        if "systemImageName" in lab:
            return {"image": lab["systemImageName"]}
        lab = lab.get("text", "")
    if lab:
        return str(lab)
    if isinstance(converted, dict):
        return str(next(iter(converted.values())))
    return {"space": "空格", "enter": "↵", "backspace": "⌫", "shift": "⇧",
            "tab": "⇥", "returnPrimaryKeyboard": "返回"}.get(converted, "")


def text_style(text, color, size=21):
    if isinstance(text, dict):
        # Hamster v2 foreground SF Symbols use a direct systemImageName.
        return {"systemImageName": text["image"], "normalColor": color,
                "highlightColor": color, "fontSize": size, "center": {"x": 0.5, "y": 0.5}}
    return {"text": text, "normalColor": color, "highlightColor": color,
            "fontSize": size, "center": {"x": 0.5, "y": 0.78}}


def base(dark, landscape):
    fg = "FFFFFF" if dark else "000000"
    bg = "2C2C2C" if dark else "D1D2D9"
    normal = "707070" if dark else "FFFFFF"
    function = "4C4C4C" if dark else "ABB0BA"

    def background(color):
        return {"type": "original", "insets": {"left": 2, "right": 2, "top": 2.5, "bottom": 2.5},
                "normalColor": color, "highlightColor": function, "cornerRadius": 5,
                "normalLowerEdgeColor": "222222" if dark else "88898D"}

    candidates = {"preferredTextColor": "07C160", "textColor": fg,
                  "preferredIndexColor": fg, "indexColor": fg,
                  "preferredCommentColor": fg, "commentColor": fg,
                  "highlightBackgroundColor": function,
                  "textFontSize": 20, "indexFontSize": 10, "commentFontSize": 12}
    d = {
        "preeditHeight": 18, "toolbarHeight": 40, "keyboardHeight": 162 if landscape else 216,
        "preedit": {"insets": {"left": 8, "top": 2}, "foregroundStyle": "preeditText"},
        "preeditText": {"textColor": fg, "fontSize": 15},
        "toolbar": {"primaryButtonStyle": "settingsButton",
                    "secondaryButtonStyle": ["hideButton"],
                    "horizontalCandidateStyle": "horizontalCandidates",
                    "verticalCandidateStyle": "verticalCandidates"},
        "keyboardStyle": {"backgroundStyle": "keyboardBackground"},
        "keyboardBackground": {"type": "original", "normalColor": bg, "highlightColor": bg},
        "keyBackground": background(normal), "functionBackground": background(function),
        "enterBackground": background("07C160"),
        "toolbarBackground": {"normalColor": bg, "highlightColor": function},
        "horizontalCandidates": {**candidates, "candidateStateButtonStyle": "expandButton"},
        "verticalCandidates": {"bottomRowHeight": 44, "candidateStyle": "candidateList",
                               "pageUpButtonStyle": "pageUpButton", "pageDownButtonStyle": "pageDownButton",
                               "returnButtonStyle": "collapseButton", "backspaceButtonStyle": "deleteButton"},
        "candidateList": {**candidates, "backgroundColor": bg, "separatorColor": function},
        "keyboardLayout": [],
    }
    for name, image, act in [
        ("settings", "gearshape", "systemSettings"), ("hide", "keyboard.chevron.compact.down", "dismissKeyboard"),
        ("expand", "chevron.down", None), ("collapse", "chevron.up", None),
        ("pageUp", "chevron.left", None), ("pageDown", "chevron.right", None), ("delete", "delete.left", None),
    ]:
        d[name + "Text"] = text_style({"image": image}, fg, 20)
        d[name + "Button"] = {"backgroundStyle": "toolbarBackground", "foregroundStyle": name + "Text"}
        if act:
            d[name + "Button"]["action"] = act
    return d, fg


def row_widths(keys, orientation):
    widths = []
    for key in keys:
        v = key.get("width", "available")
        if isinstance(v, dict) and orientation in v:
            v = v[orientation]
        widths.append(float(v["percentage"]) if isinstance(v, dict) else None)
    total = sum(v for v in widths if v is not None)
    if total > 1.000001:
        # The source numeric landscape bottom row totals 110%; use a 10% return key.
        assert orientation == "landscape" and keys[0]["action"] == {"keyboardType": "xingmao"}
        assert math.isclose(total, 1.1)
        widths[0] = 0.1
        total = sum(v for v in widths if v is not None)
        NOTES.add("原数字横屏末排宽度合计 110%，皮肤版将返回键改为 10%，修正为 100%。")
    count = widths.count(None)
    if not count and not math.isclose(total, 1):
        assert orientation == "landscape" and math.isclose(total, 0.96)
        assert keys[0]["action"] == {"shortcutCommand": "#中英切换"}
        widths[0] = widths[-1] = 0.15
        NOTES.add("原字母横屏第三排宽度合计 96%，皮肤版两侧功能键各为 15%，字母仍为 10%。")
    result = [(1 - total) / count if v is None else v for v in widths]
    assert all(v > 0 for v in result) and math.isclose(sum(result), 1)
    return result


def add_key(d, fg, name, key, width):
    act = action(key["action"], key.get("processByRIME") != "false")
    cell = {"size": {"width": {"percentage": round(width, 8)}}}
    d[name] = cell
    if act is None:  # preserve the invisible margins beside A and L
        cell["foregroundStyle"] = name + "Text"
        d[name + "Text"] = text_style("", fg)
        return
    cell.update(action=act, backgroundStyle="keyBackground", foregroundStyle=name + "Text")
    d[name + "Text"] = text_style(label(key, act), "FFFFFF" if act == "enter" else fg)
    if (isinstance(act, str) and act != "space") or (isinstance(act, dict) and (
            "keyboardType" in act or "shortcutCommand" in act)):
        cell["backgroundStyle"] = "enterBackground" if act == "enter" else "functionBackground"
    if act == "backspace":
        d[name + "Text"] = text_style({"image": "delete.left"}, fg, 21)
    if act == "space":
        d[name + "Text"]["fontSize"] = 21
    if isinstance(act, dict) and "keyboardType" in act:
        d[name + "Text"]["fontSize"] = 18 if label(key, act) == "123" else 21
    if isinstance(act, dict) and act.get("shortcutCommand") == "#中英切换":
        cell["backgroundStyle"] = "keyBackground"
        d[name + "Text"] = text_style(MODE_SCRIPT, fg, 18)
        d[name + "UpperText"] = text_style("⇧", fg, 20)
        cell["uppercasedStateForegroundStyle"] = name + "UpperText"
        cell["capsLockedStateForegroundStyle"] = name + "UpperText"
    if isinstance(act, dict) and len(act.get("character", "")) == 1 and act["character"].islower():
        upper = act["character"].upper()
        cell["uppercasedStateAction"] = {"character": upper}
        d[name + "UpperText"] = text_style(upper, fg)
        cell["uppercasedStateForegroundStyle"] = name + "UpperText"
        cell["capsLockedStateForegroundStyle"] = name + "UpperText"
    if act == "backspace":
        cell["repeatAction"] = "backspace"
    for gesture in key.get("swipe", []):
        converted = action(gesture["action"], gesture.get("processByRIME") != "false")
        if converted is not None:
            cell["swipe" + gesture["direction"].capitalize() + "Action"] = converted
    # Restore visible hints from the original letter keys without changing gestures.
    if isinstance(act, dict) and len(act.get("character", "")) == 1 and act["character"].islower():
        hints = []
        for gesture in key.get("swipe", []):
            direction = gesture["direction"]
            if direction not in ("up", "down") or gesture.get("display") == "false":
                continue
            converted = action(gesture["action"], gesture.get("processByRIME") != "false")
            if not isinstance(converted, dict) or not ({"character", "symbol"} & converted.keys()):
                continue
            ref = name + direction.capitalize() + "Text"
            hint_color = "BBBBBB" if fg == "FFFFFF" else "999999"
            d[ref] = text_style(label(gesture, converted), hint_color, 8)
            d[ref]["center"]["y"] = 0.48 if direction == "up" else 1.16
            hints.append(ref)
        for state in ("foregroundStyle", "uppercasedStateForegroundStyle", "capsLockedStateForegroundStyle"):
            cell[state] = [cell[state], *hints]
    options = []
    for opt in key.get("callout", []):
        converted = action(opt["action"], opt.get("processByRIME") != "false")
        if converted is not None:
            ref = name + "HoldText" + str(len(options))
            d[ref] = text_style(label(opt, converted), fg, 18)
            options.append((ref, converted))
    if options:
        cell["holdSymbolsStyle"] = name + "Hold"
        d[name + "Hold"] = {"backgroundStyle": "keyBackground", "selectedStyle": "functionBackground",
                             "foregroundStyle": [x[0] for x in options], "actions": [x[1] for x in options],
                             "selectedIndex": 0 if width < 0.5 else len(options) - 1}


def layout(source, dark, orientation):
    d, fg = base(dark, orientation == "landscape")
    for r, row in enumerate(source["rows"]):
        views = []
        for i, (key, width) in enumerate(zip(row["keys"], row_widths(row["keys"], orientation))):
            name = f"r{r}k{i}"
            add_key(d, fg, name, key, width)
            views.append({"Cell": name})
        d["keyboardLayout"].append({"HStack": {"subviews": views}})
    return d


def symbols(dark, orientation, second=False):
    # ponytail: explicit symbol pages avoid guessing undocumented category data structures.
    d, fg = base(dark, orientation == "landscape")
    chars = (list("，。、；：？！…—·") + list("“”‘’（）【】《》") + list("「」『』〈〉〔〕～￥")) if not second else (
        list(",.;:?!'\"/\\") + list("()[]{}<>@#") + list("+-*=_%&|~`"))
    rows = [chars[i:i + 10] for i in range(0, 30, 10)]
    for r, chars_row in enumerate(rows):
        views = []
        for i, char in enumerate(chars_row):
            name = f"r{r}k{i}"
            add_key(d, fg, name, {"action": {"symbol": {"char": char}}, "label": char}, 0.1)
            views.append({"Cell": name})
        d["keyboardLayout"].append({"HStack": {"subviews": views}})
    bottom = [({"keyboardType": "xingmao"}, "返回", 0.2),
              ({"keyboardType": "classifySymbolic"}, "中文" if second else "英文", 0.2),
              ("space", "🌟🐈", 0.25), ("backspace", "⌫", 0.15), ("enter", "↵", 0.2)]
    views = []
    for i, (act, lab, width) in enumerate(bottom):
        name = f"r3k{i}"
        add_key(d, fg, name, {"action": act, "label": lab}, width)
        if i == 1:
            d[name]["action"] = {"keyboardType": "symbolic" if second else "symbols_more"}
        views.append({"Cell": name})
    d["keyboardLayout"].append({"HStack": {"subviews": views}})
    return d


def validate(d):
    for row in d["keyboardLayout"]:
        cells = [d[v["Cell"]] for v in row["HStack"]["subviews"]]
        assert math.isclose(sum(c["size"]["width"]["percentage"] for c in cells), 1, abs_tol=1e-7)

    def references(obj):
        if isinstance(obj, dict):
            for key, value in obj.items():
                if key.endswith("Style"):
                    for ref in value if isinstance(value, list) else [value]:
                        assert isinstance(ref, str) and ref in d, (key, ref)
                else:
                    references(value)
        elif isinstance(obj, list):
            for item in obj:
                references(item)
    # keyboardStyle is a container, other *Style fields are references.
    for key, value in d.items():
        references(value)


def validate_package(z):
    """Check what the importer sees: each top-level folder is a whole skin.

    Do not put config.yaml/light/dark directly at archive root. That creates
    separate 'light' and 'dark' entries with no config.yaml on the phone.
    """
    assert z.testzip() is None
    names = z.namelist()
    roots = {name.split("/")[0] for name in names}
    assert len(roots) == 1, "Archive must wrap one complete skin in one folder"
    folder = next(iter(roots))
    assert all(name.startswith(folder + "/") for name in names)
    assert folder + "/config.yaml" in names
    config = yaml.safe_load(z.read(folder + "/config.yaml"))
    for kind in ("pinyin", "alphabetic", "numeric", "symbolic", "symbols_more"):
        for device in ("iPhone", "iPad"):
            for orientation in ("portrait", "landscape"):
                filename = config[kind][device][orientation]
                for theme in ("light", "dark"):
                    path = f"{folder}/{theme}/{filename}.yaml"
                    assert path in names, path
                    validate(yaml.safe_load(z.read(path)))
    return folder


def build(output):
    source = yaml.load((ROOT / "hamster.yaml").read_text(encoding="utf-8"), Loader=yaml.BaseLoader)
    keyboards = {k["name"]: k for k in source["keyboards"]}
    config = {"name": SKIN_NAME, "author": "xmjd6-personal"}
    for kind in ("pinyin", "alphabetic", "numeric", "symbolic", "symbols_more"):
        prefix = "pinyin" if kind == "alphabetic" else kind
        config[kind] = {"iPhone": {"portrait": prefix + "_portrait", "landscape": prefix + "_landscape"},
                        "iPad": {"portrait": prefix + "_portrait", "landscape": prefix + "_landscape",
                                 "floating": prefix + "_portrait"}}
    files = {"config.yaml": config}
    for theme in ("light", "dark"):
        for orientation in ("portrait", "landscape"):
            for kind, kb in (("pinyin", "xingmao"), ("numeric", "123"), ("symbolic", None), ("symbols_more", None)):
                d = layout(keyboards[kb], theme == "dark", orientation) if kb else symbols(
                    theme == "dark", orientation, kind == "symbols_more")
                validate(d)
                files[f"{theme}/{kind}_{orientation}.yaml"] = d
    for theme in ("light", "dark"):
        for kind in config.values():
            if isinstance(kind, dict):
                for device in kind.values():
                    for name in device.values():
                        assert f"{theme}/{name}.yaml" in files
    for name, d in files.items():
        if "/pinyin_" in name:
            mode = d["r2k0"]
            assert mode["action"] == {"shortcutCommand": "#中英切换"}
            assert d[mode["foregroundStyle"]]["text"] == MODE_SCRIPT
            assert d[mode["holdSymbolsStyle"]]["actions"] == ["shift"]
            assert d["r3k1Text"]["text"] == "🔣"
            assert d["r3k2"]["swipeUpAction"] == {"shortcutCommand": "#次选上屏"}
            assert d["r3k2"]["swipeDownAction"] == {"shortcutCommand": "#三选上屏"}
            assert d["r3k2"]["backgroundStyle"] == "keyBackground"
            assert d["r3k3Text"]["systemImageName"] == "paperplane.fill"
            assert d["r2k8Text"]["systemImageName"] == "delete.left"
            assert d["hideText"]["systemImageName"] == "keyboard.chevron.compact.down"
            assert d["r0k0UpText"]["text"] == "1"
            assert len(d["r0k0"]["foregroundStyle"]) == 3
            assert d["r0k0Text"]["fontSize"] == 21
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, "w", ZIP_DEFLATED) as z:
        z.writestr(SKIN_NAME + "/", "")
        for theme in ("light", "dark"):
            z.writestr(f"{SKIN_NAME}/{theme}/resources/", "")
        for name, data in files.items():
            z.writestr(f"{SKIN_NAME}/{name}", yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
    with ZipFile(output) as z:
        assert validate_package(z) == SKIN_NAME
        expected = {f"{SKIN_NAME}/{name}" for name in files}
        expected |= {SKIN_NAME + "/", f"{SKIN_NAME}/light/resources/", f"{SKIN_NAME}/dark/resources/"}
        assert set(z.namelist()) == expected
        for name in files:
            assert yaml.safe_load(z.read(f"{SKIN_NAME}/{name}")) == files[name]
    # Regression: the rootless v1 package must never pass the importer check.
    old = io.BytesIO()
    with ZipFile(old, "w", ZIP_DEFLATED) as z:
        for name, data in files.items():
            z.writestr(name, yaml.safe_dump(data, allow_unicode=True, sort_keys=False))
    with ZipFile(old) as z:
        try:
            validate_package(z)
        except AssertionError as exc:
            assert str(exc) == "Archive must wrap one complete skin in one folder"
        else:
            raise AssertionError("Broken v1 archive structure unexpectedly accepted")
    print(f"Checked archive structure (wrapped accepted/rootless rejected), 16 layouts, references, row widths, actions and ZIP: {output}")
    for note in sorted(NOTES):
        print(note)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / "手机皮肤" / "xingmao-mode-key-v3-20261210.hskin")
    parser.add_argument("--mode-script", action="store_true")
    args = parser.parse_args()
    if args.mode_script:
        print(json.dumps(MODE_SCRIPT, ensure_ascii=False))
    else:
        build(args.output.resolve())
