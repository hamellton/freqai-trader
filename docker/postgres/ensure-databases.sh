#!/bin/sh
# Idempotent: creates bot databases added after the postgres volume was first initialised
# (docker-entrypoint-initdb.d runs only on an empty volume). Run by the one-shot compose service db-init.
set -eu
export PGPASSWORD="$POSTGRES_PASSWORD"
q() { psql -v ON_ERROR_STOP=1 -h postgres -U "$POSTGRES_USER" "$@"; }
ensure() {
  db="$1"; pass="$2"
  q -d postgres -tAc "SELECT 1 FROM pg_roles WHERE rolname = '$db'" | grep -q 1 \
    || q -d postgres -c "CREATE ROLE \"$db\" LOGIN PASSWORD '$pass'"
  if ! q -d postgres -tAc "SELECT 1 FROM pg_database WHERE datname = '$db'" | grep -q 1; then
    q -d postgres -c "CREATE DATABASE \"$db\" OWNER \"$db\""
    q -d postgres -c "REVOKE ALL ON DATABASE \"$db\" FROM PUBLIC"
  fi
  # The control service reads bot trades read-only, as for the other bot databases.
  q -d "$db" -c "GRANT CONNECT ON DATABASE \"$db\" TO control" \
    -c "GRANT USAGE ON SCHEMA public TO control" \
    -c "ALTER DEFAULT PRIVILEGES FOR ROLE \"$db\" IN SCHEMA public GRANT SELECT ON TABLES TO control"
  echo "database $db ready"
}
ensure ft_futures "$FT_FUTURES_DB_PASSWORD"
