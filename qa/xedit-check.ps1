param(
  [Parameter(Mandatory=$true)][string]$PluginsFile,
  [string]$Script = 'KC Check Plugins.pas',
  [string]$LogName = 'KC_Check_Plugins.txt',
  [string]$DataPath = $(if ($env:LIBNASTY_XEDIT_DATA_DIR) { $env:LIBNASTY_XEDIT_DATA_DIR } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) '_xedit_data\Data' }),
  [string]$XEdit = $(if ($env:LIBNASTY_XEDIT_EXE) { Split-Path -Parent $env:LIBNASTY_XEDIT_EXE } else { '.' }),
  [int]$TimeoutSec = 1200,
  [string[]]$Targets,
  [switch]$AllFiles,
  [string]$CompletionFile,
  [string]$ReceiptPath,
  [string]$NativeLogPath,
  [switch]$PseudoESL
)
$kcPrefix = '^(servo|fcomic|armada|necessity|paladin|gloss|order|relic|despair|forge|regalia|codex|eagle|ambitious|critters|2 the teeth|vile|ccccc|the train|doomsdayer|friends|fyi|witch|we people|depo|visor|signal)'
$tf = Join-Path $XEdit 'KC_Check_Targets.txt'
Remove-Item $tf -ErrorAction SilentlyContinue
if (-not $AllFiles) {
  if (-not $Targets) { $Targets = Get-Content $PluginsFile | ForEach-Object { $_.TrimStart('*').Trim() } | Where-Object { $_ -match $kcPrefix } }
  if ($Targets) { Set-Content $tf $Targets }
}
Add-Type -TypeDefinition @'
using System;
using System.Text;
using System.Collections.Generic;
using System.Runtime.InteropServices;
public static class XWin {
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
$log = Join-Path $XEdit $LogName
Remove-Item $log -ErrorAction SilentlyContinue
$slog = if ($NativeLogPath) { $NativeLogPath } else { Join-Path $XEdit 'FO4Edit_log.txt' }
$slogs = @($slog)
if (-not $NativeLogPath) { $slogs += Join-Path $XEdit 'FO4Script_log.txt' }
$slens = @{}
foreach ($sl in $slogs) { $slens[$sl] = if (Test-Path $sl) { (Get-Item $sl).Length } else { 0 } }
$a = @('-FO4', "-D:`"$DataPath\\`"", "-P:`"$PluginsFile`"", "-script:`"$Script`"", '-autoload', '-nobuildrefs', '-IKnowWhatImDoing')
if ($NativeLogPath) { $a += "-R:`"$NativeLogPath`"" }
if ($PseudoESL) { $a += '-PseudoESL' }
$completion = if ($CompletionFile) { $CompletionFile } else { $log }
if ($CompletionFile -and (Test-Path -LiteralPath $CompletionFile)) { throw 'Completion file already exists' }
$exe = Join-Path $XEdit 'FO4Edit.exe'
if (-not (Test-Path -LiteralPath $exe)) { $exe = Join-Path $XEdit 'xFOEdit.exe' }
if (-not (Test-Path -LiteralPath $exe)) { throw "No FO4Edit.exe or xFOEdit.exe in $XEdit" }
$p = Start-Process $exe -ArgumentList $a -PassThru -WindowStyle Hidden
$seen = @{}
$acknowledgments = @()
$t = 0
while (-not (Test-Path -LiteralPath $completion) -and $t -lt $TimeoutSec -and -not $p.HasExited) {
  Start-Sleep -Seconds 2
  $t += 2
  foreach ($d in [XWin]::Dialogs([uint32]$p.Id)) {
    $f = $d.Split('|', 3)
    if (-not $seen.ContainsKey($f[0]) -or ($t - $seen[$f[0]]) -ge 4) {
      $seen[$f[0]] = $t
      "DIALOG $($f[1]): $($f[2])"
      [XWin]::Enter([long]$f[0])
      $acknowledgments += @{ class = $f[1]; title = $f[2]; elapsed_seconds = $t }
    }
  }
}
Start-Sleep -Seconds 2
if (-not $p.HasExited) { $null = $p.CloseMainWindow(); $w = 0; while (-not $p.HasExited -and $w -lt 30) { Start-Sleep -Seconds 1; $w++; foreach ($d in [XWin]::Dialogs([uint32]$p.Id)) { [XWin]::Enter([long]($d.Split('|', 3)[0])) } } }
$forced = -not $p.HasExited
if ($forced) { Stop-Process -Id $p.Id -Force; $p.WaitForExit() }
if ($ReceiptPath) {
  @{ worker_pid = $p.Id; helper = $PSCommandPath; completion_file = $completion; completed = (Test-Path -LiteralPath $completion); dialogs_acknowledged = @($acknowledgments); forced_cleanup = $forced; worker_exited = $p.HasExited; elapsed_poll_seconds = $t } | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $ReceiptPath -Encoding UTF8
}
if (Test-Path -LiteralPath $completion) { Get-Content -LiteralPath $completion } else { "NO LOG after $t s" }
$le = @()
foreach ($sl in $slogs) {
  if (-not (Test-Path $sl)) { continue }
  $fs = [System.IO.File]::Open($sl, 'Open', 'Read', 'ReadWrite')
  $null = $fs.Seek([Math]::Min($slens[$sl], $fs.Length), 'Begin')
  $sr = New-Object System.IO.StreamReader($fs)
  $new = $sr.ReadToEnd() -split "`r?`n"
  $sr.Close()
  $le += @($new | Where-Object { $_ -match 'unexpected \(or out of order\)|Error: record|Errors were found in|Exception' })
}
$le = @($le | Select-Object -Unique)
$le | ForEach-Object { 'LOADERR ' + ($_ -replace '^\[[0-9:]+\] (Background Loader: )?', '') }
'LOADERRORS ' + $le.Count

