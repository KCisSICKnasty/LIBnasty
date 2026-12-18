param(
    [string]$ScriptLibDir = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),
    [string]$ResourceLibDir = $(if ($env:LIBNASTY_RESOURCE_LIBRARY) { $env:LIBNASTY_RESOURCE_LIBRARY } else { Join-Path (Split-Path $PSScriptRoot -Parent) "Resource Library" }),
    [string]$ToolsDir = $(if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path $PSScriptRoot "tools" }),
    [string]$XmakeRootDir = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "xmake" } else { Join-Path $PSScriptRoot "tools\xmake" }),
    [string]$WorkspaceRoot = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { $env:LIBNASTY_OUTPUTS_ROOT } else { Split-Path $PSScriptRoot -Parent }),
    [string]$DuckDbPath = $(if ($env:LIBNASTY_DUCKDB) { $env:LIBNASTY_DUCKDB } else { Join-Path $PSScriptRoot "..\suite-index.duckdb" }),
    [string]$CleanupLogPath = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" }),
    [switch]$SetUserEnvVars
)

$ErrorActionPreference = "Stop"

$XmakeGlobalDir = Join-Path $XmakeRootDir "global"
$XmakeCacheDir = Join-Path $XmakeRootDir "cache"
$XmakeLocalRepoDir = Join-Path $ScriptLibDir "xmake_repo"
$XmakePackagesDir = Join-Path $XmakeLocalRepoDir "packages"
$ToolchainCmakePath = Join-Path $ScriptLibDir "sicknasty_toolchain.cmake"
$VsPropsPath = Join-Path $ScriptLibDir "SICKnasty_ScriptLibrary.props"
$PapyrusManifestPath = Join-Path $ScriptLibDir "papyrus_imports.json"
$SetupManifestPath = Join-Path $ScriptLibDir "toolchain_setup_manifest.json"
$KiroSettingsDir = Join-Path $WorkspaceRoot ".kiro\settings"
$KiroSteeringDir = Join-Path $WorkspaceRoot ".kiro\steering"

foreach ($dir in @(
    $ScriptLibDir,
    $XmakeRootDir,
    $XmakeGlobalDir,
    $XmakeCacheDir,
    $XmakePackagesDir,
    $KiroSettingsDir,
    $KiroSteeringDir
)) {
    if (-not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Path $dir -Force | Out-Null
    }
}

if (-not (Test-Path -LiteralPath $CleanupLogPath)) {
    "timestamp,action,item_id,name,target_path,package" | Out-File -FilePath $CleanupLogPath -Encoding utf8
}

function Get-FileSha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower()
}

function Add-CleanupEntry {
    param([string]$Action, [string]$Name, [string]$TargetPath, [string]$Package)
    $Ts = (Get-Date).ToUniversalTime().ToString("o")
    "$Ts,$Action,0,`"$Name`",`"$TargetPath`",`"$Package`"" | Out-File -FilePath $CleanupLogPath -Append -Encoding utf8
}

$EnvVarsMap = @{
    "SICKNASTY_SCRIPT_LIB"   = $ScriptLibDir
    "SICKNASTY_RESOURCE_LIB" = $ResourceLibDir
    "SICKNASTY_TOOLS"        = $ToolsDir
    "XMAKE_ROOT"             = $XmakeRootDir
    "XMAKE_GLOBALDIR"        = $XmakeGlobalDir
    "XMAKE_PKG_CACHEDIR"     = $XmakeCacheDir
    "CMAKE_TOOLCHAIN_FILE"   = ($ToolchainCmakePath -replace '\\', '/')
}

foreach ($k in $EnvVarsMap.Keys) {
    [Environment]::SetEnvironmentVariable($k, $EnvVarsMap[$k], "Process")
    if ($SetUserEnvVars) {
        [Environment]::SetEnvironmentVariable($k, $EnvVarsMap[$k], "User")
    }
}

