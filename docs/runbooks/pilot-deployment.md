# Pilot Deployment Runbook (docker-compose.prod.yml)

Production/pilot bring-up for MediCore using `docker-compose.prod.yml`:
Postgres (internal network only) + API + frontend + Caddy TLS proxy.
Complements `deployment-release-checklist.md` (operator gate) and
`backup-restore-rehearsal-2026-08-10.md` (backup drill).

## Hosting decision — DECIDED (2026-08-10): machine at the hospital

Chosen by the owner: the pilot runs on a dedicated machine inside the
hospital. Patient data never leaves the building and reception keeps
working during internet outages. The rejected alternative (VPS) remains
viable later if remote administration becomes necessary.

Consequences for this runbook:
- TLS uses Caddy's internal CA (`tls internal` in the Caddyfile). Install
  Caddy's local CA certificate once on each reception/billing workstation
  (https://caddyserver.com/docs/local-https), or browsers will warn.
- Pick a stable LAN hostname (e.g. `medicore.local` via the router's DNS or
  each workstation's hosts file) and use it consistently in the Caddyfile,
  `PILOT_PUBLIC_API_URL`, `BACKEND_CORS_ORIGINS`, and `BACKEND_ALLOWED_HOSTS`.
- Off-machine backup copy means a second physical location in the building
  (external drive) or an encrypted cloud sync — dumps hold ciphertext for
  national IDs, but treat them as sensitive regardless.

### Hospital machine preparation checklist

- [ ] Dedicated machine (not a reception workstation): 4+ cores, 8+ GB RAM,
      SSD with 100+ GB free; any x86-64 box of the last ~6 years is fine
- [ ] UPS so a power blip doesn't corrupt the database mid-write
- [ ] OS: Ubuntu LTS (or Debian stable) with automatic security updates on
- [ ] Docker Engine + compose plugin installed
- [ ] Static LAN IP + the chosen hostname resolvable from workstations
- [ ] OS firewall allows only 80/443 (and SSH from the admin machine)
- [ ] External backup drive connected, or cloud sync tool configured
- [ ] Machine physically in a locked/staff-only room
- [ ] Login to the machine itself is password-protected; disk encryption on

## One-time bring-up

```bash
# 1. Secrets (prints to stdout; store in a password manager)
./scripts/generate_pilot_secrets.sh

# 2. Config files (all three gitignored)
cp backend/.env.production.example backend/.env.production   # fill in secrets, CORS origin, allowed hosts
cp deploy/pilot.env.example deploy/pilot.env                 # fill in DB password + public URL
cp deploy/Caddyfile.example deploy/Caddyfile                 # set site address; `tls internal` for LAN-only

# 3. Validate the configuration before starting anything
make deployment-config-readiness DEPLOYMENT_CONFIG_ENV_FILE=<redacted-env-bundle>

# 4. Build and start
docker compose -f docker-compose.prod.yml --env-file deploy/pilot.env up --build -d

# 5. Migrate
docker compose -f docker-compose.prod.yml exec api alembic upgrade head

# 6. First admin (over HTTPS, from a workstation)
curl -X POST https://<site>/api/v1/auth/bootstrap-admin \
  -H "Content-Type: application/json" \
  -d '{"email": "...", "full_name": "...", "password": "...", "role": "admin"}'
```

## Security posture enforced by this composition

- Postgres has **no published port** — reachable only from api/worker
  containers on the compose network. Verify: `docker compose -f
  docker-compose.prod.yml ps` must show no `5432` mapping.
- Only Caddy publishes ports (80/443). API and frontend are `expose`-only.
- The backend refuses to boot with placeholder `SECRET_KEY` /
  `FIELD_ENCRYPTION_KEY`, insecure cookies, memory rate limiting, or
  wildcard/http CORS in production (`app/core/config.py`); the same
  conditions are pre-checked by `make deployment-config-readiness`.
- `NEXT_PUBLIC_OPERATING_PROFILE=clinic` is the default for the pilot
  (hides inpatient/ED/surgery from non-admin roles).
- Frontend and backend containers run as non-root users.

## Key custody

`FIELD_ENCRYPTION_KEY` encrypts patient national identifiers at rest.
Database dumps contain ciphertext only. **Keep the key in the operator's
password manager AND in a second sealed location; never store it next to
the backups.** Losing the key means losing every stored national ID.

## Routine operations

- Backups: nightly cron + off-machine copy — see
  `backup-restore-rehearsal-2026-08-10.md`. The pilot DB container name is
  `<project>-db-1` (check with `docker compose -f docker-compose.prod.yml ps`).
- Upgrades: `git pull` → rebuild (`up --build -d`) → `alembic upgrade head`.
  Take a backup first, every time.
- Logs: `docker compose -f docker-compose.prod.yml logs -f api` (structured
  request logs carry X-Request-ID; no identifier plaintext is logged).
- Smoke: `make deployment-target-smoke` against the deployed target per the
  deployment release checklist.
