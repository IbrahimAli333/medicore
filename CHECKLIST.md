# MediCore Clinic Pilot Readiness Checklist

Use this checklist before live outpatient clinic testing. It is intentionally
lightweight and does not replace security, privacy, or clinical governance
review.

For empty staging or production-like deployment approval, use
your deployment release checklist
before this clinic workflow checklist. Real hospital data and old-data load
approval remain separate gates.

## Environment

- HTTPS is enabled for every non-local environment.
- Frontend and backend environments are separated from local development.
- CORS is restricted to approved clinic frontend origins.
- Default development secrets are replaced:
  - `SECRET_KEY`
  - database password
  - admin password
  - any SMTP or notification credentials
- `.env` files are not committed and are stored through the approved deployment
  secret manager.
- Redacted staging or production environment bundles pass
  `make deployment-config-readiness` before deployment approval.
- Approved deployment target backend and frontend origins pass
  `make deployment-target-smoke` before deployment approval.

## Accounts And Access

- Every staff member has an individual role-based account.
- Shared admin or shared staff credentials are not used.
- Default demo passwords are changed before live use.
- Reception, doctor, nurse, lab, pharmacy, finance, and stock users have only
  the modules needed for their daily clinic work.
- Inpatient, ED, and surgery workflows are hidden from normal clinic users.
- Admin users can still verify hospital modules for future rollout testing.
- Direct unauthorized access returns a forbidden screen or backend 403.

## Data Protection

- Database backups are scheduled.
- At least one restore test has been completed and documented.
- Audit logs are enabled and reviewed for:
  - login activity
  - patient record access
  - visit changes
  - billing and insurance updates
  - stock movements and transfers
- Test data is clearly separated from real patient data.

## Operational Smoke Tests

- Receptionist can register, search, schedule, check in, and open a patient
  chart.
- Waiting room moves patients through checked in, in visit, ready, and completed
  states.
- Doctor can open outpatient visits, clinical notes, orders, and results.
- Nurse can see outpatient support work without being sent to inpatient boards.
- Lab orders load without pagination validation errors.
- Pharmacy and stock users see only role-appropriate queues and stock screens.
- Billing and insurance users can open invoices, claims, payments, and denials.
- Stock transfers subtract from source, add to destination, and preserve lot,
  expiry, user, timestamp, reason, and movement history.

## Go-Live Gate

- Empty-environment deployment release evidence has passed through
  the deployment release checklist.
- `make deployment-config-readiness` exits `0` for the approved target
  environment bundle.
- `make deployment-target-smoke` exits `0` for the approved backend origin and
  frontend origin, with redacted JSON evidence retained outside Git.
- `alembic current` and `alembic upgrade head` pass against the target database.
- Backend test suite passes.
- Frontend typecheck passes.
- Frontend production build passes.
- Clinic role smoke tests are completed with named test accounts.
- A rollback plan exists for deployment and database changes.
