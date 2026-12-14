#!/usr/bin/env bash
# Backtest every third-party strategy from user_data/strategies_ext/ (see fetch-ext-strategies.sh)
# with OUR rules: fee 0.15 % per side, protections on, same in-sample / OOS periods, start 1000 USDT.
# Each strategy keeps its own timeframe, stop-loss, ROI and exit logic.
# 5m strategies run without intra-candle detail (no 1m data); others use 5m detail.
# Usage: scripts/backtest-ext.sh [periods...]   (default: insample oos)   Env: JOBS=3 parallel runs.
source "$(dirname "$0")/_lib.sh"; need_env; cd "$ROOT"
periods=("${@:-insample}"); [ $# -eq 0 ] && periods=(insample oos)
log="$ROOT/user_data/backtest_results/ext-logs"; mkdir -p "$log"
jobs=()
for m in spot futures; do
  for f in "$ROOT"/user_data/strategies_ext/$m/*.py; do
    s="$(grep -oE '^class [A-Za-z0-9_]+' "$f" | head -1 | cut -d' ' -f2)"
    tf="$(grep -E '^\s+timeframe\b.*=' "$f" | head -1 | grep -oE '[0-9]+[mhd]' | head -1)"; tf="${tf:-5m}"
    for p in "${periods[@]}"; do jobs+=("$m $s $tf $p"); done
  done
done
run_one() {
  read -r m s tf p <<<"$1"
  local detail=5m; [ "$tf" = 5m ] && detail=""
  MARKET=$m DETAIL="$detail" SKIP_DOWNLOAD=1 NOTES="ext freqtrade-strategies@$(cat "$ROOT/user_data/strategies_ext/COMMIT") tf=$tf" \
    "$ROOT/scripts/backtest.sh" "$s" "$p" --strategy-path "/freqtrade/user_data/strategies_ext/$m" --timeframe "$tf" \
    > "$log/$m-$s-$p.log" 2>&1
  grep "^registry:" "$log/$m-$s-$p.log" || echo "FAIL $m $s $p (see $log/$m-$s-$p.log)"
}
export -f run_one; export ROOT log
printf '%s\n' "${jobs[@]}" | xargs -P "${JOBS:-3}" -I{} bash -c 'run_one "$@"' _ {}
