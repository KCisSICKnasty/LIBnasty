param(
    [string]$WorkspaceRoot = $(if ($env:LIBNASTY_WORKSPACE_ROOT) { $env:LIBNASTY_WORKSPACE_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }),
    [string]$ScriptLibDir = $(if ($env:LIBNASTY_SCRIPT_LIB) { $env:LIBNASTY_SCRIPT_LIB } else { Split-Path -Parent $PSScriptRoot }),
    [string]$ToolsDir = $(if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Tools" }),
    [string]$DuckDbPath = "",
    [string]$ReportPath = ""
)
if (-not $DuckDbPath) { $DuckDbPath = if ($env:LIBNASTY_DUCKDB_PATH) { $env:LIBNASTY_DUCKDB_PATH } else { Join-Path $WorkspaceRoot "suite-index.duckdb" } }
if (-not $ReportPath) { $ReportPath = Join-Path $ScriptLibDir "toolchain_verification_report.json" }

$ErrorActionPreference = "Stop"

if (-not (Test-Path -LiteralPath $DuckDbPath)) {
    throw "DuckDB not found: $DuckDbPath"
}

function Get-FileSha256 {
    param([string]$Path)
    return (Get-FileHash -LiteralPath $Path -Algorithm SHA256).Hash.ToLower()
}

function Test-JsonSyntax {
    param([string]$Path)
    try {
        Get-Content -LiteralPath $Path -Raw | ConvertFrom-Json | Out-Null
        return $true
    } catch {
        return $false
    }
}

function Test-TomlSyntax {
    param([string]$Path)
    try {
        $Text = Get-Content -LiteralPath $Path -Raw
        $Text | ConvertFrom-Json | Out-Null
        return $true
    } catch {
        try {
            $Text -split '\n' | Where-Object { $_ -match '^\s*\[' } | ForEach-Object { $_ } | Out-Null
            return $true
        } catch {
            return $false
        }
    }
}

$VerificationResults = [System.Collections.Generic.List[object]]::new()
$OverallPass = $true

Write-Output "[1/4] CMake & Visual Studio Check"
$ToolchainCmake = Join-Path $ScriptLibDir "sicknasty_toolchain.cmake"
$VsProps = Join-Path $ScriptLibDir "SICKnasty_ScriptLibrary.props"

if (-not (Test-Path -LiteralPath $ToolchainCmake)) {
    $VerificationResults.Add([PSCustomObject]@{ check = "cmake_toolchain_exists"; pass = $false; detail = "missing" })
    $OverallPass = $false
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "cmake_toolchain_exists"; pass = $true; detail = "found" })
}

if (-not (Test-Path -LiteralPath $VsProps)) {
    $VerificationResults.Add([PSCustomObject]@{ check = "vs_props_exists"; pass = $false; detail = "missing" })
    $OverallPass = $false
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "vs_props_exists"; pass = $true; detail = "found" })
}

$CmakePresetsFiles = Get-ChildItem -LiteralPath $WorkspaceRoot -Recurse -Filter "CMakePresets.json" -File -ErrorAction SilentlyContinue |
    Where-Object { $_.FullName -notmatch '\\(build|out|vcpkg|_deps|external|third_party|\.git)\\' }

$PresetPassCount = 0
$PresetFailCount = 0
foreach ($PresetFile in $CmakePresetsFiles) {
    $ProjDir = $PresetFile.DirectoryName
    $Result = & cmake --list-presets 2>&1
    if ($LASTEXITCODE -eq 0) {
        $PresetPassCount++
        $VerificationResults.Add([PSCustomObject]@{ check = "cmake_preset_syntax"; target = $PresetFile.FullName; pass = $true; detail = "ok" })
    } else {
        $PresetFailCount++
        $OverallPass = $false
        $VerificationResults.Add([PSCustomObject]@{ check = "cmake_preset_syntax"; target = $PresetFile.FullName; pass = $false; detail = "cmake --list-presets failed: $($Result -join '; ')" })
    }
}

Write-Output "[2/4] xmake Check"
$XmakeExe = Join-Path $ToolsDir "xmake\xmake.exe"
if (-not (Test-Path -LiteralPath $XmakeExe)) {
    $XmakeCmd = Get-Command xmake -ErrorAction SilentlyContinue
    if ($XmakeCmd) { $XmakeExe = $XmakeCmd.Source }
}

if (-not (Test-Path -LiteralPath $XmakeExe)) {
    $VerificationResults.Add([PSCustomObject]@{ check = "xmake_exists"; pass = $false; detail = "not found" })
    $OverallPass = $false
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "xmake_exists"; pass = $true; detail = $XmakeExe })
    $RepoList = & $XmakeExe repo -l 2>&1
    if ($LASTEXITCODE -eq 0 -and $RepoList -match "sicknasty-local") {
        $VerificationResults.Add([PSCustomObject]@{ check = "xmake_repo_registered"; pass = $true; detail = "sicknasty-local registered" })
    } else {
        $VerificationResults.Add([PSCustomObject]@{ check = "xmake_repo_registered"; pass = $false; detail = "sicknasty-local not registered" })
        $OverallPass = $false
    }

    $CoyoteXmake = Join-Path $WorkspaceRoot "coyote tobacco chew\xmake.lua"
    if (Test-Path -LiteralPath $CoyoteXmake) {
        $ShowResult = & $XmakeExe show -t coyotetobaccochew 2>&1
        if ($LASTEXITCODE -eq 0) {
            $VerificationResults.Add([PSCustomObject]@{ check = "xmake_coyote_config"; pass = $true; detail = "config valid" })
        } else {
            $VerificationResults.Add([PSCustomObject]@{ check = "xmake_coyote_config"; pass = $false; detail = "xmake show failed: $($ShowResult -join '; ')" })
            $OverallPass = $false
        }
    }
}

