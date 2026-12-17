$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::ServerCertificateValidationCallback = {$true}
$plugDir = Join-Path $env:APPDATA 'GIMP\3.0\plug-ins'
if (!(Test-Path $plugDir)) { New-Item -ItemType Directory -Path $plugDir -Force | Out-Null }
$downloadUrl = 'https://downloads.sourceforge.net/project/gimp3-tools/general/ofn3-export-layers.zip?download'
$zipPath = Join-Path $env:TEMP 'ofn3-export-layers.zip'
$wc = New-Object System.Net.WebClient
$wc.DownloadFile($downloadUrl, $zipPath)
$dest = Join-Path $plugDir 'ofn3-export-layers'
if (!(Test-Path $dest)) { New-Item -ItemType Directory -Path $dest -Force | Out-Null }
Expand-Archive -Path $zipPath -DestinationPath $dest -Force
Write-Host "✅ Ofnuts Export Layers installed – restart GIMP"
