param()

$ErrorActionPreference = "Stop"

$toolsRoot = if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Tools" }
$cleanupLogPath = Join-Path $toolsRoot "_cleanup-log.csv"

function Write-Log {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-ddTHH:mm:ss.fffZ"
    $line = "$timestamp $Message"
    Write-Host $line
    $line | Out-File -FilePath $cleanupLogPath -Append -Encoding utf8
}

Write-Log "VERIFY_LOCAL_SUITE Starting verification"

$duckdb = if ($env:LIBNASTY_DUCKDB_PATH) { $env:LIBNASTY_DUCKDB_PATH } else { "suite-index.duckdb" }
$tables = @(
    "suite_libs_catalog",
    "github_catalog",
    "suite_project_audits",
    "xedit_suite_checks",
    "dist_packages",
    "nexus_release_readiness",
    "github_forks",
    "toolchain_bindings"
)

$allPassed = $true

foreach ($table in $tables) {
    try {
        $script = @"
import duckdb
con = duckdb.connect(r'$duckdb', read_only=True)
print(con.execute('SELECT COUNT(*) FROM $table').fetchone()[0])
"@
        $count = py -3 -c $script
        $errors = 0
        if ($table -eq "xedit_suite_checks") {
            $errorsScript = @"
import duckdb
con = duckdb.connect(r'$duckdb', read_only=True)
print(con.execute('SELECT SUM(error_count) FROM xedit_suite_checks').fetchone()[0])
"@
            $errors = py -3 -c $errorsScript
        }
        if ($table -eq "toolchain_bindings") {
            $unverifiedScript = @"
import duckdb
con = duckdb.connect(r'$duckdb', read_only=True)
print(con.execute('SELECT COUNT(*) FROM toolchain_bindings WHERE verified = FALSE').fetchone()[0])
"@
            $unverified = py -3 -c $unverifiedScript
            if ($unverified -gt 0) {
                Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED $table unverified=$unverified"
                $allPassed = $false
            }
        }
        Write-Log "VERIFY_LOCAL_SUITE TABLE $table count=$count errors=$errors"
    }
    catch {
        Write-Log "VERIFY_LOCAL_SUITE TABLE $table ERROR $_"
        $allPassed = $false
    }
}

$retiredScript = @"
import duckdb
con = duckdb.connect(r'$duckdb', read_only=True)
res = con.execute("SELECT COUNT(*) FROM suite_libs_catalog WHERE name LIKE '%Fallout 34%' AND status = 'RETIRED'").fetchone()[0]
print(res)
"@
$retired = py -3 -c $retiredScript
if ($retired -eq 0) {
    Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED Fallout 34 not marked RETIRED"
    $allPassed = $false
}
else {
    Write-Log "VERIFY_LOCAL_SUITE Fallout 34 RETIRED confirmed"
}

$backupRoot = if ($env:LIBNASTY_BACKUP_ROOT) { $env:LIBNASTY_BACKUP_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "backup" }
$outputsRoot = if ($env:LIBNASTY_OUTPUTS_ROOT) { $env:LIBNASTY_OUTPUTS_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
$archivePath = Join-Path $backupRoot "Retired_Mods"
if (Test-Path $archivePath) {
    $archives = Get-ChildItem "$archivePath\Fallout_34_retired_*.zip"
    if ($archives.Count -gt 0) {
        Write-Log "VERIFY_LOCAL_SUITE Fallout 34 archive found count=$($archives.Count)"
    }
    else {
        Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED Fallout 34 archive missing"
        $allPassed = $false
    }
}
else {
    Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED Retired_Mods directory missing"
    $allPassed = $false
}

$distArchives = Join-Path $outputsRoot "Staging\MO2_Dist_Archives"
if (Test-Path $distArchives) {
    $manifestPath = "$distArchives\release_bundle_manifest.json"
    if (Test-Path $manifestPath) {
        $manifest = Get-Content $manifestPath -Raw | ConvertFrom-Json
        $archives = Get-ChildItem "$distArchives\*.7z"
        foreach ($archive in $archives) {
            $hash = Get-FileHash -Algorithm SHA256 -Path $archive.FullName
            $expected = $manifest.archives[$archive.Name].sha256
            if ($hash.Hash.ToLower() -eq $expected.ToLower()) {
                Write-Log "VERIFY_LOCAL_SUITE ARCHIVE_OK $($archive.Name) sha256=$($hash.Hash)"
            }
            else {
                Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED ARCHIVE_MISMATCH $($archive.Name) got=$($hash.Hash) expected=$expected"
                $allPassed = $false
            }
        }
    }
    else {
        Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED release_bundle_manifest.json missing"
        $allPassed = $false
    }
}

$backupPath = Join-Path $backupRoot "DuckDB"
if (Test-Path $backupPath) {
    $parquetFiles = Get-ChildItem "$backupPath\*.parquet.zst"
    if ($parquetFiles.Count -gt 0) {
        $latest = $parquetFiles | Sort-Object LastWriteTime -Descending | Select-Object -First 1
        Write-Log "VERIFY_LOCAL_SUITE DUCKDB_BACKUP latest=$($latest.Name) size=$($latest.Length) bytes"
    }
    else {
        Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED No ZSTD Parquet backups found"
        $allPassed = $false
    }
}
else {
    Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED DuckDB backup directory missing"
    $allPassed = $false
}

if ($allPassed) {
    Write-Log "VERIFY_LOCAL_SUITE ALL_CHECKS_PASSED"
    exit 0
}
else {
    Write-Log "VERIFY_LOCAL_SUITE CHECK_FAILED"
    exit 1
}