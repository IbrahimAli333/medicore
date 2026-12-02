#!/usr/bin/env bash
# Full PostgreSQL backup (pg_dump custom format) for MediCore.
#
# Container mode (default for docker-compose deployments):
#   scripts/db_backup.sh --container <postgres-container> [--database hospital_system] \
#       [--user postgres] [--output-dir backups]
#
# Local mode (pg_dump on PATH, connection via standard PG* env vars):
#   PGHOST=... PGPORT=... PGUSER=... PGPASSWORD=... scripts/db_backup.sh --local \
#       [--database hospital_system] [--output-dir backups]
#
# Produces <output-dir>/<database>-<UTC timestamp>.dump plus a .sha256
# checksum file. Exits non-zero on any failure.
set -euo pipefail

CONTAINER=""
LOCAL_MODE=0
DATABASE="hospital_system"
DB_USER="postgres"
OUTPUT_DIR="backups"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --container) CONTAINER="$2"; shift 2 ;;
    --local) LOCAL_MODE=1; shift ;;
    --database) DATABASE="$2"; shift 2 ;;
    --user) DB_USER="$2"; shift 2 ;;
    --output-dir) OUTPUT_DIR="$2"; shift 2 ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

if [[ -z "$CONTAINER" && "$LOCAL_MODE" -ne 1 ]]; then
  echo "Either --container <name> or --local is required." >&2
  exit 2
fi

mkdir -p "$OUTPUT_DIR"
TIMESTAMP="$(date -u +%Y%m%dT%H%M%SZ)"
BACKUP_FILE="$OUTPUT_DIR/${DATABASE}-${TIMESTAMP}.dump"

START_SECONDS=$SECONDS
if [[ -n "$CONTAINER" ]]; then
  docker exec "$CONTAINER" pg_dump -U "$DB_USER" -Fc --no-owner "$DATABASE" > "$BACKUP_FILE"
else
  pg_dump -Fc --no-owner --dbname="$DATABASE" > "$BACKUP_FILE"
fi
DURATION=$((SECONDS - START_SECONDS))

if [[ ! -s "$BACKUP_FILE" ]]; then
  echo "Backup file is empty: $BACKUP_FILE" >&2
  exit 1
fi

if command -v shasum >/dev/null 2>&1; then
  (cd "$OUTPUT_DIR" && shasum -a 256 "$(basename "$BACKUP_FILE")" > "$(basename "$BACKUP_FILE").sha256")
else
  (cd "$OUTPUT_DIR" && sha256sum "$(basename "$BACKUP_FILE")" > "$(basename "$BACKUP_FILE").sha256")
fi

SIZE="$(du -h "$BACKUP_FILE" | cut -f1 | tr -d ' ')"
echo "Backup complete: $BACKUP_FILE (${SIZE}, ${DURATION}s)"
echo "Checksum:        ${BACKUP_FILE}.sha256"
echo "Reminder: copy this file off the machine (external drive or remote storage)."
