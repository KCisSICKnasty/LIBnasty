#!/usr/bin/env bash
set -euo pipefail

SOURCE=""
WIN_DIR="/mnt/f/Claude/AgentConfigs"
WSL_DIR="$HOME/.config/agents"
LOG_FILE="/mnt/f/Claude/Resource Library/agent_sync.log"
LOCK_FILE="$WIN_DIR/.sync-lock"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --source)
      SOURCE="${2:-}"
      shift 2
      ;;
    *)
      echo "Usage: $0 --source windows|wsl2" >&2
      exit 1
      ;;
  esac
done

if [[ "$SOURCE" != "windows" && "$SOURCE" != "wsl2" ]]; then
  echo "Error: --source must be 'windows' or 'wsl2'" >&2
  exit 1
fi

mkdir -p "$WIN_DIR" "$WSL_DIR" "$(dirname "$LOG_FILE")"

CREATED_LOCK=0
if [[ ! -f "$LOCK_FILE" ]]; then
  touch "$LOCK_FILE"
  CREATED_LOCK=1
fi
cleanup() {
  if [[ "$CREATED_LOCK" -eq 1 && -f "$LOCK_FILE" ]]; then
    rm -f "$LOCK_FILE"
  fi
}
trap cleanup EXIT

TIMESTAMP="$(date '+%Y-%m-%d %H:%M:%S')"

if [[ "$SOURCE" == "windows" ]]; then
  SRC="$WIN_DIR/"
  DST="$WSL_DIR/"
else
  SRC="$WSL_DIR/"
  DST="$WIN_DIR/"
fi

RSYNC_ARGS=(
  -rc --itemize-changes
  --exclude='.sync-lock'
  --exclude='*.tmp'
  --exclude='*~'
  --exclude='.DS_Store'
)

DIFF_OUT="$(rsync "${RSYNC_ARGS[@]}" --dry-run "$SRC" "$DST")"

if [[ -z "$DIFF_OUT" ]]; then
  echo "[$TIMESTAMP] [$SOURCE] No config diffs detected." >> "$LOG_FILE"
  exit 0
fi

rsync "${RSYNC_ARGS[@]}" "$SRC" "$DST" >> "$LOG_FILE" 2>&1
echo "[$TIMESTAMP] [$SOURCE] Synced changes from $SRC -> $DST" >> "$LOG_FILE"
echo "$DIFF_OUT" | sed "s/^/[$TIMESTAMP] [$SOURCE] /" >> "$LOG_FILE"