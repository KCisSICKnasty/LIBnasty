#!/usr/bin/env pwsh
param(
    [string]$StagingRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Suite_Release" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Suite_Release" }),
    [string]$OutputRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "Staging\MO2_Dist_Archives" } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Staging\MO2_Dist_Archives" }),
    [string]$SevenZipPath = $(if ($env:LIBNASTY_7ZIP) { $env:LIBNASTY_7ZIP } elseif (Get-Command 7z.exe -ErrorAction SilentlyContinue) { (Get-Command 7z.exe).Source } elseif ($env:ProgramFiles -and (Test-Path (Join-Path $env:ProgramFiles "7-Zip\7z.exe"))) { Join-Path $env:ProgramFiles "7-Zip\7z.exe" } else { "7z.exe" })
)

if (-not (Test-Path $SevenZipPath)) {
    Write-Error "7-Zip not found at $SevenZipPath"
    exit 1
}

if (-not (Test-Path $OutputRoot)) {
    New-Item -ItemType Directory -Path $OutputRoot -Force | Out-Null
}

$mods = @(
    @{ Name = "TheAbomination"; ArchiveName = "TheAbomination" },
    @{ Name = "TheAegis"; ArchiveName = "TheAegis" },
    @{ Name = "TheAnachronist"; ArchiveName = "TheAnachronist" },
    @{ Name = "TheBehemoth"; ArchiveName = "TheBehemoth" },
    @{ Name = "TheCourser"; ArchiveName = "TheCourser" },
    @{ Name = "TheFiend"; ArchiveName = "TheFiend" },
    @{ Name = "TheHunter"; ArchiveName = "TheHunter" },
    @{ Name = "TheIsotope"; ArchiveName = "TheIsotope" },
    @{ Name = "TheMachinist"; ArchiveName = "TheMachinist" },
    @{ Name = "TheMaverick"; ArchiveName = "TheMaverick" },
    @{ Name = "TheMonster"; ArchiveName = "TheMonster" },
    @{ Name = "TheProspector"; ArchiveName = "TheProspector" },
    @{ Name = "ThePsyker"; ArchiveName = "ThePsyker" },
    @{ Name = "TheUnstoppable"; ArchiveName = "TheUnstoppable" },
    @{ Name = "TheZealot"; ArchiveName = "TheZealot" },
    @{ Name = "TheTrain_RERAILED"; ArchiveName = "TheTrain-RERAILED" },
    @{ Name = "DEPO"; ArchiveName = "DEPO" },
    @{ Name = "CCCCC"; ArchiveName = "CCCCC" },
    @{ Name = "Vile"; ArchiveName = "Vile" },
    @{ Name = "GLOSS"; ArchiveName = "GLOSS" },
    @{ Name = "FYI"; ArchiveName = "FYI" },
    @{ Name = "HarmCity"; ArchiveName = "HarmCity" },
    @{ Name = "BadBlood"; ArchiveName = "BadBlood" },
    @{ Name = "Radhorses"; ArchiveName = "Radhorses" }
)

foreach ($mod in $mods) {
    $modDir = Join-Path $StagingRoot $mod.Name
    $archivePath = Join-Path $OutputRoot "$($mod.ArchiveName).7z"
    
    if (-not (Test-Path $modDir)) {
        Write-Warning "Mod directory not found: $modDir"
        continue
    }
    
    $tempDir = Join-Path $env:TEMP "SICKnasty_$($mod.Name)_$([guid]::NewGuid())"
    New-Item -ItemType Directory -Path $tempDir -Force | Out-Null
    
    try {
        $srcFomod = Join-Path $modDir "fomod"
        $dstFomod = Join-Path $tempDir "fomod"
        Copy-Item $srcFomod $dstFomod -Recurse -Force
        
        $srcData = Join-Path $modDir "Data"
        if (Test-Path $srcData) {
            $dstData = Join-Path $tempDir "Data"
            Copy-Item $srcData $dstData -Recurse -Force
        }
        
        Push-Location $tempDir
        $args = @(
            "a", "-t7z", $archivePath,
            "-mx=9",
            "-mmt=on",
            "*"
        )
        
        & $SevenZipPath @args 2>&1 | Out-Null
        Pop-Location
        
        if (Test-Path $archivePath) {
            $size = (Get-Item $archivePath).Length
            $sha = (Get-FileHash $archivePath -Algorithm SHA256).Hash
            Write-Host "Created: $($mod.ArchiveName).7z ($size bytes, SHA256: $sha)"
        } else {
            Write-Error "Failed to create archive for $($mod.Name)"
        }
    }
    finally {
        if (Test-Path $tempDir) {
            Remove-Item $tempDir -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
}

Write-Host "All archives created in $OutputRoot"