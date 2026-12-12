"""Compare duplicate filtering in an isolated copy of the complete real scheme.

Usage: python tools/check_candidate_duplicates.py <universal-package.zip>
Never deploys the live scheme or opens live learning databases.
"""
from pathlib import Path
import argparse
import subprocess
import tempfile
import zipfile
import yaml

from check_sentence_learning import PROBE

FILTER = 'lua_filter@*xmjd6/unique_candidates'
SELF_CHECK = r'''
  local a = {start=0, _end=2, text="same"}
  local b = {start=0, _end=2, text="other"}
  local short = {start=0, _end=1, text="same"}
  local tail = {start=1, _end=2, text="same"}
  local empty1, empty2 = {start=0, _end=2, text=""}, {start=0, _end=2, text=""}
  local source = {a, b, {start=0, _end=2, text="same"}, short, tail, empty1, empty2}
  local output, original_yield = {}, yield
  yield = function(c) output[#output+1] = c end
  local ok, err = pcall(require("xmjd6.unique_candidates"), {iter=function()
    local i=0
    return function() i=i+1; return source[i] end
  end})
  yield = original_yield
  assert(ok, err)
  local expected = {a, b, short, tail, empty1, empty2}
  assert(#output == #expected, "Duplicate filter lost distinct ranges or empty previews")
  for i, c in ipairs(expected) do assert(output[i] == c, "Candidate identity or order changed") end
'''
DRIVER = r'''
  static string[] Rows(UIntPtr s, string root) {
    RimeProcessKey(s,0xffc5,0);
    return System.IO.File.ReadAllLines(System.IO.Path.Combine(root,"candidates.tsv"),Encoding.UTF8);
  }
  public static void DuplicateRun(string root, string mode) {
    var t=new Traits {size=Marshal.SizeOf(typeof(Traits))-4, shared=root, user=root, app="rime.duplicatecheck", minLog=2, log=root};
    RimeSetup(ref t); RimeInitialize(ref t); RimeDeployerInitialize(ref t);
    try {
      foreach(string schema in new[]{"english","xmjd6.cx","xmjd6_luna","pinyin_simp","liangfen","xmjd6"}) {
        if(RimeDeploySchema(System.IO.Path.Combine(root,schema+".schema.yaml"))==0) throw new Exception("Isolated compile failed: "+schema);
      }
      var s=RimeCreateSession();
      if(RimeSelectSchema(s,"xmjd6")==0) throw new Exception("Select failed");
      foreach(string opt in new[]{"ascii_mode","jffh","emoji_cn","mars","tofu"}) RimeSetOption(s,opt,0);
      foreach(int traditional in new[]{0,1}) {
        RimeSetOption(s,"jffh",traditional);
        foreach(string code in new[]{"zmer","xzzu","ekke","jqhz","b","r","w","wl","nk","el","ek","bw","ebde","xeeu","wzml","hhh"}) {
          RimeClearComposition(s); TypeAscii(s,code);
          System.IO.File.WriteAllLines(System.IO.Path.Combine(root,mode+"-"+traditional+"-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
        }
      }
      RimeSetOption(s,"jffh",0);
      if(mode=="train") {
        RimeClearComposition(s); TypeAscii(s,"jqhz");
        string[] rows=Rows(s,root);
        int target=-1;
        for(int i=1;i<rows.Length;i++) {
          string[] f=rows[i].Split('\t');
          if(f.Length==4 && f[0]=="table" && f[1]=="0" && f[2]=="4" && f[3].Length>1) {target=i; break;}
        }
        if(target<0) throw new Exception("No alternate static phrase to train");
        string wanted=rows[target].Split('\t')[3];
        System.IO.File.WriteAllText(System.IO.Path.Combine(root,"trained-word.txt"),wanted,Encoding.UTF8);
        for(int n=0;n<8;n++) {
          RimeClearComposition(s); TypeAscii(s,"jqhz");
          rows=Rows(s,root); target=-1;
          for(int i=0;i<rows.Length;i++) if(rows[i].Split('\t')[3]==wanted) {target=i;break;}
          if(target<0 || RimeSelectCandidate(s,(UIntPtr)target)==0) throw new Exception("Phrase selection failed");
          if(TakeCommit(s)!=wanted) throw new Exception("Wrong phrase commit");
        }
      }
      if(mode=="train" || mode=="restart") {
        RimeClearComposition(s); TypeAscii(s,"jqhz");
        string wanted=System.IO.File.ReadAllText(System.IO.Path.Combine(root,"trained-word.txt"),Encoding.UTF8);
        string[] rows=Rows(s,root);
        string[] first=rows[0].Split('\t');
        if(first[0]!="user_table" || first[3]!=wanted) throw new Exception("Phrase learning lost: "+String.Join(" / ",rows));
        int count=0; foreach(string row in rows) if(row.Split('\t')[3]==wanted) count++;
        if(count!=1) throw new Exception("Learned phrase duplicated");
        System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"learned-"+mode+".tsv"),rows,Encoding.UTF8);
        Console.WriteLine("PASS: learned phrase is unique and first ("+mode+")");
      }
    } finally { RimeFinalize(); }
  }
}
'@
[NativePunctuationCheck]::DuplicateRun($fixture, $Mode)
'''


