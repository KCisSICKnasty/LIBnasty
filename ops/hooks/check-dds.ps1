$f = & "$PSScriptRoot\_staged.ps1" -Ext '.dds'
if (-not $f) { exit 0 }
$fail = 0
foreach ($p in $f) {
  $info = & D:\Claude\_Tools\bin\texdiag.cmd info -nologo (Resolve-Path $p) 2>&1 | Out-String
  $fmt = if ($info -match 'format\s*=\s*(\S+)') { $Matches[1] } else { '?' }
  $mips = if ($info -match 'mipLevels\s*=\s*(\d+)') { [int]$Matches[1] } else { 0 }
  $ui = $p -match '(?i)[\\/]interface[\\/]'
  if ($fmt -eq '?') { Write-Host "Unreadable DDS: $p"; $fail = 1; continue }
  if (-not $ui -and $fmt -match '^(R8G8B8A8|B8G8R8A8|B8G8R8X8)' -and $p -notmatch '(?i)facecustomization') { Write-Host "Uncompressed ${fmt}: $p"; $fail = 1 }
  if (-not $ui -and $mips -le 1) { Write-Host "No mipmaps: $p"; $fail = 1 }
  if ([IO.Path]::GetFileNameWithoutExtension($p) -match '_n$' -and $fmt -notmatch '^BC5' -and -not $ui) { Write-Host "Normal map $fmt, expected BC5: $p"; $fail = 1 }
}
exit $fail
