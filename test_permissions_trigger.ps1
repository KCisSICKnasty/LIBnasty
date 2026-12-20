param(
    [string]$Summary = 'D:\Claude\permissions\sweep-summary-2026-12-17.md',
    [string]$PermissionsDir = 'D:\Claude\permissions',
    [string]$Publish = 'F:\Claude\Resource Library\permissions\permissions_manifest.v1.json'
)

$ErrorActionPreference = 'Stop'
$script = Join-Path $PSScriptRoot 'parse_nexus_permissions.py'
$work = Join-Path $env:TEMP 'libnasty_perm_test'
$lock = Join-Path $work '.sync-lock'
$manifest = Join-Path $work 'permissions_manifest.v1.json'
$log = Join-Path $work '_cleanup-log.csv'
$failures = New-Object System.Collections.Generic.List[string]
$exit = 1

function Assert-That([bool]$Condition, [string]$Message) {
    if ($Condition) { Write-Host "PASS  $Message" } else { Write-Host "FAIL  $Message"; $failures.Add($Message) }
}

if (Test-Path -LiteralPath $lock) {
    Write-Host "Another run holds $lock"
    exit 2
}

try {
    New-Item -ItemType Directory -Force -Path $work | Out-Null
    Set-Content -LiteralPath $lock -Value $PID -Encoding ASCII

    & py -3 $script --input $Summary --permissions-dir $PermissionsDir --log-csv $log --dry-run
    $dry = $LASTEXITCODE
    Assert-That ($dry -eq 0) "dry-run exit code 0 (got $dry)"
    Assert-That (-not (Test-Path -LiteralPath $manifest)) 'dry-run wrote no manifest'

    & py -3 $script --input $Summary --permissions-dir $PermissionsDir --log-csv $log --output $manifest
    $live = $LASTEXITCODE
    Assert-That ($live -eq 0) "live exit code 0 (got $live)"
    Assert-That (Test-Path -LiteralPath $manifest) 'manifest written'

    if (Test-Path -LiteralPath $manifest) {
        $m = Get-Content -LiteralPath $manifest -Raw -Encoding UTF8 | ConvertFrom-Json
        Assert-That ($m.schema_version -eq '1.0') 'schema_version 1.0'
        Assert-That ($m.sweep_date -eq '2026-12-17') 'sweep_date 2026-12-17'
        Assert-That ($m.inbox_conversations_scanned -eq 489) 'inbox_conversations_scanned 489'
        Assert-That ($m.file_count_before -eq 255) 'file_count_before 255'
        Assert-That ($m.file_count_after -eq 316) 'file_count_after 316'
        $dm = @($m.authors | Where-Object { $_.author -eq 'DeathMotif' })
        Assert-That ($dm.Count -eq 1 -and $dm[0].status -eq 'confirmed') 'DeathMotif confirmed'
        Assert-That ($dm.Count -eq 1 -and $dm[0].proof_file -eq 'DeathMotif.png' -and $dm[0].proof_sha256) 'DeathMotif.png proof hashed'
        Assert-That ($dm.Count -eq 1 -and $dm[0].date -eq '2026-12-15') 'DeathMotif dated 2026-12-15'
        $va = @($m.authors | Where-Object { $_.author -eq 'Vallesi' })
        Assert-That ($va.Count -eq 1 -and $va[0].status -eq 'mixed') 'Vallesi author status mixed'
        Assert-That ($va.Count -eq 1 -and $va[0].summary_status -eq 'denied') 'Vallesi summary_status denied kept'
        if ($va.Count -eq 1) {
            $ghoul = @($va[0].mods | Where-Object { $_.mod -eq 'C Horror Ghoul' })
            Assert-That ($ghoul.Count -eq 1 -and $ghoul[0].status -eq 'denied') 'Vallesi C Horror Ghoul denied'
            $drone = @($va[0].mods | Where-Object { $_.mod -eq 'ACD-37 Drone' })
            Assert-That ($drone.Count -eq 1 -and $drone[0].status -eq 'granted' -and $drone[0].date -eq '2025-12-09') 'Vallesi ACD-37 Drone granted 2025-12-09'
            Assert-That ($drone.Count -eq 1 -and $drone[0].scope -like '*I.A.M. B.O.O.M.*') 'ACD-37 Drone scoped to I.A.M. B.O.O.M.'
            Assert-That ($drone.Count -eq 1 -and @($drone[0].proofs | Where-Object { $_.sha256 }).Count -eq 2) 'ACD-37 Drone linked to both screenshots'
            $rad = @($va[0].mods | Where-Object { $_.mod -eq 'C Rad Parasite + C Spore Carrier' })
            Assert-That ($rad.Count -eq 1 -and $rad[0].status -eq 'granted' -and $rad[0].date -eq '2025-10-29') 'Vallesi C Rad Parasite + C Spore Carrier granted 2025-10-29'
            Assert-That (@($va[0].mods | Where-Object { $_.verification -ne 'screenshot_read' -and $_.verification -ne 'sweep_summary' }).Count -eq 0) 'Vallesi verification sources labelled'
        }
        foreach ($n in 'Tinuvia', 'DegenerateDak') {
            $p = @($m.authors | Where-Object { $_.author -eq $n })
            Assert-That ($p.Count -eq 1 -and $p[0].status -eq 'pending') "$n pending"
        }
        foreach ($n in 'bludwolf77', 'Flip777', 'LarannKiar', 'pra', 'newermind43', 'sophianexus', 'cattotoro', 'BlahBlahDEEBlahBlah') {
            $c = @($m.authors | Where-Object { $_.author -eq $n })
            Assert-That ($c.Count -eq 1 -and $c[0].status -eq 'conditional') "$n conditional"
        }
        $before = (Get-Content -LiteralPath $log | Measure-Object -Line).Lines
        & py -3 $script --input $Summary --permissions-dir $PermissionsDir --log-csv $log --output $manifest | Out-Null
        $after = (Get-Content -LiteralPath $log | Measure-Object -Line).Lines
        Assert-That ($before -eq $after) "rerun adds no duplicate log rows ($before -> $after)"
        $real = 'D:\Claude\permissions\_cleanup-log.csv'
        if (Test-Path -LiteralPath $real) {
            $rows = @(Import-Csv -LiteralPath $real | ForEach-Object { ($_.Path + '|' + $_.SHA256 + '|' + $_.KeptCopy).ToLower() })
            $dupes = $rows.Count - @($rows | Sort-Object -Unique).Count
            Assert-That ($dupes -eq 0) "permissions log has no duplicate rows ($dupes)"
        }
    }

    if ($failures.Count -eq 0) {
        $dest = Split-Path -Parent $Publish
        New-Item -ItemType Directory -Force -Path $dest | Out-Null
        Copy-Item -LiteralPath $manifest -Destination $Publish -Force
        Write-Host "ALL PASSED; published $Publish"
        $exit = 0
    } else {
        Write-Host "$($failures.Count) assertion(s) failed"
        $exit = 1
    }
}
catch {
    Write-Host "ERROR  $($_.Exception.Message)"
    $exit = 1
}
finally {
    if (Test-Path -LiteralPath $lock) { Remove-Item -LiteralPath $lock -Force }
    if (Test-Path -LiteralPath $work) { Remove-Item -LiteralPath $work -Recurse -Force }
}
exit $exit
