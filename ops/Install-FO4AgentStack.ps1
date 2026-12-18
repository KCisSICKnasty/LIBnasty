[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidateSet("All", "PythonOnly", "ReposOnly", "ManifestOnly")]
    [string]$Mode = "All",

    [Parameter(Mandatory = $false)]
    [switch]$DryRun,

    [Parameter(Mandatory = $false)]
    [string]$ToolsRoot = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "Agents" } else { Join-Path $PSScriptRoot "tools\Agents" }),

    [Parameter(Mandatory = $false)]
    [string]$ScriptLibrary = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),

    [Parameter(Mandatory = $false)]
    [string]$ResourceLibrary = $(if ($env:LIBNASTY_RESOURCE_LIBRARY) { Join-Path $env:LIBNASTY_RESOURCE_LIBRARY "AI_Agents" } else { Join-Path (Split-Path $PSScriptRoot -Parent) "Resource Library\AI_Agents" }),

    [Parameter(Mandatory = $false)]
    [string]$AuditLogCsv = $(if ($env:LIBNASTY_OUTPUTS_ROOT) { Join-Path $env:LIBNASTY_OUTPUTS_ROOT "_cleanup-log.csv" } else { Join-Path $PSScriptRoot "_cleanup-log.csv" })
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$BinDir   = Join-Path $ToolsRoot "bin"
$VenvRoot = Join-Path $ToolsRoot "venvs"
$NodeRoot = Join-Path $ToolsRoot "node"

