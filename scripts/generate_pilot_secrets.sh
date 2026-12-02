#!/usr/bin/env bash
# Generate the secrets required for a MediCore pilot/production deployment.
#
# Prints values to stdout only — nothing is written to disk. Copy each value
# into its destination (backend/.env.production, deploy/pilot.env,
# frontend runtime env) and store a copy in the operator's password manager.
# The FIELD_ENCRYPTION_KEY in particular MUST be backed up separately from
# database dumps: dumps hold ciphertext that is unreadable without it.
set -euo pipefail

PYTHON_BIN="${PYTHON_BIN:-python3}"
if [[ -x "backend/.venv/bin/python" ]]; then
  PYTHON_BIN="backend/.venv/bin/python"
fi

echo "# Generated $(date -u +%Y-%m-%dT%H:%M:%SZ) — store these in a password manager."
echo
echo "# backend/.env.production"
echo "SECRET_KEY=$("$PYTHON_BIN" -c 'import secrets; print(secrets.token_urlsafe(48))')"
echo "FIELD_ENCRYPTION_KEY=$("$PYTHON_BIN" -c 'from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())')"
echo
echo "# deploy/pilot.env"
echo "PILOT_DB_PASSWORD=$("$PYTHON_BIN" -c 'import secrets; print(secrets.token_urlsafe(24))')"
echo
echo "# frontend runtime env (reserved; not consumed by app code yet)"
echo "SESSION_SECRET=$("$PYTHON_BIN" -c 'import secrets; print(secrets.token_urlsafe(48))')"
