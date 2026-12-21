param(
  [Parameter(Mandatory=$true)]
  [string]$ScriptPath,
  [Parameter(Mandatory=$true)]
  [string]$OutputDir,
  [Parameter()]
  [string]$XEditExe = "D:\xEdit 4.1.5q\FO4Edit.exe"
)

if (-not (Test-Path -LiteralPath $XEditExe)) {
  Write-Error "xEdit executable not found: $XEditExe"
  exit 1
}

if (-not (Test-Path -LiteralPath $ScriptPath)) {
  Write-Error "Exporter script not found: $ScriptPath. Clone from https://github.com/KCisSICKnasty/K2040_xEdit_JSON_Exporter"
  exit 2
}

New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null

$xeditArgs = @(
  "-FO4",
  "-autoload",
  "-script:`"$ScriptPath`"",
  "-O:`"$OutputDir`""
)

Start-Process -FilePath $XEditExe -ArgumentList $xeditArgs -Wait -NoNewWindow
Write-Host "xEdit JSON export finished. Check: $OutputDir"
