param(
    [string]$CleanupLogPath = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" }),
    [string]$DuckDbPath = $(if ($env:LIBNASTY_DUCKDB) { $env:LIBNASTY_DUCKDB } else { Join-Path $PSScriptRoot "..\suite-index.duckdb" }),
    [int]$TailLines = 25,
    [string]$OutJson = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { Join-Path $env:LIBNASTY_SCRIPT_LIBRARY "pipeline_live_snapshot.json" } else { Join-Path $PSScriptRoot "pipeline_live_snapshot.json" })
)

$ErrorActionPreference = "Stop"

$UtcNow = (Get-Date).ToUniversalTime().ToString("o")

function Compute-Sha256 {
    param([string]$Path)
    $hasher = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    $hash = $hasher.ComputeHash($stream)
    $stream.Close()
    return [System.BitConverter]::ToString($hash).Replace("-", "").ToLower()
}

function Append-CleanupLog {
    param(
        [string]$Timestamp,
        [string]$TargetPath,
        [string]$BackupPath
    )
    $dir = Split-Path $CleanupLogPath -Parent
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
    $writeHeader = -not (Test-Path -LiteralPath $CleanupLogPath)
    $csv = @()
    if ($writeHeader) {
        $csv += "timestamp,action,item_id,name,target_path,package"
    }
    $csv += "$Timestamp,watch_snapshot,0,$(Split-Path $TargetPath -Leaf),$TargetPath,$BackupPath"
    $csv | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8
}

$LogTail = @()
if (Test-Path -LiteralPath $CleanupLogPath) {
    $LogTail = Get-Content -LiteralPath $CleanupLogPath -Tail $TailLines
}

$DuckDbTables = @()
if (Test-Path -LiteralPath $DuckDbPath) {
    $query = "SELECT table_name FROM information_schema.tables ORDER BY table_name"
    $tables = & py -3 -c "import duckdb; con=duckdb.connect(r'$DuckDbPath', read_only=True); [print(t[0]) for t in con.execute('$query').fetchall()]; con.close()"
    $tableNames = $tables.Trim().Split("`n") | Where-Object { $_ -and $_ -ne '' }
    foreach ($table in $tableNames) {
        $countQuery = "SELECT COUNT(*) FROM $table"
        $count = & py -3 -c "import duckdb; con=duckdb.connect(r'$DuckDbPath', read_only=True); r=con.execute('$countQuery').fetchone()[0]; con.close(); print(r)"
        $tsCols = & py -3 (Join-Path $PSScriptRoot "get_ts_columns.py") $DuckDbPath $table
        $tsColNames = $tsCols.Trim().Split("`n") | Where-Object { $_ -and $_ -ne '' }
        $latestTs = $null
        foreach ($tsCol in $tsColNames) {
            $maxQuery = "SELECT MAX($tsCol) FROM $table"
            $maxVal = & py -3 -c "import duckdb; con=duckdb.connect(r'$DuckDbPath', read_only=True); r=con.execute('$maxQuery').fetchone()[0]; con.close(); print(r) if r else ''"
            if ($maxVal) { $latestTs = $maxVal.Trim(); break }
        }
        $DuckDbTables += @{
            table = $table
            row_count = [int]$count.Trim()
            timestamp_columns = $tsColNames
            latest_timestamp = $latestTs
        }
    }
}

$Snapshot = @{
    schema_version = "1.0.0"
    generated_utc = $UtcNow
    cleanup_log_tail = $LogTail
    duckdb_tables = $DuckDbTables
    total_tables = $DuckDbTables.Count
}

$JsonBody = $Snapshot | ConvertTo-Json -Depth 5
$JsonSha256 = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($JsonBody)
    )
).Replace("-", "").ToLower()

$Envelope = @{
    manifest_sha256 = $JsonSha256
    payload = $Snapshot
} | ConvertTo-Json -Depth 6

$OutJsonPath = $OutJson
$Envelope | Out-File -FilePath $OutJsonPath -Encoding utf8
Append-CleanupLog -Timestamp $UtcNow -TargetPath $OutJsonPath -BackupPath ""

Write-Output "Pipeline live snapshot written to $OutJsonPath"
Write-Output "Manifest SHA-256: $JsonSha256"
Write-Output "Log tail lines: $($LogTail.Count)"
Write-Output "DuckDB tables: $($DuckDbTables.Count)"