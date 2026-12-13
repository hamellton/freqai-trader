#!/bin/sh
# Runs once, when the postgres volume is created empty.
# One database and one owner per component, so a bot can never touch another bot's trades.
set -eu

create_db() {
  db="$1"; user="$2"; pass="$3"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres <<SQL
CREATE ROLE "$user" LOGIN PASSWORD '$pass';
CREATE DATABASE "$db" OWNER "$user";
REVOKE ALL ON DATABASE "$db" FROM PUBLIC;
SQL
}

create_db ft_ml       ft_ml       "$FT_ML_DB_PASSWORD"
create_db ft_baseline ft_baseline "$FT_BASELINE_DB_PASSWORD"
create_db ft_live     ft_live     "$FT_LIVE_DB_PASSWORD"
create_db control     control     "$CONTROL_DB_PASSWORD"

# The control service reads bot trades directly (read-only) for reports.
for db in ft_ml ft_baseline ft_live; do
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" <<SQL
GRANT CONNECT ON DATABASE "$db" TO control;
GRANT USAGE ON SCHEMA public TO control;
ALTER DEFAULT PRIVILEGES FOR ROLE "$db" IN SCHEMA public GRANT SELECT ON TABLES TO control;
SQL
done
