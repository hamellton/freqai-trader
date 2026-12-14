#!/usr/bin/env bash
# One honest backtest run, recorded in experiments/registry.jsonl.
# Fixed rules (PLAN.md section 4): fee+slippage 0.15 % per side, 5m intra-candle detail, protections ON.
#
# Usage: scripts/backtest.sh <Strategy> <period> [extra freqtrade args...]
#   periods: insample  2024-03-01 .. 2025-08-31   (evaluation start leaves warm-up/training data before it)
#            oos       2025-09-01 .. 2026-05-31
#            holdout   2026-06-01 .. now          (refused unless HOLDOUT_OK=yes: final candidate only, once)
#            YYYYMMDD-YYYYMMDD                    (custom, marked as such)
# Env: MARKET=futures adds config.futures.json (USDT-M perpetuals, long+short, leverage 1);
#      LEVERAGE=<x> futures leverage for testing (default 1; passed as project_leverage and to NFI);
#      PAIRS=<name> adds user_data/config/pairs/<name>.json (another pair whitelist; recorded in notes and folder name);
#      RISK=<name> adds user_data/config/risk/<name>.json (stop / take-profit / trailing / exit-signal override);
#      DETAIL=<tf|empty> intra-candle detail timeframe (default 5m);
#      FEE=<ratio> fee per side (default 0.0015 = 0.15 %, conservative; Binance futures taker is 0.0005);
#      VARIANT=<backtest-ml config> for FreqAI strategies; SKIP_DOWNLOAD=1 to skip the data update; NOTES="..." free text stored with the run.
source "$(dirname "$0")/_lib.sh"; need_env
strategy="${1:?strategy}"; period="${2:?period}"; shift 2
case "$period" in
  insample) timerange=20240301-20250901 ;;
  oos)      timerange=20250901-20260601 ;;
  holdout)  [ "${HOLDOUT_OK:-}" = yes ] || { echo "Holdout is for the final candidate only. Set HOLDOUT_OK=yes if that is what this is."; exit 1; }
            timerange=20260601- ;;
  [0-9]*-*) timerange="$period"; period=custom ;;
  *) echo "Unknown period: $period"; exit 1 ;;
esac
FEE="${FEE:-0.0015}"; DETAIL="${DETAIL-5m}"   # DETAIL= (empty) for 5m strategies: no 1m data, so no intra-candle detail
configs=(--config /freqtrade/user_data/config/config.base.json)
[ "${MARKET:-spot}" = futures ] && configs+=(--config /freqtrade/user_data/config/config.futures.json)
[[ "$strategy" == NostalgiaForInfinity* ]] && configs+=(--config /freqtrade/user_data/config/config.nfi.json)
[ "$strategy" = BuyAndHold ] && configs+=(--config /freqtrade/user_data/config/config.backtest-bh.json)
# FreqAI strategies: VARIANT=<name> adds user_data/config/backtest-ml/<name>.json (model + features + identifier).
if [ -n "${VARIANT:-}" ]; then
  [ -f "user_data/config/backtest-ml/$VARIANT.json" ] || { echo "No variant config $VARIANT"; exit 1; }
  configs+=(--config "/freqtrade/user_data/config/backtest-ml/$VARIANT.json")
fi
if [ -n "${RISK:-}" ]; then
  [ -f "user_data/config/risk/$RISK.json" ] || { echo "No risk config $RISK"; exit 1; }
  configs+=(--config "/freqtrade/user_data/config/risk/$RISK.json")
fi
if [ -n "${PAIRS:-}" ]; then
  [ -f "user_data/config/pairs/$PAIRS.json" ] || { echo "No pair set $PAIRS"; exit 1; }
  configs+=(--config "/freqtrade/user_data/config/pairs/$PAIRS.json")
  NOTES="pairs=$PAIRS${NOTES:+; $NOTES}"
fi
[ "${SKIP_DOWNLOAD:-0}" = 1 ] || "$ROOT/scripts/download-data.sh" >/dev/null

LEVERAGE="${LEVERAGE:-1}"
[[ "$LEVERAGE" =~ ^[0-9]+(\.[0-9]+)?$ ]] || { echo "LEVERAGE must be a number"; exit 1; }
if [ "$LEVERAGE" != 1 ] && [ "${MARKET:-spot}" != futures ]; then echo "LEVERAGE needs MARKET=futures (spot has no leverage)"; exit 1; fi

# Own results folder per run, so parallel runs never read each other's "last result".
rundir="user_data/backtest_results/$(date -u +%Y%m%dT%H%M%SZ)-$strategy-${VARIANT:-default}${RISK:+-$RISK}${PAIRS:+-$PAIRS}-${MARKET:-spot}$([ "$LEVERAGE" = 1 ] || echo "-x$LEVERAGE")-$period-$$"
mkdir -p "$rundir"
# Leverage overlay lives in the run folder (applied last, so it wins).
jq -n --argjson l "$LEVERAGE" '{project_leverage: $l, nfi_parameters: {futures_mode_leverage: $l,
  futures_mode_leverage_rebuy_mode: $l, futures_mode_leverage_grind_mode: $l}}' > "$rundir/leverage.json"