def rows(path):
    return [line.split('\t') for line in path.read_text(encoding='utf-8-sig').splitlines()]


def unique(items):
    seen = set()
    result = []
    for row in items:
        key = tuple(row[1:])
        if not row[3] or key not in seen:
            seen.add(key)
            result.append(row)
    return result


def check(archive):
    root = Path(tempfile.mkdtemp(prefix='xmjd6-duplicates-'))
    (root / 'ISOLATED_TEST_ONLY').touch()
    with zipfile.ZipFile(archive) as z:
        z.extractall(root)
    schema_path = root / 'xmjd6.schema.yaml'
    schema = yaml.safe_load(schema_path.read_text(encoding='utf-8'))
    assert schema['engine']['filters'][-2] == FILTER
    schema['engine']['processors'].insert(0, 'lua_processor@*duplicate_probe')
    probe = PROBE.replace('199', '1999').replace('  local ctx =', SELF_CHECK + '\n  local ctx =', 1)
    (root / 'lua/duplicate_probe.lua').write_text(probe, encoding='utf-8')
    binding = Path(__file__).with_name('check_mobile_native.ps1').read_text(encoding='utf-8')
    prefix = binding.split('  public static void Run(string root) {', 1)[0]
    prefix = prefix.replace('param([Parameter(Mandatory=$true)][string]$FixtureRoot)',
                            'param([Parameter(Mandatory=$true)][string]$FixtureRoot,[string]$Mode)')
    script = root / 'duplicates-check.ps1'
    script.write_text(prefix + DRIVER, encoding='utf-8-sig')
    dynamic = (root / 'dynamic_phrases.txt').read_bytes()
    print(f'Isolated fixture: {root}', flush=True)
    for mode in ('baseline', 'fixed', 'train', 'restart'):
        if mode == 'baseline':
            schema['engine']['filters'].remove(FILTER)
        elif mode == 'fixed':
            schema['engine']['filters'].insert(-1, FILTER)
        schema['schema']['version'] = 'isolated-duplicates-' + mode
        schema_path.write_text(yaml.safe_dump(schema, allow_unicode=True), encoding='utf-8')
        result = subprocess.run([
            r'C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe',
            '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', str(script),
            '-FixtureRoot', str(root), '-Mode', mode,
        ], capture_output=True)
        print(result.stdout.decode('utf-8', errors='replace'), flush=True)
        if result.returncode:
            print(result.stderr.decode('utf-8', errors='replace'))
            raise SystemExit(result.returncode)
    for baseline in root.glob('baseline-*.tsv'):
        suffix = baseline.name.removeprefix('baseline-')
        expected = unique(rows(baseline))
        actual = rows(root / ('fixed-' + suffix))
        # Native uniquifier may lazily wrap an equivalent table as "uniquified".
        # Compare the visible text and consumed input span, not that wrapper type.
        assert [r[1:] for r in actual] == [r[1:] for r in expected], (suffix, expected[:8], actual[:8])
        # Learning must not change single-character ordering after deduplication.
        before = [r[3] for r in expected if len(r[3]) == 1]
        for mode in ('train', 'restart'):
            after = [r[3] for r in rows(root / (mode + '-' + suffix)) if len(r[3]) == 1]
            assert after == before, (mode, suffix, before, after)
    for flag in (0, 1):
        for code in ('zmer', 'xzzu'):
            before = rows(root / f'baseline-{flag}-{code}.tsv')
            after = rows(root / f'fixed-{flag}-{code}.tsv')
            key = before[0][1:]
            assert sum(r[1:] == key for r in before) == 2, (flag, code, before[:4])
            assert sum(r[1:] == key for r in after) == 1, (flag, code, after[:4])
    assert (root / 'dynamic_phrases.txt').read_bytes() == dynamic
    print('PASS: 32 candidate lists equal their original stable deduplication; simplified/traditional duplicates removed')
    print('PASS: single-character order survives phrase learning and process restart; manual word file unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    check(parser.parse_args().archive)
