param([Parameter(Mandatory=$true)][string]$FixtureRoot)
# Isolated fixture only: never point this check at a live Rime directory.
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
if ([IntPtr]::Size -ne 4) { throw 'Run with SysWOW64 Windows PowerShell (32 bit).' }
$fixture = (Resolve-Path -LiteralPath $FixtureRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $fixture 'ISOLATED_TEST_ONLY'))) { throw 'Missing isolation marker.' }
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Runtime.InteropServices;
public static class NativePunctuationCheck {
  const string Dll = @"D:\Rime\weasel-0.15.0\rime.dll";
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
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeDeployConfigFile(string name, string version);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern UIntPtr RimeCreateSession();
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeSelectSchema(UIntPtr s, string schema);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeSetOption(UIntPtr s, string key, int value);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeProcessKey(UIntPtr s, int key, int mask);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeGetCommit(UIntPtr s, ref Commit c);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeFreeCommit(ref Commit c);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern void RimeClearComposition(UIntPtr s);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeConfigOpen(string id, out IntPtr config);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern IntPtr RimeConfigGetCString(ref IntPtr c, string key);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeConfigGetBool(ref IntPtr c, string key, out int value);
  [DllImport(Dll, CallingConvention=CallingConvention.Cdecl)] static extern int RimeConfigClose(ref IntPtr c);
  static string Utf8(IntPtr p) {
    if(p == IntPtr.Zero) return "<none>";
    int n=0; while(Marshal.ReadByte(p,n)!=0) n++;
    byte[] b=new byte[n]; Marshal.Copy(p,b,0,n); return Encoding.UTF8.GetString(b);
  }
  static string TakeCommit(UIntPtr session) {
    var c=new Commit {size=Marshal.SizeOf(typeof(Commit))-4};
    if(RimeGetCommit(session,ref c)==0) return "";
    string result=Utf8(c.text); RimeFreeCommit(ref c); return result;
  }
  static string TypeAscii(UIntPtr session, string text) {
    string output="";
    foreach(char key in text) {
      int handled=RimeProcessKey(session,key,0);
      string committed=TakeCommit(session);
      output+=handled==0 && committed=="" ? key.ToString() : committed;
    }
    return output;
  }
  public static void Run(string root) {
    var t=new Traits {size=Marshal.SizeOf(typeof(Traits))-4, shared=root, user=root, app="rime.nativecheck", minLog=2, log=root};
    RimeSetup(ref t); RimeInitialize(ref t); RimeDeployerInitialize(ref t);
    try {
      if(System.IO.File.Exists(System.IO.Path.Combine(root,"probe_stale.schema.yaml"))) {
        if(RimeDeployConfigFile("probe_stale.schema.yaml", "schema/version")==0) throw new Exception("Stale fixture compile failed");
        var stale=RimeCreateSession();
        if(RimeSelectSchema(stale,"probe_stale")==0) throw new Exception("Stale fixture select failed");
        foreach(int staleKey in new[]{0x60,0x2f}) {
          RimeClearComposition(stale);
          if(RimeProcessKey(stale,staleKey,0)==0) throw new Exception("Stale fixture did not handle key");
          var pending=new Commit {size=Marshal.SizeOf(typeof(Commit))-4};
          if(RimeGetCommit(stale,ref pending)!=0) { RimeFreeCommit(ref pending); throw new Exception("Stale list unexpectedly auto-committed"); }
        }
        Console.WriteLine("PASS: old same-name preset reproduces pending A/J punctuation; dedicated preset is tested with both conflicting lists present");
      }
      if(System.IO.File.Exists(System.IO.Path.Combine(root,"xmjd6.schema.yaml"))) {
        if(RimeDeployConfigFile("xmjd6.schema.yaml", "schema/version")==0) throw new Exception("Actual schema config compile failed");
        IntPtr actual; if(RimeConfigOpen("xmjd6.schema",out actual)==0) throw new Exception("Actual schema config open failed");
        if(Utf8(RimeConfigGetCString(ref actual,"schema/version"))!="2026.12.10.3") throw new Exception("New schema version missing");
        if(Utf8(RimeConfigGetCString(ref actual,"schema/name"))!="\uD83C\uDF1F\uD83D\uDC08\u00B7\u7CBE\u7B801") throw new Exception("Visible schema marker missing");
        if(Utf8(RimeConfigGetCString(ref actual,"punctuator/import_preset"))!="xmjd6_punctuation") throw new Exception("Dedicated preset missing");
        foreach(string[] item in new[]{new[]{"`","\u00B7"},new[]{";","\uFF1B"}}) {
          if(Utf8(RimeConfigGetCString(ref actual,"punctuator/half_shape/"+item[0]+"/commit"))!=item[1]) throw new Exception("Actual schema mapping failed: "+item[0]);
        }
        RimeConfigClose(ref actual);
        if(RimeDeployConfigFile("hamster.yaml", "config_version")==0) throw new Exception("Actual keyboard config compile failed");
        if(RimeConfigOpen("hamster",out actual)==0) throw new Exception("Actual keyboard config open failed");
        int flag;
        if(RimeConfigGetBool(ref actual,"keyboard/swipeLabelUpAndDownLayout",out flag)==0 || flag!=1) throw new Exception("Vertical labels patch missing");
        if(RimeConfigGetBool(ref actual,"keyboard/upSwipeOnLeft",out flag)==0 || flag!=0) throw new Exception("Horizontal labels still enabled");
        if(Utf8(RimeConfigGetCString(ref actual,"keyboards/@0/rows/@1/keys/@3/swipe/@0/action/symbol/char"))!="\u00F7") throw new Exception("D division gesture missing");
        RimeConfigClose(ref actual);
        Console.WriteLine("PASS: real packaged schema punctuation and keyboard/custom merge, vertical labels and D division");
      }
      if(RimeDeployConfigFile("probe.schema.yaml", "schema/version")==0) throw new Exception("Fixture compile failed");
      IntPtr c; if(RimeConfigOpen("probe.schema",out c)==0) throw new Exception("Config open failed");
      if(Utf8(RimeConfigGetCString(ref c,"punctuator/half_shape/;/commit"))!="\uFF1B") throw new Exception("Compiled semicolon mapping is missing or incorrect");
      RimeConfigClose(ref c);
      var s=RimeCreateSession(); if(RimeSelectSchema(s,"probe")==0) throw new Exception("Select fixture failed");
      string keys="!@#$%^&*()`~+-/=[]<>{}\\;:_?,.|";
      string[] outputs={"\uFF01","@","#","\uFFE5","%","\u2026\u2026","&","*","\uFF08","\uFF09","\u00B7","\uFF5E","+","-","\u3001","=","\u3010","\u3011","\u300A","\u300B","\u300C","\u300D","\u3001","\uFF1B","\uFF1A","\u2014\u2014","\uFF1F","\uFF0C","\u3002","\uFF5C"};
      int checks=0;
      foreach(int shape in new[]{0,1}) foreach(int mode in new[]{0,1}) {
        RimeSetOption(s,"full_shape",shape);
        RimeSetOption(s,"ascii_mode",mode);
        for(int i=0;i<keys.Length;i++) {
          char key=keys[i];
          RimeClearComposition(s);
          int handled=RimeProcessKey(s,key,0);
          var commit=new Commit {size=Marshal.SizeOf(typeof(Commit))-4};
          int exists=RimeGetCommit(s,ref commit);
          string text=exists!=0?Utf8(commit.text):"";
          if(exists!=0)RimeFreeCommit(ref commit);
          // In English, an unhandled ASCII key is inserted by the frontend.
          string expected=mode==0?outputs[i]:key.ToString();
          if(shape==1 && expected.Length==1 && expected[0]>=0x21 && expected[0]<=0x7e) expected=((char)(expected[0]+0xfee0)).ToString();
          if(mode==1 && handled==0 && text=="") text=key.ToString();
          if(text!=expected) throw new Exception("Wrong punctuation: mode="+mode+" shape="+shape+" key="+key+" expected="+expected+" actual="+text);
          checks++;
        }
      }
      Console.WriteLine("PASS: "+checks+" native engine punctuation checks (Chinese/English x half/full shape); compiled preset and immediate commits verified");
      if(System.IO.File.Exists(System.IO.Path.Combine(root,"shift_probe.schema.yaml"))) {
        if(RimeDeployConfigFile("shift_probe.schema.yaml", "schema/version")==0) throw new Exception("Shift fixture compile failed");
        var shift=RimeCreateSession();
        if(RimeSelectSchema(shift,"shift_probe")==0) throw new Exception("Shift fixture select failed");
        RimeSetOption(shift,"ascii_mode",1);
        if(TypeAscii(shift,"hello")!="hello") throw new Exception("Normal English changed");
        if(RimeProcessKey(shift,0xffc9,5)!=1) throw new Exception("Phone shift trigger not consumed");
        if(TypeAscii(shift,"hello")!="HELLO") throw new Exception("Continuous uppercase failed");
        if(TypeAscii(shift," world")!=" WORLD") throw new Exception("Uppercase did not persist across words");
        RimeProcessKey(shift,0xffc9,5);
        if(TypeAscii(shift,"hello")!="hello") throw new Exception("Return to lowercase failed");
        RimeProcessKey(shift,0xffc9,5);
        string title=TypeAscii(shift,"h");
        RimeProcessKey(shift,0xffc9,5);
        title+=TypeAscii(shift,"ello");
        if(title!="Hello") throw new Exception("Manual Hello failed");
        RimeProcessKey(shift,0xffc9,5); RimeProcessKey(shift,0xffc9,5);
        if(TypeAscii(shift,"hello")!="hello") throw new Exception("Shift cancellation failed");
        RimeProcessKey(shift,0xffc9,5);
        RimeSetOption(shift,"ascii_mode",0); RimeSetOption(shift,"ascii_mode",1);
        if(TypeAscii(shift,"hello")!="hello") throw new Exception("Shift leaked across mode change");
        RimeSetOption(shift,"ascii_mode",0);
        if(RimeProcessKey(shift,0xffc9,5)!=1) throw new Exception("Chinese trigger was not consumed");
        if(TypeAscii(shift,"h")!="h") throw new Exception("Chinese input was uppercased");
        RimeClearComposition(shift);
        RimeSetOption(shift,"ascii_mode",1);
        if(TypeAscii(shift,"hello")!="hello") throw new Exception("Chinese trigger armed uppercase");
        RimeProcessKey(shift,0xffc9,5);
        if(TypeAscii(shift,"1/hello")!="1/HELLO") throw new Exception("Digits/punctuation changed");
        RimeProcessKey(shift,0xffc9,0x40000005);
        if(TypeAscii(shift,"hi")!="HI") throw new Exception("Key release changed uppercase");
        RimeProcessKey(shift,0xff08,0); TakeCommit(shift);
        if(TypeAscii(shift,"hi")!="HI") throw new Exception("Backspace changed uppercase");
        RimeProcessKey(shift,0xff0d,0); TakeCommit(shift);
        if(TypeAscii(shift,"hi")!="HI") throw new Exception("Return changed uppercase");
        RimeProcessKey(shift,0xffc9,5);
        if(TypeAscii(shift,"hi")!="hi") throw new Exception("Final lowercase toggle failed");
        Console.WriteLine("PASS: native Lua phone-host simulation: continuous HELLO WORLD, toggle back to lowercase, manual Hello, Chinese ignored, mode reset, punctuation/digits unchanged, release/backspace/return preserve uppercase; Windows no-op");
      }
      if(System.IO.File.Exists(System.IO.Path.Combine(root,"paging.schema.yaml"))) {
        if(RimeDeployConfigFile("paging.schema.yaml", "schema/version")==0) throw new Exception("Paging fixture compile failed");
        var paging=RimeCreateSession();
        if(RimeSelectSchema(paging,"paging")==0) throw new Exception("Paging fixture select failed");
        foreach(int[] sequence in new[]{new[]{0x5d},new[]{0x5d,0x5d},new[]{0x5d,0x5b}}) {
          RimeClearComposition(paging); TakeCommit(paging);
          RimeProcessKey(paging,'x',0);
          foreach(int key in sequence) RimeProcessKey(paging,key,0);
          if(TakeCommit(paging)!="") throw new Exception("Bracket committed text instead of paging");
          RimeProcessKey(paging,0x20,0);
          string expected=sequence.Length==1?"C6":sequence[1]==0x5d?"C11":"C1";
          string got=TakeCommit(paging);
          if(got!=expected) throw new Exception("Wrong page selection: expected="+expected+" actual="+got);
        }
        foreach(int key in new[]{0x2d,0x3d}) {
          RimeClearComposition(paging); RimeProcessKey(paging,'x',0); RimeProcessKey(paging,key,0);
          if(TakeCommit(paging)!="C1"+(char)key) throw new Exception("Minus/equal still pages or fails to insert punctuation");
        }
        RimeClearComposition(paging); RimeProcessKey(paging,'x',0); RimeProcessKey(paging,0xff09,0);
        if(TakeCommit(paging)!="") throw new Exception("Tab unexpectedly commits candidate");
        RimeProcessKey(paging,0x20,0);
        if(TakeCommit(paging)!="C1") throw new Exception("Tab changed selected candidate");
        Console.WriteLine("PASS: real key bindings page 1/2/3 with brackets; minus/equal insert text; Tab does not select second candidate");
      }
    } finally { RimeFinalize(); }
  }
}
'@
[NativePunctuationCheck]::Run($fixture)
