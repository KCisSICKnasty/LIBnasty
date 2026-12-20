param(
    [switch]$OnlyForked,
    [switch]$Offline,
    [switch]$SkipNexus,
    [switch]$IncludeSystem,
    [int]$Limit = 0,
    [int]$Workers = 12
)

$ErrorActionPreference = "Stop"
$scriptPath = "F:\Claude\Script Library\check_all_updates.py"
$outDir = "F:\Claude\Resource Library\update_checks"
$pyArgs = @("-3", $scriptPath)

if ($OnlyForked) { $pyArgs += "--only-forked" }
if ($Offline) { $pyArgs += "--offline" }
if ($SkipNexus) { $pyArgs += "--skip-nexus" }
if ($Limit -gt 0) {
    $pyArgs += "--limit"
    $pyArgs += $Limit.ToString()
}
if ($Workers -gt 0) {
    $pyArgs += "--workers"
    $pyArgs += $Workers.ToString()
}

& py @pyArgs
$exitCode = $LASTEXITCODE
if ($exitCode -ne 0) {
    exit $exitCode
}

if ($IncludeSystem) {
    New-Item -ItemType Directory -Force -Path $outDir | Out-Null
    $sysOut = Join-Path $outDir "latest_system_updates.txt"
    $lines = @()
    $lines += "Generated: $((Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ'))"
    $lines += ""
    $lines += "== winget upgrade =="
    if (Get-Command winget -ErrorAction SilentlyContinue) {
        $lines += (& winget upgrade --accept-source-agreements 2>&1 | Out-String).TrimEnd()
    } else {
        $lines += "winget not found"
    }
    $lines += ""
    $lines += "== npm outdated -g =="
    if (Get-Command npm -ErrorAction SilentlyContinue) {
        $lines += (& npm outdated -g 2>&1 | Out-String).TrimEnd()
    } else {
        $lines += "npm not found"
    }
    [System.IO.File]::WriteAllText($sysOut, ($lines -join "`n") + "`n", (New-Object System.Text.UTF8Encoding($false)))
    Write-Output "System check written: $sysOut"
}

exit 0
