#!/usr/bin/env bash
# All automated checks: Java tests (Testcontainers needs Docker), compose file, strategy loading.
# Uses .env if present, otherwise a throwaway .env.ci with generated secrets (e.g. in CI).
source "$(dirname "$0")/_lib.sh"
envf=.env
[ -f "$envf" ] || { envf=.env.ci; "$ROOT/scripts/init-env.sh" "$envf" >/dev/null; }
(cd control && ./gradlew test --console=plain -q)
echo "Java tests: OK"
docker compose --env-file "$envf" --profile live config -q
echo "Compose file: OK"
docker compose --env-file "$envf" run --rm --no-deps --entrypoint freqtrade bot-baseline \
  list-strategies --userdir /freqtrade/user_data --config /freqtrade/user_data/config/config.base.json -1 \
  | tee /dev/stderr | grep -q '^FreqaiLgbmV1$'
echo "Strategies load: OK"
echo "All checks passed."
