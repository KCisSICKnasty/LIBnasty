[CmdletBinding()]
param(
  [string]$ToolsJsonPath = 'D:\Claude\tools.json',
  [string]$CatalogJsonPath = 'F:\Claude\Script Library\catalog.json',
  [string]$HealthJsonPath = 'D:\Claude\fo4_env_health.json',
  [string]$AuditLogPath = 'D:\Claude\audit_ledger.csv',
  [string]$Tool = '',
  [string]$Workspace = '',
  [switch]$Apply
)

$header = 'Time,Action,Path,KeptCopy,SHA256,Result'
if (-not (Test-Path -LiteralPath $AuditLogPath)) {
  Set-Content -LiteralPath $AuditLogPath -Value $header -Encoding UTF8
}

$mode = if ($Apply) { 'APPLY' } else { 'DRY-RUN' }
$utcNow = [DateTime]::UtcNow.ToString('o')

foreach ($targetPath in @($ToolsJsonPath, $CatalogJsonPath, $HealthJsonPath)) {
  $exists = Test-Path -LiteralPath $targetPath
  $sha = if ($exists) {
    (Get-FileHash -LiteralPath $targetPath -Algorithm SHA256).Hash
  } else {
    'MISSING'
  }
  $status = if ($exists) { "FOUND ($mode)" } else { "MISSING ($mode)" }
  $csvRow = '"{0}","RESOLVE_FO4_TOOLS_{1}","{2}","","{3}","{4}"' -f $utcNow, $mode, $targetPath, $sha, $status
  Add-Content -LiteralPath $AuditLogPath -Value $csvRow -Encoding UTF8

  [pscustomobject]@{
    Mode   = $mode
    Path   = $targetPath
    Exists = $exists
    SHA256 = $sha
  }
}

if ($Tool) {
  if (-not (Test-Path -LiteralPath $ToolsJsonPath)) {
    Write-Warning "tools.json not found: $ToolsJsonPath"
  } else {
    $registry = Get-Content -LiteralPath $ToolsJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $entryProp = $registry.PSObject.Properties['tools']
    $entry = $null
    if ($entryProp) { $entry = $entryProp.Value.PSObject.Properties[$Tool] }
    if ($null -eq $entry) {
      Write-Warning "Tool '$Tool' is not registered in $ToolsJsonPath"
    } else {
      $resolved = $null
      foreach ($candidate in @($entry.Value.candidates)) {
        if ($candidate -and (Test-Path -LiteralPath $candidate)) { $resolved = $candidate; break }
      }
      if (-not $resolved) {
        $cmd = Get-Command $entry.Value.exe -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($cmd) { $resolved = $cmd.Source }
      }
      [pscustomobject]@{
        Tool     = $Tool
        Id       = $entry.Value.id
        Resolved = if ($resolved) { $resolved } else { 'NOT_FOUND' }
      }
    }
  }
}

if ($Workspace) {
  if (Test-Path -LiteralPath $ToolsJsonPath) {
    $registry = Get-Content -LiteralPath $ToolsJsonPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $gameProp = $registry.PSObject.Properties['game']
    $wsProp = $null
    if ($gameProp) { $wsProp = $gameProp.Value.PSObject.Properties['workspaces'] }
    $path = $null
    if ($wsProp) {
      foreach ($p in @($wsProp.Value.PSObject.Properties)) {
        if ($p.Name -ieq $Workspace) { $path = $p.Value; break }
      }
    }
    [pscustomobject]@{
      Workspace = $Workspace
      Path      = if ($path) { $path } else { 'NOT_REGISTERED' }
      Exists    = if ($path) { Test-Path -LiteralPath $path } else { $false }
    }
  }
}
