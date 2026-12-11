#!/bin/sh
# Runs once, when the Postgres volume is first created. Makes the login Hephaestus uses to create
# PostgreSQL data stores. It may create roles (each store gets two) and schemas, and pass on CONNECT to the
# roles it makes; it is NOT a superuser and does NOT own the database (so it can't touch the public schema,
# Hephaestus's tables or database settings).
# Does nothing when STORES_DB_PASSWORD is empty (PostgreSQL stores stay off; DuckDB stores still work).
if [ -z "${STORES_DB_PASSWORD:-}" ]; then
  echo "10-stores-role: STORES_DB_PASSWORD is empty, PostgreSQL stores stay off"
else
  psql -v ON_ERROR_STOP=1 -v pw="$STORES_DB_PASSWORD" --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
CREATE ROLE hephaestus_stores LOGIN CREATEROLE NOCREATEDB PASSWORD :'pw';
SELECT format('GRANT CREATE, CONNECT ON DATABASE %I TO hephaestus_stores WITH GRANT OPTION', current_database()) \gexec
SQL
  echo "10-stores-role: created hephaestus_stores"
fi
