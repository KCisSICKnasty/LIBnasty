param(
    [string]$ScriptLibDir = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),
    [string]$LogDir = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "MERGEnasty\logs" } else { Join-Path $PSScriptRoot "logs" }),
    [string]$DuckDbPath = $(if ($env:LIBNASTY_DUCKDB) { $env:LIBNASTY_DUCKDB } else { Join-Path $PSScriptRoot "..\suite-index.duckdb" }),
    [string]$CleanupLogPath = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" }),
    [string]$ManifestOutPath = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { Join-Path $env:LIBNASTY_SCRIPT_LIBRARY "nightly_pipeline_manifest.json" } else { Join-Path $PSScriptRoot "nightly_pipeline_manifest.json" }),
    [string]$AgentsDir = $(if ($env:LIBNASTY_AGENTS_DIR) { $env:LIBNASTY_AGENTS_DIR } else { Join-Path (Split-Path (Split-Path $PSScriptRoot -Parent) -Parent) "Agents" })
)

$ErrorActionPreference = "Stop"

foreach ($dir in @($ScriptLibDir, $LogDir)) {
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$TranscriptPath = Join-Path $LogDir "nightly_pipeline_$Stamp.log"
Start-Transcript -Path $TranscriptPath -Force | Out-Null

$StepRecords = [System.Collections.Generic.List[object]]::new()
$StartTotal = [System.Diagnostics.Stopwatch]::StartNew()

function Invoke-Stage {
    param([string]$StageName, [scriptblock]$Action)
    $Sw = [System.Diagnostics.Stopwatch]::StartNew()
    Write-Output "=== [$StageName] Starting ==="
    & $Action
    $Code = $LASTEXITCODE
    $Sw.Stop()
    $StepRecords.Add([PSCustomObject]@{
        stage       = $StageName
        exit_code   = $Code
        duration_ms = $Sw.ElapsedMilliseconds
    })
    if ($Code -ne 0) {
        throw "Stage '$StageName' failed with exit code $Code."
    }
}

Invoke-Stage -StageName "0_preflight_routing_audit" -Action {
    & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $AgentsDir "tools\Test-AgentRoutingSync.ps1")
}

Invoke-Stage -StageName "1_suite_health_audit" -Action {
    & py -3 (Join-Path $PSScriptRoot "query_suite_health.py") --db $DuckDbPath --fail-on-issues
}

Invoke-Stage -StageName "2_duckdb_backup" -Action {
    & pwsh -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot "Backup-SuiteDuckDB.ps1") -DuckDbPath $DuckDbPath -CleanupLogPath $CleanupLogPath
}

Invoke-Stage -StageName "3_manifest_integrity_audit" -Action {
    & py -3 (Join-Path (Split-Path $PSScriptRoot -Parent) "qa\verify_all_manifests.py") --fail-on-tamper
}

$StartTotal.Stop()
$UtcNow = (Get-Date).ToUniversalTime().ToString("o")

$Payload = [PSCustomObject]@{
    schema_version    = "1.0.0"
    generated_utc     = $UtcNow
    total_duration_ms = $StartTotal.ElapsedMilliseconds
    stages            = $StepRecords
}

$JsonBody = $Payload | ConvertTo-Json -Depth 5
$ManifestSha256 = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($JsonBody)
    )
).Replace("-", "").ToLower()

[PSCustomObject]@{
    manifest_sha256 = $ManifestSha256
    payload         = $Payload
} | ConvertTo-Json -Depth 6 | Out-File -FilePath $ManifestOutPath -Encoding utf8

"$UtcNow,nightly_pipeline_run,0,`"Invoke-NightlySuitePipeline`",`"$ManifestOutPath`",`"$ManifestSha256`"" | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8

Write-Output "Nightly pipeline complete -> $ManifestOutPath"
Write-Output "Manifest SHA-256: $ManifestSha256"

Stop-Transcript | Out-Null
exit 0