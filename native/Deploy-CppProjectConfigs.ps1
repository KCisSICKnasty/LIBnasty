param(
    [string]$WorkspaceRoot = $(if ($env:LIBNASTY_WORKSPACE_ROOT) { $env:LIBNASTY_WORKSPACE_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }),
    [string]$ScriptLibDir = $(if ($env:LIBNASTY_SCRIPT_LIB) { $env:LIBNASTY_SCRIPT_LIB } else { Split-Path -Parent $PSScriptRoot }),
    [string]$ResourceLibDir = $(if ($env:LIBNASTY_RESOURCE_LIB) { $env:LIBNASTY_RESOURCE_LIB } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Resource Library" }),
    [string]$ToolsDir = $(if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Tools" }),
    [string]$PropsSource = "",
    [string]$PresetsTemplate = "",
    [string]$CleanupLogPath = "",
    [string]$ManifestOutPath = "",
    [switch]$ForceOverwritePresets
)

$ErrorActionPreference = "Stop"

if (-not $PropsSource) { $PropsSource = Join-Path $ScriptLibDir "SICKnasty_ScriptLibrary.props" }
if (-not $PresetsTemplate) { $PresetsTemplate = Join-Path $WorkspaceRoot "coyote tobacco chew\CMakePresets.json" }
if (-not $CleanupLogPath) { $CleanupLogPath = Join-Path $ToolsDir "_cleanup-log.csv" }
if (-not $ManifestOutPath) { $ManifestOutPath = Join-Path $ScriptLibDir "cpp_project_deploy_manifest.json" }

if (-not (Test-Path -LiteralPath $PropsSource)) {
    throw "Property sheet not found: $PropsSource"
}

if (-not (Test-Path -LiteralPath $CleanupLogPath)) {
    "timestamp,action,item_id,name,target_path,package" | Out-File -FilePath $CleanupLogPath -Encoding utf8
}

function Get-FileSha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower()
}

function Add-CleanupEntry {
    param([string]$Action, [string]$Name, [string]$TargetPath, [string]$BackupOrSource)
    $Ts = (Get-Date).ToUniversalTime().ToString("o")
    "$Ts,$Action,0,`"$Name`",`"$TargetPath`",`"$BackupOrSource`"" | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8
}

$ScriptLibUnix = $ScriptLibDir.Replace('\', '/')
$ResourceLibUnix = $ResourceLibDir.Replace('\', '/')
$ToolsDirUnix = $ToolsDir.Replace('\', '/')

$DefaultPresetsJson = @"
{
  "version": 6,
  "cmakeMinimumRequired": {
    "major": 3,
    "minor": 24,
    "patch": 0
  },
  "configurePresets": [
    {
      "name": "fo4-x64-base",
      "hidden": true,
      "generator": "Visual Studio 17 2022",
      "architecture": {
        "value": "x64",
        "strategy": "set"
      },
      "toolchainFile": "$ScriptLibUnix/sicknasty_toolchain.cmake",
      "binaryDir": "`${sourceDir}/build/`${presetName}",
      "cacheVariables": {
        "CMAKE_EXPORT_COMPILE_COMMANDS": "ON",
        "SICKNASTY_SCRIPT_LIBRARY": "$ScriptLibUnix",
        "SICKNASTY_RESOURCE_LIBRARY": "$ResourceLibUnix",
        "SICKNASTY_TOOLS_DIR": "$ToolsDirUnix"
      }
    },
    {
      "name": "fo4-x64-release",
      "displayName": "Fallout 4 F4SE x64 Release",
      "inherits": "fo4-x64-base",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "Release",
        "CMAKE_MSVC_RUNTIME_LIBRARY": "MultiThreadedDLL"
      }
    },
    {
      "name": "fo4-x64-relwithdebinfo",
      "displayName": "Fallout 4 F4SE x64 RelWithDebInfo",
      "inherits": "fo4-x64-base",
      "cacheVariables": {
        "CMAKE_BUILD_TYPE": "RelWithDebInfo",
        "CMAKE_MSVC_RUNTIME_LIBRARY": "MultiThreadedDLL"
      }
    }
  ],
  "buildPresets": [
    {
      "name": "build-release",
      "configurePreset": "fo4-x64-release",
      "configuration": "Release"
    },
    {
      "name": "build-relwithdebinfo",
      "configurePreset": "fo4-x64-relwithdebinfo",
      "configuration": "RelWithDebInfo"
    }
  ]
}
"@

$PresetBody = if (Test-Path -LiteralPath $PresetsTemplate) {
    Get-Content -LiteralPath $PresetsTemplate -Raw
} else {
    $DefaultPresetsJson
}

$DeployedRecords = [System.Collections.Generic.List[object]]::new()

$CmakeFiles = Get-ChildItem -LiteralPath $WorkspaceRoot -Recurse -Filter "CMakeLists.txt" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '\\(build|out|vcpkg|_deps|external|third_party|\.git)\\' }

foreach ($CmakeFile in $CmakeFiles) {
    $ProjDir = $CmakeFile.DirectoryName
    $TargetPresets = Join-Path $ProjDir "CMakePresets.json"
    if ((Test-Path -LiteralPath $TargetPresets) -and (-not $ForceOverwritePresets)) {
        $Status = "already_exists"
    } else {
        if (Test-Path -LiteralPath $TargetPresets) {
            $BakPath = "$TargetPresets.bak"
            Copy-Item -LiteralPath $TargetPresets -Destination $BakPath -Force
            Add-CleanupEntry -Action "cmake_presets_backup" -Name "CMakePresets.json" -TargetPath $TargetPresets -BackupOrSource $BakPath
        }
        $PresetBody | Out-File -FilePath $TargetPresets -Encoding utf8
        Add-CleanupEntry -Action "cmake_presets_deploy" -Name "CMakePresets.json" -TargetPath $TargetPresets -BackupOrSource $PropsSource
        $Status = "deployed"
    }
    $DeployedRecords.Add([PSCustomObject]@{
        kind   = "CMakePresets.json"
        target = $TargetPresets
        status = $Status
        sha256 = Get-FileSha256 $TargetPresets
    })
}

$VcxprojFiles = Get-ChildItem -LiteralPath $WorkspaceRoot -Recurse -Filter "*.vcxproj" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '\\(build|out|vcpkg|_deps|external|third_party|\.git)\\' }

foreach ($VcxFile in $VcxprojFiles) {
    $VcxPath = $VcxFile.FullName
    [xml]$XmlDoc = Get-Content -LiteralPath $VcxPath -Raw
    $NsUri = $XmlDoc.DocumentElement.NamespaceURI
    $NsMgr = New-Object System.Xml.XmlNamespaceManager($XmlDoc.NameTable)
    $NsMgr.AddNamespace("msb", $NsUri)

    $ExistingImport = $XmlDoc.SelectNodes("//msb:Import", $NsMgr) | Where-Object {
        $_.GetAttribute("Project") -like "*SICKnasty_ScriptLibrary.props*"
    }

    if ($ExistingImport) {
        $Status = "already_imported"
    } else {
        $BakVcx = "$VcxPath.bak"
        Copy-Item -LiteralPath $VcxPath -Destination $BakVcx -Force
        Add-CleanupEntry -Action "vcxproj_backup" -Name $VcxFile.Name -TargetPath $VcxPath -BackupOrSource $BakVcx

        $NewImport = $XmlDoc.CreateElement("Import", $NsUri)
        $NewImport.SetAttribute("Project", $PropsSource)
        $NewImport.SetAttribute("Condition", "Exists('$PropsSource')")

        $PropSheetsGroup = $XmlDoc.SelectSingleNode("//msb:ImportGroup[@Label='PropertySheets']", $NsMgr)
        if ($PropSheetsGroup) {
            $PropSheetsGroup.AppendChild($NewImport) | Out-Null
        } else {
            $NewGroup = $XmlDoc.CreateElement("ImportGroup", $NsUri)
            $NewGroup.SetAttribute("Label", "PropertySheets")
            $NewGroup.AppendChild($NewImport) | Out-Null
            $XmlDoc.DocumentElement.AppendChild($NewGroup) | Out-Null
        }

        $XmlDoc.Save($VcxPath)
        Add-CleanupEntry -Action "vcxproj_props_inject" -Name $VcxFile.Name -TargetPath $VcxPath -BackupOrSource $PropsSource
        $Status = "injected"
    }

    $DeployedRecords.Add([PSCustomObject]@{
        kind   = "vcxproj_props"
        target = $VcxPath
        status = $Status
        sha256 = Get-FileSha256 $VcxPath
    })
}

$Payload = [PSCustomObject]@{
    schema_version  = "1.0.0"
    generated_utc   = (Get-Date).ToUniversalTime().ToString("o")
    workspace_root  = $WorkspaceRoot
    props_source    = $PropsSource
    deployed_count  = $DeployedRecords.Count
    deployments     = $DeployedRecords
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

Write-Output "C++ config deployment complete: $($DeployedRecords.Count) targets -> $ManifestOutPath"
Write-Output "Manifest SHA-256: $ManifestSha256"