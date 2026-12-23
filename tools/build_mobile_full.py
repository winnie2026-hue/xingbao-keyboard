"""Build complete Hamster or universal packages from current sources. Never deploy."""
from pathlib import Path
import argparse
import json
import re
import tempfile
import zipfile
import yaml

from build_mobile_punctuation import build as build_punctuation, load

ROOT = Path(__file__).resolve().parent.parent

WINDOWS_RECORDER_GUARD = '''-- Universal package: run the existing recorder only on Windows.
-- Lua's native path separator is backslash on Windows and slash on iOS.
-- Unknown hosts stay disabled; no notifier, files, or learning counters.
if not (package and type(package.config) == "string"
        and package.config:sub(1, 1) == "\\\\") then
    return {
        init = function() end,
        func = function() return 2 end,
        fini = function() end,
    }
end

'''


def recorder_body() -> str:
    """Recorder source with every leading Windows guard removed."""
    data = (ROOT / "lua/xingbao/phrase_usage.lua").read_text(encoding="utf-8")
    while data.startswith(WINDOWS_RECORDER_GUARD):
        data = data[len(WINDOWS_RECORDER_GUARD):]
    return data


def guarded_recorder() -> bytes:
    return (WINDOWS_RECORDER_GUARD + recorder_body()).encode("utf-8")


