#!/usr/bin/env bash
# Mandatory bias checks before a strategy may be compared (PLAN.md section 4):
#   lookahead-analysis  — does any signal use future candles? (backtest vs candle-by-candle replay)
#   recursive-analysis  — do indicators change with the amount of startup history?
# Output: experiments/bias/<Strategy>.txt ; exit code 1 if lookahead bias is found.
# Usage: scripts/check-bias.sh <Strategy> [timerange]   (default: first half of in-sample)
source "$(dirname "$0")/_lib.sh"; need_env
strategy="${1:?strategy}"; timerange="${2:-20240301-20241201}"
mkdir -p experiments/bias; out="experiments/bias/$strategy.txt"
cfg=(--config /freqtrade/user_data/config/config.base.json)
{
  echo "# Bias checks for $strategy, timerange $timerange, $(date -u +%F), commit $(git rev-parse --short HEAD)"
  echo; echo "## lookahead-analysis"
  compose run --rm --no-deps --entrypoint freqtrade bot-baseline lookahead-analysis "${cfg[@]}" \
    --strategy "$strategy" --timerange "$timerange" --fee 0.0015 \
    --minimum-trade-amount 10 --targeted-trade-amount 30 2>&1 \
    | grep -vE "environment_vars|Key parts| INFO - |data starts at|calls to get OHLCV" | grep -E "│|┃|bias|Bias|ERROR|WARN" || true
  echo; echo "## recursive-analysis (startup candles 400 vs 820 vs 1600)"
  compose run --rm --no-deps --entrypoint freqtrade bot-baseline recursive-analysis "${cfg[@]}" \
    --strategy "$strategy" --timerange "$timerange" --startup-candle 400 820 1600 2>&1 \
    | grep -vE "environment_vars|Key parts| INFO - |data starts at|calls to get OHLCV" | grep -E "│|┃|No variance|variance|ERROR|WARN|lookahead" || true
} | tee "$out"
! grep -qE "│ *(Yes|True) *│" "$out"
