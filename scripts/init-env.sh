#!/usr/bin/env bash
# Create an env file from .env.example with fresh random secrets. Never overwrites an existing file.
# Usage: scripts/init-env.sh [target]   (default .env; use .env.windows for the Windows host)
source "$(dirname "$0")/_lib.sh"
target="${1:-.env}"
[ -e "$target" ] && { echo "$target already exists, not touching it."; exit 0; }
gen() { openssl rand -hex 24; }
while IFS= read -r line; do
  case "$line" in
    *=change-me) echo "${line%=change-me}=$(gen)" ;;
    *) echo "$line" ;;
  esac
done < .env.example > "$target"
chmod 600 "$target"
echo "Created $target with random secrets. FreqUI login: user $(grep ^FT_API_USERNAME= "$target" | cut -d= -f2), password in $target (FT_API_PASSWORD)."
