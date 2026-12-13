#!/usr/bin/env bash
# Download / update historical candles from Binance (public data, no keys) into user_data/data/binance/.
# Idempotent, two passes:
#   1) --prepend: extend files that start later than <start> backwards (e.g. files FreqAI created
#      with only ~90 days; without this pass Freqtrade would only append new candles to them);
#   2) normal: append candles newer than the last stored one.
# Usage: scripts/download-data.sh [start YYYYMMDD]   (default 20231101: 3 years + FreqAI training warm-up)
#        MARKET=futures scripts/download-data.sh ...   (USDT-M perpetuals: candles + mark + funding rate,
#                                                       into user_data/data/binance/futures/)
source "$(dirname "$0")/_lib.sh"; need_env
start="${1:-20231101}"
cfg=(--config /freqtrade/user_data/config/config.base.json)
[[ "${MARKET:-spot}" == futures ]] && cfg+=(--config /freqtrade/user_data/config/config.futures.json)
dl() {
  compose run --rm --no-deps backtester download-data "${cfg[@]}" \
    --timerange "${start}-" --timeframes 5m 1h 4h 1d --data-format-ohlcv feather "$@" \
    2>&1 | grep -vE "environment_vars|Key parts" | grep -E "Downloaded data|ERROR|WARNING" || true
}
echo "== pass 1: history back to $start"; dl --prepend
echo "== pass 2: newest candles";        dl
