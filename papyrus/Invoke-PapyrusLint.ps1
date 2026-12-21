param(
  [Parameter(Mandatory=$true)]
  [string]$TargetPath,
  [Parameter()]
  [string]$ConfigPath = "",
  [Parameter()]
  [string]$ToolRoot = "F:\Claude\Tools"
)

if (-not (Test-Path -LiteralPath $TargetPath)) {
  Write-Error "Target path not found: $TargetPath"
  exit 1
}

$exe = (Get-Command papyrus-lint -ErrorAction SilentlyContinue).Source
if (-not $exe) {
  $candidates = @(
    (Join-Path $ToolRoot "papyrus-lint\papyrus-lint.exe"),
    (Join-Path $ToolRoot "papyrus-lint\target\release\papyrus-lint.exe"),
    (Join-Path $ToolRoot "github\papyrus-lint\target\release\papyrus-lint.exe")
  )
  $exe = $candidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
}

if (-not $exe) {
  Write-Error "papyrus-lint binary not found. Build or install from https://github.com/KCisSICKnasty/papyrus-lint"
  exit 2
}

$argsList = @($TargetPath)
if ($ConfigPath -and (Test-Path -LiteralPath $ConfigPath)) {
  $argsList += @("--config", $ConfigPath)
}

& $exe @argsList
exit $LASTEXITCODE
