#!/usr/bin/env bash
# Mandatory bias checks before a strategy may be compared (PLAN.md section 4):
#   lookahead-analysis  — does any signal use future candles? (backtest vs candle-by-candle replay)
#   recursive-analysis  — do indicators change with the amount of startup history?
# Output: experiments/bias/<Strategy>.txt ; exit code 1 if lookahead bias is found.
# Usage: [MARKET=futures] [VARIANT=<name>] [STRATEGY_PATH=user_data/strategies_ext/nfi] scripts/check-bias.sh <Strategy> [timerange]   (default: first half of in-sample)
source "$(dirname "$0")/_lib.sh"; need_env
strategy="${1:?strategy}"; timerange="${2:-20240301-20241201}"
mkdir -p experiments/bias; out="experiments/bias/$strategy.txt"
cfg=(--config /freqtrade/user_data/config/config.base.json)
[ "${MARKET:-spot}" = futures ] && cfg+=(--config /freqtrade/user_data/config/config.futures.json)
case "$strategy" in NostalgiaForInfinity*) cfg+=(--config /freqtrade/user_data/config/config.nfi.json) ;; esac
# External strategies (scripts/fetch-ext-strategies.sh) live outside user_data/strategies.
sdir="${STRATEGY_PATH:-user_data/strategies}"
[ -n "${STRATEGY_PATH:-}" ] && cfg+=(--strategy-path "/freqtrade/$STRATEGY_PATH")
# Freqtrade reports the file name; several strategies may share one file.
file="$(grep -lE "^class $strategy\(" "$sdir"/*.py | head -1)"; file="$(basename "${file:-$strategy.py}")"
# FreqAI strategies: VARIANT=<backtest-ml config>; the _bias-check overlay gives the analysis its own model folder
# (it deletes that folder before running). FreqAI marks the target columns (&...) as "biased": that is expected.
if [ -n "${VARIANT:-}" ]; then
  cfg+=(--config "/freqtrade/user_data/config/backtest-ml/$VARIANT.json" --config /freqtrade/user_data/config/backtest-ml/_bias-check.json)
  out="experiments/bias/$strategy-$VARIANT.txt"
fi
{
  echo "# Bias checks for $strategy${VARIANT:+ [$VARIANT]}, timerange $timerange, $(date -u +%F), commit $(git rev-parse --short HEAD)"
  echo; echo "## lookahead-analysis"
  compose run --rm --no-deps backtester lookahead-analysis "${cfg[@]}" \
    --strategy "$strategy" --timerange "$timerange" --fee 0.0015 \
    --minimum-trade-amount 10 --targeted-trade-amount 30 2>&1 \
    | grep -vE "environment_vars|Key parts| INFO - |data starts at|calls to get OHLCV" | grep -E "│|┃|bias|Bias|ERROR|WARN" || true
  echo; echo "## recursive-analysis (startup candles 400 vs 820 vs 1600)"
  compose run --rm --no-deps backtester recursive-analysis "${cfg[@]}" \
    --strategy "$strategy" --timerange "$timerange" --startup-candle 400 820 1600 2>&1 \
    | grep -vE "environment_vars|Key parts| INFO - |data starts at|calls to get OHLCV" | grep -E "│|┃|No variance|variance|ERROR|WARN|lookahead" || true
} | tee "$out"
# Verdict: biased entry/exit signals, or a biased indicator that is not a FreqAI target (&...), fail the check.
row="$(grep -E "│ *${file//./\\.} *│" "$out" | head -1)"
[ -n "$row" ] || { echo "VERDICT: no lookahead result (analysis failed)"; exit 1; }
entry=$(awk -F'│' '{gsub(/ /,"",$6); print $6}' <<<"$row"); exitsig=$(awk -F'│' '{gsub(/ /,"",$7); print $7}' <<<"$row")
# Indicators can wrap onto continuation rows of the table: collect them all.
inds=$(awk -v f="$file" -F'│' '$2 ~ " "f" " {on=1} on && $2 !~ " "f" " && $2 !~ /^ *$/ {on=0} on {print $8}' "$out")
others=$(tr ',' '\n' <<<"$inds" | sed 's/^ *//; s/ *$//' | grep -v '^&' | grep -v '^$' || true)
# FreqAI: the analysis retrains the model on cut data, so model outputs (do_predict, DI_values) and the
# signal columns built from them differ row by row; Freqtrade documents this. What matters for FreqAI
# is that no entry/exit SIGNAL changed (biased_entry_signals / biased_exit_signals == 0).
[ -n "${VARIANT:-}" ] && others=$(grep -vE '^(do_predict|DI_values|enter_long|enter_short|enter_tag|exit_long|exit_short|exit_tag)$' <<<"$others" || true)
others=$(paste -sd, - <<<"$others")
if [ "${entry:-0}" != 0 ] || [ "${exitsig:-0}" != 0 ] || [ -n "$others" ]; then
  echo "VERDICT: LOOKAHEAD BIAS (entry=$entry exit=$exitsig indicators=${others:-none})" | tee -a "$out"; exit 1
fi
echo "VERDICT: no lookahead bias (FreqAI target columns, if listed, are expected)" | tee -a "$out"
