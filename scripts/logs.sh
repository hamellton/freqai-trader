#!/usr/bin/env bash
# Follow logs. Usage: scripts/logs.sh [service...]   e.g. scripts/logs.sh bot-ml
source "$(dirname "$0")/_lib.sh"; need_env
compose logs -f --tail=200 "$@"
