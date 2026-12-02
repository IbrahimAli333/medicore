# Hospital Management System

FastAPI/PostgreSQL backend and Next.js frontend for a hospital management system.

## Stack

- FastAPI with versioned routes under `/api/v1`
- SQLAlchemy 2.x models
- Alembic migrations
- PostgreSQL via `psycopg`
- Cookie-based JWT sessions with role-based access control
- Docker and Docker Compose support
- Environment configuration through `.env`

## Project Structure

```text
backend/
  app/
    api/
      deps.py
      v1/
        api.py
        endpoints/
    core/
      config.py
      security.py
    crud/
    db/
    models/
    modules/
      <domain>/
        models.py
        schemas.py
        repository.py
        service.py
        router.py
        test_*.py
    schemas/
    services/
  alembic/
    env.py
    versions/
  tests/
    integration/
    db/
frontend/
  src/
  tests/
    e2e/
```

## Local Setup

```bash
cd backend
cp .env.example .env
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload
```

For local test tooling:

```bash
pip install -r requirements-dev.txt
pytest
```

Backend tests are split by scope. Colocate pure utilities, schemas, services,
permission helpers, and small workflow-unit tests beside the Python code they
cover using `test_*.py`. Keep API endpoint tests in `backend/tests/integration/`,
and database transaction, migration, and constraint tests in `backend/tests/db/`.

Root shortcuts are available through `make`:

```bash
make backend-test
make backend-python312-tooling
make api-types
make frontend-test
make seed-dev-staff
make seed-synthetic-pilot
make refresh-synthetic-pilot-waits
make validate
```

`make api-types` exports FastAPI OpenAPI JSON to
`frontend/src/lib/api/openapi.json` and regenerates
`frontend/src/lib/api/generated.d.ts`.
Frontend API modules should import DTOs from that generated file instead of
hand-maintaining backend response shapes.

Database-backed tests run only when `TEST_DATABASE_URL` is set. Use a separate
local database; do not point tests at the normal `hospital_system` development
database.

The safe default local test database is `hospital_system_test`. With PostgreSQL
running on `localhost:5432`, create it if missing, run migrations, and execute
the DB-backed subset with:

```bash
make backend-test-db
```

`make backend-test-db` uses:

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test
```

The helper refuses protected names such as `hospital_system`, `postgres`, and
`template1`, and also refuses database names that do not clearly end in
`_test`. It creates the test database only when missing; it does not drop or
reset databases.

For a full backend run with DB-backed tests enabled:

```bash
TEST_DATABASE_URL=postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test make backend-test
```

The exact tests that skip without `TEST_DATABASE_URL` are listed in
`backend/tests/db/README.md`.

### Python 3.12 backend tooling baseline

Backend local/tooling Make targets require Python 3.12. Rebuild
`backend/.venv` with `python3.12 -m venv .venv`, or pass
`BACKEND_PYTHON=/path/to/python3.12` when invoking backend Make targets. If a
stale Python 3.9 virtualenv is selected, the Makefile version guard fails with
an explicit Python 3.12 message before pip or pytest runs.

To prove the backend tooling path under Python 3.12 without requiring a local
`python3.12` binary, run:

```bash
make backend-python312-tooling
```

This target uses the repo-owned Docker image setting
`BACKEND_PYTHON312_IMAGE`, defaulting to `python:3.12-slim-trixie`. It mounts
the repository read-only, creates a temporary venv inside the container,
installs `backend/requirements-dev.txt` including runtime requirements, and
runs the backend static test suite under Python 3.12. It does not require
production secrets, target database credentials, PHI, real hostnames, staging
access, or a local Python 3.12 install.

## Docker Setup

```bash
cp backend/.env.example backend/.env
docker compose up --build
```

Docker Compose loads `backend/.env.example` by default and overlays
`backend/.env` when present.

Run migrations inside the API container:

```bash
docker compose exec api alembic upgrade head
```

## Production / Pilot Deployment

`docker-compose.prod.yml` is the hardened composition (internal-only
Postgres, non-root API + frontend images, Caddy TLS proxy). Follow
[`docs/runbooks/pilot-deployment.md`](docs/runbooks/pilot-deployment.md);
generate secrets with `./scripts/generate_pilot_secrets.sh` and back up the
database with `make db-backup` (see
[`docs/runbooks/backup-restore-rehearsal-2026-08-10.md`](docs/runbooks/backup-restore-rehearsal-2026-08-10.md)).

## Request Logging

The API writes one JSON line per request to stdout (`app.request` logger) with
`timestamp`, `request_id`, `http_method`, `http_path`, `http_status`,
`duration_ms`, and the staff `user_id`/`hospital_id` when known. `http_path` is
the matched route template (for example `/api/v1/patients/{patient_id}`), so
path values, query strings and request bodies are never written; unmatched
paths are logged as `<unmatched>`. Exceptions keep their type and stack frames
but not their message. Uvicorn's own access log is disabled because it prints
the raw request line. Set the level with `LOG_LEVEL` (default `INFO`). Send
`X-Request-ID` (letters, digits, `.`, `_`, `:`, `-`; at most 128 characters) to
correlate a call; any other value is replaced by a generated id, which is
echoed in the response header.

## First Admin

After migrations, create the first admin account. This works on a fresh
install even when the development staff seed (or any other non-admin users)
already exists. Setup is refused with `409` once any admin exists, and it
closes permanently the first time it succeeds: the `system_setup_state` row it
writes is never removed by the application, so deactivating or deleting admins
later does not reopen it. The first admin must use an email that no existing
account has; setup never promotes an existing (for example seeded) account.
Outside `local`/`development`/`test`, the request also needs the
`X-Setup-Token` header matching `BOOTSTRAP_ADMIN_SETUP_TOKEN`. Upgrading an
install that already has an admin, or where bootstrap already ran, records
setup as complete during migration `202609250002`.

```bash
curl -X POST http://localhost:8000/api/v1/auth/bootstrap-admin \
  -H "Content-Type: application/json" \
  -d '{
    "email": "admin@example.com",
    "full_name": "System Admin",
    "password": "ChangeMe123!",
    "role": "admin"
  }'
