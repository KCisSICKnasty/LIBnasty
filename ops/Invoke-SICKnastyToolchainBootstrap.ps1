param(
    [switch]$SetUserEnvVars,
    [switch]$ForceOverwritePresets,
    [string]$ScriptLibDir = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),
    [string]$CleanupLog = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" })
)

$ErrorActionPreference = "Stop"

$SummaryManifest = Join-Path $ScriptLibDir "bootstrap_summary_manifest.json"

if (-not (Test-Path -LiteralPath $CleanupLog)) {
    "timestamp,action,item_id,name,target_path,package" | Out-File -FilePath $CleanupLog -Encoding utf8
}

function Add-SummaryEntry {
    param([string]$Stage, [int]$ExitCode, [string]$ManifestPath, [string]$ManifestSha256)
    $script:SummaryStages += [PSCustomObject]@{
        stage              = $Stage
        exit_code          = $ExitCode
        manifest_path      = $ManifestPath
        manifest_sha256    = $ManifestSha256
        executed_utc       = (Get-Date).ToUniversalTime().ToString("o")
    }
}

function Get-FileSha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower()
}

$Script:SummaryStages = [System.Collections.Generic.List[object]]::new()

Write-Output "[1/4] Running Setup-SICKnastyToolchains.ps1"
$SetupArgs = @((Join-Path $PSScriptRoot "Setup-SICKnastyToolchains.ps1"))
if ($SetUserEnvVars) { $SetupArgs += "-SetUserEnvVars" }
& pwsh -File $SetupArgs
$Exit1 = $LASTEXITCODE
$SetupManifest = Join-Path $ScriptLibDir "toolchain_setup_manifest.json"
$SetupSha = if (Test-Path -LiteralPath $SetupManifest) { Get-FileSha256 $SetupManifest } else { "" }
Add-SummaryEntry -Stage "Setup-SICKnastyToolchains" -ExitCode $Exit1 -ManifestPath $SetupManifest -ManifestSha256 $SetupSha
if ($Exit1 -ne 0) { throw "Setup-SICKnastyToolchains.ps1 exited with code $Exit1" }

Write-Output "[2/4] Running Deploy-CppProjectConfigs.ps1"
$DeployArgs = @((Join-Path $PSScriptRoot "Deploy-CppProjectConfigs.ps1"))
if ($ForceOverwritePresets) { $DeployArgs += "-ForceOverwritePresets" }
& pwsh -File $DeployArgs
$Exit2 = $LASTEXITCODE
$DeployManifest = Join-Path $ScriptLibDir "cpp_project_deploy_manifest.json"
$DeploySha = if (Test-Path -LiteralPath $DeployManifest) { Get-FileSha256 $DeployManifest } else { "" }
Add-SummaryEntry -Stage "Deploy-CppProjectConfigs" -ExitCode $Exit2 -ManifestPath $DeployManifest -ManifestSha256 $DeploySha
if ($Exit2 -ne 0) { throw "Deploy-CppProjectConfigs.ps1 exited with code $Exit2" }

Write-Output "[3/4] Running sync_agent_mcp_configs.py"
& py -3 (Join-Path $PSScriptRoot "sync_agent_mcp_configs.py")
$Exit3 = $LASTEXITCODE
$SyncManifest = Join-Path $ScriptLibDir "agent_mcp_sync_manifest.json"
$SyncSha = if (Test-Path -LiteralPath $SyncManifest) { Get-FileSha256 $SyncManifest } else { "" }
Add-SummaryEntry -Stage "Sync-Agent-MCP-Configs" -ExitCode $Exit3 -ManifestPath $SyncManifest -ManifestSha256 $SyncSha
if ($Exit3 -ne 0) { throw "sync_agent_mcp_configs.py exited with code $Exit3" }

Write-Output "[4/4] Running index_toolchain_duckdb.py"
& py -3 (Join-Path $PSScriptRoot "index_toolchain_duckdb.py")
$Exit4 = $LASTEXITCODE
$IndexManifest = Join-Path $ScriptLibDir "bootstrap_summary_manifest.json"
$IndexSha = if (Test-Path -LiteralPath $IndexManifest) { Get-FileSha256 $IndexManifest } else { "" }
Add-SummaryEntry -Stage "Index-Toolchain-DuckDB" -ExitCode $Exit4 -ManifestPath $IndexManifest -ManifestSha256 $IndexSha
if ($Exit4 -ne 0) { throw "index_toolchain_duckdb.py exited with code $Exit4" }

$Payload = [PSCustomObject]@{
    schema_version = "1.0.0"
    generated_utc  = (Get-Date).ToUniversalTime().ToString("o")
    stages         = $Script:SummaryStages
    overall_status = if ($Script:SummaryStages.ExitCode -contains 0) { "all_passed" } else { "failed" }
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
} | ConvertTo-Json -Depth 6 | Out-File -FilePath $SummaryManifest -Encoding utf8

Write-Output "Bootstrap complete -> $SummaryManifest"
Write-Output "Manifest SHA-256: $ManifestSha256"