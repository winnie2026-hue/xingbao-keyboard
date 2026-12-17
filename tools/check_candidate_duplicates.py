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

FILTER = 'lua_filter@*xingbao/unique_candidates'
SELF_CHECK = r'''
  local a = {start=0, _end=2, text="same"}
  local b = {start=0, _end=2, text="other"}
  local short = {start=0, _end=1, text="same"}
  local tail = {start=1, _end=2, text="same"}
  local empty1, empty2 = {start=0, _end=2, text=""}, {start=0, _end=2, text=""}
  local source = {a, b, {start=0, _end=2, text="same"}, short, tail, empty1, empty2}
  local output, original_yield = {}, yield
  yield = function(c) output[#output+1] = c end
  local ok, err = pcall(require("xingbao.unique_candidates"), {iter=function()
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
      foreach(string schema in new[]{"english","xingbao.cx","xingbao_luna","pinyin_simp","liangfen","xingbao"}) {
        if(RimeDeploySchema(System.IO.Path.Combine(root,schema+".schema.yaml"))==0) throw new Exception("Isolated compile failed: "+schema);
      }
      var s=RimeCreateSession();
      if(RimeSelectSchema(s,"xingbao")==0) throw new Exception("Select failed");
      foreach(string opt in new[]{"ascii_mode","jffh","emoji_cn","mars","tofu"}) RimeSetOption(s,opt,0);
      foreach(int traditional in new[]{0,1}) {
        RimeSetOption(s,"jffh",traditional);
        foreach(string code in new[]{"zmer","xzzu","ekke","jqhz","b","r","w","wl","nk","el","ek","bw","ebde","xeeu","wzml","hhh","fnxk"}) {
          RimeClearComposition(s); TypeAscii(s,code);
          System.IO.File.WriteAllLines(System.IO.Path.Combine(root,mode+"-"+traditional+"-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
        }
        if(mode=="fixed" && traditional==0) {
          foreach(string code in new[]{"bkjc","feek","qeek","xffm","xffx","wzgl","jzgl","thlf","jjf","jjq","jjbg","emljk"}) {
            RimeClearComposition(s); TypeAscii(s,code);
            System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"common-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
          }
          RimeSetOption(s,"emoji_cn",1);
          RimeClearComposition(s); TypeAscii(s,"xhxb");
          System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"emoji-pink-heart.tsv"),Rows(s,root),Encoding.UTF8);
          foreach(string code in new[]{"sc","sd","gb","js","cn","jp","zw"}) {
            RimeClearComposition(s); TypeAscii(s,code);
            System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"emoji-flag-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
          }
          foreach(string code in new[]{"fygl","mwgl","rkbn","fgxq","ggj","tlsd"}) {
            RimeClearComposition(s); TypeAscii(s,code);
            System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"emoji-country-name-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
          }
          foreach(string code in new[]{"jmdzi","gav","zg"}) {
            RimeClearComposition(s); TypeAscii(s,code);
            System.IO.File.WriteAllLines(System.IO.Path.Combine(root,"emoji-no-text-"+code+".tsv"),Rows(s,root),Encoding.UTF8);
          }
          RimeSetOption(s,"emoji_cn",0);
        }
      }
      RimeSetOption(s,"jffh",0);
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
    root = Path(tempfile.mkdtemp(prefix='xingbao-duplicates-'))
    (root / 'ISOLATED_TEST_ONLY').touch()
    with zipfile.ZipFile(archive) as z:
        z.extractall(root)
    schema_path = root / 'xingbao.schema.yaml'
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
    for mode in ('baseline', 'fixed'):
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
    for flag in (0, 1):
        fnxk = rows(root / f'fixed-{flag}-fnxk.tsv')
        assert all(r[3] != '分系' for r in fnxk), (flag, fnxk[:8])
        full_span = [r for r in fnxk if r[1:3] == ['0', '4']]
        assert full_span and full_span[0][3] == '分析', (flag, full_span[:8])
    for code, text in {
        'bkjc': '比较', 'feek': '这是', 'qeek': '这是',
        'xffm': '安装', 'xffx': '安装',
        'wzgl': '超过', 'jzgl': '超过',
        'thlf': '天花乱坠', 'jjf': '佼佼者', 'jjq': '佼佼者',
        'jjbg': '居家办公',
    }.items():
        result = rows(root / f'common-{code}.tsv')
        exact = [r for r in result if r[1:3] == ['0', str(len(code))]]
        assert exact and exact[0][3] == text, (code, exact[:8])
    emoji = rows(root / 'common-emljk.tsv')
    exact = [r for r in emoji if r[1:3] == ['0', '5']]
    assert exact and exact[0][3].strip() == 'Emoji', exact[:8]
    pink_heart = rows(root / 'emoji-pink-heart.tsv')
    assert any(r[1:3] == ['0', '4'] and r[3] == '🩷' for r in pink_heart), pink_heart[:12]
    for code, country, flag in (
        ('sc', 'AC', '🇦🇨'), ('sd', 'AD', '🇦🇩'), ('gb', 'GB', '🇬🇧'),
        ('js', 'US', '🇺🇸'), ('cn', 'CN', '🇨🇳'), ('jp', 'JP', '🇯🇵'),
        ('zw', 'ZW', '🇿🇼'),
    ):
        result = rows(root / f'emoji-flag-{code}.tsv')
        exact = [r for r in result if r[1:3] == ['0', str(len(code))]]
        assert any(r[3].strip() == country for r in exact), (code, exact[:12])
        assert any(r[3] == flag for r in exact), (code, exact[:12])
    for code, name, combined, bare_code, bare_flag in (
        ('fygl', '中国', 'CN🇨🇳', 'CN', '🇨🇳'),
        ('mwgl', '美国', 'US🇺🇸', 'US', '🇺🇸'),
        ('rkbn', '日本', 'JP🇯🇵', 'JP', '🇯🇵'),
        ('fgxq', '中国香港特别行政区', 'HK🇭🇰', 'HK', '🇭🇰'),
        ('ggj', '刚果（金）', 'CD🇨🇩', 'CD', '🇨🇩'),
        ('tlsd', '特里斯坦-达库尼亚群岛', 'TA🇹🇦', 'TA', '🇹🇦'),
    ):
        result = rows(root / f'emoji-country-name-{code}.tsv')
        exact = [r for r in result if r[1:3] == ['0', str(len(code))]]
        texts = [r[3] for r in exact]
        assert name in texts and combined in texts, (code, exact[:12])
        assert bare_code not in texts and bare_flag not in texts, (code, exact[:12])
        assert texts.count(combined) == 1, (code, exact[:12])
    forbidden_text = ('开天门', '工资', '五笔:')
    for code, forbidden in zip(('jmdzi', 'gav', 'zg'), forbidden_text):
        result = rows(root / f'emoji-no-text-{code}.tsv')
        assert all(forbidden not in r[3] for r in result), (code, result[:12])
    assert (root / 'dynamic_phrases.txt').read_bytes() == dynamic
    print('PASS: candidate lists equal their original stable deduplication; simplified/traditional duplicates removed')
    print('PASS: fnxk blocks the erroneous phrase and keeps 分析 as the first full-span candidate')
    print('PASS: common-word ordinary, fly-key and uang-pair codes compile to their intended phrases')
    print('PASS: emljk produces Emoji through the ordinary static dictionary')
    print('PASS: xhxb with Emoji enabled includes the pink heart U+1FA77')
    print('PASS: AC/AD/GB/US/CN/JP/ZW ordinary candidates append their flag Emoji')
    print('PASS: country-name inputs keep the name and append one combined code+flag candidate')
    print('PASS: jmdzi/gav/zg no longer append Chinese prose from the Emoji data')
    print('PASS: static candidate order is unchanged; manual word file is unchanged')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('archive', type=Path)
    check(parser.parse_args().archive)
