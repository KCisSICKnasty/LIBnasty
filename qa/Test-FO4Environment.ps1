[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [string]$OutJson = ""
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

function Test-CommandInfo {
    param([string]$Name)
    $cmd = Get-Command -Name $Name -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($null -eq $cmd) {
        return [PSCustomObject]@{
            Command = $Name
            Found   = $false
            Path    = "MISSING"
            Version = ""
        }
    }

    $resolvedPath = $cmd.Name
    if ($cmd.PSObject.Properties['Source'] -and $cmd.Source) {
        $resolvedPath = $cmd.Source
    } elseif ($cmd.PSObject.Properties['Path'] -and $cmd.Path) {
        $resolvedPath = $cmd.Path
    }

    $verString = ""
    try {
        switch -Regex ($Name.ToLower()) {
            "^(py|python|python3)$" {
                $verString = (& $resolvedPath -3 --version 2>&1 | Select-Object -First 1)
                if (-not $verString) { $verString = (& $resolvedPath --version 2>&1 | Select-Object -First 1) }
            }
            "^(uv|node|npm|git|winget|gh|just|task|wsl|pwsh)$" {
                $verString = (& $resolvedPath --version 2>&1 | Select-Object -First 1)
            }
        }
    } catch {
        $verString = ""
    }

    return [PSCustomObject]@{
        Command = $Name
        Found   = $true
        Path    = $resolvedPath
        Version = [string]$verString
    }
}

$UserPathRaw     = [Environment]::GetEnvironmentVariable("Path", "User")
$MachinePathRaw  = [Environment]::GetEnvironmentVariable("Path", "Machine")
$UserPathEntries = @($UserPathRaw -split ";" | Where-Object { -not [string]::IsNullOrWhiteSpace($_) })

$WorkspaceRoot = if ($env:LIBNASTY_WORKSPACE_ROOT) { $env:LIBNASTY_WORKSPACE_ROOT } else { Split-Path -Parent (Split-Path -Parent $PSScriptRoot) }
$ScriptLibDir = if ($env:LIBNASTY_SCRIPT_LIB) { $env:LIBNASTY_SCRIPT_LIB } else { Split-Path -Parent $PSScriptRoot }
$ToolsDir = if ($env:LIBNASTY_TOOLS_ROOT) { $env:LIBNASTY_TOOLS_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Tools" }

$ExpectedPathDirs = @(
    $WorkspaceRoot,
    $ToolsDir,
    (Join-Path $ToolsDir "Agents\bin"),
    (Join-Path $ToolsDir "Extended100\bin"),
    $ScriptLibDir
)

$PathChecks = foreach ($dir in $ExpectedPathDirs) {
    $inUser    = $UserPathEntries -contains $dir
    $inProcess = ($env:Path -split ";") -contains $dir
    $exists    = Test-Path -LiteralPath $dir
    [PSCustomObject]@{
        Directory  = $dir
        Exists     = $exists
        InUserPath = $inUser
        InSession  = $inProcess
    }
}

$CoreCommands = @("py", "python3", "uv", "node", "npm", "git", "winget", "wsl", "pwsh", "gh", "just", "task")
$RuntimeChecks = foreach ($c in $CoreCommands) {
    Test-CommandInfo -Name $c
}

$RegistryFiles = @(
    (Join-Path $WorkspaceRoot "tools.json"),
    (Join-Path $WorkspaceRoot "resolve_tools.py"),
    (Join-Path $WorkspaceRoot "Resolve-FO4Tools.ps1"),
    (Join-Path $WorkspaceRoot "Justfile"),
    (Join-Path $WorkspaceRoot "Taskfile.yml"),
    (Join-Path $WorkspaceRoot "AGENTS.md"),
    (Join-Path $WorkspaceRoot "Install-FO4AgentStack.ps1"),
    (Join-Path $WorkspaceRoot "Install-FO4ExtendedStack100.ps1"),
    (Join-Path $WorkspaceRoot "audit_paladin_fcomic_batch.py"),
    (Join-Path $WorkspaceRoot "Invoke-SweepBatchAudit.ps1"),
    (Join-Path $WorkspaceRoot "suite_audit_summary.py"),
    (Join-Path $WorkspaceRoot "esl_formid_audit_agent.py"),
    (Join-Path $ScriptLibDir "catalog.json"),
    (Join-Path $ScriptLibDir "fetch_cc0_assets.py"),
    (Join-Path $ScriptLibDir "cc0_to_fo4_dds.py"),
    (Join-Path $ScriptLibDir "nif_path_audit.py"),
    (Join-Path $ScriptLibDir "ai_agents_50_registry.json"),
    (Join-Path $ScriptLibDir "extended_100_agents_clis_registry.json")
)

$RegistryChecks = foreach ($rf in $RegistryFiles) {
    $exists = Test-Path -LiteralPath $rf
    $meta   = ""
    $sha    = ""

    if ($exists) {
        try {
            $sha = (Get-FileHash -LiteralPath $rf -Algorithm SHA256).Hash.Substring(0, 12) + "..."
        } catch {
            $sha = "ERR"
        }

        if ($rf.EndsWith(".json")) {
            try {
                $parsed = Get-Content -LiteralPath $rf -Raw -Encoding utf8 | ConvertFrom-Json
                if ($rf.EndsWith("tools.json")) {
                    $toolsProp = $parsed.PSObject.Properties['tools']
                    $gameProp  = $parsed.PSObject.Properties['game']
                    $toolCount = 0
                    if ($toolsProp) { $toolCount = @($toolsProp.Value.PSObject.Properties).Count }
                    $wsCount = 0
                    if ($gameProp) {
                        $wsProp = $gameProp.Value.PSObject.Properties['workspaces']
                        if ($wsProp) { $wsCount = @($wsProp.Value.PSObject.Properties).Count }
                    }
                    $meta = "schema=$($parsed.schema_version); tools=$toolCount; workspaces=$wsCount"
                } elseif ($rf.EndsWith("catalog.json")) {
                    $entryProp = $parsed.PSObject.Properties['entries']
                    if ($parsed -is [System.Array]) {
                        $meta = "entries=$($parsed.Count)"
                    } elseif ($entryProp) {
                        $meta = "entries=$(@($entryProp.Value).Count)"
                    } else {
                        $meta = "entries=$(@($parsed.PSObject.Properties).Count)"
                    }
                } elseif ($parsed.PSObject.Properties['schema_version']) {
                    $meta = "schema=$($parsed.schema_version)"
                }
            } catch {
                $meta = "JSON_PARSE_WARN"
            }
        }
    }

    [PSCustomObject]@{
        File   = $rf
        Exists = $exists
        Info   = $meta
        SHA256 = $sha
    }
}

Write-Host "=== FO4 Modding & Multi-Agent Environment Check ===" -ForegroundColor Cyan

Write-Host "`n[1] User PATH Key Directories ($($UserPathEntries.Count) total entries in User PATH):" -ForegroundColor Yellow
$PathChecks | Format-Table -AutoSize

Write-Host "[2] Core Runtimes & CLI Tools:" -ForegroundColor Yellow
$RuntimeChecks | Format-Table -AutoSize

Write-Host "[3] Toolchains, Registries & Scripts ($WorkspaceRoot & $ScriptLibDir):" -ForegroundColor Yellow
$RegistryChecks | Format-Table -AutoSize

if (-not [string]::IsNullOrWhiteSpace($OutJson)) {
    $report = [ordered]@{
        checked_utc      = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
        user_path_count  = $UserPathEntries.Count
        machine_path_raw = $MachinePathRaw
        path_checks      = $PathChecks
        runtime_checks   = $RuntimeChecks
        registry_checks  = $RegistryChecks
    }
    $outParent = Split-Path -Parent $OutJson
    if ($outParent -and (-not (Test-Path -LiteralPath $outParent))) {
        New-Item -ItemType Directory -Path $outParent -Force | Out-Null
    }
    $report | ConvertTo-Json -Depth 5 | Out-File -FilePath $OutJson -Encoding utf8
    Write-Host "[SAVED] JSON report written to: $OutJson" -ForegroundColor Green
}
