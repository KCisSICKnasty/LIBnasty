param(
    [string]$RepoRoot = (Get-Item ".").FullName,
    [string]$LogFile = "F:\Claude\Resource Library\agent_sync.log",
    [string]$InboxDir = "F:\Claude\Resource Library\nowledge_mem_inbox"
)

try {
    $commit = & git -C "$RepoRoot" rev-parse HEAD 2>$null
    $branch = & git -C "$RepoRoot" rev-parse --abbrev-ref HEAD 2>$null
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

    if (-not $commit) { $commit = "unknown" }
    if (-not $branch) { $branch = "unknown" }

    # 1. Append push/release summary to agent_sync.log (non-blocking, try/catch)
    try {
        $logLine = "[$timestamp] [libnasty] Pushed commit $commit on branch $branch from $RepoRoot"
        [System.IO.File]::AppendAllText($LogFile, $logLine + [environment]::NewLine, [System.Text.UTF8Encoding]::UTF8)
    } catch {
        # Never block or crash the push flow
    }

    # 2. Drop a Nowledge Mem inbox note tagged [windows, git, libnasty]
    try {
        if (-not (Test-Path $InboxDir)) { New-Item -ItemType Directory -Path $InboxDir -Force | Out-Null }
        $safeBranch = $branch -replace '[^A-Za-z0-9._-]', '_'
        $noteName = "libnasty_push_$safeBranch_$commit.mem.md"
        $notePath = Join-Path $InboxDir $noteName
        $frontmatter = @"
---
title: LIBnasty push - $branch ($commit)
status: pending-ingest
tags: [windows, git, libnasty]
source: libnasty
commit: $commit
branch: $branch
timestamp: $timestamp
---
LIBnasty post-push log: commit `$commit` on branch `$branch` pushed at `$timestamp`.

Repo: $RepoRoot
"@
        [System.IO.File]::WriteAllText($notePath, $frontmatter, [System.Text.UTF8Encoding]::UTF8)
    } catch {
        # Never block or crash the push flow
    }
} catch {
    # Never block or crash the push flow
}
