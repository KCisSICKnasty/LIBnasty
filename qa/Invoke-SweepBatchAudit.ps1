[CmdletBinding()]
param(
  [string]$WorkspaceRoot = $(if ($env:LIBNASTY_WORKSPACE_ROOT) { $env:LIBNASTY_WORKSPACE_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }),
  [string]$VenvPython = '',
  [string]$AuditScript = '',
  [string]$AuditLogPath = '',
  [switch]$Apply
)
if (-not $VenvPython) { $VenvPython = Join-Path $WorkspaceRoot '.venv-audit\Scripts\python.exe' }
if (-not $AuditScript) { $AuditScript = Join-Path $WorkspaceRoot 'audit_paladin_fcomic_batch.py' }
if (-not $AuditLogPath) { $AuditLogPath = Join-Path $WorkspaceRoot 'audit_ledger.csv' }

$header = 'Time,Action,Path,KeptCopy,SHA256,Result'
if (-not (Test-Path -LiteralPath $AuditLogPath)) {
  Set-Content -LiteralPath $AuditLogPath -Value $header -Encoding UTF8
}

$mode = if ($Apply) { 'APPLY' } else { 'DRY-RUN' }
$utcNow = [DateTime]::UtcNow.ToString('o')
$scriptHash = if (Test-Path -LiteralPath $AuditScript) {
  (Get-FileHash -LiteralPath $AuditScript -Algorithm SHA256).Hash
} else {
  'MISSING'
}

if (Test-Path -LiteralPath $VenvPython) {
  $pyCmd = @($VenvPython, $AuditScript)
} else {
  Write-Warning "Venv python not found at $VenvPython; falling back to py -3.15"
  $pyCmd = @('py', '-3.15', $AuditScript)
}

if ($Apply) {
  $pyCmd += '--apply'
}

Add-Content -LiteralPath $AuditLogPath -Value ('"{0}","SWEEP_BATCH_{1}","{2}","","{3}","INVOKED ({1})"' -f $utcNow, $mode, $AuditScript, $scriptHash) -Encoding UTF8

$exe = $pyCmd[0]
$rest = @($pyCmd[1..($pyCmd.Length - 1)])
& $exe @rest
