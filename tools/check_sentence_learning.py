"""Exercise actual double-pinyin correction and persistence in an isolated Rime copy.

Usage: python tools/check_sentence_learning.py <universal-package.zip>
Reuses the installed 32-bit native binding from check_mobile_native.ps1.
Never opens live user databases, deploys the live scheme, or restarts Weasel.
"""
from pathlib import Path
import argparse
import copy
import subprocess
import tempfile
import zipfile
import yaml

PROBE = r'''return function(key, env)
  if key.keycode ~= 0xffc5 then return 2 end
  local ctx = env.engine.context
  local seg = ctx.composition:back()
  local f = assert(io.open(rime_api.get_user_data_dir() .. "/candidates.tsv", "w"))
  if seg and seg.menu then
    for i = 0, 199 do
      local c = seg.menu:get_candidate_at(i)
      if not c then break end
      f:write(c.type, "\t", c.start, "\t", c._end, "\t", c.text, "\n")
    end
  end
  f:close()
  return 1
end
'''

DRIVER = r'''
  static string[] Candidates(UIntPtr s, string root) {
    RimeProcessKey(s,0xffc5,0);
    return System.IO.File.ReadAllLines(System.IO.Path.Combine(root,"candidates.tsv"),Encoding.UTF8);
  }
  static string SingleOrder(UIntPtr s, string root, string code) {
    RimeClearComposition(s); TypeAscii(s,code);
    var result=new System.Collections.Generic.List<string>();
    foreach(string line in Candidates(s,root)) {
      string[] fields=line.Split('\t');
      if(fields.Length==4 && fields[3].Length==1) result.Add(fields[3]);
    }
    RimeClearComposition(s);
    return String.Join("|",result.ToArray());
  }
  static string Choose(UIntPtr s,string root,string text) {
    string[] rows=Candidates(s,root);
    for(int i=0;i<rows.Length;i++) {
      string[] fields=rows[i].Split('\t');
      if(fields.Length==4 && fields[3]==text) {
        if(RimeSelectCandidate(s,(UIntPtr)i)==0) throw new Exception("Selection failed: "+text);
        return TakeCommit(s);
      }
    }
    throw new Exception("Missing correction candidate "+text+": "+String.Join(" / ",rows));
  }
  static void AssertShortFallbackBlocked(UIntPtr s,string root,string code,string blocked,string required) {
    RimeClearComposition(s); TypeAscii(s,code);
    string[] rows=Candidates(s,root);
    bool found=false;
    foreach(string line in rows) {
      string[] fields=line.Split('\t');
      if(fields.Length!=4) continue;
      if(fields[3]==blocked) throw new Exception("Short phonetic fallback leaked: "+code+" => "+blocked);
      if(fields[3]==required) found=true;
    }
    if(!found) throw new Exception("Missing static completion: "+code+" => "+required+": "+String.Join(" / ",rows));
  }
  public static void LearningRun(string root, string mode) {
    var t=new Traits {size=Marshal.SizeOf(typeof(Traits))-4, shared=root, user=root, app="rime.learningcheck", minLog=2, log=root};
    RimeSetup(ref t); RimeInitialize(ref t); RimeDeployerInitialize(ref t);
    try {
      if(mode=="train") {
        foreach(string schema in new[]{"english","xingbao.cx","xingbao_luna","pinyin_simp","liangfen","xingbao","learning_singles"}) {
          if(RimeDeploySchema(System.IO.Path.Combine(root,schema+".schema.yaml"))==0) throw new Exception("Isolated compile failed: "+schema);
        }
      }
      var s=RimeCreateSession();
      if(RimeSelectSchema(s,"xingbao")==0) throw new Exception("Actual schema select failed");
      foreach(string opt in new[]{"ascii_mode","jffh","emoji_cn","mars","tofu"}) RimeSetOption(s,opt,0);
      AssertShortFallbackBlocked(s,root,"xhxk","\u7231\u7CFB","\u7231\u60DC");
      AssertShortFallbackBlocked(s,root,"helk","\u548C\u91CC","\u5408\u7406");
      Console.WriteLine("PASS: one-to-four-character input uses static candidates only");
      string code="nkelenmejqekenmebw";
      string wanted="\u4F60\u8BF4\u4EC0\u4E48\u5C31\u662F\u4EC0\u4E48\u5457";
      string[] singles=new[]{"b","r","w","wl","nk","el","ek","bw"};
      if(mode=="train") {
        foreach(string input in singles) System.IO.File.WriteAllText(System.IO.Path.Combine(root,"order-"+input+".txt"),SingleOrder(s,root,input),Encoding.UTF8);
        TypeAscii(s,code);
        System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"before.tsv"),Candidates(s,root),Encoding.UTF8);
        string committed="";
        for(int i=0;i<wanted.Length;i++) {
          string piece=Choose(s,root,wanted.Substring(i,1));
          if(i+1<wanted.Length && piece!="") throw new Exception("Partial correction committed too early: "+piece);
          committed+=piece;
        }
        if(committed!=wanted) throw new Exception("Corrected sentence commit mismatch: "+committed);
        RimeClearComposition(s); TypeAscii(s,code);
        string[] immediate=Candidates(s,root)[0].Split('\t');
        if(immediate[0]!="user_phrase" || immediate[3]!=wanted) throw new Exception("One correction did not produce the learned first candidate");
        Console.WriteLine("PASS: actual scheme corrects the sentence by selecting characters, then commits the entire corrected text");
        // Adversarial data: another phonetic client learns a standalone single
        // into the same test database. Production single protection stays active.
        var poison=RimeCreateSession();
        if(RimeSelectSchema(poison,"learning_singles")==0) throw new Exception("Single stress schema select failed");
        for(int i=0;i<12;i++) { TypeAscii(poison,"bw"); Choose(poison,root,"\u5457"); }
      }
      RimeClearComposition(s); TypeAscii(s,code);
      string[] learned=Candidates(s,root);
      System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"learned-"+mode+".tsv"),learned,Encoding.UTF8);
      bool found=false;
      foreach(string line in learned) { string[] fields=line.Split('\t'); if(fields.Length==4 && fields[0]=="user_phrase" && fields[3]==wanted) found=true; }
      if(!found) throw new Exception("Corrected full sentence is not a learned phonetic candidate: "+String.Join(" / ",learned).Substring(0,Math.Min(700,String.Join(" / ",learned).Length)));
      if(learned[0].Split('\t')[3]!=wanted) throw new Exception("Corrected full sentence is not first");
      Console.WriteLine("PASS: learned full sentence is available ("+mode+")");
      foreach(string input in singles) {
        string before=System.IO.File.ReadAllText(System.IO.Path.Combine(root,"order-"+input+".txt"),Encoding.UTF8);
        string after=SingleOrder(s,root,input);
        if(before!=after) throw new Exception("Single-character order changed for "+input+": "+before+" => "+after);
      }
      Console.WriteLine("PASS: eight single-character candidate orders survive correction and adversarial single learning ("+mode+")");
      foreach(string shortCode in new[]{"nken","nkenjqenb"}) {
        RimeClearComposition(s); TypeAscii(s,shortCode);
        foreach(string line in Candidates(s,root)) if(line.EndsWith("\t"+wanted)) throw new Exception("Long learned phrase leaked through abbreviated input");
      }
      Console.WriteLine("PASS: learned long phrase does not appear with short or abbreviated input");
    } finally { RimeFinalize(); }
  }
}
'@
[NativePunctuationCheck]::LearningRun($fixture, $Mode)
'''


