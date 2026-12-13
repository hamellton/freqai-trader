#!/usr/bin/env bash
# Data completeness check. For every pair/timeframe: expected candles = (last - first) / timeframe + 1.
# Freqtrade de-duplicates candles on save, so count == expected means no gaps and no duplicates.
# Also fails if data starts later than <start> or ends more than 2 candles (plus a day for 1d) ago.
# Usage: scripts/check-data.sh [start YYYY-MM-DD]   (default 2023-12-01). Exit code 1 on any problem.
source "$(dirname "$0")/_lib.sh"; need_env
want_start="${1:-2023-12-01} 00:00:00"
epoch() { date -j -u -f "%Y-%m-%d %H:%M:%S" "$1" +%s 2>/dev/null || date -u -d "$1" +%s; }
tf_sec() { case "$1" in 5m) echo 300;; 15m) echo 900;; 1h) echo 3600;; 4h) echo 14400;; 1d) echo 86400;; *) echo 0;; esac; }
now=$(date -u +%s); ws=$(epoch "$want_start"); bad=0; rows=0
while IFS='|' read -r pair tf from to count; do
  rows=$((rows+1)); step=$(tf_sec "$tf"); f=$(epoch "$from"); t=$(epoch "$to")
  expected=$(( (t - f) / step + 1 )); lag=$(( (now - t) / step ))
  status=OK
  [ "$count" -ne "$expected" ] && status="GAPS: $((expected - count)) missing"
  [ "$f" -gt "$ws" ] && status="STARTS LATE ($from)"
  [ "$lag" -gt 2 ] && [ "$tf" != 1d ] && status="STALE ($to)"
  [ "$tf" = 1d ] && [ "$lag" -gt 2 ] && status="STALE ($to)"
  [ "$status" = OK ] || bad=$((bad+1))
  printf "%-10s %-3s %s .. %s %7s/%-7s %s\n" "$pair" "$tf" "$from" "$to" "$count" "$expected" "$status"
done < <(compose run --rm --no-deps --entrypoint freqtrade bot-baseline list-data \
          --config /freqtrade/user_data/config/config.base.json --show-timerange 2>/dev/null \
        | grep '│' | grep '/' | awk -F'│' '{gsub(/^ +| +$/,"",$2); gsub(/^ +| +$/,"",$3); gsub(/^ +| +$/,"",$5);
            gsub(/^ +| +$/,"",$6); gsub(/^ +| +$/,"",$7); print $2"|"$3"|"$5"|"$6"|"$7}')
[ "$rows" -gt 0 ] || { echo "No data found."; exit 1; }
echo "Checked $rows series: $((rows - bad)) OK, $bad with problems."
[ "$bad" -eq 0 ]