$RepoDirs = Get-ChildItem -LiteralPath $ScriptLibDir -Directory | Where-Object {
    $_.Name -notin @("xmake_repo", "_demucs_tmp", "__pycache__", ".git")
} | Sort-Object Name

$CppRepos = [System.Collections.Generic.List[object]]::new()
$PythonRepos = [System.Collections.Generic.List[string]]::new()
$PapyrusDirs = [System.Collections.Generic.List[string]]::new()
$AllIncludeDirs = [System.Collections.Generic.List[string]]::new()
$AllLibDirs = [System.Collections.Generic.List[string]]::new()
$AllLibFiles = [System.Collections.Generic.List[string]]::new()
$AllPrefixDirs = [System.Collections.Generic.List[string]]::new()

foreach ($Repo in $RepoDirs) {
    $RPath = $Repo.FullName
    $RName = $Repo.Name
    $HasCmake = Test-Path -LiteralPath (Join-Path $RPath "CMakeLists.txt")
    $HasXmake = Test-Path -LiteralPath (Join-Path $RPath "xmake.lua")
    $HasPy = (Test-Path -LiteralPath (Join-Path $RPath "pyproject.toml")) -or
             (Test-Path -LiteralPath (Join-Path $RPath "setup.py")) -or
             ((Get-ChildItem -LiteralPath $RPath -Filter "*.py" -File -ErrorAction SilentlyContinue).Count -gt 0)

    $IncCandidates = @($RPath, (Join-Path $RPath "include"), (Join-Path $RPath "src")) | Where-Object { Test-Path -LiteralPath $_ }
    $LibCandidates = @((Join-Path $RPath "lib"), (Join-Path $RPath "build\Release"), (Join-Path $RPath "bin\Release")) | Where-Object { Test-Path -LiteralPath $_ }

    $FoundHeaders = (Get-ChildItem -LiteralPath $RPath -Recurse -Include "*.h","*.hpp" -File -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($HasCmake -or $HasXmake -or $FoundHeaders) {
        $AllPrefixDirs.Add(($RPath -replace '\\', '/'))
        foreach ($inc in $IncCandidates) {
            $AllIncludeDirs.Add(($inc -replace '\\', '/'))
        }
        foreach ($ld in $LibCandidates) {
            $AllLibDirs.Add(($ld -replace '\\', '/'))
            Get-ChildItem -LiteralPath $ld -Filter "*.lib" -File -ErrorAction SilentlyContinue | ForEach-Object {
                $AllLibFiles.Add($_.Name)
            }
        }
        $CppRepos.Add([PSCustomObject]@{
            name      = $RName
            path      = $RPath
            has_cmake = $HasCmake
            has_xmake = $HasXmake
            includes  = $IncCandidates
            lib_dirs  = $LibCandidates
        })
    }

    if ($HasPy) {
        $PythonRepos.Add($RPath)
    }

    $PscFiles = Get-ChildItem -LiteralPath $RPath -Recurse -Filter "*.psc" -File -ErrorAction SilentlyContinue
    if ($PscFiles) {
        $PscFiles | ForEach-Object { $_.DirectoryName } | Select-Object -Unique | ForEach-Object {
            if (-not $PapyrusDirs.Contains($_)) {
                $PapyrusDirs.Add($_)
            }
        }
    }
}

$UniquePrefixes = $AllPrefixDirs | Select-Object -Unique
$UniqueIncludes = $AllIncludeDirs | Select-Object -Unique
$UniqueLibDirs = $AllLibDirs | Select-Object -Unique
$UniqueLibs = $AllLibFiles | Select-Object -Unique

$CmakeLines = [System.Collections.Generic.List[string]]::new()
$CmakeLines.Add("cmake_minimum_required(VERSION 3.24)")
$CmakeLines.Add("set(SICKNASTY_SCRIPT_LIBRARY `"$($ScriptLibDir -replace '\\', '/')`" CACHE PATH `"`")")
$CmakeLines.Add("set(SICKNASTY_RESOURCE_LIBRARY `"$($ResourceLibDir -replace '\\', '/')`" CACHE PATH `"`")")
$CmakeLines.Add("set(SICKNASTY_TOOLS_DIR `"$($ToolsDir -replace '\\', '/')`" CACHE PATH `"`")")
foreach ($pfx in $UniquePrefixes) {
    $CmakeLines.Add("list(APPEND CMAKE_PREFIX_PATH `"$pfx`")")
    $CmakeLines.Add("list(APPEND CMAKE_MODULE_PATH `"$pfx`")")
}
foreach ($inc in $UniqueIncludes) {
    $CmakeLines.Add("include_directories(SYSTEM `"$inc`")")
}
foreach ($ld in $UniqueLibDirs) {
    $CmakeLines.Add("link_directories(`"$ld`")")
}
$CmakeLines | Out-File -FilePath $ToolchainCmakePath -Encoding utf8
Add-CleanupEntry -Action "toolchain_write" -Name "sicknasty_toolchain.cmake" -TargetPath $ToolchainCmakePath -Package "cmake"

$IncXml = ($UniqueIncludes -replace '/', '\') -join ";"
$LibDirXml = ($UniqueLibDirs -replace '/', '\') -join ";"
$LibFilesXml = $UniqueLibs -join ";"

$PropsContent = @"
<?xml version="1.0" encoding="utf-8"?>
<Project ToolsVersion="4.0" xmlns="http://schemas.microsoft.com/developer/msbuild/2003">
  <PropertyGroup Label="UserMacros">
    <SICKnastyScriptLib>$ScriptLibDir</SICKnastyScriptLib>
    <SICKnastyResourceLib>$ResourceLibDir</SICKnastyResourceLib>
    <SICKnastyTools>$ToolsDir</SICKnastyTools>
  </PropertyGroup>
  <PropertyGroup>
    <IncludePath>$IncXml;`$(IncludePath)</IncludePath>
    <LibraryPath>$LibDirXml;`$(LibraryPath)</LibraryPath>
  </PropertyGroup>
  <ItemDefinitionGroup>
    <ClCompile>
      <AdditionalIncludeDirectories>$IncXml;%(AdditionalIncludeDirectories)</AdditionalIncludeDirectories>
    </ClCompile>
    <Link>
      <AdditionalLibraryDirectories>$LibDirXml;%(AdditionalLibraryDirectories)</AdditionalLibraryDirectories>
      <AdditionalDependencies>$LibFilesXml;%(AdditionalDependencies)</AdditionalDependencies>
    </Link>
  </ItemDefinitionGroup>
</Project>
"@
$PropsContent | Out-File -FilePath $VsPropsPath -Encoding utf8
Add-CleanupEntry -Action "toolchain_write" -Name "SICKnasty_ScriptLibrary.props" -TargetPath $VsPropsPath -Package "msbuild"

foreach ($CppItem in $CppRepos) {
    $PkgKey = ($CppItem.name.ToLower() -replace '[^a-z0-9\-_]', '-')
    $PkgDir = Join-Path $XmakePackagesDir (Join-Path $PkgKey.Substring(0, 1) $PkgKey)
    New-Item -ItemType Directory -Path $PkgDir -Force | Out-Null
    $LocalSourceEsc = $CppItem.path -replace '\\', '/'
    $XmakePkgLua = @"
package("$PkgKey")
    set_description("Local SICKnasty Script Library package: $($CppItem.name)")
    set_sourcedir("$LocalSourceEsc")
    on_install("windows", function (package)
        if os.isfile("xmake.lua") then
            import("package.tools.xmake").install(package)
        elseif os.isfile("CMakeLists.txt") then
            import("package.tools.cmake").install(package)
        else
            if os.isdir("include") then
                os.cp("include/*", package:installdir("include"))
            else
                os.cp("*.h", package:installdir("include"))
                os.cp("*.hpp", package:installdir("include"))
            end
        end
    end)
package_end()
"@
    $PkgLuaPath = Join-Path $PkgDir "xmake.lua"
    $XmakePkgLua | Out-File -FilePath $PkgLuaPath -Encoding utf8
}

$XmakeExe = Join-Path $XmakeRootDir "xmake.exe"
if (-not (Test-Path -LiteralPath $XmakeExe)) {
    $CmdXmake = Get-Command xmake -ErrorAction SilentlyContinue
    if ($CmdXmake) {
        $XmakeExe = $CmdXmake.Source
    }
}
if (Test-Path -LiteralPath $XmakeExe) {
    & $XmakeExe repo --add sicknasty-local $XmakeLocalRepoDir 2>$null
}

$SitePackages = & py -3 -c "import site; print(site.getusersitepackages())" 2>$null
if (-not $SitePackages) {
    $SitePackages = & py -3 -c "import sysconfig; print(sysconfig.get_paths()['purelib'])" 2>$null
}
$PthWrittenPath = ""
if ($SitePackages) {
    New-Item -ItemType Directory -Path $SitePackages -Force | Out-Null
    $PthWrittenPath = Join-Path $SitePackages "sicknasty_script_library.pth"
    $PthEntries = @($ScriptLibDir) + $PythonRepos
    ($PthEntries | Select-Object -Unique) | Out-File -FilePath $PthWrittenPath -Encoding utf8
    Add-CleanupEntry -Action "toolchain_write" -Name "sicknasty_script_library.pth" -TargetPath $PthWrittenPath -Package "python"
}

$PapyrusObj = [PSCustomObject]@{
    schema_version = "1.0.0"
    generated_utc  = (Get-Date).ToUniversalTime().ToString("o")
    import_paths   = $PapyrusDirs
}
$PapyrusObj | ConvertTo-Json -Depth 4 | Out-File -FilePath $PapyrusManifestPath -Encoding utf8
Add-CleanupEntry -Action "toolchain_write" -Name "papyrus_imports.json" -TargetPath $PapyrusManifestPath -Package "papyrus"

$UtcNow = (Get-Date).ToUniversalTime().ToString("o")
$Payload = [PSCustomObject]@{
    schema_version      = "1.0.0"
    generated_utc       = $UtcNow
    script_lib_dir      = $ScriptLibDir
    resource_lib_dir    = $ResourceLibDir
    tools_dir           = $ToolsDir
    xmake_root_dir      = $XmakeRootDir
    xmake_local_repo    = $XmakeLocalRepoDir
    cmake_toolchain     = $ToolchainCmakePath
    vs_props_file       = $VsPropsPath
    python_pth_file     = $PthWrittenPath
    papyrus_manifest    = $PapyrusManifestPath
    cpp_repo_count      = $CppRepos.Count
    python_repo_count   = $PythonRepos.Count
    papyrus_dir_count   = $PapyrusDirs.Count
    cpp_repositories    = $CppRepos
    python_repositories = $PythonRepos
    papyrus_directories = $PapyrusDirs
    artifacts_sha256    = @{
        cmake_toolchain  = Get-FileSha256 $ToolchainCmakePath
        vs_props_file    = Get-FileSha256 $VsPropsPath
        papyrus_manifest = Get-FileSha256 $PapyrusManifestPath
    }
}

$JsonBody = $Payload | ConvertTo-Json -Depth 6
$ManifestSha256 = [System.BitConverter]::ToString(
    [System.Security.Cryptography.SHA256]::Create().ComputeHash(
        [System.Text.Encoding]::UTF8.GetBytes($JsonBody)
    )
).Replace("-", "").ToLower()

[PSCustomObject]@{
    manifest_sha256 = $ManifestSha256
    payload         = $Payload
} | ConvertTo-Json -Depth 7 | Out-File -FilePath $SetupManifestPath -Encoding utf8

Write-Output "Toolchain wiring complete -> $SetupManifestPath"
Write-Output "C++ Repos: $($CppRepos.Count) | Python Repos: $($PythonRepos.Count) | Papyrus Dirs: $($PapyrusDirs.Count)"
Write-Output "Manifest SHA-256: $ManifestSha256"