def verify(files, universal=False):
    """Check actual archive contents, including dictionary and Lua dependencies."""
    archive_count = len(files)
    expected_dictionaries = {
        "english.dict.yaml", "liangfen.dict.yaml", "pinyin_simp.dict.yaml",
        "xingbao.yingwen.dict.yaml", "xingbao.chaojizici.dict.yaml",
        "xingbao.emoji.dict.yaml",
        "xingbao.cizu.dict.yaml", "xingbao.cx.dict.yaml", "xingbao.danzi.dict.yaml",
        "xingbao.extended.dict.yaml", "xingbao.fuhao.dict.yaml",
        "xingbao.ostroke_common.dict.yaml", "xingbao.biaoqing.dict.yaml",

        "xingbao.user.dict.yaml", "xingbao.wxw.dict.yaml",
    }
    assert {Path(name).name for name in files if name.endswith(".dict.yaml")} == expected_dictionaries
    # Flat ZIP matches Hamster's direct-import contract and Windows copy install.
    assert not any(name.startswith("Rime/") for name in files)
    for required in ("xingbao.schema.yaml", "xingbao.custom.yaml", "xingbao_punctuation.yaml",
                     "hamster.yaml", "hamster.custom.yaml", "lua/xingbao/direct_ascii.lua"):
        assert required in files, required
    for path in ROOT.glob("*.dict.yaml"):
        assert files[path.name] == path.read_bytes(), path.name
    if universal:
        for rel in ("tools/keytao6-reverse.html", "tools/open_queue.vbs"):
            assert files[rel] == (ROOT / rel).read_bytes(), rel
    # Dependency checks below use a logical Rime namespace, not an archive folder.
    files = {("Rime/" + name if name not in {"INSTALL.md", "AI交接说明-星宝键道当前规则.md"} else name): data
             for name, data in files.items()}
    files["hamster.yaml"] = files["Rime/hamster.yaml"]
    assert all(not any(part in {"build", "sync", ".git", "__pycache__"}
                       or "userdb" in part or ".bak" in part
                       for part in Path(name).parts) for name in files)
    assert not any(term in name for name in files for term in
                   ("phrase_usage.tsv", "new_phrase_pending", "phrase_promotion_log.txt",
                    "candidate_order.txt",
                    "installation.yaml", "user.yaml", "mobile_punctuation.lua"))
    main = load(files["Rime/xingbao.schema.yaml"].decode("utf-8"))
    assert main["schema"]["version"] == "2026.12.17.11"
    assert "script_translator@phonetic_fallback" in main["engine"]["translators"]
    assert main["phonetic_fallback"]["dictionary"] == "pinyin_simp"
    assert main["phonetic_fallback"]["prism"] == "xingbao_luna"
    assert main["phonetic_fallback"]["user_dict"] == "xingbao_fallback"
    assert main["phonetic_fallback"]["enable_sentence"] == "true"
    assert main["engine"]["filters"][-2:] == [
        "lua_filter@*xingbao/unique_candidates", "lua_filter@*xingbao/manual_phrase"]
    assert main["translator"]["dictionary"] == "xingbao.extended"
    assert "table_translator@phrase_learning" not in main["engine"]["translators"]
    assert "phrase_learning" not in main
    assert main["engine"]["processors"][0] == "lua_processor@*xingbao/manual_phrase"
    assert "lua_filter@*xingbao/manual_phrase" in main["engine"]["filters"]
    assert main["punctuator"]["import_preset"] == "xingbao_punctuation"
    custom = load(files["Rime/xingbao.custom.yaml"].decode("utf-8"))["patch"]
    assert custom["schema/name"] == "星宝键道"
    assert "xingbaogbk" not in main
    assert "o_number_select" not in main
    assert "xingbaogbk" not in main["recognizer"]["patterns"]
    active = [item for chain in main["engine"].values() for item in chain]
    assert not any(term in item for item in active for term in
                   ("eng_quick", "sentence_buffer", "quick_symbol", "select_character"))
    assert active.count("lua_translator@*xingbao/repeat_history") == 1
    assert main["repeat_history"] == {"input": "a", "size": "6"}
    assert main["recognizer"]["patterns"]["expression"] == "^=.*$"
    assert main["recognizer"]["patterns"]["uppercase"] == "[A-Z][-_+.'0-9A-Za-z]*$"
    assert "input_stats" not in main
    assert "text_transform" not in main
    assert not any(term in item for item in active for term in
                   ("text_transform", "dict_search", "phrase_decorate"))
    assert not any(key.startswith("text_transform/") for key in custom)
    for name in ("text_transform.lua", "dict_search.lua", "phrase_decorate.lua"):
        assert "Rime/lua/xingbao/" + name not in files
    assert not any("input_statistics" in item or "key_counter" in item for item in active)
    assert "lua_processor@*xingbao/app_launcher" in active
    assert "lua_translator@*xingbao/text_utils@zimu" not in active
    assert "help_panel" not in main["recognizer"]["patterns"]
    assert "Rime/lua/xingbao/input_statistics.lua" not in files
    assert "Rime/lua/xingbao/key_counter.lua" not in files
    assert "eng_quick_mode" not in main["recognizer"]["patterns"]
    assert "lua_translator@*xingbao/dynamic_phrase" in active
    assert not any("mobile_shift" in item for item in active)
    assert "Rime/lua/xingbao/mobile_shift.lua" not in files
    keyboard_patch = load(files["Rime/hamster.custom.yaml"].decode("utf-8"))["patch"]["keyboard/+"]
    assert keyboard_patch["lockShiftState"] == "true"
    mode_key = load(files["hamster.yaml"].decode("utf-8"))["keyboards"][0]["rows"][2]["keys"][0]
    assert mode_key["action"] == {"shortcutCommand": "#中英切换"}
    assert mode_key["swipe"][0]["action"] == "shift"
    assert mode_key["swipe"][0]["processByRIME"] == "false"
    letter_keys = [
        key for row in load(files["hamster.yaml"].decode("utf-8"))["keyboards"][0]["rows"]
        for key in row["keys"]
        if isinstance(key.get("action"), dict)
        and isinstance(key["action"].get("character", {}).get("char"), str)
        and key["action"].get("character", {}).get("char") in "abcdefghijklmnopqrstuvwxyz"
    ]
    assert len(letter_keys) == 26
    assert all("label" not in key for key in letter_keys)
    assert "callout" not in mode_key  # Mode-key long-press menu removed by request.
    bindings = main["key_binder"]["bindings"]
    assert not any(b.get("accept") in {"Tab", "F6", "Control+backslash", "Control+period", "minus", "equal", "$", "&", "%", "*", "#"} for b in bindings)
    assert {"when": "has_menu", "accept": "bracketleft", "send": "Page_Up"} in bindings
    assert {"when": "has_menu", "accept": "bracketright", "send": "Page_Down"} in bindings
    assert "xingbao_luna" in main["schema"]["dependencies"]
    processors = custom.get("engine/processors", main["engine"]["processors"])
    if universal:
        assert processors.count("lua_processor@*xingbao/phrase_usage") == 1
        assert main["phrase_usage"] == {"file": "phrase_usage.tsv"}
        recorder = files["Rime/lua/xingbao/phrase_usage.lua"].decode("utf-8")
        assert recorder.startswith(WINDOWS_RECORDER_GUARD)
        # Exactly one Windows guard: the source copy and the packaged copy must not stack.
        assert recorder.count("Lua's native path separator") == 1
        assert recorder.count("PENDING_THRESHOLD = 3") == 1
        assert recorder.endswith(recorder_body())
        assert "Rime/weasel.custom.yaml" in files
    else:
        assert "phrase_usage" not in main
        assert not any("phrase_usage" in p for p in processors)
        assert "Rime/lua/xingbao/phrase_usage.lua" not in files
    assert not any(k.startswith("punctuator/") for k in custom)
    assert files["hamster.yaml"] == files["Rime/hamster.yaml"]
    schemas = []
    dictionaries = 0
    for name, data in files.items():
        if name.endswith(".dict.yaml"):
            # Upstream headers contain tabs accepted by yaml-cpp; normalize only
            # this inspection string. Archive dictionary bytes stay unchanged.
            header = load(data.decode("utf-8-sig").split("\n...", 1)[0].expandtabs(2))
            dictionaries += 1
            for table in header.get("import_tables", []):
                assert f"Rime/{table}.dict.yaml" in files, (name, table)
            if header.get("use_preset_vocabulary") == "true":
                assert "Rime/essay.txt" in files
        elif name.endswith(".schema.yaml"):
            config = load(data.decode("utf-8-sig"))
            schemas.append(config)
            for dep in config.get("schema", {}).get("dependencies", []):
                assert f"Rime/{dep}.schema.yaml" in files, (name, dep)
            for section in config.values():
                if isinstance(section, dict) and section.get("dictionary"):
                    assert f"Rime/{section['dictionary']}.dict.yaml" in files, (name, section)
            for components in config.get("engine", {}).values():
                if isinstance(components, list):
                    for component in components:
                        match = re.match(r"lua_\w+@\*([^@]+)", component)
                        if match:
                            assert f"Rime/lua/{match[1]}.lua" in files, (name, component)
        elif name.startswith("Rime/lua/") and name.endswith(".lua"):
            code = data.decode("utf-8-sig")
            # Literal project requires; lfs is optional and supplied by the host.
            for module in re.findall(r'(?:require\s*\(|pcall\s*\(\s*require\s*,)\s*[\'"]((?:xingbao|eng)\.[^\'"]+)', code):
                assert "Rime/lua/" + module.replace(".", "/") + ".lua" in files, (name, module)
    # octagram 只读翻译器命名空间下的 grammar；顶层 grammar 是无效配置。
    assert "grammar" not in main
    grammar_language = main["phonetic_fallback"]["grammar"]["language"]
    assert grammar_language == "wanxiang-lts-zh-hans"
    assert "Rime/" + grammar_language + ".gram" in files
    assert not any(name.endswith(".gram") and grammar_language not in name for name in files)
    # lazy_simplifier reads precompiled emoji tables, not emoji.json/emoji.txt.
    for rel in ("xingbao_emoji_chars.lua", "xingbao_emoji_phrases_index.lua",
                "xingbao_mars_chars.lua", "xingbao_tofu_chars.lua"):
        assert "Rime/opencc/Data/" + rel in files
    for bucket in "0123456789abcdef":
        assert f"Rime/opencc/Data/xingbao_emoji_phrases_{bucket}.lua" in files
    for name, data in files.items():
        if name.startswith("Rime/opencc/") and name.endswith(".json") and not name.endswith("/emoji.json"):
            def check_references(node):
                if isinstance(node, dict):
                    if "file" in node:
                        assert "Rime/opencc/" + node["file"].removeprefix("./") in files, (name, node)
                    for value in node.values():
                        check_references(value)
                elif isinstance(node, list):
                    for value in node:
                        check_references(value)
            check_references(json.loads(data.decode("utf-8")))
    mode = "Windows-only guarded recorder" if universal else "phone recorder exclusion"
    print(f"PASS: {archive_count} files, {len(schemas)} schemas, {dictionaries} dictionaries; dependency closure, {mode}, archive integrity")