```

Then log in with OAuth2 form fields:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=admin@example.com&password=ChangeMe123!"
```

Login sets an httpOnly `hms_session` cookie. Frontend API calls use
`withCredentials`, and protected frontend routes check that cookie before
rendering the dashboard shell. Unsafe cookie-authenticated requests also require
the `X-CSRF-Token` header to match the readable `hms_csrf` cookie.

Each login creates an `auth_sessions` row keyed by the JWT `jti`. `/auth/me`
requires that session to still be active, and logout revokes it. Login attempts
are rate-limited per IP/email pair and login success/failure/logout events are
audited without logging passwords or full tokens.

Failed sign-ins are also stored in `auth_login_failures` (reason, time, IP,
user agent; never the password or the typed email) and linked to the account
when one exists. Admins review them per user with
`GET /api/v1/users/{id}/login-failures` or on the user's page. The login
response is the same `401 Incorrect email or password` for unknown emails,
wrong passwords and deactivated accounts, and unknown emails still spend a
bcrypt check, so neither the answer nor its timing reveals which accounts exist.
Because these records hold IP addresses and user agents, they are deleted after
`LOGIN_FAILURE_RETENTION_DAYS` (default 90): expired rows are purged whenever a
new failure is recorded and hourly by the notifications worker, the review API
never returns them, and `python -m app.scripts.purge_login_failures` purges on
demand (for example right after lowering the setting).

Signed-in users change their own password with `POST /api/v1/auth/change-password`
(`current_password`, `new_password`); this revokes their other sessions. Accounts
created through `/users` or `/staff/accounts`, and passwords reset by an admin,
get `must_change_password: true`; an admin reset also ends every existing session
of that account. While the flag is set, login still succeeds and
`/auth/me` reports the flag, but every other authenticated endpoint returns
`403 Password change required` and the frontend opens `/change-password`. Own
passwords cannot be changed through `PATCH /users/{id}`, which does not check the
current password.

## Development Staff Seed

After running migrations, seed realistic staff accounts for local development/testing:

```bash
cd backend
.venv/bin/python -m app.scripts.seed_staff
```

From the repository root, the same safe dev seed is available as:

```bash
make seed-dev-staff
```

The seed is idempotent: departments are matched by code and staff accounts are matched by email/employee ID, so rerunning the command will update the same records instead of duplicating them. Newly created staff accounts use the temporary password `Staff123!`.

This command is dev-only and refuses to run when `ENVIRONMENT=production`. It is not executed automatically during application startup.

When running inside Docker:

```bash
docker compose exec api python -m app.scripts.seed_staff
```

## Synthetic Pilot Dataset

After migrations, populate a local development database with fictional patients
and connected reception, visit, insurance, claim, invoice, payment, notification,
and audit activity:

```bash
make seed-synthetic-pilot
```

The command first ensures the development staff seed exists, then creates
records marked `SYNTHETIC_PILOT_V1`. It is idempotent, uses reserved
`example.com` patient email addresses, exercises the normal service paths, and
refuses to run outside local/dev/test environments. It never deletes or resets
existing data. Use only a disposable local or test database; never import the
dataset into a hospital production database.

Immediately before demo or visual-audit browser testing, run:

```bash
make refresh-synthetic-pilot-waits
```

This explicit, idempotent development-only command refreshes only the two
active `SYNTHETIC_PILOT_V1` visits to realistic 6- and 18-minute waits. It does
not run during API reads or page rendering, does not revive terminal visits,
does not touch unmarked visits, and does not create records or audit events.
The waits age naturally after the command completes.

## Database Snapshot Seeds

`backend/seed/*.json` is a table-by-table snapshot scaffold. The committed
files are metadata-only and contain no row data, so they are useful for schema
coverage but not for demo hydration.

`make seed-load` only loads JSON files produced by a successful
`make seed-export` against a real database snapshot. It refuses metadata-only
files by default. Use `make seed-dev-staff` for the safe runnable local seed
path when no database snapshot exists.

Production backup, PITR, restore drills, and migration rollback/forward-fix
safety are covered in
[`docs/runbooks/database-backup-restore.md`](docs/runbooks/database-backup-restore.md).
Seed snapshots are not production backup or restore tooling.

## Design Notes

Proposals that are written down but not implemented:

- [Database-level hospital separation with Postgres RLS](docs/design/postgres-row-level-security.md)
- [Safer Debian package pins in the backend Dockerfile](docs/design/backend-dockerfile-package-pins.md)

## Key Endpoints

- `GET /api/v1/health`
- `GET /api/v1/health/db`
- `POST /api/v1/auth/login`
- `GET /api/v1/auth/me`
- `POST /api/v1/auth/bootstrap-admin`
- `GET|POST /api/v1/users`
- `GET|POST /api/v1/patients`
- `GET|POST /api/v1/insurance-companies`
- `GET|POST /api/v1/departments`
- `GET|POST /api/v1/staff`
- `GET|POST /api/v1/visits`
- `GET|POST /api/v1/appointments`
- `GET /api/v1/audit-logs`

Operational endpoints support `skip`, `limit`, `q`, and module-specific filters such as `department_id`, `patient_id`, `doctor_id`, `status`, and date ranges.
