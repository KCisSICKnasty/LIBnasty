$ErrorActionPreference = 'Stop'

$plugDir = Join-Path $env:APPDATA 'GIMP\3.0\plug-ins'

if (-not (Test-Path $plugDir)) {
    "Plug‑ins folder not found: $plugDir" | Set-Content "$env:TEMP\gimp_plugins.txt"
    exit 0
}

$lines = Get-ChildItem -Path $plugDir -Recurse |
    ForEach-Object { "{0} | {1} bytes" -f $_.FullName, $_.Length }

$outFile = "$env:TEMP\gimp_plugins.txt"
$lines | Set-Content $outFile

"==> List written to $outFile"
