"""Isolated native check for the two 2026-12-17 phrase features.

Builds a throwaway fixture from the live source tree, deploys it with the real
32-bit librime, and drives keys through it. Never deploys, opens, or writes the
live user's Rime directory.
"""
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import yaml

root = Path(__file__).resolve().parent.parent


def build(fixture: Path):
    (fixture / "ISOLATED_TEST_ONLY").touch()
    shutil.copytree(root / "lua", fixture / "lua")
    shutil.copy2(root / "xingbao_punctuation.yaml", fixture / "xingbao_punctuation.yaml")
    actual = yaml.safe_load((root / "xingbao.schema.yaml").read_text(encoding="utf-8"))
    (fixture / "dynamic_phrases.txt").write_text(
        "# xingbao dynamic phrases\n吃饭\twkaa\n吃饭\twkff\n", encoding="utf-8")
    (fixture / "phrase_fixture.dict.yaml").write_text(
        "---\nname: phrase_fixture\nversion: '1'\nsort: original\n...\n"
        "人\tr\n时刻\tekke\n吃饭\twkff\n单\tabcd\n", encoding="utf-8")
    (fixture / "lua/phrase_seed.lua").write_text('''return function(input, seg)
  local words = {aa = "吃", bb = "饭", r = "人", ekke = "时刻", cc = "的", dd = "一", ee = "是"}
  if words[input] then yield(Candidate("table", seg.start, seg._end, words[input], "")) end
end
''', encoding="utf-8")
    schema = {
        "schema": {"schema_id": "phrase", "name": "phrase", "version": "1"},
        "switches": [{"name": "ascii_mode", "reset": 0}, {"name": "full_shape", "reset": 0}],
        "engine": {
            "processors": [
                "lua_processor@*xingbao/manual_phrase",
                "lua_processor@*xingbao/phrase_usage",
                "ascii_composer", "recognizer", "key_binder", "speller",
                "punctuator", "selector", "navigator", "express_editor",
            ],
            "segmentors": ["ascii_segmentor", "matcher", "abc_segmentor", "punct_segmentor", "fallback_segmentor"],
            "translators": [
                "lua_translator@*xingbao/manual_phrase",
                "lua_translator@*xingbao/dynamic_phrase",
                "lua_translator@*phrase_seed",
                "punct_translator",
                "table_translator",
            ],
            "filters": ["lua_filter@*xingbao/manual_phrase"],
        },
        "menu": {"page_size": 5},
        "speller": {"alphabet": "zyxwvutsrqponmlkjihgfedcba'", "initials": "abcdefghijklmnopqrstuvwxyz", "delimiter": " '"},
        "key_binder": actual["key_binder"],
        "recognizer": actual["recognizer"],
        "translator": {"dictionary": "phrase_fixture", "enable_completion": False,
                       "enable_sentence": False, "enable_user_dict": False},
        "punctuator": {"import_preset": "xingbao_punctuation"},
        "dynamic_phrase": {"store_file": "dynamic_phrases.txt"},
        "phrase_usage": {"file": "phrase_usage.tsv"},
    }
    (fixture / "phrase.schema.yaml").write_text(
        yaml.safe_dump(schema, allow_unicode=True, sort_keys=False), encoding="utf-8")


def main():
    fixture = Path(tempfile.mkdtemp(prefix="xingbao-phrase-probe-"))
    build(fixture)
    print(f"Isolated fixture: {fixture}", flush=True)
    shell = shutil.which("pwsh") or r"C:\Program Files\PowerShell\7\pwsh.exe"
    result = subprocess.run([
        shell, "-NoProfile", "-ExecutionPolicy", "Bypass", "-File",
        str(Path(__file__).with_suffix(".ps1")), "-FixtureRoot", str(fixture),
    ], capture_output=True)
    print(result.stdout.decode("utf-8", errors="replace"))
    if result.returncode:
        print(result.stderr.decode("utf-8", errors="replace"))
        print("fixture kept for inspection:", fixture)
        raise SystemExit(result.returncode)
    shutil.rmtree(fixture, ignore_errors=True)


if __name__ == "__main__":
    main()
