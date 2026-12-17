param([Parameter(Mandatory=$true)][string]$FixtureRoot)
# Isolated fixture only: never point this check at a live Rime directory.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
if ([IntPtr]::Size -ne 8) { throw 'Run with 64-bit PowerShell: weasel-0.17.4/rime.dll is x64.' }
$fixture = (Resolve-Path -LiteralPath $FixtureRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $fixture 'ISOLATED_TEST_ONLY'))) { throw 'Missing isolation marker.' }
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.IO;
using System.Runtime.InteropServices;
public static class PhraseFeatureCheck {
  const string Dll = @"D:\Rime\weasel-0.17.4\rime.dll";
  [StructLayout(LayoutKind.Sequential)] public struct Traits {
    public int size;
    public string shared, user, name, code, version, app;
    public IntPtr modules;
    public int minLog;
    public string log, prebuilt, staging;
  }
  [StructLayout(LayoutKind.Sequential)] public struct Commit { public int size; public IntPtr text; }
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeSetup(ref Traits t);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeInitialize(ref Traits t);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeFinalize();
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeDeployerInitialize(ref Traits t);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeDeploySchema(string path);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern UIntPtr RimeCreateSession();
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeSelectSchema(UIntPtr s, string schema);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeProcessKey(UIntPtr s, int key, int mask);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeGetCommit(UIntPtr s, ref Commit c);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeFreeCommit(ref Commit c);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeClearComposition(UIntPtr s);
  static string Utf8(IntPtr p) {
    if(p == IntPtr.Zero) return "<none>";
    int n=0; while(Marshal.ReadByte(p,n)!=0) n++;
    byte[] b=new byte[n]; Marshal.Copy(p,b,0,n); return Encoding.UTF8.GetString(b);
  }
  static string Take(UIntPtr session) {
    var c=new Commit {size=Marshal.SizeOf(typeof(Commit))-4};
    if(RimeGetCommit(session,ref c)==0) return "";
    string result=Utf8(c.text); RimeFreeCommit(ref c); return result;
  }
  static string Type(UIntPtr session, string text) {
    string output="";
    foreach(char key in text) {
      int handled=RimeProcessKey(session,key,0);
      string committed=Take(session);
      output+=handled==0 && committed=="" ? key.ToString() : committed;
    }
    return output;
  }
  static void Reset(UIntPtr session) { RimeClearComposition(session); Take(session); }
  static string Read(string path) { return File.Exists(path) ? File.ReadAllText(path, Encoding.UTF8) : ""; }
  public static void Run(string root) {
    var t=new Traits {size=Marshal.SizeOf(typeof(Traits))-4, shared=root, user=root, app="rime.phrasecheck", minLog=2, log=root};
    RimeSetup(ref t); RimeInitialize(ref t); RimeDeployerInitialize(ref t);
    try {
      string schema=Path.Combine(root,"phrase.schema.yaml");
      if(RimeDeploySchema(schema)==0) throw new Exception("Phrase fixture compile failed");
      var s=RimeCreateSession();
      if(RimeSelectSchema(s,"phrase")==0) throw new Exception("Phrase fixture select failed");
      string store=Path.Combine(root,"dynamic_phrases.txt");
      string pending=Path.Combine(root,"new_phrase_pending.tsv");
      string usage=Path.Combine(root,"phrase_usage.tsv");

      // 1) 没有动态词的编码：- 不拦截，标点输出与原方案一致（时刻-）
      Reset(s);
      string punct=Type(s,"ekke-");
      if(punct!="\u65F6\u523B-") throw new Exception("Minus on a static-only code changed punctuation: "+punct);
      Console.WriteLine("PASS: minus on a code without dynamic words stays a plain punctuation key (时刻-)");

      // 2) 上屏满 3 次静默登记（第 2 次不登记、第 3 次登记、第 4 次不重复）
      Reset(s);
      if(File.Exists(pending)) throw new Exception("Pending list created before any dynamic commits");
      Type(s,"wkaa=aa bb ");
      RimeProcessKey(s,0xff0d,0);
      if(Take(s)!="\u5403\u996D") throw new Exception("Re-adding the dynamic word failed");
      if(File.Exists(pending)) throw new Exception("Pending list created after the 1st commit");
      if(Type(s,"wkaa ")!="\u5403\u996D") throw new Exception("Dynamic word unusable after re-adding");
      if(File.Exists(pending)) throw new Exception("Pending list created after the 2nd commit");
      if(Type(s,"wkaa ")!="\u5403\u996D") throw new Exception("Dynamic word unusable on the 3rd commit");
      string first=Read(pending);
      if(!first.Contains("\u5403\u996D\twkaa\t3")) throw new Exception("3rd commit did not register the pending entry: "+first);
      if(Read(usage).Split('\n').Length<4) throw new Exception("Usage recorder wrote nothing");
      if(Type(s,"wkaa ")!="\u5403\u996D") throw new Exception("Dynamic word unusable on the 4th commit");
      if(Read(pending)!=first) throw new Exception("4th commit duplicated the pending entry");
      Console.WriteLine("PASS: 2nd commit registers nothing, 3rd registers once, 4th does not duplicate; recorder writes usage events");

      // 3) 有动态词的编码：- 进入删除态，不向应用输出任何文本
      Reset(s);
      if(Type(s,"wkaa-")!="") throw new Exception("Entering delete state committed text");
      RimeProcessKey(s,0xff1b,0);
      if(Take(s)!="") throw new Exception("Esc in delete state committed text");
      string afterEsc=Type(s," ");
      if(afterEsc!="\u5403\u996D") throw new Exception("Esc did not restore the original code and its candidates: ["+afterEsc+"]");
      // 退格取消
      Reset(s);
      if(Type(s,"wkaa-")!="") throw new Exception("Delete state leaked on backspace entry");
      RimeProcessKey(s,0xff08,0);
      if(Take(s)!="") throw new Exception("Backspace in delete state committed text");
      if(Type(s," ")!="\u5403\u996D") throw new Exception("Backspace did not restore the original code");
      // 空格与数字只移动高亮
      Reset(s);
      Type(s,"wkaa-");
      RimeProcessKey(s,0x20,0);
      if(Take(s)!="") throw new Exception("Space committed text inside delete state");
      RimeProcessKey(s,'1',0);
      if(Take(s)!="") throw new Exception("Digit committed text inside delete state");
      Console.WriteLine("PASS: minus opens delete state only for dynamic codes; Esc/backspace cancel; space and digits never commit");

      // 4) 回车只删动态词，静态库不受影响，待加清单同步剔除
      if(!Read(store).Contains("\u5403\u996D\twkaa")) throw new Exception("Delete fixture entry missing before test");
      RimeProcessKey(s,0xff0d,0);
      if(Take(s)!="") throw new Exception("Delete committed text to the application");
      if(Read(store).Contains("\u5403\u996D\twkaa")) throw new Exception("Dynamic entry was not deleted");
      if(Read(pending).Contains("\u5403\u996D\twkaa")) throw new Exception("Deleted word was left in the pending list");
      RimeProcessKey(s,0xff1b,0);
      if(Take(s)!="") throw new Exception("Leaving delete state committed text");
      if(Type(s," ")!="wkaa") throw new Exception("After deleting the last dynamic word the original code was not restored");
      // 同名词静态副本必须还在
      Reset(s);
      if(Type(s,"wkff-")!="") throw new Exception("Static duplicate entry did not open delete state");
      RimeProcessKey(s,0xff0d,0);
      if(Take(s)!="") throw new Exception("Static duplicate delete committed text");
      if(Read(store).Contains("\u5403\u996D\twkff")) throw new Exception("Dynamic duplicate was not deleted");
      RimeProcessKey(s,0xff1b,0); Reset(s);
      if(Type(s,"wkff ")!="\u5403\u996D") throw new Exception("Static dictionary lost the word after deleting the dynamic copy");
      Console.WriteLine("PASS: Return deletes only the dynamic entry, clears its pending row; static dictionary keeps its own copy");

      // 5) 等号加词回归：逐字选取已在上面覆盖，这里补取消与两条校验
      Reset(s);
      Type(s,"abcd=aa bb ");
      RimeProcessKey(s,0xff0d,0);
      if(Take(s)!="") throw new Exception("Single-character code protection let the word through");
      if(Read(store).Contains("\u5403\u996D\tabcd")) throw new Exception("Single-character code protection still saved the word");
      RimeProcessKey(s,0xff1b,0); Reset(s);
      Type(s,"xyzw=aa bb cc dd ee ");
      RimeProcessKey(s,0xff0d,0);
      if(Take(s)!="") throw new Exception("Five-character code length check let the word through");
      if(Read(store).Contains("\u5403\u996D\u7684\u4E00\u662F")) throw new Exception("Five-character length check still saved the word");
      RimeProcessKey(s,0xff1b,0); Reset(s);
      Type(s,"rrrr=aa bb ");
      RimeProcessKey(s,0xff1b,0); Reset(s);
      if(Read(store).Contains("rrrr")) throw new Exception("Esc cancel still saved the word");
      Reset(s);
      Type(s,"ssss=aa");
      RimeProcessKey(s,0xff08,0); RimeProcessKey(s,0xff08,0); RimeProcessKey(s,0xff08,0);
      Reset(s);
      if(Read(store).Contains("ssss")) throw new Exception("Backspace cancel still saved the word");
      if(Read(store).Contains("\u5403\u996D\twkaa")) throw new Exception("Cancel paths resurrected a deleted word");
      Console.WriteLine("PASS: equals entry regression: single-character protection, five-character code length, Esc and backspace cancel");
    } finally { RimeFinalize(); }
  }
}
'@
[PhraseFeatureCheck]::Run($fixture)
