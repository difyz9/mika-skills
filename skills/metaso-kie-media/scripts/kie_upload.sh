#!/usr/bin/env bash
# Upload local media to KIE temp storage and print public URLs (one per line).
# Usage: kie_upload.sh file1.png [file2.png ...]
# Requires KIE_API_KEY (falls back to extracting it from ~/.zshrc).
set -euo pipefail

: "${KIE_API_KEY:=$(sed -n 's/^export KIE_API_KEY=//p' "$HOME/.zshrc" | tr -d '"' | head -1)}"
[ -n "$KIE_API_KEY" ] || { echo "KIE_API_KEY not found" >&2; exit 1; }

UPLOAD_HOST="https://kieai.redpandaai.co"   # NOT api.kie.ai

for f in "$@"; do
  [ -f "$f" ] || { echo "skip missing: $f" >&2; continue; }
  resp=$(curl -s -X POST "$UPLOAD_HOST/api/file-stream-upload" \
    -H "Authorization: Bearer $KIE_API_KEY" \
    -F "file=@$f" \
    -F "uploadPath=images/user-uploads" \
    -F "fileName=$(basename "$f")")
  url=$(printf '%s' "$resp" | python3 -c 'import json,sys;
print(json.load(sys.stdin)["data"]["downloadUrl"])' 2>/dev/null) \
    || { echo "upload failed for $f: $resp" >&2; exit 1; }
  echo "$url"
done
