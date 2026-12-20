$f = & "$PSScriptRoot\_staged.ps1" -Ext '.psc'
if (-not $f) { exit 0 }
$src = 'D:\SteamLibrary\steamapps\common\Fallout 4\Data\Scripts\Source'
$flg = "$src\Base\Institute_Papyrus_Flags.flg"
$out = Join-Path $env:TEMP 'sn-precommit-pex'
New-Item -ItemType Directory -Force $out | Out-Null
$fail = 0
foreach ($p in $f) {
  $full = (Resolve-Path $p).Path; $dir = Split-Path $full -Parent
  $imp = "$dir;D:\Claude\doomsdayer\build-smo-2026-11-16\f4sefull;$src\User;$src\Base;$src"
  Push-Location $dir
  $r = & D:\Claude\_Tools\bin\papyruscompiler.cmd (Split-Path $full -Leaf) "-f=$flg" "-i=$imp" "-o=$out" 2>&1
  Pop-Location
  if (($r -join "`n") -notmatch '1 succeeded') { $r | Select-Object -Last 6 | Write-Host; $fail = 1 }
}
exit $fail
