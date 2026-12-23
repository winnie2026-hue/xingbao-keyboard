param([Parameter(Mandatory=$true)][string]$FixtureRoot, [Parameter(Mandatory=$true)][string]$Cases)
# 隔离夹具：绝不对线上 Rime 目录部署。用真实 librime 逐条验收本次改码。
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
if ([IntPtr]::Size -ne 8) { throw 'Run with 64-bit PowerShell: weasel-0.17.4/rime.dll is x64.' }
$fixture = (Resolve-Path -LiteralPath $FixtureRoot).Path
if (-not (Test-Path -LiteralPath (Join-Path $fixture 'ISOLATED_TEST_ONLY'))) { throw 'Missing isolation marker.' }
Add-Type -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Text;
using System.IO;
using System.Runtime.InteropServices;
public static class ShapeRimeCheck {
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
    if(p == IntPtr.Zero) return "";
    int n=0; while(Marshal.ReadByte(p,n)!=0) n++;
    byte[] b=new byte[n]; Marshal.Copy(p,b,0,n); return Encoding.UTF8.GetString(b);
  }
  static string Take(UIntPtr session) {
    var c=new Commit {size=Marshal.SizeOf(typeof(Commit))-4};
    if(RimeGetCommit(session,ref c)==0) return "";
    string r=Utf8(c.text); RimeFreeCommit(ref c); return r;
  }
  static void TypeKeys(UIntPtr s, string text) { foreach(char k in text) RimeProcessKey(s,k,0); }
  static string CommitOf(UIntPtr s, string code, char pick) {
    RimeClearComposition(s); Take(s);
    TypeKeys(s, code);
    RimeProcessKey(s, pick, 0);
    return Take(s);
  }
  public static void Run(string root, string casesPath) {
    var t=new Traits {size=Marshal.SizeOf(typeof(Traits))-4, shared=root, user=root, app="rime.shapecheck", minLog=2, log=root};
    RimeSetup(ref t); RimeInitialize(ref t); RimeDeployerInitialize(ref t);
    List<string> fails = new List<string>();
    int newOk=0, newMiss=0, oldOk=0, oldLeak=0, firstOk=0, firstBad=0;
    try {
      string schema=Path.Combine(root,"shapecheck.schema.yaml");
      if(RimeDeploySchema(schema)==0) throw new Exception("shapecheck schema compile failed");
      var s=RimeCreateSession();
      if(RimeSelectSchema(s,"shapecheck")==0) throw new Exception("shapecheck schema select failed");
      foreach(string line in File.ReadAllLines(casesPath, Encoding.UTF8)) {
        if(line.Length==0 || line[0]=='#') continue;
        string[] f=line.Split('\t');
        string word=f[0], fresh=f[1], old=f[2];
        bool inNew=false, inOld=false;
        for(char d='1'; d<='9'; d++) {
          if(CommitOf(s, fresh, d)==word) inNew=true;
          if(CommitOf(s, old, d)==word) inOld=true;
        }
        if(inNew) newOk++; else { newMiss++; if(fails.Count<20) fails.Add("新码无候选: "+word+" "+fresh); }
        if(!inOld) oldOk++; else { oldLeak++; if(fails.Count<20) fails.Add("旧码仍出词: "+word+" "+old); }
      }
      // 原高频首选未被破坏：整码 + 空格 应上屏原首位词
      string firstPath=Path.Combine(root,"first.tsv");      if(File.Exists(firstPath)) {
        foreach(string line in File.ReadAllLines(firstPath, Encoding.UTF8)) {
          if(line.Length==0 || line[0]=='#') continue;
          string[] f=line.Split('\t');
          string code=f[0], expect=f[1];
          RimeClearComposition(s); Take(s);
          TypeKeys(s, code);
          RimeProcessKey(s, 0x20, 0);
          string got=Take(s);
          if(got==expect) firstOk++;
          else { firstBad++; if(fails.Count<40) fails.Add("首选被破坏: "+code+" 期望["+expect+"] 实得["+got+"]"); }
        }
      }
    } finally { RimeFinalize(); }
    foreach(string f in fails) Console.WriteLine("FAIL "+f);
    Console.WriteLine("新码出词 "+newOk+"；新码缺候选 "+newMiss+"；旧码已移除 "+oldOk+"；旧码仍出词 "+oldLeak+"；首选保持 "+firstOk+"；首选被破坏 "+firstBad);
    if(newMiss>0 || oldLeak>0 || firstBad>0) Environment.Exit(1);
  }
}
'@
$casesPath = (Resolve-Path -LiteralPath $Cases).Path
[ShapeRimeCheck]::Run($fixture, $casesPath)
