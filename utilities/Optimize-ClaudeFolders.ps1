param(
    [switch]$DryRun,
    [string]$CleanupLog = "F:\Claude\Tools\_cleanup-log.csv"
)

$ErrorActionPreference = "Stop"
$UtcNow = (Get-Date).ToUniversalTime().ToString("o")

function Compute-Sha256 {
    param([string]$Path)
    $hasher = [System.Security.Cryptography.SHA256]::Create()
    $stream = [System.IO.File]::OpenRead($Path)
    try {
        $hash = $hasher.ComputeHash($stream)
        return [System.BitConverter]::ToString($hash).Replace("-", "").ToLower()
    } finally {
        $stream.Close()
    }
}

function Log-Move {
    param([string]$Action, [string]$Name, [string]$DestPath, [string]$Sha256)
    $dir = Split-Path $CleanupLog -Parent
    if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Path $dir -Force | Out-Null }
    if (-not (Test-Path -LiteralPath $CleanupLog)) {
        "timestamp,action,item_id,name,target_path,package" | Out-File -FilePath $CleanupLog -Encoding utf8
    }
    "`"$UtcNow`",`"$Action`",0,`"$Name`",`"$DestPath`",`"$Sha256`"" | Out-File -FilePath $CleanupLog -Append -Encoding utf8
}

$plan = @()

$toolsRoot = "F:\Claude\Tools"
if (Test-Path -LiteralPath $toolsRoot) {
    Get-ChildItem -LiteralPath $toolsRoot -File -Force | ForEach-Object {
        $name = $_.Name
        if ($name -in @("TOOLS-INDEX.md", "TOOLS-INDEX-2026-12-10.md", "_cleanup-log.csv")) { return }
        $sub = $null
        if ($name -match '\.log$') {
            $sub = "_logs"
        } elseif ($name -match '^(log_|intake_|add_links_|add_link_|links_|handoff_|dl_)') {
            $sub = "_scripts_archive"
        } elseif ($name -match '\.(json|txt|out)$') {
            $sub = "_reports"
        } elseif ($name -match '\.(py|ps1|cmd|sh)$') {
            $sub = "_scripts"
        }
        if ($sub) {
            $plan += [PSCustomObject]@{ Src = $_.FullName; Dst = (Join-Path $toolsRoot "$sub\$name"); Category = "Tools/$sub"; Size = $_.Length }
        }
    }
}

$resRoot = "F:\Claude\Resource Library"
if (Test-Path -LiteralPath $resRoot) {
    Get-ChildItem -LiteralPath $resRoot -File -Force | ForEach-Object {
        $name = $_.Name
        if ($name -match '\.bak' -or $name -in @("_audit_dup.py", "_unzip_batch.py")) {
            $plan += [PSCustomObject]@{ Src = $_.FullName; Dst = (Join-Path $resRoot "_archive\$name"); Category = "ResourceLibrary/_archive"; Size = $_.Length }
        }
    }
}

$scrRoot = "F:\Claude\Script Library"
if (Test-Path -LiteralPath $scrRoot) {
    Get-ChildItem -LiteralPath $scrRoot -File -Force | ForEach-Object {
        $name = $_.Name
        if ($name -match '\.bak') {
            $plan += [PSCustomObject]@{ Src = $_.FullName; Dst = (Join-Path $scrRoot "_archive\$name"); Category = "ScriptLibrary/_archive"; Size = $_.Length }
        } elseif ($name -match '^(duckdb_restore_report_|jobs_benchmark_)') {
            $plan += [PSCustomObject]@{ Src = $_.FullName; Dst = (Join-Path $scrRoot "_reports\$name"); Category = "ScriptLibrary/_reports"; Size = $_.Length }
        }
    }
}

Write-Output "Planned moves: $($plan.Count)"
$plan | Group-Object Category | Select-Object Name, Count | Format-Table -AutoSize

if ($DryRun) {
    Write-Output "[DRY-RUN] No files were moved."
    exit 0
}

$movedCount = 0
foreach ($item in $plan) {
    $dstDir = Split-Path $item.Dst -Parent
    if (-not (Test-Path -LiteralPath $dstDir)) { New-Item -ItemType Directory -Path $dstDir -Force | Out-Null }
    $shaBefore = Compute-Sha256 -Path $item.Src
    if (Test-Path -LiteralPath $item.Dst) {
        Write-Warning "Destination exists, skipping: $($item.Dst)"
        continue
    }
    Move-Item -LiteralPath $item.Src -Destination $item.Dst
    $shaAfter = Compute-Sha256 -Path $item.Dst
    if ($shaBefore -ne $shaAfter) { throw "SHA-256 mismatch after move: $($item.Dst)" }
    Log-Move -Action "organize_move" -Name (Split-Path $item.Src -Leaf) -DestPath $item.Dst -Sha256 $shaAfter
    $movedCount++
}

Write-Output "Successfully moved and SHA-256 verified $movedCount files."
