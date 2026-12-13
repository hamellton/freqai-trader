#!/usr/bin/env bash
# Build (if needed) and start the dry-run stack. Never starts the live bot.
source "$(dirname "$0")/_lib.sh"; need_env
compose up -d --build
"$ROOT/scripts/status.sh"
