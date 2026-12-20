#!/usr/bin/env bash
set -euo pipefail

INBOX_DIR="/mnt/f/Claude/Resource Library/nowledge_mem_inbox"
IDX_FILE="$HOME/.local/state/ingested_mem.idx"

mkdir -p "$INBOX_DIR" "$(dirname "$IDX_FILE")"
touch "$IDX_FILE"

# Load already-ingested hashes for idempotency
declare -A INGESTED=()
while IFS= read -r line; do
  [[ -n "$line" ]] && INGESTED["$line"]=1
done < "$IDX_FILE"

shopt -s nullglob
for file in "$INBOX_DIR"/*.mem.md; do
  [[ -f "$file" ]] || continue

  hash=$(sha256sum "$file" | awk '{print $1}')

  # Idempotent: skip if this exact content was already ingested
  if [[ -n "${INGESTED[$hash]:-}" ]]; then
    continue
  fi

  # Only process files whose frontmatter declares status: pending-ingest
  if ! grep -q "^status: pending-ingest" "$file"; then
    continue
  fi

  # Record the hash
  printf '%s\n' "$hash" >> "$IDX_FILE"
  INGESTED["$hash"]=1

  # Rewrite frontmatter: status: pending-ingest -> status: ingested
  tmp="$(mktemp)"
  in_fm=0
  seen_close=0
  while IFS= read -r line || [[ -n "$line" ]]; do
    if [[ "$line" == "---" ]]; then
      if [[ $in_fm -eq 0 ]]; then
        in_fm=1
        printf '%s\n' "$line"
        continue
      else
        in_fm=0
        seen_close=1
        printf '%s\n' "$line"
        continue
      fi
    fi
    if [[ $in_fm -eq 1 && "$line" == "status: pending-ingest" ]]; then
      printf 'status: ingested\n'
    else
      printf '%s\n' "$line"
    fi
  done < "$file" > "$tmp"
  mv "$tmp" "$file"
done
