#!/usr/bin/env bash
# Stream the IEX HIST TOPS file for one trading day through the parser.
# Usage: fetch_hist.sh YYYYMMDD  -> writes day.json, exits 3 if IEX has no file
set -euo pipefail
d="$1"
meta=$(curl -fsSL --retry 3 "https://iextrading.com/api/1.0/hist?date=${d}" || true)
link=$(printf '%s' "$meta" | python3 -c '
import json, sys
try:
    data = json.load(sys.stdin)
except Exception:
    sys.exit(0)
if isinstance(data, dict):
    data = data.get(sys.argv[1], [])
for f in data or []:
    if str(f.get("feed", "")).upper() == "TOPS":
        print(f["link"]); break
' "$d")
if [ -z "$link" ]; then
  echo "IEX has no TOPS file for ${d} (holiday, weekend, or not published yet)"
  exit 3
fi
echo "Downloading TOPS for ${d}"
curl -fsSL --retry 3 "$link" | gunzip -c | python3 scripts/parse_tops.py tickers.txt > day.json
