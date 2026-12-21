using System;
using System.ComponentModel;
using System.Diagnostics;
using System.Globalization;
using System.IO;
using System.Runtime.InteropServices;
using System.Text;

internal static class WriteBenchmarkMinidump
{
    [StructLayout(LayoutKind.Sequential)]
    private struct UserStream { public uint Type, Size; public IntPtr Buffer; }

    [StructLayout(LayoutKind.Sequential)]
    private struct UserStreams { public uint Count; public IntPtr Streams; }

    [DllImport("dbghelp.dll", SetLastError = true)]
    [return: MarshalAs(UnmanagedType.Bool)]
    private static extern bool MiniDumpWriteDump(IntPtr process, uint pid, IntPtr file,
        uint flags, IntPtr exception, ref UserStreams streams, IntPtr callback);

    private static void Write(IntPtr process, uint pid, string output, string metadata)
    {
        byte[] comment = Encoding.Unicode.GetBytes(metadata + "\0");
        IntPtr buffer = Marshal.AllocHGlobal(comment.Length);
        IntPtr stream = IntPtr.Zero;
        try
        {
            Marshal.Copy(comment, 0, buffer, comment.Length);
            stream = Marshal.AllocHGlobal(Marshal.SizeOf(typeof(UserStream)));
            const uint commentStreamW = 11;
            Marshal.StructureToPtr(new UserStream { Type = commentStreamW, Size = (uint)comment.Length, Buffer = buffer }, stream, false);
            UserStreams streams = new UserStreams { Count = 1, Streams = stream };
            using (FileStream file = new FileStream(output, FileMode.CreateNew, FileAccess.Write))
            {
                const uint withThreadInfo = 0x1000, withUnloadedModules = 0x20;
                if (!MiniDumpWriteDump(process, pid, file.SafeFileHandle.DangerousGetHandle(),
                    withThreadInfo | withUnloadedModules, IntPtr.Zero, ref streams, IntPtr.Zero))
                    throw new Win32Exception(Marshal.GetLastWin32Error());
            }
        }
        finally
        {
            Marshal.FreeHGlobal(stream);
            Marshal.FreeHGlobal(buffer);
        }
    }

    private static int Main(string[] args)
    {
        try
        {
            int pid = int.Parse(args[0], CultureInfo.InvariantCulture);
            long startTicks = long.Parse(args[1], CultureInfo.InvariantCulture);
            string reportPath = args[2];
            string dump = Path.Combine(Path.GetDirectoryName(reportPath), "turn-timeout.dmp");
            using (Process target = Process.GetProcessById(pid))
            {
                IntPtr handle = target.Handle;
                if (target.StartTime.ToUniversalTime().Ticks != startTicks)
                    throw new InvalidOperationException("Target PID was reused.");
                Write(handle, (uint)pid, dump + ".partial", File.ReadAllText(reportPath));
                File.Move(dump + ".partial", dump);
            }
            return 0;
        }
        catch (Exception error)
        {
            Console.Error.WriteLine(error);
            return 1;
        }
    }
}
