param(
    [string]$DuckDbPath = $(if ($env:LIBNASTY_DUCKDB) { $env:LIBNASTY_DUCKDB } else { Join-Path $PSScriptRoot "..\suite-index.duckdb" }),
    [string]$BackupRoot = $(if ($env:LIBNASTY_DUCKDB_BACKUP_ROOT) { $env:LIBNASTY_DUCKDB_BACKUP_ROOT } else { Join-Path $PSScriptRoot "backups\duckdb" }),
    [string]$CleanupLogPath = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" }),
    [int]$RetainCount = 14
)

$ErrorActionPreference = "Stop"

$UtcNow = (Get-Date).ToUniversalTime().ToString("o")
$Stamp = (Get-Date).ToUniversalTime().ToString("yyyyMMddTHHmmssZ")
$BackupDir = Join-Path $BackupRoot "suite-index_$Stamp"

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
    $csv += "$Timestamp,duckdb_backup,0,$(Split-Path $TargetPath -Leaf),$TargetPath,$BackupPath"
    $csv | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8
}

if (-not (Test-Path -LiteralPath $DuckDbPath)) {
    throw "DuckDB file not found: $DuckDbPath"
}

if (-not (Test-Path -LiteralPath $BackupRoot)) {
    New-Item -ItemType Directory -Path $BackupRoot -Force | Out-Null
}

New-Item -ItemType Directory -Path $BackupDir -Force | Out-Null

Write-Output "Running CHECKPOINT on $DuckDbPath..."
& py -3 -c "import duckdb; con=duckdb.connect(r'$DuckDbPath'); con.execute('CHECKPOINT'); con.close(); print('CHECKPOINT complete')"

$DbSha256 = Compute-Sha256 -Path $DuckDbPath
$DestDbPath = Join-Path $BackupDir "suite-index.duckdb"
Copy-Item -LiteralPath $DuckDbPath -Destination $DestDbPath -Force
$CopiedSha256 = Compute-Sha256 -Path $DestDbPath
if ($DbSha256 -ne $CopiedSha256) {
    throw "SHA-256 mismatch after copy: source=$DbSha256, dest=$CopiedSha256"
}
Write-Output "Copied DuckDB to $DestDbPath (SHA-256: $DbSha256)"

$TablesResult = & py -3 -c "
import duckdb
con = duckdb.connect(r'$DuckDbPath', read_only=True)
tables = con.execute('SELECT table_name FROM information_schema.tables ORDER BY table_name').fetchall()
con.close()
for t in tables:
    print(t[0])
"
$Tables = $TablesResult.Trim().Split("`n") | Where-Object { $_ -and $_ -ne '' }

$ParquetFiles = @()
foreach ($table in $Tables) {
    $ParquetPath = Join-Path $BackupDir "$table.parquet"
    Write-Output "Exporting table '$table' to Parquet..."
    $TempPy = Join-Path $env:TEMP "export_$table.py"
    $pyScript = @"
import duckdb
con = duckdb.connect(r'$DuckDbPath', read_only=True)
parquet_path = r'$ParquetPath'
con.execute(f"COPY $table TO '{parquet_path}' (FORMAT PARQUET, COMPRESSION ZSTD)")
con.close()
print('Exported $table')
"@
    $pyScript | Out-File -FilePath $TempPy -Encoding utf8
    & py -3 $TempPy
    Remove-Item -LiteralPath $TempPy -Force -ErrorAction SilentlyContinue
    if (Test-Path -LiteralPath $ParquetPath) {
        $ParquetFiles += @{
            table = $table
            path = $ParquetPath
            sha256 = Compute-Sha256 -Path $ParquetPath
            size_bytes = (Get-Item -LiteralPath $ParquetPath).Length
        }
    } else {
        Write-Warning "Parquet export failed for table: $table"
    }
}

$AllBackups = Get-ChildItem -LiteralPath $BackupRoot -Directory | Where-Object { $_.Name -like "suite-index_*" } | Sort-Object { $_.Name } -Descending
if ($AllBackups.Count -gt $RetainCount) {
    $ToRemove = $AllBackups[$RetainCount..($AllBackups.Count - 1)]
    foreach ($b in $ToRemove) {
        $bPath = $b.FullName
        Write-Output "Pruning old backup: $bPath"
        Remove-Item -LiteralPath $bPath -Recurse -Force
        Append-CleanupLog -Timestamp $UtcNow -TargetPath $bPath -BackupPath ""
    }
}

$Manifest = @{
    schema_version = "1.0.0"
    generated_utc = $UtcNow
    source_db = $DuckDbPath
    backup_dir = $BackupDir
    db_sha256 = $DbSha256
    parquet_files = $ParquetFiles
    retained_backups = $RetainCount
}

$ManifestPath = Join-Path $BackupDir "backup_manifest.json"
$PayloadJson = $Manifest | ConvertTo-Json -Depth 5
$PayloadSha256 = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($PayloadJson)
    )
).Replace("-", "").ToLower()

$Envelope = @{
    manifest_sha256 = $PayloadSha256
    payload = $Manifest
} | ConvertTo-Json -Depth 6
$Envelope | Out-File -FilePath $ManifestPath -Encoding utf8

$ManifestSha256 = Compute-Sha256 -Path $ManifestPath
if ($ManifestSha256 -ne $PayloadSha256) {
    Write-Warning "Envelope file SHA-256 differs from payload SHA-256 (expected due to JSON formatting): file=$ManifestSha256, payload=$PayloadSha256"
}

Append-CleanupLog -Timestamp $UtcNow -TargetPath $DestDbPath -BackupPath $BackupDir
foreach ($pf in $ParquetFiles) {
    Append-CleanupLog -Timestamp $UtcNow -TargetPath $pf.path -BackupPath $BackupDir
}
Append-CleanupLog -Timestamp $UtcNow -TargetPath $ManifestPath -BackupPath $BackupDir

Write-Output "Backup complete: $BackupDir"
Write-Output "Manifest: $ManifestPath (SHA-256: $ManifestSha256)"
Write-Output "Tables exported: $($ParquetFiles.Count)"