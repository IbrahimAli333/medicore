# Pilot Account Setup (Admin + Staff)

How to create the real accounts for the hospital pilot. Do this AFTER
`docker compose -f docker-compose.prod.yml ... up` and `alembic upgrade head`
(see [`pilot-deployment.md`](pilot-deployment.md)). Never reuse the dev seed
(`Staff123!`) in the pilot environment — it refuses to run in production
anyway.

## 1. First admin (bootstrap)

The bootstrap endpoint creates the first admin once. It works on a fresh
install even if non-admin users (for example imported staff) already exist,
and it is closed for good after it succeeds or as soon as any admin exists.
Use an email that no existing account has. In production it also needs the
setup token (`X-Setup-Token` header, value from `BOOTSTRAP_ADMIN_SETUP_TOKEN`).
From a workstation on the hospital LAN:

```bash
curl -X POST https://<site>/api/v1/auth/bootstrap-admin \
  -H "Content-Type: application/json" \
  -H "X-Setup-Token: <BOOTSTRAP_ADMIN_SETUP_TOKEN>" \
  -d '{
    "email": "<your admin email>",
    "full_name": "<your name>",
    "password": "<strong password from the password manager>",
    "role": "admin"
  }'
```

Then sign in at `https://<site>/login`. Verify you can see the Admin area.
Store the admin password in the operator password manager; it cannot be
recovered, only reset by another admin. Create a second admin account early:
if every admin is lost, bootstrap does not reopen, and recovery needs
database break-glass access (see `database-break-glass-access.md`). Remove
`BOOTSTRAP_ADMIN_SETUP_TOKEN` from the environment once setup is done.

## 2. Staff accounts (reception, billing, insurance)

Sign in as admin → **Staff** → create each account (name, email, employee
ID, role, department). Use the combined account creation so the user login
and staff profile are made together. For the pilot slice you need at least:

| Person | Role | Sees |
|---|---|---|
| Designated pilot staff member | `receptionist` | Reception desk, check-in, patients, appointments, visits |
| Cashier/billing person (may be the same person initially) | `billing_officer` | Billing, invoices, payments |
| Insurance handler (optional at start) | `insurance_officer` | Policies, claims, payers |
| You | `admin` | Everything |

Rules that keep the pilot clean:
- One person = one account. No shared logins — the audit trail is per user.
- Set a **temporary strong password** for each person and hand it over in
  person. New accounts are flagged "must change password": at first sign-in
  MediCore opens the Change password screen (English, Azerbaijani, Russian)
  and the API refuses every other call until they choose their own password.
- Forgotten passwords are reset by an admin (there is no self-service reset
  by email). Only admins can reset another user's password. A reset signs the
  person out everywhere and sets the same "must change password" flag. Anyone signed in can change their own
  password from the user menu.
- When someone leaves or must be locked out, set their staff status to
  `suspended` or `terminated` (or deactivate the user). That blocks sign-in
  everywhere and ends their open sessions at once. `on_leave` keeps sign-in
  but grants no module access. Deactivation needs rights over every hospital
  the account belongs to, and nobody can deactivate their own account.
- The clinic operating profile hides inpatient/ED/surgery from non-admin
  roles automatically.

## 3. Verification checklist

- [ ] Bootstrap endpoint returns 409 on a second call (setup complete)
- [ ] Each staff member can sign in and lands on their role's workspace
- [ ] Receptionist cannot open `/billing` (Forbidden page) and vice versa
- [ ] Login failures show up in Audit Logs
- [ ] A wrong-password attempt shows on that user's page under Failed sign-in attempts
- [ ] `notifications-worker` is running: it also deletes failed sign-in records older than `LOGIN_FAILURE_RETENTION_DAYS` (default 90)
- [ ] `Staff123!` does NOT work for any account
- [ ] A new account is sent to Change password at first sign-in, and can
      use the workspace only after changing it
