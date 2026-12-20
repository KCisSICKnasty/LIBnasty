$f = & "$PSScriptRoot\_staged.ps1" -Ext '.esp','.esm','.esl'
if (-not $f) { exit 0 }
$fail = 0
foreach ($p in $f) {
  $root = Split-Path (Resolve-Path $p) -Parent
  $out = Join-Path $root ("Spriggit\" + [IO.Path]::GetFileNameWithoutExtension($p))
  & D:\Claude\_Tools\bin\Spriggit.CLI.cmd serialize -i (Resolve-Path $p) -o $out -g Fallout4 -p Spriggit.Yaml
  if ($LASTEXITCODE -ne 0) { Write-Host "Spriggit serialize failed: $p"; $fail = 1 } else { git add -- $out }
}
exit $fail
