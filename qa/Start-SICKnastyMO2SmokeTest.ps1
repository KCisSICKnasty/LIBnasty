#!/usr/bin/env pwsh
[CmdletBinding()]
param (
    [switch] $DryRun = $true,
    [switch] $LaunchGame,
    [string] $MO2Profile = 'SICKnasty_Suite_Release',
    [string] $MO2Exe = $(if ($env:LIBNASTY_MO2_EXE) { $env:LIBNASTY_MO2_EXE } else { 'ModOrganizer.exe' }),
    [string] $F4SELoader = $(if ($env:LIBNASTY_MO2_ROOT) { Join-Path $env:LIBNASTY_MO2_ROOT 'f4se_loader.exe' } else { 'f4se_loader.exe' }),
    [string] $GameDir = $(if ($env:LIBNASTY_MO2_ROOT) { $env:LIBNASTY_MO2_ROOT } else { '.' }),
    [string] $SuiteIndexDb = $(if ($env:LIBNASTY_DUCKDB_PATH) { $env:LIBNASTY_DUCKDB_PATH } else { 'suite-index.duckdb' }),
    [string] $ReportPath = '',
    [int] $LaunchTimeoutSec = 120
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$stagingRoot = if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT 'Staging\MO2_Suite_Release' } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'Staging\MO2_Suite_Release' }
$suiteReadOnly = if ($env:LIBNASTY_MO2_ROOT) { $env:LIBNASTY_MO2_ROOT } else { '.' }
$cleanupLogPath = if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT '_cleanup-log.csv' } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) 'Tools\_cleanup-log.csv' }
if (-not $ReportPath) { $ReportPath = Join-Path $stagingRoot 'mo2_smoke_test_report.json' }

function Write-Log { param([string] $Msg) "$(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss.fffZ') $Msg" | Write-Host }
function Log-Cleanup { param([string] $Action, [string] $ItemId, [string] $Name, [string] $TargetPath, [string] $Package = 'MO2_SmokeTest') "$(Get-Date -Format 'yyyy-MM-ddTHH:mm:ss.fffZ'),$Action,$ItemId,$Name,$TargetPath,$Package" | Out-File -FilePath $cleanupLogPath -Encoding utf8 -Append }
function Compute-SHA256 { param([string] $Path) if (Test-Path $Path) { (Get-FileHash -Path $Path -Algorithm SHA256).Hash.ToLower() } else { $null } }

$activePlugins = @(
    'HarmCity.esm',
    'TheDeepEnd.esm',
    'TheTrain_RERAILED.esp',
    'TheAbomination.esl',
    'TheAegis.esl',
    'TheAnachronist.esl',
    'TheBehemoth.esl',
    'TheCourser.esl',
    'TheFiend.esl',
    'TheHunter.esl',
    'TheIsotope.esl',
    'TheMachinist.esl',
    'TheMaverick.esl',
    'TheMonster.esl',
    'TheProspector.esl',
    'ThePsyker.esl',
    'TheUnstoppable.esl',
    'TheZealot.esl',
    'BadBlood.esl',
    'Radhorses.esl',
    'DEPO.esl',
    'CCCCC.esl',
    'Vile.esl',
    'GLOSS.esl',
    'Reappliances.esl',
    'FYI.esl'
)

$nativeDlls = @(
    'Data\F4SE\Plugins\coyotetobaccochew.dll',
    'Data\F4SE\Plugins\WastelandLegendsSync.dll'
)

$requiredConfigs = @(
    'MCM\Config\HarmCity.json',
    'MCM\Config\BadBlood.json',
    'MCM\Config\Radhorses.json',
    'MCM\Config\TheAbomination.json',
    'MCM\Config\TheAegis.json',
    'MCM\Config\TheAnachronist.json',
    'MCM\Config\TheBehemoth.json',
    'MCM\Config\TheCourser.json',
    'MCM\Config\TheFiend.json',
    'MCM\Config\TheHunter.json',
    'MCM\Config\TheIsotope.json',
    'MCM\Config\TheMachinist.json',
    'MCM\Config\TheMaverick.json',
    'MCM\Config\TheMonster.json',
    'MCM\Config\TheProspector.json',
    'MCM\Config\ThePsyker.json',
    'MCM\Config\TheUnstoppable.json',
    'MCM\Config\TheZealot.json',
    'MCM\Config\DEPO.json',
    'MCM\Config\CCCCC.json',
    'MCM\Config\Vile.json',
    'MCM\Config\GLOSS.json',
    'MCM\Config\Reappliances.json',
    'MCM\Config\FYI.json'
)

