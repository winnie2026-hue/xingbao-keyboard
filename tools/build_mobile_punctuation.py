"""Build a phone-only native punctuation update. Never deploy."""
from pathlib import Path
import argparse
import zipfile
import yaml

root = Path(__file__).resolve().parent.parent


def load(text):
    return yaml.load(text, Loader=yaml.BaseLoader)


def build(destination):
    layout_text = (root / "hamster.yaml").read_text(encoding="utf-8")
    layout = load(layout_text)
    assert [k["name"] for k in layout["keyboards"]] == ["xingmao", "123"]
    keyboard = load((root / "hamster.custom.yaml").read_text(encoding="utf-8"))["patch"]["keyboard/+"]
    assert keyboard["swipeLabelUpAndDownLayout"] == "true"
    assert keyboard["swipeLabelUpAndDownIrregularLayout"] == "false"
    assert keyboard["upSwipeOnLeft"] == "false"
    keys = {
        k["action"]["character"]["char"]: k
        for row in layout["keyboards"][0]["rows"] for k in row["keys"]
        if isinstance(k["action"], dict) and "character" in k["action"]
    }
    for letter, digit in zip("qwertyuiop", "1234567890"):
        up = next(s for s in keys[letter]["swipe"] if s["direction"] == "up")
        assert up["action"] == {"character": {"char": digit}}
    slots = [(k, "down") for k in "qwertyuiop"] + [
        (k, d) for k in "asdfghjklzxcvbn" for d in ("up", "down")
    ]
    symbols = load((root / "symbols.yaml").read_text(encoding="utf-8"))
    punctuation = symbols["punctuator"]["half_shape"]
    punctuation.update({
        "?": {"commit": "？"}, "|": {"commit": "｜"},
        "{": {"commit": "「"}, "}": {"commit": "」"},
    })
    for letter, direction in slots:
        swipe = next(s for s in keys[letter]["swipe"] if s["direction"] == direction)
        if (letter, direction) == ("d", "up"):
            assert swipe["action"] == {"symbol": {"char": "÷"}}
            assert swipe["processByRIME"] == "false"
            continue
        char = swipe["action"]["character"]["char"]
        assert len(char) == 1 and char.isascii() and char in punctuation
        assert swipe["processByRIME"] == "true"
        # Reject the corrupted dual-language labels shipped by the previous build.
        assert "?/" not in swipe["label"] and "??" not in swipe["label"]
        mapping = punctuation[char]
        assert isinstance(mapping, dict) and set(mapping) in ({"commit"}, {"pair"})
    base = (root / "xmjd6.custom.yaml").read_text(encoding="utf-8")
    original_patch = load(base)["patch"]
    assert not any("engine/processors" in k or k.startswith("punctuator/") for k in original_patch)
    assert "mobile_punctuation" not in base
    processors = load((root / "xmjd6.schema.yaml").read_text(encoding="utf-8"))["engine"]["processors"]
    processors = [p for p in processors if p != "lua_processor@*xmjd6/phrase_usage"]
    assert not any("mobile_punctuation" in p or "phrase_usage" in p for p in processors)
    # Replace the previous phone override; retain all existing processors except the PC recorder.
    additions = {
        "engine/processors": processors,
    }
    # Patch the preset itself. Adding maps over the phone's imported lists fails
    # in librime's legacy-preset MergeTree (incompatible node type: commit).
    symbols["punctuator"]["full_shape"] = {**punctuation, " ": {"commit": "　"}}
    symbols_text = yaml.safe_dump(symbols, allow_unicode=True, sort_keys=False)
    extra = yaml.safe_dump(additions, allow_unicode=True, sort_keys=False, indent=2)
    mobile_patch = base.rstrip() + "\n\n  # 手机原生标点；不加载额外标点处理器及电脑记录器。\n"
    mobile_patch += "".join("  " + line + "\n" for line in extra.splitlines())
    parsed = load(mobile_patch)["patch"]
    for field in additions:
        assert parsed.pop(field) == load(yaml.safe_dump(additions[field], allow_unicode=True))
    assert parsed == original_patch
    contents = {
        "hamster.yaml": layout_text,
        "Rime/xmjd6.custom.yaml": mobile_patch,
        "Rime/symbols.yaml": symbols_text,
        "Rime/xmjd6_punctuation.yaml": symbols_text,
        "INSTALL.md": (root / "手机固定标点说明.md").read_text(encoding="utf-8"),
    }
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, content in contents.items():
            archive.writestr(name, content.encode("utf-8"))
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        assert set(archive.namelist()) == set(contents)
    print(f"PASS: 10 number swipes, 39 native punctuation swipes, fixed division symbol, vertical labels, preset replacement, ZIP integrity\n{destination}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
