Database-focused backend tests live here.

Use this directory for Alembic migration checks, schema constraint tests,
transaction behavior, and tests that need a real database boundary.

## Local PostgreSQL test database

Use a separate local database for DB-backed tests. Do not point
`TEST_DATABASE_URL` at the normal development database (`hospital_system`) or
any shared/staging/production database.

Safe default:

```bash
postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test
```

From the repository root:

```bash
docker compose up -d db
make backend-test-db
```

`make backend-test-db` runs:

1. `python -m app.scripts.test_db setup`
2. `python -m app.scripts.test_db migrate`
3. The current DB-backed pytest subset

## Audit immutability tests

DB-backed migration tests verify audit immutability at the PostgreSQL boundary.
`test_audit_logs_are_immutable_at_database_level` covers
`trg_audit_logs_immutable` on `audit_logs`. Revision `202606120001` also creates
`prevent_module_audit_events_mutation()` and
`trg_<module_audit_table>_immutable` triggers for billing, insurance, lab,
imaging, pharmacy, inventory, inpatient, ED, surgery, clinical, and AI audit
event tables; `test_module_audit_events_are_immutable_at_database_level`
verifies inserts still succeed, normal update/delete operations fail, and the
controlled `app.module_audit_events_mutable` break-glass/maintenance bypass
works only when set locally for the maintenance transaction.

## Tenant preflight diagnostics

`tenant_preflight` defaults to checks derived from applied tenant hardening
migrations, including the AI assistant tenant refs and AI/notification
membership refs enforced by `202606120002`, plus module audit event tenant refs
and actor membership refs enforced by `202606120003`, plus
`user_notification_states` hospital, notification-tenant, and user-membership
refs enforced by `202606120004`.

Use `--include-candidate-gaps` to opt into read-only diagnostics for future
tenant-integrity DDL candidates. There is no remaining candidate-only
diagnostic for `user_notification_states`; the table now has a direct
`hospital_id` key and default preflight coverage.

Module audit event `entity_type`/`entity_id` string references are not parsed or
constrained by tenant preflight or DDL because they do not encode a typed
database relationship.

## Foreign-key index diagnostics

`fk_index_diagnostics` inspects database metadata and reports child-side
foreign keys whose constrained columns are not covered by a supporting index,
unique constraint, or primary key. Composite foreign keys require the child
columns to be the leftmost indexed columns in the same order.

