# Backup/Restore Rehearsal — Executed Log (2026-08-10)

This is an **executed rehearsal record**, not a plan. It documents a full
create → backup → destroy → restore → verify cycle run locally on
2026-08-10 using the tooling committed in this repository
(`scripts/db_backup.sh`, `scripts/db_restore.sh`, `make db-backup`,
`make db-restore`). The vendor-neutral procedure remains
[`database-backup-restore.md`](database-backup-restore.md).

## Environment

| Item | Value |
|---|---|
| Host | Local macOS development machine (Darwin 25.5.0) |
| PostgreSQL | `postgres:16-alpine` in Docker container `hms-phase1-db`, port 5544 |
| Database | `hospital_system_test` |
| Schema | Alembic head `202608100002` (includes encrypted patient identifiers) |
| Tooling | `pg_dump -Fc --no-owner` / `pg_restore --no-owner`, SHA-256 checksum |

## Steps executed and results

### 1. Create data

- Ran migrations to head `202608100002`.
- Ran `app.scripts.seed_staff` (17 staff accounts, 12 departments).
- Inserted 3 rehearsal patients with encrypted `identity_number` /
  `social_guarantee_number` values via the ORM.
- Residual rows from the DB-backed test suite were left in place
  intentionally (more data than a bare seed).

Pre-backup state (captured 10:54:05Z):

```
users=61 staff=35 departments=26 patients=29 hospitals=49
alembic_version=202608100002
```

### 2. Backup

```
make db-backup DB_CONTAINER=hms-phase1-db DB_NAME=hospital_system_test
```

Result: `backups/hospital_system_test-20260810T105405Z.dump`
(1.1 MB custom-format dump + `.sha256` checksum). **Duration: 1 s.**

### 3. Destroy

```
DROP DATABASE hospital_system_test WITH (FORCE);
```

Confirmed gone: `pg_database` count for the name returned `0`.

### 4. Restore

```
make db-restore RESTORE_FILE=backups/hospital_system_test-20260810T105405Z.dump \
  CONFIRM=yes DB_CONTAINER=hms-phase1-db DB_NAME=hospital_system_test
```

- Checksum verification: `hospital_system_test-20260810T105405Z.dump: OK`
- Database dropped/recreated, `pg_restore` completed. **Duration: 9 s.**

### 5. Verify integrity (10:54:25Z)

| Check | Result |
|---|---|
| Row counts | Identical to pre-backup: `users=61 staff=35 departments=26 patients=29 hospitals=49` |
| Alembic version | `202608100002` (unchanged) |
| Encrypted fields | `MRN-REH-000002` decrypts to the expected national ID via the ORM (ciphertext survived dump/restore byte-exact) |

**Outcome: PASS.** Total wall-clock for backup → destroy → restore → verify: ~20 s at this data volume.

## Notes and caveats

- Timings are for a near-empty database; expect minutes, not seconds, once
  real data accumulates. Re-measure during the pilot.
- The backup contains **ciphertext** for national identifiers. Restoring it
  is only useful together with the same `FIELD_ENCRYPTION_KEY` — the key
  must be backed up separately and stored apart from the dumps (e.g. in the
  operator's password manager), or restored data will be unreadable.
- `--no-owner` is used on both sides so dumps restore cleanly regardless of
  the role that created them.

## Scheduled backups for the pilot machine

Pilot approach (single machine running docker compose):

1. Nightly cron on the host, 02:30 local time:

   ```cron
   30 2 * * * cd /opt/medicore && ./scripts/db_backup.sh --container medicore-db-1 --database hospital_system --output-dir /var/backups/medicore >> /var/log/medicore-backup.log 2>&1
   ```

2. **Off-machine copy is mandatory**: sync `/var/backups/medicore` to a
   second location daily (external drive or `rclone` to cloud storage), e.g.:

   ```cron
   0 3 * * * rclone copy /var/backups/medicore remote:medicore-backups >> /var/log/medicore-backup-sync.log 2>&1
   ```

3. Retention for the pilot: keep 14 daily dumps
   (`find /var/backups/medicore -name '*.dump*' -mtime +14 -delete` after the sync).
4. Restore drill cadence: repeat this rehearsal against the pilot machine
   **before** go-live (record it as a new dated file here in
   `docs/runbooks/`), then monthly during the pilot.
