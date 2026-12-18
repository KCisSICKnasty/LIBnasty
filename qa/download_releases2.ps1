$ErrorActionPreference = "Continue"

function Download-ReleaseAssets {
    param(
        [string]$Repo,
        [string]$TargetDir,
        [string[]]$Extensions = @('.exe', '.dmg', '.AppImage', '.deb', '.rpm', '.msi', '.zip', '.tar.gz', '.vsix', '.whl', '.tar.gz'),
        [int]$MaxSizeMB = 100
    )
    
    Write-Host "Processing $Repo..."
    $url = "https://api.github.com/repos/$Repo/releases/latest"
    try {
        $release = Invoke-RestMethod -Uri $url -Headers @{'Accept'='application/vnd.github.v3+json'}
        Write-Host "  Latest release: $($release.tag_name)"
        
        foreach ($asset in $release.assets) {
            $matched = $false
            foreach ($ext in $Extensions) {
                if ($asset.name -like "*$ext") { $matched = $true; break }
            }
            if ($matched) {
                $sizeMB = [math]::round($asset.size/1MB, 1)
                if ($sizeMB -gt $MaxSizeMB) {
                    Write-Host "  SKIPPING (too large): $($asset.name) ($sizeMB MB)"
                    continue
                }
                $out = Join-Path $TargetDir $asset.name
                Write-Host "  Downloading: $($asset.name) ($sizeMB MB)"
                try {
                    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $out -ErrorAction Stop
                    Write-Host "    OK"
                } catch {
                    Write-Host "    FAILED: $($_.Exception.Message)"
                }
            }
        }
    } catch {
        Write-Host "  FAILED to get release: $($_.Exception.Message)"
    }
}

$SourcesRoot = if ($env:LIBNASTY_SOURCES_ROOT) { $env:LIBNASTY_SOURCES_ROOT } else { Join-Path (Split-Path -Parent (Split-Path -Parent $PSScriptRoot)) "Sources" }
$repos = @(
    @{Repo="lobehub/lobehub"; Dir=(Join-Path $SourcesRoot "lobehub-lobehub")},
    @{Repo="diggerhq/opencomputer"; Dir=(Join-Path $SourcesRoot "diggerhq-opencomputer")},
    @{Repo="HKUDS/CLI-Anything"; Dir=(Join-Path $SourcesRoot "HKUDS-CLI-Anything")},
    @{Repo="VRSEN/agency-swarm"; Dir=(Join-Path $SourcesRoot "VRSEN-agency-swarm")},
    @{Repo="affaan-m/ECC"; Dir=(Join-Path $SourcesRoot "affaan-m-ECC")},
    @{Repo="safishamsi/graphify"; Dir=(Join-Path $SourcesRoot "safishamsi-graphify")},
    @{Repo="morluto/rea"; Dir=(Join-Path $SourcesRoot "morluto-rea")},
    @{Repo="strands-agents/harness-sdk"; Dir=(Join-Path $SourcesRoot "strands-agents-harness-sdk")},
    @{Repo="pydantic/pydantic-ai"; Dir=(Join-Path $SourcesRoot "pydantic-pydantic-ai")},
    @{Repo="huggingface/smolagents"; Dir=(Join-Path $SourcesRoot "huggingface-smolagents")},
    @{Repo="run-llama/llama_index"; Dir=(Join-Path $SourcesRoot "run-llama-llama-index")},
    @{Repo="deepset-ai/haystack"; Dir=(Join-Path $SourcesRoot "deepset-ai-haystack")},
    @{Repo="crewAIInc/crewAI"; Dir=(Join-Path $SourcesRoot "crewAIInc-crewAI")},
    @{Repo="camel-ai/camel"; Dir=(Join-Path $SourcesRoot "camel-ai-camel")},
    @{Repo="agentscope-ai/agentscope"; Dir=(Join-Path $SourcesRoot "agentscope-ai-agentscope")},
    @{Repo="FoundationAgents/MetaGPT"; Dir=(Join-Path $SourcesRoot "FoundationAgents-MetaGPT")},
    @{Repo="langchain-ai/langgraph"; Dir=(Join-Path $SourcesRoot "langchain-ai-langgraph")},
    @{Repo="bytedance/deer-flow"; Dir=(Join-Path $SourcesRoot "bytedance-deer-flow")},
    @{Repo="miabi-io/miabi"; Dir=(Join-Path $SourcesRoot "miabi-io-miabi")},
    @{Repo="openai/swarm"; Dir=(Join-Path $SourcesRoot "openai-swarm")},
    @{Repo="microsoft/autogen"; Dir=(Join-Path $SourcesRoot "microsoft-autogen")}
)

foreach ($r in $repos) {
    Download-ReleaseAssets -Repo $r.Repo -TargetDir $r.Dir
}

Write-Host "Done."