Revision `202606130001` adds the first scoped FK-index batch for inpatient
operational tables only: admissions, bed assignments, movements, transfer
requests, tasks, and supply usages. Revision `202606130002` adds the next
scoped batch for Surgery/OR operational tables only: OR rooms, surgical cases,
surgical checklists, surgical supply usages, anesthesia events, and surgical
complications. Revision `202606130003` adds the clinical operational-table
batch for `clinical_notes` and `clinical_orders` only. Revision
`202606130004` adds the ED operational-table batch for `ed_encounters`,
`ed_room_assignments`, `ed_supply_usages`, and `ed_escalation_events` only.
Revision `202606130005` adds the inventory stock operational-table batch for
`inventory_stock_movements` and `inventory_stock_lots` only. Revision
`202606130006` adds the imaging operational-table batch for `imaging_orders`,
`imaging_reports`, and `imaging_critical_findings` only. Revision
`202606130007` adds the pharmacy medication operational-table batch for
`pharmacy_medication_orders` and `pharmacy_medication_warnings` only. Revision
`202606130008` adds the inventory item/stock-transfer operational-table batch
for `inventory_items` and `inventory_stock_transfers` only. Revision
`202606130009` adds the insurance claim operational-table batch for
`insurance_claims` only. Revision `202606130010` adds the notifications
operational-table batch for `notifications` only. Revision `202606130011` adds
the AI assistant operational-table batch for `ai_assistant_sessions`,
`ai_assistant_messages`, and `ai_suggestions` only. Revision `202606130012`
adds the billing operational-table batch for `billing_invoices`,
`billing_line_items`, and `billing_payments` only. Revision `202606130013`
adds the lab operational-table batch for `lab_orders` only. Revision
`202606130014` adds the notification activity operational-table batch for
`activity_events` and `notification_outbox` only. Revision `202606130015`
adds the inventory purchase-order operational-table batch for
`inventory_purchase_orders` and `inventory_purchase_order_lines` only.
Revision `202606130016` adds the clinical care-plan operational-table batch
for `clinical_care_plans`, `clinical_care_plan_goals`,
`clinical_care_plan_interventions`, and `clinical_care_plan_progress` only.
Revision `202606130017` adds the visit/appointment operational-table batch
for `appointments` and `visits` only. Revision `202606130018` adds the
inpatient care-team/vitals operational-table batch for
`inpatient_care_team_assignments` and `inpatient_vital_signs` only. Revision
`202606130019` adds the insurance authorization/policy operational-table
batch for `insurance_authorizations` and `patient_insurance_policies` only.
Revision `202606130020` adds the inpatient ward/room/bed topology batch for
`inpatient_wards`, `inpatient_rooms`, and `inpatient_beds` only. Revision
`202606130021` adds the staff scoping batch for `staff_profiles`,
`staff_module_assignments`, and `staff_patient_assignments` only. Revision
`202606130022` adds the lab residual operational-table batch for
`lab_order_tests`, `lab_specimens`, `lab_results`, and
`lab_critical_acknowledgements` only. Revision `202606130023` adds the
pharmacy residual operational-table batch for `pharmacy_medication_dispenses`
and `pharmacy_medication_administrations` only. Revision `202606130024` adds
the inventory metadata/reference batch for `inventory_categories`,
`inventory_units`, `inventory_vendors`, and `inventory_stock_locations` only.
Revision `202606130025` adds the ED room topology batch for `ed_rooms` only.
Revision `202606130026` adds the clinical residual batch for
`clinical_note_addenda`, `clinical_note_revisions`, and
`clinical_discharge_summaries` only. Revision `202606130027` adds the patient
insurance-company reference batch for `patients` only. Revision
`202606130028` adds the first audit-event FK index batch for
`inpatient_audit_events` only. Revision `202606130029` adds the next
audit-event FK index batch for `ai_audit_events` only. Revision
`202606130030` adds the revenue audit-event FK index batch for
`billing_audit_events` and `insurance_audit_events` only. Revision
`202606130031` adds the care-setting audit-event FK index batch for
`clinical_audit_events`, `ed_audit_events`, and `surgery_audit_events` only.
Revision `202606130032` adds the ancillary audit-event FK index batch for
`lab_audit_events` and `imaging_audit_events` only. Revision `202606130033`
adds the pharmacy audit-event FK index batch for `pharmacy_audit_events`
only. Revision `202606130034` adds the final inventory audit-event FK index
batch for `inventory_audit_events` only.

After revision `202606130034`, the expected global diagnostic state is `0`
remaining gaps if starting from the `7` gaps present after `202606130033`;
the inventory audit-event target and the global diagnostic should both have no
remaining diagnostic gaps. The audit-event planning pass documents the original
audit-event gaps and recommended DDL shapes in `HANDOFF_CODEX.md`.
Future FK-index hardening should use tenant-leading FK-supporting indexes.
Where a legacy single-column FK and a tenant composite FK both remain, one
index cannot satisfy both unless their required leftmost column order matches.

The diagnostic is read-only and safe to run against local test databases,
staging clones, or restored production snapshots:

```bash
cd backend
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/python -m app.scripts.fk_index_diagnostics \
  --database-url postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
  --json
```

The helper creates `hospital_system_test` only if it is missing. It refuses
protected database names such as `hospital_system`, `postgres`, `template0`,
and `template1`, and refuses names that do not clearly end in `_test`. It does
not drop, truncate, or reset databases.

To use a different local test database, keep the `_test` suffix explicit:

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/my_feature_test make backend-test-db
```

To run the full backend suite with DB-backed tests enabled:

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test make backend-test
```

## Grants readiness diagnostics

`grants_readiness` is a PostgreSQL-only, read-only catalog diagnostic for
staging, restored-copy, or local test role checks. It reports:

- Missing runtime, migration, or optional owner roles.
- Runtime role high-privilege attributes: `SUPERUSER`, `CREATEDB`,
  `CREATEROLE`, `REPLICATION`, and `BYPASSRLS`.
- Runtime CONNECT/USAGE requirements and forbidden CREATE on the application
  schema.
- PUBLIC CREATE grants on the application schema or current database.
- Runtime object privilege gaps on application-schema tables, partitioned
  tables, foreign tables, views, materialized views, and sequences.
