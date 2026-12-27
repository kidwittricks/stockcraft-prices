#!/usr/bin/env bash
# Stream the IEX HIST TOPS file for one trading day through the parser.
# IEX lists its free next-day files (last few trading days only) on one index page.
# Usage: fetch_hist.sh YYYYMMDD  -> writes day.json, exits 3 if IEX has no file for that day
set -euo pipefail
d="$1"
index="https://marketdata.iex.io/equities/pcaps/index.html"
ua="stockcraft-prices/1.0 (+https://github.com/kidwittricks/stockcraft-prices)"
page=$(curl -fsSL --retry 3 -A "$ua" "$index" || true)
base="https://marketdata.iex.io/equities/pcaps"
# the index links each file relatively, e.g. ./2026/12/20261224_IEXTP1_TOPS1.6.pcap.gz
rel=$(printf '%s' "$page" | grep -oE "[0-9]{4}/[0-9]{2}/${d}_IEXTP1_TOPS1\.6\.pcap\.gz" | head -1 || true)
link=""
if [ -n "$rel" ]; then link="$base/$rel"; fi
if [ -z "$page" ]; then echo "Could not read IEX's file list"; fi
if [ -z "$link" ]; then
  echo "IEX lists no TOPS file for ${d} (holiday, weekend, not published yet, or older than IEX keeps)"
  exit 3
fi
echo "Downloading $link"
curl -fsSL --retry 5 --retry-delay 10 -A "$ua" "$link" | gunzip -c | python3 scripts/parse_tops.py tickers.txt > day.json
