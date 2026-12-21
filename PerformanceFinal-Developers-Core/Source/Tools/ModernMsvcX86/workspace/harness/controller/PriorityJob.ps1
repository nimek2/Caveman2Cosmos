# Process-local Windows job limits: no machine-wide scheduler settings change.
if(-not ('C2CBenchmarkPriorityJob' -as [type])){
 Add-Type -TypeDefinition @'
using System;
using System.Diagnostics;
using System.ComponentModel;
using System.Runtime.InteropServices;
public static class C2CBenchmarkPriorityJob {
 [StructLayout(LayoutKind.Sequential)] struct Limits {
  public long ProcessTime, JobTime; public uint Flags;
  public UIntPtr MinWorkingSet, MaxWorkingSet; public uint ActiveProcesses;
  public UIntPtr Affinity; public uint Priority, Scheduling;
 }
 [DllImport("kernel32.dll", CharSet=CharSet.Unicode, SetLastError=true)] static extern IntPtr CreateJobObject(IntPtr attributes,string name);
 [DllImport("kernel32.dll", SetLastError=true)] static extern bool SetInformationJobObject(IntPtr job,int kind,ref Limits limits,uint size);
 [DllImport("kernel32.dll", SetLastError=true)] static extern bool AssignProcessToJobObject(IntPtr job,IntPtr process);
 [DllImport("kernel32.dll", SetLastError=true)] public static extern bool CloseHandle(IntPtr handle);
 public static IntPtr Hold(int pid) {
  IntPtr job=CreateJobObject(IntPtr.Zero,null);
  if(job==IntPtr.Zero)throw new Win32Exception(Marshal.GetLastWin32Error());
  try {
   Limits limits=new Limits();limits.Flags=0x30;limits.Priority=0x4000;limits.Affinity=new UIntPtr(0x554);
   if(!SetInformationJobObject(job,2,ref limits,(uint)Marshal.SizeOf(typeof(Limits))))throw new Win32Exception(Marshal.GetLastWin32Error());
   using(Process process=Process.GetProcessById(pid)){
    if(!AssignProcessToJobObject(job,process.Handle))throw new Win32Exception(Marshal.GetLastWin32Error());
   }
   return job;
  } catch {CloseHandle(job);throw;}
 }
}
'@
}
