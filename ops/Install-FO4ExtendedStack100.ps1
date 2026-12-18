[CmdletBinding()]
param(
    [Parameter(Mandatory = $false)]
    [ValidateSet("All", "PythonOnly", "NodeOnly", "WingetOnly", "ReposOnly", "ManifestOnly")]
    [string]$Mode = "All",

    [Parameter(Mandatory = $false)]
    [switch]$DryRun,

    [Parameter(Mandatory = $false)]
    [string]$ToolsRoot = $(if ($env:LIBNASTY_TOOLS_ROOT) { Join-Path $env:LIBNASTY_TOOLS_ROOT "Extended100" } else { Join-Path $PSScriptRoot "tools\Extended100" }),

    [Parameter(Mandatory = $false)]
    [string]$ScriptLibrary = $(if ($env:LIBNASTY_SCRIPT_LIBRARY) { $env:LIBNASTY_SCRIPT_LIBRARY } else { Split-Path $PSScriptRoot -Parent }),

    [Parameter(Mandatory = $false)]
    [string]$ResourceLibrary = $(if ($env:LIBNASTY_RESOURCE_LIBRARY) { Join-Path $env:LIBNASTY_RESOURCE_LIBRARY "Extended100_Repos" } else { Join-Path (Split-Path $PSScriptRoot -Parent) "Resource Library\Extended100_Repos" }),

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

$PythonTools = @(
    @{ Id = 104; Name = "litellm";           Package = "litellm[proxy]";           Exe = "litellm.exe" },
    @{ Id = 105; Name = "qwen-agent";        Package = "qwen-agent";               Exe = "python.exe" },
    @{ Id = 108; Name = "taskweaver";        Package = "taskweaver";               Exe = "python.exe" },
    @{ Id = 109; Name = "agentops";          Package = "agentops";                 Exe = "python.exe" },
    @{ Id = 111; Name = "inspect-ai";        Package = "inspect-ai";               Exe = "inspect.exe" },
    @{ Id = 113; Name = "fastmcp";           Package = "fastmcp";                  Exe = "fastmcp.exe" },
    @{ Id = 115; Name = "mcp-server-git";    Package = "mcp-server-git";           Exe = "mcp-server-git.exe" },
    @{ Id = 116; Name = "mcp-server-sqlite"; Package = "mcp-server-sqlite";        Exe = "mcp-server-sqlite.exe" },
    @{ Id = 117; Name = "mcp-server-fetch";  Package = "mcp-server-fetch";         Exe = "mcp-server-fetch.exe" },
    @{ Id = 126; Name = "mcp-server-qdrant"; Package = "mcp-server-qdrant";        Exe = "mcp-server-qdrant.exe" },
    @{ Id = 130; Name = "gitingest";         Package = "gitingest";                Exe = "gitingest.exe" },
    @{ Id = 131; Name = "llm-cli";           Package = "llm";                      Exe = "llm.exe" },
    @{ Id = 134; Name = "gptme";             Package = "gptme";                    Exe = "gptme.exe" },
    @{ Id = 135; Name = "open-interpreter";  Package = "open-interpreter";         Exe = "interpreter.exe" },
    @{ Id = 137; Name = "tree-sitter";       Package = "tree-sitter tree-sitter-cpp tree-sitter-c-sharp"; Exe = "python.exe" },
    @{ Id = 140; Name = "lief";              Package = "lief";                     Exe = "python.exe" },
    @{ Id = 145; Name = "binwalk";           Package = "binwalk";                  Exe = "binwalk.exe" },
    @{ Id = 147; Name = "kaitai";            Package = "kaitaistruct";             Exe = "python.exe" },
    @{ Id = 151; Name = "meson";             Package = "meson";                    Exe = "meson.exe" },
    @{ Id = 158; Name = "open3d";            Package = "open3d";                   Exe = "open3d.exe" },
    @{ Id = 159; Name = "trimesh";           Package = "trimesh[easy]";            Exe = "python.exe" },
    @{ Id = 160; Name = "pygltflib";         Package = "pygltflib";                Exe = "python.exe" },
    @{ Id = 174; Name = "fonttools";         Package = "fonttools";                Exe = "ttx.exe" },
    @{ Id = 177; Name = "ffmpeg-normalize";  Package = "ffmpeg-normalize";         Exe = "ffmpeg-normalize.exe" },
    @{ Id = 181; Name = "sherpa-onnx";       Package = "sherpa-onnx";              Exe = "python.exe" },
    @{ Id = 183; Name = "visidata";          Package = "visidata";                 Exe = "vd.exe" },
    @{ Id = 192; Name = "pre-commit";        Package = "pre-commit";               Exe = "pre-commit.exe" },
    @{ Id = 199; Name = "uv";                Package = "uv";                       Exe = "uv.exe" },
    @{ Id = 200; Name = "pipx";              Package = "pipx";                     Exe = "pipx.exe" }
)

$NodeTools = @(
    @{ Id = 110; Name = "promptfoo";               Pkg = "promptfoo";                                        Shim = "promptfoo.cmd" },
    @{ Id = 112; Name = "mcp-inspector";           Pkg = "@modelcontextprotocol/inspector";                  Shim = "mcp-inspector.cmd" },
    @{ Id = 114; Name = "mcp-filesystem";          Pkg = "@modelcontextprotocol/server-filesystem";          Shim = "mcp-server-filesystem.cmd" },
    @{ Id = 118; Name = "mcp-memory";              Pkg = "@modelcontextprotocol/server-memory";              Shim = "mcp-server-memory.cmd" },
    @{ Id = 119; Name = "mcp-sequential-thinking"; Pkg = "@modelcontextprotocol/server-sequential-thinking"; Shim = "mcp-server-sequential-thinking.cmd" },
    @{ Id = 120; Name = "desktop-commander-mcp";   Pkg = "@wonderwhy-er/desktop-commander";                  Shim = "desktop-commander.cmd" },
    @{ Id = 129; Name = "repomix";                 Pkg = "repomix";                                          Shim = "repomix.cmd" },
    @{ Id = 136; Name = "ast-grep";                Pkg = "@ast-grep/cli";                                    Shim = "sg.cmd" },
    @{ Id = 156; Name = "gltf-transform";          Pkg = "@gltf-transform/cli";                              Shim = "gltf-transform.cmd" },
    @{ Id = 188; Name = "mermaid-cli";             Pkg = "@mermaid-js/mermaid-cli";                          Shim = "mmdc.cmd" }
)

$WingetTools = @(
    @{ Id = 101; Name = "Ollama";         WingetId = "Ollama.Ollama" },
    @{ Id = 128; Name = "code2prompt";    WingetId = "mufeedvh.code2prompt" },
    @{ Id = 132; Name = "mods";           WingetId = "charmbracelet.mods" },
    @{ Id = 133; Name = "aichat";         WingetId = "sigoden.aichat" },
    @{ Id = 138; Name = "Rizin";          WingetId = "Rizin.Rizin" },
    @{ Id = 148; Name = "hexyl";          WingetId = "sharkdp.hexyl" },
    @{ Id = 150; Name = "xmake";          WingetId = "xmake-io.xmake" },
    @{ Id = 152; Name = "Cppcheck";       WingetId = "Cppcheck.Cppcheck" },
    @{ Id = 154; Name = "sccache";        WingetId = "Mozilla.sccache" },
    @{ Id = 155; Name = "Doxygen";        WingetId = "DimitriVanHeesch.Doxygen" },
    @{ Id = 161; Name = "KTX-Software";   WingetId = "KhronosGroup.KTX-Software" },
    @{ Id = 162; Name = "Compressonator"; WingetId = "AMD.Compressonator" },
    @{ Id = 165; Name = "GMIC";           WingetId = "GMIC.GMIC" },
    @{ Id = 167; Name = "ExifTool";       WingetId = "OliverBetz.ExifTool" },
    @{ Id = 172; Name = "RenderDoc";      WingetId = "BaldurKarlsson.RenderDoc" },
    @{ Id = 180; Name = "eSpeak-NG";      WingetId = "eSpeak-NG.eSpeak-NG" },
    @{ Id = 182; Name = "DuckDB";         WingetId = "DuckDB.cli" },
    @{ Id = 184; Name = "Miller";         WingetId = "JohnKercher.Miller" },
    @{ Id = 185; Name = "yq";             WingetId = "MikeFarah.yq" },
    @{ Id = 187; Name = "Graphviz";       WingetId = "Graphviz.Graphviz" },
    @{ Id = 189; Name = "watchexec";      WingetId = "watchexec.watchexec" },
    @{ Id = 191; Name = "Task";           WingetId = "Task.Task" },
    @{ Id = 193; Name = "Gitleaks";       WingetId = "Gitleaks.Gitleaks" },
    @{ Id = 194; Name = "Trivy";          WingetId = "AquaSecurity.Trivy" },
    @{ Id = 195; Name = "Rclone";         WingetId = "Rclone.Rclone" },
    @{ Id = 196; Name = "Restic";         WingetId = "restic.restic" },
    @{ Id = 197; Name = "Zstandard";      WingetId = "Facebook.Zstandard" },
    @{ Id = 198; Name = "aria2";          WingetId = "aria2.aria2" }
)

$GitRepos = @(
    @{ Id = 102; Name = "llama.cpp";       Url = "https://github.com/ggml-org/llama.cpp.git" },
    @{ Id = 103; Name = "vllm";            Url = "https://github.com/vllm-project/vllm.git" },
    @{ Id = 106; Name = "AutoGPT";         Url = "https://github.com/Significant-Gravitas/AutoGPT.git" },
    @{ Id = 107; Name = "SuperAGI";        Url = "https://github.com/TransformerOptimus/SuperAGI.git" },
    @{ Id = 121; Name = "Windows-MCP";     Url = "https://github.com/CursorTouch/Windows-MCP.git" },
    @{ Id = 122; Name = "blender-mcp";     Url = "https://github.com/ahujasid/blender-mcp.git" },
    @{ Id = 123; Name = "ida-pro-mcp";     Url = "https://github.com/mrexodia/ida-pro-mcp.git" },
    @{ Id = 124; Name = "MCP-BinaryNinja"; Url = "https://github.com/MCP-BinaryNinja/mcp-server-binaryninja.git" },
    @{ Id = 127; Name = "ast-grep-mcp";    Url = "https://github.com/ast-grep/ast-grep-mcp.git" },
    @{ Id = 139; Name = "radare2";         Url = "https://github.com/radareorg/radare2.git" },
    @{ Id = 146; Name = "fq";              Url = "https://github.com/wader/fq.git" },
    @{ Id = 157; Name = "meshoptimizer";   Url = "https://github.com/zeux/meshoptimizer.git" },
    @{ Id = 164; Name = "OpenImageIO";     Url = "https://github.com/AcademySoftwareFoundation/OpenImageIO.git" },
    @{ Id = 169; Name = "whitebox-tools";  Url = "https://github.com/jblindsay/whitebox-tools.git" },
    @{ Id = 178; Name = "audiowaveform";   Url = "https://github.com/bbc/audiowaveform.git" }
)

Write-Host "=== FO4 Extended 100-Tool & Agent Installer (Mode=$Mode, DryRun=$DryRun) ===" -ForegroundColor Cyan

if ($Mode -in @("All", "PythonOnly")) {
    Write-Host "`n[Phase A] Provisioning isolated Python environments in $VenvRoot..." -ForegroundColor Yellow
    $uvCmd = Get-Command uv.exe -ErrorAction SilentlyContinue
    foreach ($tool in $PythonTools) {
        $venvPath  = Join-Path $VenvRoot $tool.Name
        $shimPath  = Join-Path $BinDir "$($tool.Name).cmd"
        $targetExe = Join-Path $venvPath "Scripts\$($tool.Exe)"

        if ($DryRun) {
            Write-Host "  [DRY-RUN] [$($tool.Id)] venv=$venvPath | install $($tool.Package) -> shim=$shimPath"
            continue
        }

        Write-Host "  -> Installing [$($tool.Id)] $($tool.Name) ($($tool.Package))..." -ForegroundColor Gray
        if (-not (Test-Path -LiteralPath $venvPath)) {
            if ($uvCmd) {
                & uv.exe venv --quiet $venvPath
            } else {
                & py -3 -m venv $venvPath
            }
        }

        $pkgList = $tool.Package -split "\s+"
        if ($uvCmd) {
            $pyExe = Join-Path $venvPath "Scripts\python.exe"
            & uv.exe pip install --quiet --python $pyExe @pkgList
        } else {
            $pipExe = Join-Path $venvPath "Scripts\pip.exe"
            & $pipExe install --quiet --upgrade pip @pkgList
        }

        if (Test-Path -LiteralPath $targetExe) {
            $shimContent = "@echo off`r`n`"$targetExe`" %*`r`n"
            Set-Content -Path $shimPath -Value $shimContent -Encoding ascii
            $hash = (Get-FileHash -Path $shimPath -Algorithm SHA256).Hash
            Write-AuditLog -Action "INSTALL_PY_TOOL" -Target $shimPath -Status "OK" -Sha256 $hash
        } else {
            Write-Warning "  [WARN] Expected executable not found for $($tool.Name): $targetExe"
            Write-AuditLog -Action "INSTALL_PY_TOOL" -Target $tool.Name -Status "WARN_NO_EXE"
        }
    }
}

if ($Mode -in @("All", "NodeOnly")) {
    Write-Host "`n[Phase B] Provisioning Node MCP servers & CLIs in $NodeRoot..." -ForegroundColor Yellow
    $npmCmd = Get-Command npm.cmd -ErrorAction SilentlyContinue
    if ($npmCmd) {
        foreach ($nt in $NodeTools) {
            if ($DryRun) {
                Write-Host "  [DRY-RUN] [$($nt.Id)] npm install --prefix $NodeRoot $($nt.Pkg)"
                continue
            }
            Write-Host "  -> Installing [$($nt.Id)] $($nt.Name) ($($nt.Pkg))..." -ForegroundColor Gray
            & npm.cmd install --silent --prefix $NodeRoot $nt.Pkg
            $nodeShim = Join-Path $NodeRoot "node_modules\.bin\$($nt.Shim)"
            $binShim  = Join-Path $BinDir $nt.Shim
            if (Test-Path -LiteralPath $nodeShim) {
                Copy-Item -Path $nodeShim -Destination $binShim -Force
                $hash = (Get-FileHash -Path $binShim -Algorithm SHA256).Hash
                Write-AuditLog -Action "INSTALL_NODE_TOOL" -Target $binShim -Status "OK" -Sha256 $hash
            }
        }
    } else {
        Write-Warning "  [SKIP] npm.cmd not found on PATH; skipping Node tools."
    }
}

if ($Mode -in @("All", "WingetOnly")) {
    Write-Host "`n[Phase C] Installing native CLI binaries via winget..." -ForegroundColor Yellow
    $wingetCmd = Get-Command winget.exe -ErrorAction SilentlyContinue
    if ($wingetCmd) {
        foreach ($wt in $WingetTools) {
            if ($DryRun) {
                Write-Host "  [DRY-RUN] [$($wt.Id)] winget install --id $($wt.WingetId) --silent --accept-package-agreements --accept-source-agreements"
                continue
            }
            Write-Host "  -> Installing [$($wt.Id)] $($wt.Name) ($($wt.WingetId))..." -ForegroundColor Gray
            & winget.exe install --id $wt.WingetId --silent --accept-package-agreements --accept-source-agreements | Out-Null
            Write-AuditLog -Action "INSTALL_WINGET_CLI" -Target $wt.WingetId -Status "OK"
        }
    } else {
        Write-Warning "  [SKIP] winget.exe not found on PATH; skipping winget installs."
    }
}

if ($Mode -in @("All", "ReposOnly")) {
    Write-Host "`n[Phase D] Cloning open-source repositories into $ResourceLibrary..." -ForegroundColor Yellow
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

$RegistryPath = Join-Path $ScriptLibrary "extended_100_agents_clis_registry.json"
$ManifestObj = [ordered]@{
    schema_version   = "1.0.0"
    generated_utc    = (Get-Date).ToUniversalTime().ToString("yyyy-MM-ddTHH:mm:ssZ")
    bin_dir          = $BinDir
    venv_root        = $VenvRoot
    node_root        = $NodeRoot
    resource_library = $ResourceLibrary
    python_tools     = $PythonTools
    node_tools       = $NodeTools
    winget_tools     = $WingetTools
    git_repositories = $GitRepos
}

if (-not $DryRun) {
    $ManifestObj | ConvertTo-Json -Depth 6 | Out-File -FilePath $RegistryPath -Encoding utf8
    $regHash = (Get-FileHash -Path $RegistryPath -Algorithm SHA256).Hash
    Write-AuditLog -Action "WRITE_REGISTRY" -Target $RegistryPath -Status "OK" -Sha256 $regHash
    Write-Host "`n[DONE] Registry written to: $RegistryPath (SHA256=$regHash)" -ForegroundColor Green
    Write-Host "[NEXT] Add '$BinDir' to your User PATH to invoke any shimmed tool from any terminal." -ForegroundColor Cyan
} else {
    Write-Host "`n[DRY-RUN] Would write registry: $RegistryPath" -ForegroundColor DarkGray
    Write-Host "[DRY-RUN COMPLETE] No files or packages were modified." -ForegroundColor Cyan
}
