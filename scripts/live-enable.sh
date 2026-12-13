#!/usr/bin/env bash
# Turn on REAL-MONEY trading. Interactive only; refuses without a typed confirmation.
source "$(dirname "$0")/_lib.sh"; need_env
[ -t 0 ] || { echo "Refused: must be run interactively by the owner."; exit 1; }
for k in LIVE_STRATEGY LIVE_EXCHANGE_KEY LIVE_EXCHANGE_SECRET; do
  [ -n "$(envval $k)" ] || { echo "Refused: $k is empty in ${ENV_FILE:-.env}."; exit 1; }
done
cat <<MSG
!!! You are enabling LIVE trading with REAL money.
Checklist: keys WITHOUT withdrawal rights, IP whitelist set, small balance, strategy $(envval LIVE_STRATEGY)
passed backtest + holdout + >= 4 weeks dry-run (EXPERIMENTS.md).
MSG
read -r -p 'Type exactly "I ACCEPT REAL MONEY RISK": ' answer
[ "$answer" = "I ACCEPT REAL MONEY RISK" ] || { echo "Not confirmed. Nothing changed."; exit 1; }
f="${ENV_FILE:-.env}"
if grep -q '^LIVE_TRADING_ENABLED=' "$f"; then sed -i.bak 's/^LIVE_TRADING_ENABLED=.*/LIVE_TRADING_ENABLED=true/' "$f" && rm -f "$f.bak"
else echo 'LIVE_TRADING_ENABLED=true' >> "$f"; fi
compose --profile live up -d --build bot-live
echo "bot-live started in state STOPPED (config.live.json): start trading from FreqUI on port $(envval BOT_LIVE_PORT) or Telegram /start."
