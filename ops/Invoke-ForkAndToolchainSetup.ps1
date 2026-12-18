param(
    [string[]]$RepoRoots = @(
        $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),
        $(if ($env:LIBNASTY_RESOURCE_LIBRARY) { $env:LIBNASTY_RESOURCE_LIBRARY } else { Join-Path (Split-Path $PSScriptRoot -Parent) "Resource Library" }),
        $(if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path $PSScriptRoot "tools" })
    ),
    [string]$GitHubOwner = "KCisSICKnasty",
    [string[]]$IncludeRepos = @(),
    [string]$PatchBranch = "sicknasty-patches",
    [switch]$PushOrigin,
    [switch]$SetUserEnvVars,
    [switch]$ForceOverwritePresets,
    [string]$DuckDbPath = $(if ($env:LIBNASTY_DUCKDB) { $env:LIBNASTY_DUCKDB } else { Join-Path $PSScriptRoot "..\suite-index.duckdb" }),
    [string]$CleanupLogPath = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" }),
    [string]$ManifestOutPath = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { Join-Path $env:LIBNASTY_SCRIPT_LIBRARY "fork_toolchain_master_manifest.json" } else { Join-Path $PSScriptRoot "fork_toolchain_master_manifest.json" })
)

$ErrorActionPreference = "Stop"

$ForkScript = Join-Path $PSScriptRoot "fork_essential_repos.py"
$PatchBranchScript = Join-Path $PSScriptRoot "create_sicknasty_patch_branch.py"
$SyncForksScript = Join-Path $PSScriptRoot "sync_forked_repos.py"
$BootstrapScript = Join-Path $PSScriptRoot "Invoke-SICKnastyToolchainBootstrap.ps1"
$HealthScript = Join-Path $PSScriptRoot "query_suite_health.py"

foreach ($reqFile in @($ForkScript, $PatchBranchScript, $SyncForksScript, $BootstrapScript, $HealthScript)) {
    if (-not (Test-Path -LiteralPath $reqFile)) {
        throw "Required pipeline script missing: $reqFile"
    }
}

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

Invoke-Stage -StageName "1_fork_essential_repos" -Action {
    $ForkArgs = @($ForkScript, "--github-owner", $GitHubOwner, "--db", $DuckDbPath, "--cleanup-log", $CleanupLogPath, "--roots") + $RepoRoots
    if ($IncludeRepos.Count -gt 0) {
        $ForkArgs += @("--include-list") + $IncludeRepos
    }
    & py -3 @ForkArgs
}

Invoke-Stage -StageName "2_create_patch_branches" -Action {
    $BranchArgs = @($PatchBranchScript, "--db", $DuckDbPath, "--branch", $PatchBranch, "--cleanup-log", $CleanupLogPath)
    if ($PushOrigin) {
        $BranchArgs += "--push-origin"
    }
    & py -3 @BranchArgs
}

Invoke-Stage -StageName "3_sync_forked_repos" -Action {
    $SyncArgs = @($SyncForksScript, "--db", $DuckDbPath, "--cleanup-log", $CleanupLogPath)
    if ($PushOrigin) {
        $SyncArgs += "--push-fork"
    }
    & py -3 @SyncArgs
}

Invoke-Stage -StageName "4_toolchain_bootstrap" -Action {
    $BootParams = @{
        DuckDbPath     = $DuckDbPath
        CleanupLogPath = $CleanupLogPath
    }
    if ($SetUserEnvVars) {
        $BootParams["SetUserEnvVars"] = $true
    }
    if ($ForceOverwritePresets) {
        $BootParams["ForceOverwritePresets"] = $true
    }
    & $BootstrapScript @BootParams
}

Invoke-Stage -StageName "5_suite_health_audit" -Action {
    & py -3 $HealthScript --db $DuckDbPath --fail-on-issues
}

$StartTotal.Stop()
$UtcNow = (Get-Date).ToUniversalTime().ToString("o")

$Payload = [PSCustomObject]@{
    schema_version    = "1.0.0"
    generated_utc     = $UtcNow
    github_owner      = $GitHubOwner
    patch_branch      = $PatchBranch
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

"$UtcNow,fork_toolchain_master_run,0,`"Invoke-ForkAndToolchainSetup`",`"$ManifestOutPath`",`"$ManifestSha256`"" | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8

Write-Output "Fork-to-Toolchain master setup complete -> $ManifestOutPath"
Write-Output "Manifest SHA-256: $ManifestSha256"
exit 0