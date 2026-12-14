#!/usr/bin/env bash
# Containers, health, and what each bot reports about itself.
source "$(dirname "$0")/_lib.sh"; need_env
compose --profile live ps --format 'table {{.Service}}\t{{.State}}\t{{.Status}}'
user="$(envval FT_API_USERNAME)"; pass="$(envval FT_API_PASSWORD)"
for bot in "ml:$(envval BOT_ML_PORT)" "baseline:$(envval BOT_BASELINE_PORT)" "futures:$(envval BOT_FUTURES_PORT)"; do
  name="${bot%%:*}"; port="${bot##*:}"
  if cfg=$(curl -fsS -m 5 -u "$user:$pass" "http://127.0.0.1:$port/api/v1/show_config" 2>/dev/null); then
    prof=$(curl -fsS -m 5 -u "$user:$pass" "http://127.0.0.1:$port/api/v1/profit" 2>/dev/null || echo '{}')
    python3 - "$name" "$cfg" "$prof" <<'PY'
import json, sys
n, c, p = sys.argv[1], json.loads(sys.argv[2]), json.loads(sys.argv[3])
print(f"bot-{n}: state={c.get('state')} dry_run={c.get('dry_run')} strategy={c.get('strategy')} "
      f"closed_trades={p.get('closed_trade_count', 0)} profit={p.get('profit_all_coin', 0)} USDT")
PY
  else
    echo "bot-$name: API not answering on 127.0.0.1:$port"
  fi
done
cp="$(envval CONTROL_PORT)"
curl -fsS -m 5 "http://127.0.0.1:${cp:-8090}/actuator/health" >/dev/null 2>&1 && echo "control: UP" || echo "control: DOWN"
