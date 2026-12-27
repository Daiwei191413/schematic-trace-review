// Optional Capture 16.6 x86 host for Chinese sheet names. Process-local setting only.
using System;
using System.Runtime.InteropServices;
using System.Text;
class ChinesePages {
 const string Library=@"__TCL84__";
 [DllImport(Library,CallingConvention=CallingConvention.Cdecl)] static extern void Tcl_FindExecutable(string f);
 [DllImport(Library,CallingConvention=CallingConvention.Cdecl)] static extern IntPtr Tcl_CreateInterp();
 [DllImport(Library,CallingConvention=CallingConvention.Cdecl)] static extern int Tcl_Init(IntPtr p);
 [DllImport(Library,CallingConvention=CallingConvention.Cdecl)] static extern int Tcl_Eval(IntPtr p,byte[] s);
 [DllImport(Library,CallingConvention=CallingConvention.Cdecl)] static extern IntPtr Tcl_GetStringResult(IntPtr p);
 [DllImport("kernel32.dll")] static extern bool SetThreadLocale(uint id);
 public static int Main(string[] a){
  if(a.Length!=1)return 2;
  Tcl_FindExecutable(a[0]);
  IntPtr p=Tcl_CreateInterp();
  if(Tcl_Init(p)!=0 || !SetThreadLocale(2052))return 3;
  string s="source launch.tcl\nflush stdout";
  int r=Tcl_Eval(p,Encoding.UTF8.GetBytes(s+"\0"));
  if(r!=0)Console.Error.WriteLine(Marshal.PtrToStringAnsi(Tcl_GetStringResult(p)));
  return r;
 }
}
