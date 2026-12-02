# PostgreSQL Backup, Restore, and Migration Safety Runbook

> Executed rehearsals: see
> [`backup-restore-rehearsal-2026-08-10.md`](backup-restore-rehearsal-2026-08-10.md)
> (full local cycle with `scripts/db_backup.sh` / `scripts/db_restore.sh`,
> `make db-backup` / `make db-restore`).

This runbook covers production database operations for the hospital-system
PostgreSQL database. It is vendor-neutral and assumes a managed PostgreSQL
service. Fill in the ownership and RPO/RTO placeholders before production
launch, then rehearse the drill on a staging or restored production copy.

This is not a data model, app deployment, or seed-data guide. Do not put real
credentials, production hostnames, or patient data samples in this file or in
runbook tickets.

For real-data migration rehearsals, use
[`real-data-rehearsal-signoff-packet.md`](real-data-rehearsal-signoff-packet.md)
to record placeholder-only evidence references for backup/PITR health, restore
validation, diagnostics, abort criteria, rollback/forward-fix ownership, and
owner sign-off. Completed evidence must stay in approved hospital-controlled
storage, not in this repository. Break-glass and privileged database access
approval, evidence, and audit mutability bypass controls are documented in
[`database-break-glass-access.md`](database-break-glass-access.md).

## Production Assumptions

- PostgreSQL is managed by a cloud or database platform that provides automated
  backups, point-in-time recovery (PITR), encrypted storage, private network
  access, and database audit/monitoring hooks.
- Application migrations are run as an explicit release step. They are not run
  automatically at app startup.
- Runtime and migration database role grants are validated through read-only
  diagnostics on staging/restored copies; grants changes themselves stay in the
  approved database operations process.
- Restores and rollback rehearsals use staging or a restored production copy.
  Do not overwrite production during drills.
- Production database access is restricted to approved operators and service
  identities. Raw SQL, privileged roles, audit mutability bypasses, and
  unscoped maintenance scripts require the break-glass workflow in
  [`database-break-glass-access.md`](database-break-glass-access.md).
- Logical exports can support tenant portability or audits, but the primary
  production backup/restore path is managed PostgreSQL backup and PITR.

## Targets and Ownership

Set these values before production go-live and review them at least quarterly.

| Item | Placeholder |
| --- | --- |
| Service owner | `<database service owner>` |
| Backup monitor owner | `<team or on-call rotation>` |
| Migration owner | `<release owner>` |
| Tenant export/DR owner | `<operations or compliance owner>` |
| Backup alert escalation | `<primary and secondary escalation>` |
| RPO | `<maximum acceptable data loss, for example 15 minutes>` |
| RTO | `<maximum acceptable restore time, for example 4 hours>` |
| PITR retention | `<retention window, for example 7-35 days>` |
| Full backup retention | `<retention window>` |
| Restore drill cadence | `<monthly or quarterly>` |
| Audit-log retention | `<policy by table/classification>` |

## Backup Baseline

Require the following controls for the managed PostgreSQL instance:

- Automated backups enabled for every production database.
- PITR enabled with retention meeting or exceeding the RPO/RTO policy.
- Backups encrypted at rest with managed or customer-managed keys according to
  the compliance policy.
- TLS enforced for client connections and private networking used for app and
  operator access.
- Backup retention protected from accidental deletion by role separation where
  the platform supports it.
- Backup completion, PITR status, storage usage, replication lag, and failed
  backup events integrated with alerting.
- Backup status checked before every high-risk migration and after platform
  maintenance windows.
- Restore permissions limited to named operators. Production restore or PITR
  cutover requires incident commander and service owner approval.

Optional logical exports may be scheduled for compliance or tenant portability,
but they are supplemental. They do not replace managed physical backups or PITR.

## Monitoring and Alerts

Create alerts for:

- Failed scheduled backup.
- PITR disabled, paused, or outside the approved retention window.
- Last successful backup older than the RPO policy.
- Backup storage nearing capacity or retention failure.
- Restore job failure.
- Replication lag or WAL retention pressure that could compromise PITR.
- Migration job failure or timeout.

Every alert must have an owner, severity, escalation path, and response time.
The backup monitor owner confirms daily that the latest successful backup and
PITR window are inside policy. Evidence should be retained in the operations
tracker without secrets or production connection strings.