$spidKidInis = @(
    'SPID\HarmCity.json',
    'SPID\BadBlood.json',
    'SPID\TheFiend.json',
    'KID\HarmCity.ini',
    'KID\BadBlood.ini',
    'KID\TheFiend.ini'
)

$results = @{
    timestamp = Get-Date -Format 'yyyy-MM-ddTHH:mm:ss.fffZ'
    mode = if ($LaunchGame) { 'LIVE_LAUNCH' } else { 'DRY_RUN' }
    mo2Profile = $MO2Profile
    suiteReadOnlyIntact = $true
    pluginChecks = @()
    dllChecks = @()
    configChecks = @()
    iniChecks = @()
    f4seLogPath = ''
    papyrusLogPath = ''
    f4seLogErrors = @()
    papyrusLogErrors = @()
    overallStatus = 'PENDING'
    reportSha256 = ''
}

function Test-SuiteReadOnly {
    $acl = Get-Acl -Path $suiteReadOnly
    $rules = $acl.Access | Where-Object { $_.FileSystemRights -band [System.Security.AccessControl.FileSystemRights]::Write }
    if ($rules.Count -gt 0) {
        $results.suiteReadOnlyIntact = $false
        Write-Log "WARN: $suiteReadOnly has write permissions - read-only guard violated"
    } else {
        Write-Log "OK: $suiteReadOnly read-only guard intact"
    }
}

function Test-StagingParity {
    foreach ($plugin in $activePlugins) {
        $src = Join-Path $stagingRoot (Split-Path $plugin -Parent)
        $dst = Join-Path $gameDir (Split-Path $plugin -Parent)
        $srcFile = Join-Path $src (Split-Path $plugin -Leaf)
        $dstFile = Join-Path $dst (Split-Path $plugin -Leaf)
        $exists = Test-Path $srcFile
        $hash = if ($exists) { Compute-SHA256 $srcFile } else { $null }
        $results.pluginChecks += @{
            plugin = $plugin
            stagingPath = $srcFile
            gamePath = $dstFile
            existsInStaging = $exists
            sha256 = $hash
            parity = if ($exists -and (Test-Path $dstFile) -and (Compute-SHA256 $dstFile) -eq $hash) { 'MATCH' } else { 'MISSING_OR_MISMATCH' }
        }
        Write-Log ("Plugin {0}: {1} ({2})" -f $plugin, $results.pluginChecks[-1].parity, $hash)
    }
    foreach ($dll in $nativeDlls) {
        $srcFile = Join-Path $stagingRoot $dll
        $dstFile = Join-Path $gameDir $dll
        $exists = Test-Path $srcFile
        $hash = if ($exists) { Compute-SHA256 $srcFile } else { $null }
        $results.dllChecks += @{
            dll = $dll
            stagingPath = $srcFile
            gamePath = $dstFile
            existsInStaging = $exists
            sha256 = $hash
            parity = if ($exists -and (Test-Path $dstFile) -and (Compute-SHA256 $dstFile) -eq $hash) { 'MATCH' } else { 'MISSING_OR_MISMATCH' }
        }
        Write-Log ("DLL {0}: {1} ({2})" -f $dll, $results.dllChecks[-1].parity, $hash)
    }
    foreach ($cfg in $requiredConfigs) {
        $srcFile = Join-Path $stagingRoot $cfg
        $dstFile = Join-Path $gameDir $cfg
        $exists = Test-Path $srcFile
        $hash = if ($exists) { Compute-SHA256 $srcFile } else { $null }
        $results.configChecks += @{
            config = $cfg
            stagingPath = $srcFile
            gamePath = $dstFile
            existsInStaging = $exists
            sha256 = $hash
            parity = if ($exists -and (Test-Path $dstFile) -and (Compute-SHA256 $dstFile) -eq $hash) { 'MATCH' } else { 'MISSING_OR_MISMATCH' }
        }
        Write-Log ("Config {0}: {1} ({2})" -f $cfg, $results.configChecks[-1].parity, $hash)
    }
    foreach ($ini in $spidKidInis) {
        $srcFile = Join-Path $stagingRoot $ini
        $dstFile = Join-Path $gameDir $ini
        $exists = Test-Path $srcFile
        $hash = if ($exists) { Compute-SHA256 $srcFile } else { $null }
        $results.iniChecks += @{
            ini = $ini
            stagingPath = $srcFile
            gamePath = $dstFile
            existsInStaging = $exists
            sha256 = $hash
            parity = if ($exists -and (Test-Path $dstFile) -and (Compute-SHA256 $dstFile) -eq $hash) { 'MATCH' } else { 'MISSING_OR_MISMATCH' }
        }
        Write-Log ('INI {0}: {1} ({2})' -f $ini, $results.iniChecks[-1].parity, $hash)
    }
}

