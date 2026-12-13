#!/usr/bin/env bash
# Data completeness check. For every pair/timeframe: expected candles = (last - first) / timeframe + 1.
# Freqtrade de-duplicates candles on save, so count == expected means no gaps and no duplicates.
# Also fails if data starts later than <start> or ends more than 2 candles (plus a day for 1d) ago.
# Usage: scripts/check-data.sh [start YYYY-MM-DD]   (default 2023-11-01). Exit code 1 on any problem.
#        MARKET=futures scripts/check-data.sh ...    (perpetuals: candles, mark, funding rate every 8 h)
source "$(dirname "$0")/_lib.sh"; need_env
cfg=(--config /freqtrade/user_data/config/config.base.json)
[[ "${MARKET:-spot}" == futures ]] && cfg+=(--config /freqtrade/user_data/config/config.futures.json)
want_start="${1:-2023-11-01} 00:00:00"
epoch() { date -j -u -f "%Y-%m-%d %H:%M:%S" "$1" +%s 2>/dev/null || date -u -d "$1" +%s; }
tf_sec() { case "$1" in 5m) echo 300;; 15m) echo 900;; 1h) echo 3600;; 4h) echo 14400;; 1d) echo 86400;; *) echo 0;; esac; }
now=$(date -u +%s); ws=$(epoch "$want_start"); bad=0; rows=0
while IFS='|' read -r pair tf type from to count; do
  rows=$((rows+1)); step=$(tf_sec "$tf")
  [ "$type" = funding_rate ] && step=28800   # Binance settles funding every 8 h
 f=$(epoch "$from"); t=$(epoch "$to")
  expected=$(( (t - f) / step + 1 )); lag=$(( (now - t) / step ))
  status=OK
  [ "$count" -ne "$expected" ] && status="GAPS: $((expected - count)) missing"
  [ "$f" -gt "$ws" ] && status="STARTS LATE ($from)"
  [ "$lag" -gt 2 ] && [ "$tf" != 1d ] && [ "$type" != funding_rate ] && status="STALE ($to)"
  [ "$tf" = 1d ] && [ "$lag" -gt 2 ] && status="STALE ($to)"
  [ "$status" = OK ] || bad=$((bad+1))
  printf "%-15s %-3s %-12s %s .. %s %7s/%-7s %s\n" "$pair" "$tf" "$type" "$from" "$to" "$count" "$expected" "$status"
done < <(compose run --rm --no-deps backtester list-data "${cfg[@]}" --show-timerange 2>/dev/null \
        | grep '│' | grep '/' | awk -F'│' '{for (i = 2; i < NF; i++) gsub(/^ +| +$/,"",$i);
            print $2"|"$3"|"$4"|"$5"|"$6"|"$7}')
[ "$rows" -gt 0 ] || { echo "No data found."; exit 1; }
echo "Checked $rows series: $((rows - bad)) OK, $bad with problems."
[ "$bad" -eq 0 ]