## Restore Drill Checklist

Run restore drills against a staging environment or an isolated restored copy.
Never restore over production for a drill.

1. Open a drill ticket with date, operator, source backup/PITR timestamp, target
   restored environment, RPO/RTO targets, and expected validation scope.
   If the drill requires raw SQL or privileged database access, open and
   approve the break-glass workflow before access starts.
2. Confirm the selected backup or PITR timestamp is inside retention.
3. Restore to a new managed PostgreSQL instance or isolated database, not the
   production database.
4. Keep the restored instance private. Do not attach production app traffic.
5. Apply the same database parameter group, extensions, major version, and
   required network rules as production where practical.
6. Run Alembic current/head checks against the restored copy.
7. Run read-only tenant, constraint, FK-index, and grants diagnostics:

   ```bash
   cd backend
   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.tenant_preflight \
     --database-url "$RESTORED_DATABASE_URL" \
     --strict-schema --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.constraint_readiness \
     --database-url "$RESTORED_DATABASE_URL" \
     --strict-schema --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.fk_index_diagnostics \
     --database-url "$RESTORED_DATABASE_URL" \
     --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.grants_readiness \
     --database-url "$RESTORED_DATABASE_URL" \
     --runtime-role "<runtime role>" \
     --migration-role "<migration role>" \
     --schema public \
     --json
   ```

   Add `--owner-role "<owner role>"` when a separate owner role owns the
   application schema objects. Use
   `--allow-migration-managed-platform-privileges` only for documented managed
   PostgreSQL exceptions approved in the drill or release ticket; runtime role
   high-privilege checks are never relaxed.

8. Verify audit immutability triggers on the restored copy:

   ```sql
   SELECT tgname
   FROM pg_trigger
   WHERE tgname = 'trg_audit_logs_immutable';

   SELECT e.table_name, e.trigger_name, (t.tgname IS NOT NULL) AS present
   FROM (
     VALUES
       ('billing_audit_events', 'trg_billing_audit_events_immutable'),
       ('insurance_audit_events', 'trg_insurance_audit_events_immutable'),
       ('lab_audit_events', 'trg_lab_audit_events_immutable'),
       ('imaging_audit_events', 'trg_imaging_audit_events_immutable'),
       ('pharmacy_audit_events', 'trg_pharmacy_audit_events_immutable'),
       ('inventory_audit_events', 'trg_inventory_audit_events_immutable'),
       ('inpatient_audit_events', 'trg_inpatient_audit_events_immutable'),
       ('ed_audit_events', 'trg_ed_audit_events_immutable'),
       ('surgery_audit_events', 'trg_surgery_audit_events_immutable'),
       ('clinical_audit_events', 'trg_clinical_audit_events_immutable'),
       ('ai_audit_events', 'trg_ai_audit_events_immutable')
   ) AS e(table_name, trigger_name)
   LEFT JOIN pg_trigger AS t
     ON t.tgrelid = to_regclass('public.' || e.table_name)
    AND t.tgname = e.trigger_name
   ORDER BY e.table_name;
   ```

   The global query must return `trg_audit_logs_immutable`, and every module
   audit-event row must show `present = true`. The module triggers come from
   Alembic revision `202606120001`; the `app.module_audit_events_mutable`
   setting is a controlled break-glass/maintenance bypass only.
9. Validate critical tables by counts by hospital, recent audit-log rows, recent
   appointments/visits/orders, and representative application smoke checks.
10. Confirm audit tables and tenant-scoped data are queryable without crossing
   tenant boundaries.
11. Record elapsed restore time, data currency, validation results, blockers,
    and whether the RPO/RTO placeholders were met.
12. Destroy or quarantine the restored copy according to data retention and PHI
    handling policy.

For real-data dry-run or production-load rehearsal, copy the non-sensitive
restore evidence references into the real-data rehearsal sign-off packet. Any
unresolved restore blocker keeps dry-run import, nightly 24:00 transfer, and
production old-data load blocked. Any unresolved break-glass approval or
exception item also keeps those activities blocked.

## Pre-Migration Checklist

Use this checklist before production Alembic migrations, especially DDL, large
backfills, tenant hardening, uniqueness constraints, check constraints, and FK
changes.

