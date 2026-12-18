param(
    [string]$RepoRoot = (Get-Item ".").FullName,
    [string]$LogFile = $(if ($env:LIBNASTY_SYNC_LOG) { $env:LIBNASTY_SYNC_LOG } else { [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\..\Resource Library\agent_sync.log")) }),
    [string]$InboxDir = $(if ($env:LIBNASTY_INBOX_DIR) { $env:LIBNASTY_INBOX_DIR } else { [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot "..\..\..\Resource Library\nowledge_mem_inbox")) })
)

try {
    $commit = & git -C "$RepoRoot" rev-parse HEAD 2>$null
    $branch = & git -C "$RepoRoot" rev-parse --abbrev-ref HEAD 2>$null
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"

    if (-not $commit) { $commit = "unknown" }
    if (-not $branch) { $branch = "unknown" }

    try {
        $logLine = "[$timestamp] [libnasty] Pushed commit $commit on branch $branch from $RepoRoot"
        [System.IO.File]::AppendAllText($LogFile, $logLine + [environment]::NewLine, [System.Text.UTF8Encoding]::UTF8)
    } catch {
    }

    try {
        if (-not (Test-Path $InboxDir)) { New-Item -ItemType Directory -Path $InboxDir -Force | Out-Null }
        $safeBranch = $branch -replace '[^A-Za-z0-9._-]', '_'
        $noteName = "libnasty_push_${safeBranch}_$commit.mem.md"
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
LIBnasty post-push log: commit $commit on branch $branch pushed at $timestamp.

Repo: $RepoRoot
"@
        [System.IO.File]::WriteAllText($notePath, $frontmatter, [System.Text.UTF8Encoding]::UTF8)
    } catch {
    }
} catch {
}
