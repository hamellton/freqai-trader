#!/usr/bin/env bash
# Stop every container (data stays in volumes and user_data/).
source "$(dirname "$0")/_lib.sh"; need_env
compose --profile live down
