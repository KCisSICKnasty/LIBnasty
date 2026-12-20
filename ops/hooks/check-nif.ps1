$f = & "$PSScriptRoot\_staged.ps1" -Ext '.nif'
if (-not $f) { exit 0 }
$fail = 0
foreach ($p in $f) {
  $b = [IO.File]::ReadAllBytes((Resolve-Path $p))
  $h = [Text.Encoding]::ASCII.GetString($b, 0, [Math]::Min(38, $b.Length))
  if ($h -ne 'Gamebryo File Format, Version 20.2.0.7') { Write-Host "Not a FO4 NIF header: $p"; $fail = 1; continue }
  $nl = [Array]::IndexOf($b, [byte]10)
  $user = [BitConverter]::ToUInt32($b, $nl + 6); $bs = [BitConverter]::ToUInt32($b, $nl + 14)
  if ($user -ne 12 -or @(130,132,139,155) -notcontains $bs) { Write-Host "NIF user/bs version $user/$bs (FO4 = 12/130): $p"; $fail = 1 }
}
exit $fail
