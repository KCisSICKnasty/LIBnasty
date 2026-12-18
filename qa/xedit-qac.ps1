param(
  [Parameter(Mandatory=$true)][string]$Plugin,
  [Parameter(Mandatory=$true)][string]$PluginsFile,
  [string]$DataPath = $(if ($env:LIBNASTY_XEDIT_DATA_DIR) { $env:LIBNASTY_XEDIT_DATA_DIR } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) '_xedit_data\Data' }),
  [string]$XEdit = $(if ($env:LIBNASTY_XEDIT_EXE) { Split-Path -Parent $env:LIBNASTY_XEDIT_EXE } else { '.' }),
  [int]$TimeoutSec = 1800,
  [string]$LogPath
)
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class XQac {
  delegate bool EnumProc(IntPtr h, IntPtr l);
  [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr l);
  [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")] static extern bool IsWindowVisible(IntPtr h);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetClassName(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll", CharSet=CharSet.Unicode)] static extern int GetWindowText(IntPtr h, StringBuilder s, int n);
  [DllImport("user32.dll")] static extern bool PostMessage(IntPtr h, uint m, IntPtr w, IntPtr l);
  public static List<string> Dialogs(uint pid) {
    var r = new List<string>();
    EnumWindows((h, l) => {
      uint p; GetWindowThreadProcessId(h, out p);
      if (p == pid && IsWindowVisible(h)) {
        var c = new StringBuilder(256); GetClassName(h, c, 256);
        var t = new StringBuilder(512); GetWindowText(h, t, 512);
        string cls = c.ToString();
        if (cls == "TMessageForm" || cls == "#32770" || cls == "TfrmModuleSelect" || cls == "TfrmFileSelect")
          r.Add(h.ToInt64() + "|" + cls + "|" + t.ToString());
      }
      return true;
    }, IntPtr.Zero);
    return r;
  }
  public static void Enter(long h) {
    PostMessage(new IntPtr(h), 0x0100, new IntPtr(0x0D), IntPtr.Zero);
    PostMessage(new IntPtr(h), 0x0101, new IntPtr(0x0D), IntPtr.Zero);
  }
}
'@
if (-not $LogPath) { $LogPath = Join-Path $XEdit ("QAC_" + [IO.Path]::GetFileNameWithoutExtension($Plugin) + ".txt") }
Remove-Item -LiteralPath $LogPath -ErrorAction SilentlyContinue
$a = @('-FO4', '-qac', '-autoexit', '-autoload', '-IKnowWhatImDoing', "-D:`"$DataPath\\`"", "-P:`"$PluginsFile`"", "-R:`"$LogPath`"", "`"$Plugin`"")
$p = Start-Process (Join-Path $XEdit 'xFOEdit.exe') -ArgumentList $a -PassThru -WindowStyle Hidden
$seen = @{}
$t = 0
while (-not $p.HasExited -and $t -lt $TimeoutSec) {
  Start-Sleep -Seconds 2
  $t += 2
  foreach ($d in [XQac]::Dialogs([uint32]$p.Id)) {
    $f = $d.Split('|', 3)
    if (-not $seen.ContainsKey($f[0])) {
      $seen[$f[0]] = $t
      "DIALOG $($f[1]): $($f[2])"
      [XQac]::Enter([long]$f[0])
    }
  }
}
if (-not $p.HasExited) { Stop-Process -Id $p.Id -Force; "TIMEOUT after $t s, xEdit stopped" } else { "EXITED after $t s" }
if (Test-Path -LiteralPath $LogPath) { Get-Content -LiteralPath $LogPath | Select-String -Pattern 'Removing|Undeleting|Cleaning|Done|Error|Exception|Saving|navmesh|Itm|ITM|UDR|Deleted' | Select-Object -Last 60 | ForEach-Object { $_.Line } }
