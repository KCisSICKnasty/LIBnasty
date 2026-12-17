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

$repos = @(
    @{Repo="lobehub/lobehub"; Dir="F:\Claude\Sources\lobehub-lobehub"},
    @{Repo="diggerhq/opencomputer"; Dir="F:\Claude\Sources\diggerhq-opencomputer"},
    @{Repo="HKUDS/CLI-Anything"; Dir="F:\Claude\Sources\HKUDS-CLI-Anything"},
    @{Repo="VRSEN/agency-swarm"; Dir="F:\Claude\Sources\VRSEN-agency-swarm"},
    @{Repo="affaan-m/ECC"; Dir="F:\Claude\Sources\affaan-m-ECC"},
    @{Repo="safishamsi/graphify"; Dir="F:\Claude\Sources\safishamsi-graphify"},
    @{Repo="morluto/rea"; Dir="F:\Claude\Sources\morluto-rea"},
    @{Repo="strands-agents/harness-sdk"; Dir="F:\Claude\Sources\strands-agents-harness-sdk"},
    @{Repo="pydantic/pydantic-ai"; Dir="F:\Claude\Sources\pydantic-pydantic-ai"},
    @{Repo="huggingface/smolagents"; Dir="F:\Claude\Sources\huggingface-smolagents"},
    @{Repo="run-llama/llama_index"; Dir="F:\Claude\Sources\run-llama-llama-index"},
    @{Repo="deepset-ai/haystack"; Dir="F:\Claude\Sources\deepset-ai-haystack"},
    @{Repo="crewAIInc/crewAI"; Dir="F:\Claude\Sources\crewAIInc-crewAI"},
    @{Repo="camel-ai/camel"; Dir="F:\Claude\Sources\camel-ai-camel"},
    @{Repo="agentscope-ai/agentscope"; Dir="F:\Claude\Sources\agentscope-ai-agentscope"},
    @{Repo="FoundationAgents/MetaGPT"; Dir="F:\Claude\Sources\FoundationAgents-MetaGPT"},
    @{Repo="langchain-ai/langgraph"; Dir="F:\Claude\Sources\langchain-ai-langgraph"},
    @{Repo="bytedance/deer-flow"; Dir="F:\Claude\Sources\bytedance-deer-flow"},
    @{Repo="miabi-io/miabi"; Dir="F:\Claude\Sources\miabi-io-miabi"},
    @{Repo="openai/swarm"; Dir="F:\Claude\Sources\openai-swarm"},
    @{Repo="microsoft/autogen"; Dir="F:\Claude\Sources\microsoft-autogen"}
)

foreach ($r in $repos) {
    Download-ReleaseAssets -Repo $r.Repo -TargetDir $r.Dir
}

Write-Host "Done."