def build(destination, shared, universal=False):
    files = {}
    # Reuse the tested punctuation builder instead of maintaining a second mapping.
    with tempfile.TemporaryDirectory(prefix="xingbao-phone-full-") as temp:
        update = Path(temp) / "punctuation.zip"
        build_punctuation(update)
        with zipfile.ZipFile(update) as archive:
            files.update({name: archive.read(name) for name in archive.namelist()
                          if name != "INSTALL.md"})
    for pattern in ("*.dict.yaml", "*.schema.yaml", "*.gram"):
        for path in ROOT.glob(pattern):
            files["Rime/" + path.name] = path.read_bytes()
    for rel in ("default.yaml", "default.custom.yaml", "hamster.custom.yaml", "essay.txt",
                "dynamic_phrases.txt", "days.txt", "fx_rates.tsv", "xingbao.ico"):
        files["Rime/" + rel] = (ROOT / rel).read_bytes()
    files["Rime/hamster.yaml"] = files["hamster.yaml"]
    for folder in ("lua", "opencc", "cidian"):
        for path in (ROOT / folder).rglob("*"):
            if path.is_file() and path.suffix in {".lua", ".json", ".txt", ".ocd2", ".tsv"}:
                if path.name not in {"phrase_usage.lua", "mobile_punctuation.lua", "eng_quick.lua",
                                     "input_statistics.lua", "key_counter.lua",
                                     "text_transform.lua", "dict_search.lua", "phrase_decorate.lua"}:
                    files["Rime/" + path.relative_to(ROOT).as_posix()] = path.read_bytes()
    schema = files["Rime/xingbao.schema.yaml"].decode("utf-8")
    schema, removed = re.subn(r"^.*- lua_processor@\*xingbao/phrase_usage[^\r\n]*\r?\n", "", schema, flags=re.M)
    assert removed == 1
    schema, removed = re.subn(r"^phrase_usage:\r?\n(?:  [^\r\n]*\r?\n)+", "", schema, flags=re.M)
    assert removed == 1
    files["Rime/xingbao.schema.yaml"] = schema.encode("utf-8")
    custom = files["Rime/xingbao.custom.yaml"].decode("utf-8")
    custom = re.sub(r"^  # .*phrase_usage.*$", "  # Phone fallback uses no Windows three-commit recorder.", custom, flags=re.M)
    files["Rime/xingbao.custom.yaml"] = custom.encode("utf-8")
    if universal:
        # One shared schema/custom set. Each frontend reads its own UI file.
        files["Rime/xingbao.schema.yaml"] = (ROOT / "xingbao.schema.yaml").read_bytes()
        files["Rime/xingbao.custom.yaml"] = (ROOT / "xingbao.custom.yaml").read_bytes()
        files["Rime/weasel.custom.yaml"] = (ROOT / "weasel.custom.yaml").read_bytes()
        files["Rime/lua/xingbao/phrase_usage.lua"] = guarded_recorder()
        # Only these two desktop helper files: never include the full tools directory.
        for rel in ("tools/keytao6-reverse.html", "tools/open_queue.vbs"):
            files["Rime/" + rel] = (ROOT / rel).read_bytes()
    # Dedicated preset avoids relying on the frontend's shared symbols.yaml.
    schema = files["Rime/xingbao.schema.yaml"].decode("utf-8")
    schema, changed = re.subn(r"^  import_preset: symbols$", "  import_preset: xingbao_punctuation", schema, flags=re.M)
    assert changed == 1 or "  import_preset: xingbao_punctuation" in schema
    files["Rime/xingbao.schema.yaml"] = schema.encode("utf-8")
    # Preserve the source version and display name instead of restoring old names.
    instructions = "通用安装说明.md" if universal else "手机完整安装说明.md"
    files["INSTALL.md"] = (ROOT / instructions).read_bytes()
    files["AI交接说明-星宝键道当前规则.md"] = (ROOT / "AI交接说明-星宝键道当前规则.md").read_bytes()
    files["星宝键道-功能说明.md"] = (ROOT / "星宝键道-功能说明.md").read_bytes()
    files["词库维护规则.md"] = (ROOT / "词库维护规则.md").read_bytes()
    flat = {}
    for name, data in files.items():
        name = name.removeprefix("Rime/")
        assert name not in flat or flat[name] == data, name
        flat[name] = data
    files = flat
    destination.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(destination, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in sorted(files.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(destination) as archive:
        assert archive.testzip() is None
        verify({name: archive.read(name) for name in archive.namelist()}, universal=universal)
    print(f"{destination}\n{destination.stat().st_size:,} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    parser.add_argument("--shared", type=Path, default=Path("D:/Rime/weasel-0.15.0/data"))
    parser.add_argument("--universal", action="store_true", help="One Rime folder for Windows and iOS; recorder runs on Windows only")
    args = parser.parse_args()
    build(args.destination, args.shared, universal=args.universal)
