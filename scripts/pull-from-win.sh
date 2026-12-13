#!/usr/bin/env bash
# Make a fresh backup on the Windows host and copy it (DB dumps, configs, models) plus bot logs to the Mac:
# backups/windows/<timestamp>/ and backups/windows/logs/.
source "$(dirname "$0")/_lib.sh"
HOST="${WIN_HOST:-orbit-win}"
ts="$(ssh "$HOST" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\freqai-trader\\scripts\\windows\\backup.ps1" | tr -d '\r' | tail -1)"
[[ "$ts" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo "Backup on $HOST failed: $ts"; exit 1; }
mkdir -p backups/windows/logs
scp -q -r "$HOST:C:/freqai-trader/backups/$ts" backups/windows/
scp -q "$HOST:C:/freqai-trader/user_data/logs/*.log" backups/windows/logs/ 2>/dev/null || true
ls -1d backups/windows/*/ | grep -v '/logs/$' | sort -r | tail -n +15 | while read -r old; do rm -rf "$old"; done
echo "Pulled backup $ts from $HOST:"; du -sh "backups/windows/$ts"
