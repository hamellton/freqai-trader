#!/usr/bin/env bash
# Stop the live bot and switch live trading off.
source "$(dirname "$0")/_lib.sh"; need_env
compose --profile live stop bot-live || true
f="${ENV_FILE:-.env}"; sed -i.bak 's/^LIVE_TRADING_ENABLED=.*/LIVE_TRADING_ENABLED=false/' "$f" && rm -f "$f.bak"
echo "Live trading disabled."