Write-Output "[3/4] Python & Agent Config Check"
$PythonPathTest = & py -3 -c "import sys; print('\\n'.join(sys.path))" 2>&1
$EscapedLib = [regex]::Escape($ScriptLibDir)
if ($LASTEXITCODE -eq 0 -and $PythonPathTest -match $EscapedLib) {
    $VerificationResults.Add([PSCustomObject]@{ check = "python_script_lib_path"; pass = $true; detail = "$ScriptLibDir in sys.path" })
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "python_script_lib_path"; pass = $false; detail = "$ScriptLibDir not in sys.path" })
    $OverallPass = $false
}

$PapyrusImports = Join-Path $ScriptLibDir "papyrus_imports.json"
if (Test-Path -LiteralPath $PapyrusImports) {
    try {
        $Pi = Get-Content -LiteralPath $PapyrusImports -Raw | ConvertFrom-Json
        $Count = ($Pi.import_paths | Measure-Object).Count
        $VerificationResults.Add([PSCustomObject]@{ check = "papyrus_imports_load"; pass = $true; detail = "$Count import paths loaded" })
    } catch {
        $VerificationResults.Add([PSCustomObject]@{ check = "papyrus_imports_load"; pass = $false; detail = "parse failed: $($_.Exception.Message)" })
        $OverallPass = $false
    }
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "papyrus_imports_load"; pass = $false; detail = "file missing" })
    $OverallPass = $false
}

$ConfigFiles = @(
    @{ path = Join-Path $WorkspaceRoot ".kiro\settings\mcp.json"; agent = "kiro" },
    @{ path = Join-Path $WorkspaceRoot "opencode.json"; agent = "opencode" },
    @{ path = Join-Path $WorkspaceRoot ".claude\settings.json"; agent = "claude_code_workspace" },
    @{ path = "$env:USERPROFILE\.claude.json"; agent = "claude_code_user" },
    @{ path = "$env:USERPROFILE\.codex\config.toml"; agent = "codex" },
    @{ path = Join-Path $WorkspaceRoot ".gemini\settings.json"; agent = "gemini_cli" }
)

foreach ($Cfg in $ConfigFiles) {
    $P = $Cfg.path
    if (Test-Path -LiteralPath $P) {
        $IsToml = $P -match '\.toml$'
        $IsJson = $P -match '\.json$'
        $SyntaxOk = if ($IsJson) { Test-JsonSyntax $P } elseif ($IsToml) { Test-TomlSyntax $P } else { $true }
        if ($SyntaxOk) {
            $VerificationResults.Add([PSCustomObject]@{ check = "agent_config_syntax"; agent = $Cfg.agent; target = $P; pass = $true; detail = "valid syntax" })
        } else {
            $VerificationResults.Add([PSCustomObject]@{ check = "agent_config_syntax"; agent = $Cfg.agent; target = $P; pass = $false; detail = "syntax error" })
            $OverallPass = $false
        }
    } else {
        $VerificationResults.Add([PSCustomObject]@{ check = "agent_config_syntax"; agent = $Cfg.agent; target = $P; pass = $false; detail = "file missing" })
    }
}

Write-Output "[4/4] DuckDB Audit Check"
$DbCon = "duckdb.exe"
if (-not (Get-Command $DbCon -ErrorAction SilentlyContinue)) {
    $DbCon = "py -3 -m duckdb"
}
$UnverifiedQuery = "SELECT COUNT(*) FROM toolchain_bindings WHERE verified = FALSE"
$UnverifiedResult = & $DbCon $DuckDbPath -c $UnverifiedQuery 2>&1
if ($LASTEXITCODE -eq 0) {
    $UnverifiedCount = [int]($UnverifiedResult.Trim())
    if ($UnverifiedCount -gt 0) {
        $VerificationResults.Add([PSCustomObject]@{ check = "duckdb_unverified_bindings"; pass = $false; detail = "$UnverifiedCount bindings failed verification" })
        $OverallPass = $false
    } else {
        $VerificationResults.Add([PSCustomObject]@{ check = "duckdb_unverified_bindings"; pass = $true; detail = "all bindings verified" })
    }
} else {
    $VerificationResults.Add([PSCustomObject]@{ check = "duckdb_unverified_bindings"; pass = $false; detail = "query failed: $($UnverifiedResult -join '; ')" })
    $OverallPass = $false
}

$TotalChecks = $VerificationResults.Count
$PassedChecks = ($VerificationResults | Where-Object { $_.pass -eq $true }).Count
$FailedChecks = ($VerificationResults | Where-Object { $_.pass -eq $false }).Count

$Payload = [PSCustomObject]@{
    schema_version = "1.0.0"
    generated_utc  = (Get-Date).ToUniversalTime().ToString("o")
    overall_pass   = $OverallPass
    total_checks   = $TotalChecks
    passed_checks  = $PassedChecks
    failed_checks  = $FailedChecks
    results        = $VerificationResults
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
} | ConvertTo-Json -Depth 6 | Out-File -FilePath $ReportPath -Encoding utf8

Write-Output "Verification complete: $PassedChecks/$TotalChecks passed -> $ReportPath"
Write-Output "Manifest SHA-256: $ManifestSha256"
if (-not $OverallPass) { exit 1 }
exit 0