#!/usr/bin/env bash
# Dump every database + configs (+ latest FreqAI models) into backups/<timestamp>/. Keeps the last 14.
source "$(dirname "$0")/_lib.sh"; need_env
ts="$(date -u +%Y%m%dT%H%M%SZ)"; dir="backups/$ts"; mkdir -p "$dir"
admin="$(envval POSTGRES_ADMIN_USER)"
for db in ft_ml ft_baseline ft_futures ft_live control; do
  compose exec -T postgres pg_dump -U "${admin:-postgres}" -Fc "$db" > "$dir/$db.dump"
done
tar -czf "$dir/config.tgz" user_data/config user_data/strategies
[ -d user_data/models ] && tar -czf "$dir/models.tgz" user_data/models 2>/dev/null || true
ls -1d backups/*/ | sort -r | tail -n +15 | while read -r old; do rm -rf "$old"; done
echo "Backup written to $dir"; du -sh "$dir"
