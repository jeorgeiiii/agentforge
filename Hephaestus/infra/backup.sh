#!/usr/bin/env bash
# Nightly backup of a Hephaestus server: every database in Postgres (Hephaestus, Temporal, data-store
# schemas and their roles) and the uploaded files (including DuckDB stores when STORAGE_BACKEND=local).
# HelixDB is not backed up: it is rebuilt from the sources (Ontology > Explore > Sync now).
#
# Usage (from the infra/ folder):   ./backup.sh [backup-folder] [compose-project]
#   ENV_FILE=...  the settings file the stack was started with (default production.env)
# Cron, 02:30 every night (see docs/DEPLOY.md):
#   30 2 * * * cd /opt/hephaestus/infra && ./backup.sh >> /var/backups/hephaestus/backup.log 2>&1
# Backups hold all data and password hashes: the folder is private to this user; encrypt copies you move off
# the server. Keep production.env safe too: without CREDENTIALS_MASTER_KEY saved keys can't be read.
set -euo pipefail                      # pipefail: a failed pg_dumpall fails the backup, not just gzip
DEST="${1:-/var/backups/hephaestus}"
PROJECT="${2:-hephaestus}"
ENV_FILE="${ENV_FILE:-production.env}"
KEEP_DAYS="${BACKUP_KEEP_DAYS:-7}"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
COMPOSE=(docker compose -p "$PROJECT" -f docker-compose.prod.yml --env-file "$ENV_FILE")
umask 077
mkdir -p "$DEST" && chmod 700 "$DEST"

db_tmp="$DEST/.db-$STAMP.sql.gz"
files_tmp="$DEST/.files-$STAMP.tgz"
trap 'rm -f "$db_tmp" "$files_tmp"' EXIT

"${COMPOSE[@]}" exec -T postgres pg_dumpall -U agentforge --clean --if-exists | gzip > "$db_tmp"
gzip -t "$db_tmp"
# pg_dumpall ends with this line; a dump cut off half-way doesn't
gunzip -c "$db_tmp" | tail -n 5 | grep -q "PostgreSQL database cluster dump complete"
mv "$db_tmp" "$DEST/db-$STAMP.sql.gz"

# tar streams to this shell, so the archive gets this user's private mode (umask 077), not root's
docker run --rm -v "${PROJECT}_api-storage:/data:ro" alpine tar czf - -C /data . > "$files_tmp"
gzip -t "$files_tmp"
mv "$files_tmp" "$DEST/files-$STAMP.tgz"

find "$DEST" -maxdepth 1 -type f \( -name 'db-*.sql.gz' -o -name 'files-*.tgz' \) -mtime +"$KEEP_DAYS" -delete
echo "$(date -u +%FT%TZ) backup ok: db-$STAMP.sql.gz files-$STAMP.tgz"