configs+=(--config "/freqtrade/$rundir/leverage.json")
echo "== $strategy ${VARIANT:+[$VARIANT] }${RISK:+risk=$RISK }${PAIRS:+pairs=$PAIRS }| ${MARKET:-spot} x$LEVERAGE | $period ($timerange) | fee $FEE | detail $DETAIL | protections on"
compose run --rm --no-deps backtester backtesting \
  "${configs[@]}" --strategy "$strategy" --timerange "$timerange" \
  --fee "$FEE" ${DETAIL:+--timeframe-detail "$DETAIL"} --enable-protections \
  --breakdown week month --cache none --export trades --backtest-directory "/freqtrade/$rundir" --notes "${NOTES:-$period}" "$@" \
  > "$rundir/freqtrade.log" 2>&1 || rc=$?
grep -vE "environment_vars|Key parts| INFO - " "$rundir/freqtrade.log" | sed -n '/BACKTESTING REPORT/,$p'
if [ ! -f "$rundir/.last_result.json" ]; then
  echo "BACKTEST FAILED (exit ${rc:-?}$([ "${rc:-0}" = 137 ] && echo ': killed, most likely out of memory; raise BACKTEST_MEM_LIMIT')). Last errors from $rundir/freqtrade.log:"
  grep -E "ERROR|Error|rror:" "$rundir/freqtrade.log" | tail -5 || true
  exit 1
fi
gzip -f "$rundir/freqtrade.log"

# --- append to the registry ---
latest="$(jq -r .latest_backtest "$rundir/.last_result.json")"
json="$(unzip -p "$rundir/$latest" "${latest%.zip}.json")"
commit="$(git rev-parse --short HEAD)$([ -z "$(git status --porcelain -- user_data/strategies user_data/config)" ] || echo -dirty)"
mkdir -p experiments
row="$(jq -c --arg s "$strategy" --arg p "$period" --arg tr "$timerange" --arg c "$commit" \
      --arg v "${VARIANT:-}" --arg m "${MARKET:-spot}" --arg rk "${RISK:-}" --arg lev "$LEVERAGE" --arg n "${NOTES:-}" --arg f "${rundir#user_data/backtest_results/}/$latest" --arg fee "$FEE" --arg d "$DETAIL" --arg ft "${FREQTRADE_TAG:-$(envval FREQTRADE_TAG)}" '
  .strategy[$s] as $r | ($r.wallet_stats // {}) as $w | def r2: if . == null then null else . * 100 | round / 100 end; {
    run_at: (now | todate), strategy: $s, period: $p, timerange: $tr, commit: $c, freqtrade: $ft,
    fee: ($fee|tonumber), timeframe_detail: $d, protections: true,
    start: $r.backtest_start, end: $r.backtest_end, trades: $r.total_trades,
    profit_pct: (($r.profit_total // 0) * 100 | r2), profit_abs: ($r.profit_total_abs | r2),
    cagr_pct: (($r.cagr // 0) * 100 | r2),
    # Risk metrics from the daily WALLET balance (include open-position swings; comparable across strategies).
    max_dd_pct: (($w.max_drawdown_account // $r.max_drawdown_account // 0) * 100 | r2),
    sharpe: ($w.sharpe // null | r2), sortino: ($w.sortino // null | r2), calmar: ($w.calmar // null | r2),
    # The same, computed from closed trades only (blind to drawdowns inside open trades).
    max_dd_trades_pct: (($r.max_drawdown_account // 0) * 100 | r2),
    sortino_trades: ($r.sortino | r2), profit_factor: ($r.profit_factor | r2),
    winrate_pct: (($r.winrate // 0) * 100 | . * 10 | round / 10), avg_hold: $r.holding_avg,
    market_change_pct: (($r.market_change // 0) * 100 | r2),
    liquidations: ([($r.trades // [])[] | select(.exit_reason == "liquidation")] | length),
    # Weekly result of closed trades (weeks without closed trades are not counted).
    weeks_pos: ([($r.periodic_breakdown.week // [])[] | select(.profit_abs > 0)] | length),
    weeks_neg: ([($r.periodic_breakdown.week // [])[] | select(.profit_abs < 0)] | length),
    worst_week_abs: ([($r.periodic_breakdown.week // [])[].profit_abs] | min | r2),
    best_week_abs: ([($r.periodic_breakdown.week // [])[].profit_abs] | max | r2),
    variant: $v, market: $m, leverage: ($lev|tonumber), risk: $rk, notes: $n, result_file: $f
  }' <<<"$json")"
echo "$row" >> experiments/registry.jsonl
jq -r '"registry: \(.strategy) \(.variant)\(if .risk != "" then " risk=" + .risk else "" end) \(.market)\(if .leverage > 1 then " x\(.leverage)" else "" end) \(.period): profit \(.profit_pct)% | maxDD \(.max_dd_pct)% | trades \(.trades) | winrate \(.winrate_pct)% | sortino \(.sortino) | calmar \(.calmar) | market \(.market_change_pct)% | weeks +\(.weeks_pos)/-\(.weeks_neg), worst week \(.worst_week_abs) USDT\(if .liquidations > 0 then " | LIQUIDATIONS \(.liquidations)" else "" end)"' <<<"$row"