def check(archive):
    fixture = Path(tempfile.mkdtemp(prefix="xingbao-sentence-learning-"))
    (fixture / "ISOLATED_TEST_ONLY").touch()
    with zipfile.ZipFile(archive) as z:
        z.extractall(fixture)
    schema_path = fixture / "xingbao.schema.yaml"
    schema = yaml.safe_load(schema_path.read_text(encoding="utf-8"))
    patch = yaml.safe_load((fixture / "xingbao.custom.yaml").read_text(encoding="utf-8"))["patch"]
    assert "table_translator@phrase_learning" not in schema["engine"]["translators"]
    assert "phrase_learning" not in schema
    assert schema["phonetic_fallback"]["enable_user_dict"] is True
    assert schema["phonetic_fallback"]["user_dict"] == "xingbao_fallback"
    assert patch["phonetic_fallback/enable_user_dict"] is True
    original_dynamic = (fixture / "dynamic_phrases.txt").read_bytes()
    schema["engine"]["processors"].insert(0, "lua_processor@*learning_probe")
    schema_path.write_text(yaml.safe_dump(schema, allow_unicode=True), encoding="utf-8")
    (fixture / "lua/learning_probe.lua").write_text(PROBE, encoding="utf-8")
    stress = copy.deepcopy(schema)
    stress["schema"] = {"schema_id": "learning_singles", "name": "isolated stress", "version": "1"}
    stress["engine"]["translators"] = ["script_translator@phonetic_fallback"]
    stress["engine"]["filters"] = []
    stress["phonetic_fallback"]["disable_user_dict_for_patterns"] = []
    (fixture / "learning_singles.schema.yaml").write_text(yaml.safe_dump(stress, allow_unicode=True), encoding="utf-8")
    binding = Path(__file__).with_name("check_mobile_native.ps1").read_text(encoding="utf-8")
    prefix = binding.split("  public static void Run(string root) {", 1)[0]
    prefix = prefix.replace("param([Parameter(Mandatory=$true)][string]$FixtureRoot)",
                            "param([Parameter(Mandatory=$true)][string]$FixtureRoot,[string]$Mode)")
    driver = fixture / "learning-check.ps1"
    driver.write_text(prefix + DRIVER, encoding="utf-8")
    print(f"Isolated fixture: {fixture}", flush=True)
    for mode in ("train", "restart"):
        result = subprocess.run([
            r"C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe",
            "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(driver),
            "-FixtureRoot", str(fixture), "-Mode", mode,
        ], capture_output=True)
        print(result.stdout.decode("utf-8", errors="replace"))
        if result.returncode:
            print(result.stderr.decode("utf-8", errors="replace"))
            raise SystemExit(result.returncode)
    assert (fixture / "dynamic_phrases.txt").read_bytes() == original_dynamic
    print("PASS: native learning persists across a fresh process without writing the manual dynamic word file")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    check(parser.parse_args().archive)