- Forbidden runtime object privileges for immutable audit tables
  (`audit_logs` and `*_audit_events`), views/materialized views, and sequences.
- Unsafe PUBLIC object grants on application-schema tables, views, materialized
  views, and sequences.
- Default privilege gaps for future tables and sequences created by the
  migration role and optional owner role, including unsafe PUBLIC defaults.
- Migration role CONNECT/USAGE/CREATE requirements and high-privilege
  attributes unless a documented managed-platform exception flag is used.
- Application schema object ownership mismatches against the migration role
  and optional owner role.

The diagnostic does not create, alter, grant, revoke, or drop roles or
privileges. It does not replace the production grants plan, row-level security,
database audit logging, or break-glass workflow controls.

Example:

```bash
cd backend
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/python -m app.scripts.grants_readiness \
  --database-url "$STAGING_OR_RESTORED_DATABASE_URL" \
  --runtime-role "<runtime role>" \
  --migration-role "<migration role>" \
  --schema public \
  --json
```

Use `--owner-role "<owner role>"` if a separate owner role owns application
schema objects. Use `--allow-migration-managed-platform-privileges` only when a
managed PostgreSQL platform requires elevated migration-role attributes and the
release or restore-drill ticket documents the exception. Runtime role
high-privilege checks are never relaxed.

Unit coverage for `grants_readiness` uses small in-memory snapshots of the
catalog evaluation model instead of requiring production role names or local
role-creation privileges.

## Reception search plan diagnostics

`reception_search_plan_diagnostics` is a PostgreSQL-only, read-only
`EXPLAIN (FORMAT JSON)` diagnostic for the target-owned Global Reception Search
fan-out paths. It checks representative plans for patients, visits joined to
patients, inpatient admissions joined to patients, billing invoices joined to
patients/visits/claims, and billing/insurance summary attachment patterns.

The diagnostic does not run `EXPLAIN ANALYZE`, does not mutate data, and uses a
synthetic non-PHI query token by default. It is mainly useful on staging or a
restored-copy database with realistic target volume; local fixtures are too
small to prove production readiness.

Example:

```bash
cd backend
PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache .venv/bin/python -m app.scripts.reception_search_plan_diagnostics \
  --database-url postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test \
  --hospital-id 00000000-0000-0000-0000-000000000001 \
  --q search \
  --json
```

Use `--date-from`, `--date-to`, and threshold flags such as
`--max-total-cost`, `--max-plan-rows`, `--max-sequential-scan-rows`, and
`--max-sequential-scan-cost` to match the rehearsal dataset and warning policy.
Expected output is `[]` when no configured warning threshold is crossed.

## Tests gated by TEST_DATABASE_URL

These tests call `pytest.skip("TEST_DATABASE_URL is not configured")` when
`TEST_DATABASE_URL` is absent:

