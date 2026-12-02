# Design note: database-level hospital separation with Postgres RLS

Status: proposal, not implemented. Owner decision needed before any work.

## Problem

MediCore is multi-tenant by `hospital_id`, but separation is enforced only by
the application (see "Tenant Isolation Expectations" in
[`database-production-foundation.md`](../runbooks/database-production-foundation.md)):

- `backend/app/db/session.py` adds `hospital_id = <session tenant>` to ORM
  SELECTs and stamps the tenant on new rows.
- Composite tenant foreign keys stop cross-hospital links.
- Access is scoped through `user_hospital_memberships`.

Anything outside the ORM path bypasses this: raw SQL, a query built with
`include_all_tenants=True`, a worker that forgets `tenant_session(...)`, or a
future bug in the criteria hook. One mistake exposes another hospital's
patients. Row-level security (RLS) makes Postgres itself refuse those rows.

## Proposal

1. **Tenant in the transaction, not the connection.** When a session tenant is
   set, run `SELECT set_config('app.hospital_id', :id, true)` in SQLAlchemy's
   `after_begin` event. The `true` makes it transaction-local, so a pooled
   connection cannot carry one hospital's id into the next request.

2. **One policy per tenant-owned table** (every table with `hospital_id`; the
   list already exists in `tenant_preflight`):

   ```sql
   ALTER TABLE patients ENABLE ROW LEVEL SECURITY;
   ALTER TABLE patients FORCE ROW LEVEL SECURITY;
   CREATE POLICY tenant_isolation ON patients
     USING (hospital_id = (SELECT current_setting('app.hospital_id', true))::uuid)
     WITH CHECK (hospital_id = (SELECT current_setting('app.hospital_id', true))::uuid);
   ```

   With no tenant set, `current_setting(..., true)` is NULL, so the policy
   matches nothing: it fails closed. `WITH CHECK` blocks writing a row into
   another hospital. The sub-select lets Postgres evaluate the setting once per
   query.

3. **Roles.** The runtime role keeps no `BYPASSRLS` (`grants_readiness`
   already rejects it) and must not own tables. The migration role owns the
   schema, and `FORCE` makes RLS apply to the owner too, except in migrations
   that deliberately `SET row_security = off`.

4. **Cross-tenant code paths get their own role.** Sign-in, the hospital
   switcher (`/me/hospitals`), and worker claim queries legitimately read
   across hospitals (the `include_all_tenants=True` queries and the
   `system_session()` users). Route them through a second, small connection pool
   whose role has `BYPASSRLS` and grants only on the tables those paths need.
   A settable "cross-tenant" flag checked by the policy would be simpler, but
   any SQL on the connection could set it, so it is not recommended.

5. **Global tables stay outside tenant policies:** `hospitals`, `users`,
   `auth_sessions`, `auth_login_rate_limits`, `system_setup_state`.
   `user_hospital_memberships` gets a policy on `hospital_id` plus the system
   role for cross-hospital reads. `audit_logs` allows `hospital_id IS NULL`
   rows (sign-in events) for INSERT, and SELECT is limited to the current
   hospital.

## Rollout

1. Always set `app.hospital_id` (no policies yet). Add a DB test that fails
   if any tenant-scoped request runs a query without it.
2. Add the policies in a migration, first to a CI database: run the whole
   backend suite as a non-owner runtime role with RLS forced. Any failure is
   either a real leak or a path that needs the system role.
3. Staging, then pilot. Rollback is one migration:
   `ALTER TABLE ... DISABLE ROW LEVEL SECURITY` per table.

## Tests to add

- Connect as the runtime role with hospital A set. Raw SELECT, UPDATE and
  DELETE of hospital B rows return or affect 0 rows, and INSERT with
  `hospital_id = B` fails.
- `tenant_preflight --strict-schema` fails for any table with `hospital_id`
  that lacks `relrowsecurity`, `relforcerowsecurity` and a policy.
- `grants_readiness` checks that only the system role has `BYPASSRLS`.

## Costs and risks

- Every tenant query gains a `hospital_id = $1` predicate. The ORM already adds
  the same filter and migration `202606090001` added tenant-leading indexes,
  so plans should barely change; confirm hot paths with
  `reception_search_plan_diagnostics`.
- Backups and restores must run as the owner or a `BYPASSRLS` role, or
  `pg_dump` silently exports only visible rows. Update the backup runbook.
- Background workers that skip `tenant_session(...)` will see no rows instead
  of all rows. That is the intended fail-closed behaviour, but it can look
  like missing data until those workers are fixed.

## Decisions for the owner

- Accept a second database role and pool for cross-tenant paths.
- Whether audit log reads of NULL-hospital rows (sign-in events) should be
  visible to hospital admins or only to a platform operator.
