# Shared helpers for scripts/*.sh. Sourced, not executed.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
compose() { docker compose --env-file "${ENV_FILE:-.env}" "$@"; }
need_env() { [ -f "${ENV_FILE:-.env}" ] || { echo "No ${ENV_FILE:-.env}: run scripts/init-env.sh first." >&2; exit 1; }; }
envval() { grep -E "^$1=" "${ENV_FILE:-.env}" | tail -1 | cut -d= -f2-; }
