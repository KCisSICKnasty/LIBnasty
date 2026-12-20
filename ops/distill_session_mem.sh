#!/usr/bin/env bash
set -euo pipefail

LOG_DIR="${1:-$HOME/.local/share/agent-sessions}"
MEM_INBOX="/mnt/f/Claude/Resource Library/nowledge_mem_inbox"
STATE_FILE="$HOME/.local/state/distilled_sessions.idx"
IDLE_MINUTES=15

mkdir -p "$MEM_INBOX" "$(dirname "$STATE_FILE")"
touch "$STATE_FILE"

TIMESTAMP="$(date -u '+%Y-%m-%dT%H:%M:%SZ')"

find "$LOG_DIR" -maxdepth 2 -type f \( -name "*.log" -o -name "*.md" -o -name "*.jsonl" \) -mmin +"$IDLE_MINUTES" 2>/dev/null | while read -r file; do
  HASH="$(sha256sum "$file" | awk '{print $1}')"
  if grep -q "$HASH" "$STATE_FILE"; then
    continue
  fi

  BASE="$(basename "$file")"
  OUT_FILE="$MEM_INBOX/$(date '+%Y%m%d_%H%M%S')_${BASE%.*}.mem.md"

  {
    echo "---"
    echo "source_file: $file"
    echo "distilled_at: $TIMESTAMP"
    echo "tags: [windows, wsl2, tooling, session-distillation]"
    echo "status: pending-ingest"
    echo "---"
    echo ""
    echo "# Session Distillation: $BASE"
    echo ""
    echo "## Extracted Signals"
    grep -iE "(error|fixed|updated|installed|version|path|config|decision|warning)" "$file" | tail -n 30 || echo "- No high-signal error/config keywords matched."
  } > "$OUT_FILE"

  echo "$HASH $file" >> "$STATE_FILE"
done