#!/usr/bin/env bash
# Ship the COMMITTED version (git archive HEAD) + .env.windows to the Windows host and (re)start the stack there.
# The Windows host is a mirror: never edit files there by hand.
source "$(dirname "$0")/_lib.sh"
HOST="${WIN_HOST:-orbit-win}"
[ -f .env.windows ] || "$ROOT/scripts/init-env.sh" .env.windows
git diff --quiet HEAD -- . || { echo "Uncommitted changes: commit first, deploys are reproducible from git only."; exit 1; }
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
git archive --format=tar -o "$tmp/release.tar" HEAD
ssh "$HOST" "powershell -NoProfile -Command \"New-Item -ItemType Directory -Force 'C:\\freqai-trader-incoming' | Out-Null\""
scp -q "$tmp/release.tar" "$HOST:C:/freqai-trader-incoming/release.tar"
scp -q .env.windows "$HOST:C:/freqai-trader-incoming/env"
scp -q scripts/windows/deploy.ps1 "$HOST:C:/freqai-trader-incoming/deploy.ps1"
echo "Deploying $(git rev-parse --short HEAD) to $HOST ..."
ssh "$HOST" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\\freqai-trader-incoming\\deploy.ps1"
