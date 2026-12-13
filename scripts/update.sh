#!/usr/bin/env bash
# Back up, rebuild images (control + freqtrade from the pinned tag), restart.
# To move to a new Freqtrade version: change FREQTRADE_TAG only after backtests pass on it.
source "$(dirname "$0")/_lib.sh"; need_env
"$ROOT/scripts/backup.sh"
compose pull postgres autoheal
compose build --pull
compose up -d
"$ROOT/scripts/status.sh"