1. Assign a migration owner and rollback/forward-fix owner.
2. Record the current Alembic revision and expected target revision.
3. Confirm a recent successful backup and PITR checkpoint. Record the checkpoint
   timestamp in the release ticket.
4. Confirm whether the migration requires raw SQL, a privileged role, or an
   audit mutability bypass. If yes, complete
   [`database-break-glass-access.md`](database-break-glass-access.md) before
   the window starts.
5. Run the migration on staging or a restored production snapshot first.
6. Run tenant, constraint, FK-index, and grants diagnostics on
   staging/restored production snapshot before DDL:

   ```bash
   cd backend
   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.tenant_preflight \
     --database-url "$STAGING_OR_RESTORED_DATABASE_URL" \
     --strict-schema --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.constraint_readiness \
     --database-url "$STAGING_OR_RESTORED_DATABASE_URL" \
     --strict-schema --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.fk_index_diagnostics \
     --database-url "$STAGING_OR_RESTORED_DATABASE_URL" \
     --json

   PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache \
     .venv/bin/python -m app.scripts.grants_readiness \
     --database-url "$STAGING_OR_RESTORED_DATABASE_URL" \
     --runtime-role "<runtime role>" \
     --migration-role "<migration role>" \
     --schema public \
     --json
   ```

   Add `--owner-role "<owner role>"` or
   `--allow-migration-managed-platform-privileges` only under the documented
   conditions described in the restore drill checklist.

7. Review expected locks, table sizes, index build cost, and migration timing.
8. Prefer online DDL patterns for production-sized tables:
   `CREATE INDEX CONCURRENTLY`, `NOT VALID` constraints followed by
   `VALIDATE CONSTRAINT`, batched backfills, and nullable-column-first deploys.
9. Set explicit `lock_timeout` and `statement_timeout` for migration sessions
   where supported by the operation. Record the chosen values.
10. Verify the app version and migration order are compatible for rolling or
   blue/green deploys.
11. Confirm monitoring is active for locks, long transactions, replication lag,
    failed migration jobs, and app error rate.
12. Define abort conditions before starting: timeout, lock wait, replication
    lag, error-rate threshold, or diagnostic mismatch.
13. For real-data rehearsals, complete the sign-off packet with backup/PITR,
    restore, diagnostic, abort, rollback, forward-fix, and owner sign-off
    evidence references.

The FK-index and grants readiness diagnostics must be clean before any
old-data load, production import rehearsal, or production migration that
depends on head schema and role readiness.

## Rollback and Forward-Fix Policy

High-risk production migrations are forward-only unless rollback has been
rehearsed successfully on a restored production copy.

Treat a migration as high-risk when it includes:

- Tenant-local uniqueness or composite tenant FK changes.
- `ALTER COLUMN SET NOT NULL` on existing tables.
- Large backfills or data rewrites.
- Non-concurrent index creation on production-sized tables.
- Constraint validation on high-volume tables.
- Downgrades that would restore older global uniqueness rules after legitimate
  tenant-local duplicates may exist.

For high-risk migrations:

- Prefer a forward-fix plan over an Alembic downgrade after production data has
  changed.
- Rehearse rollback or forward-fix on a restored copy before the release.
- Do not run destructive cleanup to make a downgrade pass unless the incident
  commander, service owner, and compliance owner approve it.
- Keep validation queries and expected outcomes in the release ticket.

## Constraint, FK-Index, and Grants Gate

Before adding production constraints, validating new constraints, or rehearsing
old-data load:

1. Restore a recent production backup to staging or use an approved production
   snapshot copy.
2. Run `tenant_preflight` with `--strict-schema`.
3. Run `constraint_readiness` with `--strict-schema`.
4. Run `fk_index_diagnostics` with `--json`.
5. Run `grants_readiness` with the planned runtime and migration roles.
6. Complete the break-glass workflow for any privileged role, raw SQL,
   emergency maintenance, or audit mutability bypass needed for the migration
   or old-data rehearsal.
7. Review non-PHI samples, counts, role grants, current object grants, default
   privileges, PUBLIC grants, and ownership results with the migration owner.
8. Resolve or explicitly accept every blocker before DDL or old-data rehearsal.
9. Re-run diagnostics after cleanup and before the migration window.
10. Re-run the relevant diagnostics after the migration to confirm no new
    issues.

