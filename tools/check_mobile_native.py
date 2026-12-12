"""Check the phone ZIP with the installed 32-bit librime in an isolated fixture.

Never compiles, deploys, opens, or writes the live user's Rime directory.
Requires Windows, the existing PyYAML, and D:/Rime/weasel-0.15.0/rime.dll.
"""
from pathlib import Path
import argparse
import subprocess
import tempfile
import zipfile
import yaml


def check(archive, universal=False, full_dictionary=False):
    fixture = Path(tempfile.mkdtemp(prefix="xmjd6-native-probe-"))
    (fixture / "ISOLATED_TEST_ONLY").touch()
    schema = {
        "schema": {"schema_id": "probe", "name": "probe", "version": "1"},
        "switches": [{"name": "ascii_mode", "reset": 0}, {"name": "full_shape", "reset": 0}],
        "ascii_composer": {"switch_key": {"Shift_L": "noop"}},
        "engine": {
            "processors": ["ascii_composer", "punctuator", "selector", "express_editor"],
            "segmentors": ["ascii_segmentor", "punct_segmentor", "fallback_segmentor"],
            "translators": ["punct_translator"],
        },
        "punctuator": {"import_preset": "symbols"},
    }
    with zipfile.ZipFile(archive) as z:
        # Full packages are flat for direct Hamster ZIP import; legacy increments
        # retain their historical Rime/ prefix.
        prefix = "" if "xmjd6.custom.yaml" in z.namelist() else "Rime/"
        patch = yaml.safe_load(z.read(prefix + "xmjd6.custom.yaml"))
        (fixture / "symbols.yaml").write_bytes(z.read(prefix + "symbols.yaml"))
        preset = "symbols"
        if prefix + "xmjd6_punctuation.yaml" in z.namelist():
            preset = "xmjd6_punctuation"
            (fixture / (preset + ".yaml")).write_bytes(z.read(prefix + preset + ".yaml"))
            # Adversarial regression: a frontend/shared preset still has choices.
            old = yaml.safe_load(z.read(prefix + "symbols.yaml"))
            old["punctuator"]["half_shape"]["`"] = ["`", "``", "```"]
            old["punctuator"]["half_shape"]["/"] = ["/", "÷"]
            (fixture / "symbols.yaml").write_text(yaml.safe_dump(old, allow_unicode=True), encoding="utf-8")
            stale = {**schema, "schema": {"schema_id": "probe_stale", "name": "stale", "version": "1"}}
            (fixture / "probe_stale.schema.yaml").write_text(yaml.safe_dump(stale), encoding="utf-8")
        schema["punctuator"] = {"import_preset": preset}
        if not prefix:
            if full_dictionary:
                # Only this isolated fixture receives compiled dictionary output.
                for name in z.namelist():
                    if name.endswith(".dict.yaml"):
                        (fixture / name).write_bytes(z.read(name))
                dictionary_probe = {
                    "schema": {"schema_id": "dictionary_probe", "name": "dictionary probe", "version": "1"},
                    "engine": {
                        "processors": ["speller", "selector", "express_editor"],
                        "segmentors": ["abc_segmentor", "fallback_segmentor"],
                        "translators": ["table_translator"],
                    },
                    "speller": {"alphabet": "abcdefghijklmnopqrstuvwxyz"},
                    "translator": {"dictionary": "xmjd6.extended", "enable_user_dict": False},
                }
                (fixture / "dictionary_probe.schema.yaml").write_text(
                    yaml.safe_dump(dictionary_probe), encoding="utf-8")
            # Compile the real main-schema and keyboard patch as well as the probe.
            for name in ("xmjd6.schema.yaml", "xmjd6.custom.yaml", "hamster.yaml",
                         "hamster.custom.yaml", "default.yaml", "default.custom.yaml"):
                (fixture / name).write_bytes(z.read(name))
            actual = yaml.safe_load(z.read("xmjd6.schema.yaml"))
            paging = {
                "schema": {"schema_id": "paging", "name": "paging", "version": "1"},
                "switches": [{"name": "ascii_mode", "reset": 0}],
                "engine": {
                    "processors": ["ascii_composer", "key_binder", "speller", "punctuator", "selector", "navigator", "express_editor"],
                    "segmentors": ["ascii_segmentor", "abc_segmentor", "punct_segmentor", "fallback_segmentor"],
                    "translators": ["punct_translator", "lua_translator@*paging_candidates"],
                },
                "menu": {"page_size": 5},
                "speller": {"alphabet": "x"},
                "key_binder": actual["key_binder"],
                "punctuator": {"import_preset": preset},
            }
            (fixture / "lua").mkdir(exist_ok=True)
            (fixture / "lua/paging_candidates.lua").write_text('''return function(input, seg)
  if input ~= "x" then return end
  for i = 1, 12 do yield(Candidate("test", seg.start, seg._end, "C" .. i, "")) end
end
''', encoding="utf-8")
            (fixture / "paging.schema.yaml").write_text(yaml.safe_dump(paging, allow_unicode=True), encoding="utf-8")
            # Keep real processors/recognizer/speller, but omit large dictionaries
            # and Windows recording. Exercise the real repeat and tool modules.
            for name in z.namelist():
                if name.startswith("lua/") and name.endswith(".lua"):
                    target = fixture / name
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(z.read(name))
            (fixture / "anniversaries.txt").write_bytes(z.read("anniversaries.txt"))
            (fixture / "lua/retained_tools_check.lua").write_bytes(Path(__file__).with_name("check_retained_tools.lua").read_bytes())
            (fixture / "lua/feature_seed.lua").write_text('''return function(input, seg)
  local words = {x = "\u4f60\u597d", y = "\u7b2c\u4e8c\u6761", r = "\u4eba", wkff = "\u8bef", aa = "\u5403", bb = "\u996d"}
  if words[input] then yield(Candidate("table", seg.start, seg._end, words[input], "")) end
  if input == "aabb" then yield(Candidate("table", seg.start, seg.start + 2, "\u5403", "")) end
end
''', encoding="utf-8")
            features = {
                "schema": {"schema_id": "features", "name": "features", "version": "1"},
                "switches": schema["switches"],
                "engine": {
                    "processors": ["lua_processor@*xmjd6/manual_phrase", "lua_processor@*retained_tools_check", "lua_processor@*xmjd6/help_panel",
                                   "ascii_composer", "recognizer", "key_binder", "speller",
                                   "punctuator", "selector", "navigator", "express_editor"],
                    "segmentors": actual["engine"]["segmentors"],
                    "translators": [
                        "lua_translator@*xmjd6/manual_phrase",
                        "lua_translator@*feature_seed", "lua_translator@*xmjd6/dynamic_phrase",
                        "lua_translator@*xmjd6/repeat_history", "lua_translator@*xmjd6/xmjd6_tools",
                        "lua_translator@*xmjd6/app_launcher",
                        "lua_translator@*xmjd6/number_tools", "lua_translator@*xmjd6/xmjd6_jisuanqi",
                        "lua_translator@*xmjd6/xmjd6_shijian", "lua_translator@*xmjd6/text_utils@shuzi",
                        "lua_translator@*xmjd6/text_utils@zimu",
                        "punct_translator",
                    ],
                    "filters": ["lua_filter@*xmjd6/manual_phrase"],
                },
                "recognizer": actual["recognizer"], "speller": actual["speller"],
                "menu": {"page_size": 5},
                "key_binder": actual["key_binder"], "repeat_history": actual["repeat_history"],
                "punctuator": {"import_preset": preset},
                "pinyin_simp": actual["pinyin_simp"], "quanpinerfen": actual["quanpinerfen"],
                "translator": {"dictionary": "manual_fixture", "enable_user_dict": False, "enable_completion": True},
            }
            (fixture / "manual_fixture.dict.yaml").write_text(
                "---\nname: manual_fixture\nversion: '1'\nsort: original\n...\n人\\tr\n单\\tabcd\n时刻\\tekke\n".replace("\\t", "\t"), encoding="utf-8")
            (fixture / "features.schema.yaml").write_text(yaml.safe_dump(features, allow_unicode=True), encoding="utf-8")
        if universal:
            lua_dir = fixture / "lua"
            (lua_dir / "xmjd6").mkdir(parents=True, exist_ok=True)
            (lua_dir / "xmjd6/phrase_usage.lua").write_bytes(z.read(prefix + "lua/xmjd6/phrase_usage.lua"))
            (lua_dir / "universal_recorder_check.lua").write_bytes(Path(__file__).with_name("check_universal_recorder.lua").read_bytes())
            schema["engine"]["processors"].insert(0, "lua_processor@*universal_recorder_check")
        if prefix + "lua/xmjd6/mobile_shift.lua" in z.namelist():
            lua_dir = fixture / "lua"
            (lua_dir / "xmjd6").mkdir(parents=True, exist_ok=True)
            (lua_dir / "xmjd6/mobile_shift.lua").write_bytes(z.read(prefix + "lua/xmjd6/mobile_shift.lua"))
            (lua_dir / "mobile_shift_check.lua").write_bytes(Path(__file__).with_name("check_mobile_shift.lua").read_bytes())
            shift_probe = {
                **schema,
                "schema": {"schema_id": "shift_probe", "name": "shift probe", "version": "1"},
                "engine": {**schema["engine"], "processors": ["lua_processor@*mobile_shift_check", "ascii_composer", "punctuator", "express_editor"]},
            }
            (fixture / "shift_probe.schema.yaml").write_text(yaml.safe_dump(shift_probe), encoding="utf-8")
    # Exercise the actual phone preset and patch using native punctuation only.
    # Dictionaries and custom Lua are unrelated to this config-merging regression.
    patch["patch"]["engine/processors"] = schema["engine"]["processors"]
    for name, content in [("probe.schema.yaml", schema), ("probe.custom.yaml", patch)]:
        (fixture / name).write_text(yaml.safe_dump(content, allow_unicode=True), encoding="utf-8")
    print(f"Isolated fixture: {fixture}", flush=True)
    result = subprocess.run([
        r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
        "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
        str(Path(__file__).with_suffix(".ps1")), "-FixtureRoot", str(fixture),
    ], capture_output=True)
    print(result.stdout.decode("utf-8", errors="replace"))
    if result.returncode == 0 and (fixture / "retained-tools-pass.txt").exists():
        print((fixture / "retained-tools-pass.txt").read_text(encoding="utf-8"))
    if result.returncode:
        print(result.stderr.decode("utf-8", errors="replace"))
    else:
        assert "error merging branch" not in result.stderr.decode("utf-8", errors="replace")
        assert "incompatible node type" not in result.stderr.decode("utf-8", errors="replace")
        if (fixture / "build/xmjd6.schema.yaml").exists():
            compiled = yaml.safe_load((fixture / "build/xmjd6.schema.yaml").read_text(encoding="utf-8"))
            source = yaml.safe_load((fixture / (preset + ".yaml")).read_text(encoding="utf-8"))
            # Slash is a config-path separator; inspect the compiled map directly.
            for shape in ("half_shape", "full_shape"):
                assert compiled["punctuator"][shape] == source["punctuator"][shape]
            print("PASS: complete punctuation maps survive the real schema/custom compile unchanged")
            keyboard = yaml.safe_load((fixture / "build/hamster.yaml").read_text(encoding="utf-8"))
            assert keyboard["keyboard"]["lockShiftState"] is False
        if universal:
            print((fixture / "universal-recorder-pass.txt").read_text(encoding="utf-8"))
    raise SystemExit(result.returncode)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--universal", action="store_true", help="Also check platform-gated recorder in isolated native Lua")
    parser.add_argument("--full-dictionary", action="store_true", help="Compile the full active static dictionary in the isolated fixture")
    args = parser.parse_args()
    check(args.archive, universal=args.universal, full_dictionary=args.full_dictionary)
