$f = & "$PSScriptRoot\_staged.ps1" -Ext '.json','.xml','.ini'
if (-not $f) { exit 0 }
$fail = 0
foreach ($p in $f) {
  $full = (Resolve-Path $p).Path
  switch ([IO.Path]::GetExtension($p).ToLower()) {
    '.json' { try { Get-Content -Raw $full | ConvertFrom-Json | Out-Null } catch { Write-Host "Bad JSON: $p $_"; $fail = 1 } }
    '.xml' {
      $head = [Text.Encoding]::ASCII.GetString([IO.File]::ReadAllBytes($full), 0, 60)
      if ($head -match "encoding='") { Write-Host "Single-quoted XML declaration (breaks Vortex): $p"; $fail = 1 }
      try { [xml](Get-Content -Raw $full) | Out-Null } catch { Write-Host "Bad XML: $p $_"; $fail = 1; continue }
      if ((Split-Path $full -Leaf) -ieq 'ModuleConfig.xml') {
        $base = Split-Path (Split-Path $full -Parent) -Parent
        ([xml](Get-Content -Raw $full)).SelectNodes('//*[@source]') | ForEach-Object {
          if (-not (Test-Path (Join-Path $base $_.source))) { Write-Host "FOMOD source missing: $($_.source)"; $fail = 1 } }
      }
    }
    '.ini' { $n = 0; Get-Content $full | ForEach-Object { $n++; if ($_ -and $_ -notmatch '^\s*([;#].*|\[.+\]|[^=]+=.*)?\s*$') { Write-Host "INI line $n not key=value: $p"; $fail = 1 } } }
  }
}
exit $fail