function Write-AuditLog {
    param(
        [string]$Action,
        [string]$Target,
        [string]$Status,
        [string]$Sha256 = "N/A"
    )
    if ($DryRun) { return }
    $logDir = Split-Path -Parent $AuditLogCsv
    if (-not (Test-Path -LiteralPath $logDir)) {
        New-Item -ItemType Directory -Path $logDir -Force | Out-Null
    }
    if (-not (Test-Path -LiteralPath $AuditLogCsv)) {
        "Time,Action,Path,KeptCopy,SHA256,Result" | Out-File -FilePath $AuditLogCsv -Encoding utf8
    }
    $line = "{0},{1},`"{2}`",,{3},{4}" -f (Get-Date -Format "o"), $Action, $Target, $Sha256, $Status
    Add-Content -Path $AuditLogCsv -Value $line -Encoding utf8
}

function Ensure-Directory {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        if ($DryRun) {
            Write-Host "[DRY-RUN] Would create directory: $Path" -ForegroundColor DarkGray
        } else {
            New-Item -ItemType Directory -Path $Path -Force | Out-Null
        }
    }
}

foreach ($dir in @($ToolsRoot, $BinDir, $VenvRoot, $NodeRoot, $ScriptLibrary, $ResourceLibrary)) {
    Ensure-Directory -Path $dir
}

$PythonAgents = @(
    @{ Id = 1;  Name = "aider";           Package = "aider-chat";             Exe = "aider.exe" },
    @{ Id = 2;  Name = "goose";           Package = "goose-ai";               Exe = "goose.exe" },
    @{ Id = 6;  Name = "swe-agent";       Package = "sweagent";               Exe = "sweagent.exe" },
    @{ Id = 7;  Name = "openhands";       Package = "openhands-ai";           Exe = "openhands.exe" },
    @{ Id = 9;  Name = "mentat";          Package = "mentat";                 Exe = "mentat.exe" },
    @{ Id = 10; Name = "gpt-engineer";    Package = "gpt-engineer";           Exe = "gpte.exe" },
    @{ Id = 11; Name = "smolagents";      Package = "smolagents";             Exe = "python.exe" },
    @{ Id = 12; Name = "devon";           Package = "devon-agent";            Exe = "devon.exe" },
    @{ Id = 13; Name = "ra-aid";          Package = "ra-aid";                 Exe = "ra-aid.exe" },
    @{ Id = 14; Name = "shell-gpt";       Package = "shell-gpt";              Exe = "sgpt.exe" },
    @{ Id = 29; Name = "langgraph";       Package = "langgraph";              Exe = "python.exe" },
    @{ Id = 30; Name = "crewai";          Package = "crewai";                 Exe = "crewai.exe" },
    @{ Id = 31; Name = "autogen";         Package = "ag2";                    Exe = "python.exe" },
    @{ Id = 32; Name = "semantic-kernel"; Package = "semantic-kernel";        Exe = "python.exe" },
    @{ Id = 33; Name = "pydantic-ai";     Package = "pydantic-ai";            Exe = "python.exe" },
    @{ Id = 34; Name = "agno";            Package = "agno";                   Exe = "python.exe" },
    @{ Id = 35; Name = "llamaindex";      Package = "llama-index";            Exe = "python.exe" },
    @{ Id = 36; Name = "dspy";            Package = "dspy";                   Exe = "python.exe" },
    @{ Id = 37; Name = "metagpt";         Package = "metagpt";                Exe = "metagpt.exe" },
    @{ Id = 38; Name = "camel-ai";        Package = "camel-ai";               Exe = "python.exe" },
    @{ Id = 39; Name = "openai-agents";   Package = "openai-agents";          Exe = "python.exe" },
    @{ Id = 44; Name = "qodo-cover";      Package = "qodo-cover";             Exe = "cover-agent.exe" },
    @{ Id = 50; Name = "browser-use";     Package = "browser-use playwright"; Exe = "python.exe" }
)

$NodeAgents = @(
    @{ Id = 3;  Name = "cline-cli";       Pkg = "cline";               Shim = "cline.cmd" },
    @{ Id = 4;  Name = "kilocode-cli";    Pkg = "@kilocode/cli";       Shim = "kilocode.cmd" },
    @{ Id = 5;  Name = "plandex";         Pkg = "plandex";             Shim = "plandex.cmd" },
    @{ Id = 8;  Name = "forgecode";       Pkg = "forgecode";           Shim = "forge.cmd" },
    @{ Id = 15; Name = "fabric";          Pkg = "fabric-ai";           Shim = "fabric.cmd" },
    @{ Id = 40; Name = "mastra";          Pkg = "mastra";              Shim = "mastra.cmd" }
)

$GitRepos = @(
    @{ Id = 26; Name = "Void-Editor";     Url = "https://github.com/voideditor/void.git" },
    @{ Id = 27; Name = "PearAI";          Url = "https://github.com/trypear/pearai-app.git" },
    @{ Id = 41; Name = "BlenderGPT";      Url = "https://github.com/gd3kr/BlenderGPT.git" },
    @{ Id = 42; Name = "GhidraMCP";       Url = "https://github.com/LaurieWired/GhidraMCP.git" },
    @{ Id = 43; Name = "r2ai";            Url = "https://github.com/radareorg/r2ai.git" },
    @{ Id = 45; Name = "TabbyML";         Url = "https://github.com/TabbyML/tabby.git" },
    @{ Id = 47; Name = "n8n";             Url = "https://github.com/n8n-io/n8n.git" },
    @{ Id = 48; Name = "Dify";            Url = "https://github.com/langgenius/dify.git" },
    @{ Id = 49; Name = "Botpress";        Url = "https://github.com/botpress/botpress.git" },
    @{ Id = 52; Name = "Rasa";            Url = "https://github.com/RasaHQ/rasa.git" }
)

$IdeExtensions = @(
    @{ Id = 18; Name = "Roo Code";         ExtId = "RooVeterinaryInc.roo-cline" },
    @{ Id = 19; Name = "Continue";         ExtId = "Continue.continue" },
    @{ Id = 21; Name = "GitHub Copilot";   ExtId = "GitHub.copilot-chat" },
    @{ Id = 22; Name = "Amazon Q";         ExtId = "AmazonWebServices.amazon-q-vscode" },
    @{ Id = 23; Name = "Sourcegraph Cody"; ExtId = "Sourcegraph.cody-ai" },
    @{ Id = 24; Name = "Augment Code";     ExtId = "augment.vscode-augment" }
)

$DesktopApps = @(
    @{ Id = 16; Name = "Cursor";          WingetId = "Anysphere.Cursor";       Url = "https://cursor.com" },
    @{ Id = 17; Name = "Windsurf";        WingetId = "Codeium.Windsurf";       Url = "https://windsurf.com" },
    @{ Id = 20; Name = "Zed";             WingetId = "ZedIndustries.Zed";      Url = "https://zed.dev" },
    @{ Id = 25; Name = "Trae";            WingetId = "ByteDance.Trae";         Url = "https://trae.ai" },
    @{ Id = 28; Name = "JetBrains Junie"; WingetId = "JetBrains.Toolbox";       Url = "https://www.jetbrains.com/junie/" },
    @{ Id = 46; Name = "Jan";             WingetId = "Jan.Jan";                Url = "https://jan.ai" },
    @{ Id = 51; Name = "LM Studio";       WingetId = "ElementLabs.LMStudio";   Url = "https://lmstudio.ai" }
)

Write-Host "=== FO4 Multi-Agent Stack Installer (Mode=$Mode, DryRun=$DryRun) ===" -ForegroundColor Cyan

if ($Mode -in @("All", "PythonOnly")) {
    Write-Host "`n[Phase A] Provisioning isolated Python agent environments in $VenvRoot..." -ForegroundColor Yellow
    foreach ($agent in $PythonAgents) {
        $venvPath  = Join-Path $VenvRoot $agent.Name
        $shimPath  = Join-Path $BinDir "$($agent.Name).cmd"
        $targetExe = Join-Path $venvPath "Scripts\$($agent.Exe)"

        if ($DryRun) {
            Write-Host "  [DRY-RUN] [$($agent.Id)] venv=$venvPath | pip install $($agent.Package) -> shim=$shimPath"
            continue
        }

        Write-Host "  -> Installing [$($agent.Id)] $($agent.Name) ($($agent.Package))..." -ForegroundColor Gray
        if (-not (Test-Path -LiteralPath $venvPath)) {
            & py -3 -m venv $venvPath
        }
        $pipExe  = Join-Path $venvPath "Scripts\pip.exe"
        $pkgList = $agent.Package -split "\s+"
        & $pipExe install --quiet --upgrade pip @pkgList

        if (Test-Path -LiteralPath $targetExe) {
            $shimContent = "@echo off`r`n`"$targetExe`" %*`r`n"
            Set-Content -Path $shimPath -Value $shimContent -Encoding ascii
            $hash = (Get-FileHash -Path $shimPath -Algorithm SHA256).Hash
            Write-AuditLog -Action "INSTALL_PY_AGENT" -Target $shimPath -Status "OK" -Sha256 $hash
        } else {
            Write-Warning "  [WARN] Expected executable not found for $($agent.Name): $targetExe"
            Write-AuditLog -Action "INSTALL_PY_AGENT" -Target $agent.Name -Status "WARN_NO_EXE"
        }
    }
}

if ($Mode -eq "All") {
    Write-Host "`n[Phase B] Provisioning Node CLI agents in $NodeRoot..." -ForegroundColor Yellow
    $npmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if ($npmCmd) {
        foreach ($na in $NodeAgents) {
            if ($DryRun) {
                Write-Host "  [DRY-RUN] [$($na.Id)] npm install --prefix $NodeRoot $($na.Pkg)"
                continue
            }
            Write-Host "  -> Installing [$($na.Id)] $($na.Name) ($($na.Pkg))..." -ForegroundColor Gray
            & npm.cmd install --silent --prefix $NodeRoot $na.Pkg
            $nodeShim = Join-Path $NodeRoot "node_modules\.bin\$($na.Shim)"
            $binShim  = Join-Path $BinDir $na.Shim
            if (Test-Path -LiteralPath $nodeShim) {
                Copy-Item -Path $nodeShim -Destination $binShim -Force
                $hash = (Get-FileHash -Path $binShim -Algorithm SHA256).Hash
                Write-AuditLog -Action "INSTALL_NODE_AGENT" -Target $binShim -Status "OK" -Sha256 $hash
            }
        }
    } else {
        Write-Warning "  [SKIP] npm.cmd not found on PATH; skipping Node CLI agents."
    }
}

if ($Mode -in @("All", "ReposOnly")) {
    Write-Host "`n[Phase C] Cloning open-source agent repos into $ResourceLibrary..." -ForegroundColor Yellow
    $gitCmd = Get-Command git.exe -ErrorAction SilentlyContinue
    if ($gitCmd) {
        foreach ($repo in $GitRepos) {
            $repoDest = Join-Path $ResourceLibrary $repo.Name
            if ($DryRun) {
                Write-Host "  [DRY-RUN] [$($repo.Id)] git clone --depth 1 $($repo.Url) -> $repoDest"
                continue
            }
            if (Test-Path -LiteralPath $repoDest) {
                Write-Host "  -> Updating [$($repo.Id)] $($repo.Name)..." -ForegroundColor Gray
                & git.exe -C $repoDest pull --ff-only --quiet
                Write-AuditLog -Action "UPDATE_REPO" -Target $repoDest -Status "OK"
            } else {
                Write-Host "  -> Cloning [$($repo.Id)] $($repo.Name)..." -ForegroundColor Gray
                & git.exe clone --depth 1 --quiet $repo.Url $repoDest
                Write-AuditLog -Action "CLONE_REPO" -Target $repoDest -Status "OK"
            }
        }
    } else {
        Write-Warning "  [SKIP] git.exe not found on PATH; skipping repository clones."
    }
}

if ($Mode -eq "All") {
    Write-Host "`n[Phase D] Installing VS Code extensions (if 'code' is on PATH)..." -ForegroundColor Yellow
    $codeCmd = Get-Command code.cmd -ErrorAction SilentlyContinue
    if ($codeCmd) {
        foreach ($ext in $IdeExtensions) {
            if ($DryRun) {
                Write-Host "  [DRY-RUN] [$($ext.Id)] code --install-extension $($ext.ExtId)"
                continue
            }
            Write-Host "  -> Installing extension [$($ext.Id)] $($ext.Name) ($($ext.ExtId))..." -ForegroundColor Gray
            & code.cmd --install-extension $ext.ExtId --force | Out-Null
            Write-AuditLog -Action "INSTALL_VSCODE_EXT" -Target $ext.ExtId -Status "OK"
        }
    } else {
        Write-Host "  [INFO] 'code.cmd' not detected on PATH; skipping VS Code extension installs." -ForegroundColor DarkGray
    }
}

$RegistryPath = Join-Path $ScriptLibrary "ai_agents_50_registry.json"
$ManifestObj = [ordered]@{
    schema_version   = "1.0.0"
    generated_utc    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    bin_dir          = $BinDir
    venv_root        = $VenvRoot
    resource_library = $ResourceLibrary
    python_agents    = $PythonAgents
    node_agents      = $NodeAgents
    git_repositories = $GitRepos
    ide_extensions   = $IdeExtensions
    desktop_apps     = $DesktopApps
}

if (-not $DryRun) {
    $ManifestObj | ConvertTo-Json -Depth 6 | Out-File -FilePath $RegistryPath -Encoding utf8
    $regHash = (Get-FileHash -Path $RegistryPath -Algorithm SHA256).Hash
    Write-AuditLog -Action "WRITE_REGISTRY" -Target $RegistryPath -Status "OK" -Sha256 $regHash
    Write-Host "`n[DONE] Registry written to: $RegistryPath (SHA256=$regHash)" -ForegroundColor Green
    Write-Host "[NEXT] Add '$BinDir' to your User PATH to invoke any CLI agent from any terminal." -ForegroundColor Cyan
} else {
    Write-Host "`n[DRY-RUN] Would write registry: $RegistryPath" -ForegroundColor DarkGray
    Write-Host "[DRY-RUN COMPLETE] No files or packages were modified." -ForegroundColor Cyan
}