Current diagnostic coverage includes tenant integrity, duplicate visit
appointments, duplicate open inpatient admissions, active bed conflicts,
appointment provider overlaps, and surgery room/team overlaps. Add targeted
queries for any new constraint class not covered by these scripts. FK-index
coverage checks child-side indexes for every database foreign key and must
return `[]` before old-data load or production import rehearsal.
Grants readiness checks runtime/migration role existence, forbidden high
privilege attributes, CONNECT/USAGE/CREATE expectations, current
table/view/sequence object privileges, future table/sequence default
privileges, unsafe PUBLIC grants, and schema object ownership. It is read-only
and is not a grants hardening script.

## Seed Snapshot Warning

`backend/app/scripts/seed_snapshot.py`, `make seed-export`, and `make seed-load`
are not production backup or restore tooling.

- `backend/seed/*.json` is a metadata-only scaffold in the repository.
- `make seed-load` is for loading exported JSON snapshots into controlled
  non-production contexts.
- `seed-load --replace` can truncate tables with cascade behavior and must not
  be used against production.
- Do not use `--allow-production` for backup, restore, migration rollback, or
  incident response unless a separate approved production data procedure exists.

Production recovery must use managed PostgreSQL backup/PITR and approved
restore/cutover procedures.

## Tenant Export and Disaster Recovery

Tenant export is an operations and compliance responsibility, not an ad hoc app
script action.

- Assign an owner for tenant export, legal hold, and disaster recovery requests.
- Define what data classes are exportable, including audit logs, module audit
  events, notification/activity records, AI assistant records, and attachments
  or external objects if added later.
- Preserve tenant boundaries in every export. Child tables that do not carry a
  direct `hospital_id` may require joins through tenant-owned parents.
- Encrypt exports at rest and in transit. Store them only in approved locations.
- Keep an audit trail for who requested, approved, generated, accessed, and
  deleted each export.
- Confirm audit-log retention and module audit event retention before deleting
  restored copies or exports.

## Incident Steps

### Failed Backup

1. Acknowledge the alert and assign the backup monitor owner.
2. Confirm whether the last successful backup and PITR window still meet RPO.
3. Check managed PostgreSQL service health, storage, WAL/PITR status, and recent
   maintenance events.
4. Escalate to the service owner if the RPO is at risk.
5. Pause high-risk migrations until backups and PITR are healthy.
6. Document cause, missed backup window, RPO exposure, and remediation.

### Failed Restore Drill or Restore Job

1. Keep production untouched.
2. Capture restore job error, selected source backup/PITR timestamp, target
   environment, and elapsed time.
3. Retry only after confirming the target environment is clean or new.
4. If restore failure affects RTO confidence, escalate to service owner and
   backup monitor owner.
5. Record whether the failure is platform, permission, capacity, version, or
   validation related.
6. Schedule a follow-up drill after remediation.

### Failed Migration

1. Stop the migration job if it is still waiting on locks or has crossed abort
   thresholds.
2. Keep application traffic stable; do not start additional migration attempts.
3. Capture Alembic revision, error, lock state, long transactions, and database
   metrics.
4. If no data changes committed, fix the migration plan in staging/restored copy
   before retrying production.
5. If partial changes committed, follow the rehearsed forward-fix plan or the
   rehearsed rollback plan. For high-risk migrations, default to forward-fix.
6. Use PITR only when the incident commander and service owner accept the data
   loss/cutover implications.
7. Use the break-glass workflow for any raw SQL, privileged role, or audit
   mutability bypass required during the incident.
8. Run post-incident diagnostics and document the final schema revision.

### PITR Request

1. Open an incident ticket with requested recovery timestamp, reason, affected
   tenants, RPO/RTO targets, approvers, and application impact.
2. Freeze high-risk migrations and raw maintenance scripts.
3. Restore to a new isolated database at the requested timestamp.
4. Validate data currency, tenant scope, audit tables, audit immutability
   triggers, and application smoke checks on the restored copy.
5. Decide whether to extract selected data, cut over to the restored database,
   or abandon the PITR after validation.
6. For cutover, coordinate app maintenance mode, connection string rotation,
   post-cutover smoke checks, and monitoring.
7. Use the break-glass workflow for privileged validation, extraction, repair,
   or cutover SQL, including evidence references and post-access review.
8. Retain incident evidence without credentials, production hostnames, or PHI
   samples.