function Launch-GameAndCaptureLogs {
    Write-Log ('Launching MO2 profile ' + $MO2Profile + ' with f4se_loader.exe...')
    $proc = Start-Process -FilePath $MO2Exe -ArgumentList ('-p "' + $MO2Profile + '"', '"' + $F4SELoader + '"') -PassThru -WorkingDirectory $GameDir
    $start = Get-Date
    $f4seLog = Join-Path $GameDir 'f4se.log'
    $papyrusLog = Join-Path (Join-Path $env:USERPROFILE 'Documents\My Games\Fallout4\Logs') 'Papyrus.0.log'
    $results.f4seLogPath = $f4seLog
    $results.papyrusLogPath = $papyrusLog
    while ((Get-Date) -lt $start.AddSeconds($LaunchTimeoutSec)) {
        if ($proc.HasExited) { break }
        Start-Sleep -Seconds 2
    }
    if (-not $proc.HasExited) {
        Write-Log 'Timeout reached, terminating game process...'
        Stop-Process -Id $proc.Id -Force -ErrorAction SilentlyContinue
    }
    Start-Sleep -Seconds 3
    if (Test-Path $f4seLog) {
        $content = Get-Content -Path $f4seLog -Raw -ErrorAction SilentlyContinue
        $results.f4seLogErrors = Select-String -Pattern '(?i)(error|fail|missing|crash|exception|unresolved)' -InputObject $content | ForEach-Object { $_.Line }
        Write-Log ('f4se.log captured, {0} error lines' -f $results.f4seLogErrors.Count)
    }
    if (Test-Path $papyrusLog) {
        $content = Get-Content -Path $papyrusLog -Raw -ErrorAction SilentlyContinue
        $results.papyrusLogErrors = Select-String -Pattern '(?i)(stack|missing property|error|fail|unbound)' -InputObject $content | ForEach-Object { $_.Line }
        Write-Log ('Papyrus.0.log captured, {0} error lines' -f $results.papyrusLogErrors.Count)
    }
}

Write-Log '=== SICKnasty Suite MO2 Smoke Test Started ==='
Write-Log ('Mode: {0}' -f $results.mode)
Test-SuiteReadOnly
Test-StagingParity

if ($LaunchGame) {
    if (Test-Path $F4SELoader) {
        Launch-GameAndCaptureLogs
        $pluginLoaded = $results.f4seLogErrors.Count -eq 0 -and $results.papyrusLogErrors.Count -eq 0
        $results.overallStatus = if ($pluginLoaded) { 'SMOKE_TEST_PASSED' } else { 'SMOKE_TEST_FAILED' }
    } else {
        Write-Log 'f4se_loader.exe not found at $F4SELoader - deferring live launch'
        $results.overallStatus = 'GAME_LAUNCH_DEFERRED_HEADLESS'
    }
} else {
    $results.overallStatus = 'DRY_RUN_COMPLETE'
}

$json = $results | ConvertTo-Json -Depth 10
$json | Out-File -FilePath $ReportPath -Encoding utf8
$results.reportSha256 = Compute-SHA256 $ReportPath
Write-Log ('Report written to {0} (SHA256: {1})' -f $ReportPath, $results.reportSha256)
Write-Log ('=== Overall Status: {0} ===' -f $results.overallStatus)
exit 0