- `tests/db/test_migrations.py::test_alembic_upgrades_test_database_to_head`
- `tests/db/test_access_denied_audit.py::test_deny_access_persists_access_denied_audit_despite_raising_403`
- `tests/db/test_access_denied_audit.py::test_denied_access_auditing_does_not_commit_unrelated_request_changes`
- `tests/db/test_role_assignment_escalation.py` (all tests: role-assignment and privileged-account protection on `/users` and `/staff/accounts`)
- `tests/db/test_password_change.py` (all tests: self-service password change, the must-change-password flag and its enforcement)
- `tests/db/test_first_admin_setup.py` (all tests: one-time first-admin setup on fresh installs with and without seed users, and the setup-state migration backfill; each test uses its own throwaway `*_test` database, so the role needs `CREATEDB`)
- `tests/db/test_staff_account_controls.py` (all tests: staff profile protection for admin and hr_staff accounts, session ending on admin password resets, and account deactivation)
- `tests/db/test_login_failures.py` (all tests: per-account failed sign-in records, admin review endpoint, and enumeration resistance)
- `tests/db/test_migrations.py::test_core_unique_constraints_are_enforced`
- `tests/db/test_migrations.py::test_core_indexes_exist_for_patient_lookup`
- `tests/db/test_migrations.py::test_department_codes_are_unique_per_hospital`
- `tests/db/test_migrations.py::test_auth_session_hardening_indexes_exist`
- `tests/db/test_migrations.py::test_tenant_leading_performance_indexes_exist`
- `tests/db/test_migrations.py::test_inpatient_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inpatient_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_surgery_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_surgery_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_clinical_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_clinical_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_ed_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_ed_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inventory_stock_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inventory_stock_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_imaging_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_imaging_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_pharmacy_medication_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_pharmacy_medication_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inventory_item_transfer_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inventory_item_transfer_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_insurance_claim_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_insurance_claim_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_notifications_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_notifications_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_ai_assistant_operational_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_ai_assistant_operational_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_billing_operational_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_billing_operational_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_lab_operational_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_lab_operational_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_notification_activity_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_notification_activity_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inventory_purchase_order_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inventory_purchase_order_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_clinical_care_plan_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_clinical_care_plan_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_visit_appointment_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_visit_appointment_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inpatient_care_team_vitals_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inpatient_care_team_vitals_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_insurance_authorization_policy_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_insurance_authorization_policy_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inpatient_topology_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inpatient_topology_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_staff_scope_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_staff_scope_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_lab_residual_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_lab_residual_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_pharmacy_residual_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_pharmacy_residual_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inventory_metadata_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inventory_metadata_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_ed_room_topology_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_ed_room_topology_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_clinical_residual_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_clinical_residual_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_patient_insurance_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_patient_insurance_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inpatient_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inpatient_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_ai_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_ai_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_revenue_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_revenue_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_care_setting_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_care_setting_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_ancillary_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_ancillary_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_pharmacy_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_pharmacy_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_inventory_audit_event_foreign_key_indexes_exist`
- `tests/db/test_migrations.py::test_inventory_audit_event_foreign_key_index_diagnostic_has_no_target_gaps`
- `tests/db/test_migrations.py::test_foreign_key_index_diagnostic_has_no_gaps_at_head`
- `tests/db/test_migrations.py::test_ai_notification_tenant_integrity_constraints_exist`
- `tests/db/test_migrations.py::test_module_audit_tenant_integrity_constraints_exist`
- `tests/db/test_migrations.py::test_user_notification_state_tenant_integrity_constraints_exist`
- `tests/db/test_migrations.py::test_user_default_hospital_membership_rejects_duplicate_default_for_one_user`
- `tests/db/test_migrations.py::test_user_default_hospital_membership_allows_one_default_and_multiple_non_defaults`
- `tests/db/test_migrations.py::test_user_default_hospital_membership_allows_different_users_each_with_default`
- `tests/db/test_migrations.py::test_visit_appointment_partial_unique_index_enforces_non_null_only`
- `tests/db/test_migrations.py::test_inventory_stock_lot_identity_rejects_duplicate_null_heavy_identity`
- `tests/db/test_migrations.py::test_inventory_stock_lot_identity_rejects_duplicate_fully_populated_identity`
- `tests/db/test_migrations.py::test_inventory_stock_lot_identity_allows_different_department_or_location`
- `tests/db/test_migrations.py::test_patient_queries_are_scoped_by_hospital`
- `tests/db/test_migrations.py::test_audit_logs_follow_active_hospital`
- `tests/db/test_migrations.py::test_audit_logs_are_immutable_at_database_level`
- `tests/db/test_migrations.py::test_module_audit_events_are_immutable_at_database_level`
- `tests/db/test_migrations.py::test_user_queries_are_scoped_by_hospital_membership`
- `tests/db/test_migrations.py::test_active_hospital_membership_controls_effective_user_role`
- `tests/db/test_migrations.py::test_database_rejects_cross_hospital_patient_references`
- `tests/db/test_migrations.py::test_appointment_and_visit_queries_follow_active_hospital`
- `tests/db/test_migrations.py::test_billing_and_claim_queries_follow_active_hospital`
- `tests/db/test_migrations.py::test_ancillary_inventory_and_results_follow_active_hospital`
- `tests/integration/test_auth_api.py::test_database_login_rate_limit_persists_and_clears_with_postgres`
- `app/modules/staff/test_account_creation.py::test_create_staff_account_persists_tenant_user_membership_and_profile`
- `tests/db/test_migrations.py::test_database_rejects_ai_notification_tenant_integrity_violations`
- `tests/db/test_migrations.py::test_database_rejects_user_notification_state_tenant_integrity_violations`
- `tests/db/test_migrations.py::test_database_rejects_module_audit_tenant_integrity_violations`
- `tests/db/test_reception_search_plan_diagnostics.py::test_reception_search_plan_diagnostics_smoke_against_test_database`
