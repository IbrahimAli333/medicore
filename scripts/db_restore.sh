#!/usr/bin/env bash
# Restore a MediCore PostgreSQL backup produced by scripts/db_backup.sh.
#
# DESTRUCTIVE: drops and recreates the target database before restoring.
# Requires an explicit --yes.
#
# Container mode:
#   scripts/db_restore.sh --backup backups/<file>.dump --container <postgres-container> \
#       [--database hospital_system] [--user postgres] --yes
#
# Local mode (psql/pg_restore on PATH, connection via PG* env vars):
#   scripts/db_restore.sh --backup backups/<file>.dump --local \
#       [--database hospital_system] [--user postgres] --yes
set -euo pipefail

CONTAINER=""
LOCAL_MODE=0
DATABASE="hospital_system"
DB_USER="postgres"
BACKUP_FILE=""
CONFIRMED=0

while [[ $# -gt 0 ]]; do
  case "$1" in
    --container) CONTAINER="$2"; shift 2 ;;
    --local) LOCAL_MODE=1; shift ;;
    --database) DATABASE="$2"; shift 2 ;;
    --user) DB_USER="$2"; shift 2 ;;
    --backup) BACKUP_FILE="$2"; shift 2 ;;
    --yes) CONFIRMED=1; shift ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$BACKUP_FILE" ]]; then
  echo "--backup <file> is required." >&2
  exit 2
fi
if [[ ! -s "$BACKUP_FILE" ]]; then
  echo "Backup file missing or empty: $BACKUP_FILE" >&2
  exit 1
fi
if [[ -z "$CONTAINER" && "$LOCAL_MODE" -ne 1 ]]; then
  echo "Either --container <name> or --local is required." >&2
  exit 2
fi
if [[ "$CONFIRMED" -ne 1 ]]; then
  echo "Refusing to run: this DROPS database '$DATABASE' and restores from" >&2
  echo "  $BACKUP_FILE" >&2
  echo "Re-run with --yes to confirm." >&2
  exit 3
fi

if [[ -f "${BACKUP_FILE}.sha256" ]]; then
  echo "Verifying checksum..."
  if command -v shasum >/dev/null 2>&1; then
    (cd "$(dirname "$BACKUP_FILE")" && shasum -a 256 -c "$(basename "$BACKUP_FILE").sha256")
  else
    (cd "$(dirname "$BACKUP_FILE")" && sha256sum -c "$(basename "$BACKUP_FILE").sha256")
  fi
else
  echo "WARNING: no ${BACKUP_FILE}.sha256 found; restoring without checksum verification." >&2
fi

run_psql() {
  if [[ -n "$CONTAINER" ]]; then
    docker exec "$CONTAINER" psql -U "$DB_USER" -v ON_ERROR_STOP=1 -d postgres -c "$1"
  else
    psql -U "$DB_USER" -v ON_ERROR_STOP=1 -d postgres -c "$1"
  fi
}

START_SECONDS=$SECONDS
echo "Dropping and recreating database '$DATABASE'..."
run_psql "DROP DATABASE IF EXISTS \"$DATABASE\" WITH (FORCE);"
run_psql "CREATE DATABASE \"$DATABASE\";"

echo "Restoring from $BACKUP_FILE..."
if [[ -n "$CONTAINER" ]]; then
  docker exec -i "$CONTAINER" pg_restore -U "$DB_USER" --no-owner --dbname="$DATABASE" < "$BACKUP_FILE"
else
  pg_restore -U "$DB_USER" --no-owner --dbname="$DATABASE" "$BACKUP_FILE"
fi
DURATION=$((SECONDS - START_SECONDS))

echo "Restore complete into '$DATABASE' in ${DURATION}s."
echo "Next: run integrity checks (row counts, alembic current) before serving traffic."
