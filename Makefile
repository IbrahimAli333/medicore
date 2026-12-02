BACKEND_PYTHON ?= $(if $(wildcard backend/.venv/bin/python),.venv/bin/python,$(if $(wildcard .venv/bin/python),../.venv/bin/python,python3))
BACKEND_REPO_PYTHON ?= $(if $(wildcard backend/.venv/bin/python),backend/.venv/bin/python,$(if $(wildcard .venv/bin/python),.venv/bin/python,python3))
BACKEND_SUPPORTED_PYTHON ?= 3.12
NPM ?= npm
SEED_ARGS ?=
CONTAINER_SECURITY_IMAGE_TAG ?= hospital-system-backend:security-audit
TRIVY_IMAGE ?= aquasec/trivy:0.71.2
TRIVY_CACHE_VOLUME ?= hospital-system-trivy-cache
TRIVY_IGNORE_FILE ?= .trivyignore
CONTAINER_SBOM_DIR ?= artifacts/security
CONTAINER_SBOM_FILE ?= $(CONTAINER_SBOM_DIR)/backend-container-sbom.cdx.json
CONTAINER_SBOM_MANIFEST_FILE ?= $(CONTAINER_SBOM_DIR)/backend-container-sbom.sha256.json
CONTAINER_SBOM_ARTIFACT_NAME ?= backend-container-sbom
SECURITY_EXCEPTION_PIP_AUDIT_JSON ?= $(CONTAINER_SBOM_DIR)/production-runtime-pip-audit.unsuppressed.json
SECURITY_EXCEPTION_TRIVY_JSON ?= $(CONTAINER_SBOM_DIR)/backend-container-trivy-unsuppressed.json
SECURITY_EXCEPTION_APPLICABILITY_JSON ?= $(CONTAINER_SBOM_DIR)/security-exception-applicability.json
PRODUCTION_RUNTIME_PYTHON_IMAGE ?= python:3.12-slim-trixie
BACKEND_PYTHON312_IMAGE ?= $(PRODUCTION_RUNTIME_PYTHON_IMAGE)
BACKEND_PYTHON312_TESTS ?= tests/static
PRODUCTION_RUNTIME_PIP_AUDIT_VERSION ?= 2.9.0
DEPLOYMENT_CONFIG_ENV_FILE ?=
DEPLOYMENT_CONFIG_FROM_ENV ?=
DEPLOYMENT_CONFIG_ALLOW_API_DOCS ?=
DEPLOYMENT_TARGET_SMOKE_TIMEOUT ?= 10
PILOT_SMOKE_BASE_URL ?= http://127.0.0.1:8000
PRICE_LIST_CSV ?=
PRICE_LIST_ACTOR ?=
PRICE_LIST_ARGS ?=
DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS ?=
TEST_DATABASE_URL ?= postgresql+psycopg://postgres:postgres@localhost:5432/hospital_system_test
DB_BACKED_TESTS ?= \
	tests/db/test_access_denied_audit.py \
	tests/db/test_me_hospitals.py \
	tests/db/test_billing_payments.py \
	tests/db/test_import_price_list.py \
	tests/db/test_role_assignment_escalation.py \
	tests/db/test_password_change.py \
	tests/db/test_first_admin_setup.py \
	tests/db/test_staff_account_controls.py \
	tests/db/test_login_failures.py \
	tests/db/test_reception_search.py \
	tests/db/test_reception_search_plan_diagnostics.py \
	tests/db/test_seed_synthetic_pilot.py \
	tests/db/test_pharmacy_inventory_dispense_rollback.py \
	tests/db/test_integration_sync_concurrency.py \
	tests/db/test_migrations.py \
	tests/integration/test_auth_api.py::test_database_login_rate_limit_persists_and_clears_with_postgres \
	app/modules/staff/test_account_creation.py::test_create_staff_account_persists_tenant_user_membership_and_profile \
# No active pip-audit suppressions. Keep this variable for explicit emergency
# overrides and to make audit command wiring stable.
PIP_AUDIT_IGNORES ?=
PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES ?=
RELEASE_EVIDENCE_VERIFY_ARGS := --expected-artifact-name '$(CONTAINER_SBOM_ARTIFACT_NAME)'
ifneq ($(strip $(RELEASE_EVIDENCE_EXPECTED_SHA)),)
RELEASE_EVIDENCE_VERIFY_ARGS += --expected-sha '$(RELEASE_EVIDENCE_EXPECTED_SHA)'
endif
ifneq ($(strip $(RELEASE_EVIDENCE_EXPECTED_REPOSITORY)),)
RELEASE_EVIDENCE_VERIFY_ARGS += --expected-repository '$(RELEASE_EVIDENCE_EXPECTED_REPOSITORY)'
endif
ifneq ($(strip $(RELEASE_EVIDENCE_EXPECTED_WORKFLOW)),)
RELEASE_EVIDENCE_VERIFY_ARGS += --expected-workflow '$(RELEASE_EVIDENCE_EXPECTED_WORKFLOW)'
endif
ifneq ($(strip $(RELEASE_EVIDENCE_EXPECTED_RUN_ID)),)
RELEASE_EVIDENCE_VERIFY_ARGS += --expected-run-id '$(RELEASE_EVIDENCE_EXPECTED_RUN_ID)'
endif
ifneq ($(strip $(RELEASE_EVIDENCE_EXPECTED_EVENT_NAME)),)
RELEASE_EVIDENCE_VERIFY_ARGS += --expected-event-name '$(RELEASE_EVIDENCE_EXPECTED_EVENT_NAME)'
endif

.PHONY: help backend-python-version-check backend-repo-python-version-check backend-install backend-test backend-python312-tooling backend-test-db-setup backend-test-db-migrate backend-test-db backend-migrate backend-alembic-heads backend-openapi seed-dev-staff seed-synthetic-pilot refresh-synthetic-pilot-waits seed-export seed-load permissions permissions-check notifications-worker frontend-install frontend-test frontend-e2e frontend-typecheck frontend-build api-types deployment-config-readiness deployment-target-smoke pilot-smoke import-price-list security-exception-readiness security-exception-applicability security-audit production-runtime-dependency-audit container-security-image container-security-audit container-sbom container-sbom-manifest container-release-evidence-verify container-release-evidence test validate validate-full compose-up compose-down db-backup db-restore

help:
	@printf '%s\n' \
		'Targets:' \
		'  backend-python-version-check Check local backend Python is the supported 3.12 toolchain' \
		'  backend-install       Install backend runtime and test dependencies' \
		'  backend-test          Run backend pytest suite' \
		'  backend-python312-tooling Run backend static tests in a Dockerized Python 3.12 toolchain' \
		'  backend-test-db-setup Create the local test database if missing' \
		'  backend-test-db-migrate Apply Alembic migrations to the local test database' \
		'  backend-test-db       Set up and run DB-backed backend tests' \
		'  backend-migrate       Apply Alembic migrations' \
		'  backend-alembic-heads Show Alembic heads' \
		'  backend-openapi       Export backend OpenAPI schema for frontend tooling' \
		'  seed-dev-staff        Seed safe local departments and staff accounts' \
		'  seed-synthetic-pilot  Seed repeatable fictional pilot workflow data (dev-only)' \
		'  refresh-synthetic-pilot-waits  Refresh active fictional waits before demo QA (dev-only)' \
		'  seed-export           Export one JSON seed file per database table' \
		'  seed-load             Load exported database snapshot JSON; refuses metadata-only scaffolds' \
		'  permissions           Export backend RBAC matrix for frontend UX gates' \
		'  permissions-check     Check generated frontend RBAC matrix for drift' \
		'  notifications-worker  Run the notification outbox worker loop locally' \
		'  frontend-install      Install frontend dependencies from package-lock' \
		'  frontend-test         Run frontend unit tests' \
		'  frontend-e2e          Run frontend Playwright smoke tests' \
		'  frontend-typecheck    Run frontend TypeScript checks' \
		'  frontend-build        Build frontend production bundle' \
		'  api-types             Export OpenAPI and regenerate frontend API types' \
		'  deployment-config-readiness Validate a redacted staging/prod env bundle; set DEPLOYMENT_CONFIG_ENV_FILE=path or DEPLOYMENT_CONFIG_FROM_ENV=1' \
		'  import-price-list     Dry-run a price list CSV; set PRICE_LIST_CSV and PRICE_LIST_ACTOR, add PRICE_LIST_ARGS=--apply to commit' \
		'  pilot-smoke           Walk the reception/insurance/billing flow against a running API (writes SMOKE_TEST records); set PILOT_SMOKE_BASE_URL' \
		'  deployment-target-smoke Run redacted read-only target smoke/request-surface checks; set BACKEND_BASE_URL and FRONTEND_ORIGIN' \
		'  security-exception-readiness Check advisory suppression exception register drift' \
		'  security-exception-applicability Check active security suppressions still match scanner findings' \
		'  security-audit        Run dependency vulnerability and committed-secret gates' \
		'  production-runtime-dependency-audit Audit runtime requirements under Python 3.12 container semantics' \
		'  container-security-audit Build and scan the backend container image' \
		'  container-sbom        Generate a backend container CycloneDX SBOM artifact' \
		'  container-sbom-manifest Generate a checksum manifest for the backend container SBOM' \
		'  container-release-evidence-verify Verify the backend container SBOM checksum manifest' \
		'  container-release-evidence Build, scan, and verify backend container evidence' \
		'  test                  Run backend and frontend unit tests' \
		'  validate              Run core local validation gates' \
		'  validate-full         Run core gates plus Playwright smoke tests' \
		'  compose-up            Start Docker Compose stack' \
		'  compose-down          Stop Docker Compose stack'

backend-python-version-check:
	cd backend && $(BACKEND_PYTHON) -m app.scripts.check_python_version --required $(BACKEND_SUPPORTED_PYTHON)

backend-repo-python-version-check:
	PYTHONPATH=backend $(BACKEND_REPO_PYTHON) -m app.scripts.check_python_version --required $(BACKEND_SUPPORTED_PYTHON)

backend-install: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m pip install -r requirements.txt -r requirements-dev.txt

backend-test: backend-python-version-check
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m pytest -q

backend-python312-tooling:
	@if ! command -v docker >/dev/null 2>&1; then \
		printf '%s\n' 'Docker is required for make backend-python312-tooling because local python3.12 is optional.'; \
		exit 2; \
	fi
	@docker info >/dev/null 2>&1 || { \
		printf '%s\n' 'Docker daemon is not available; start Docker and rerun make backend-python312-tooling.'; \
		exit 2; \
	}
	docker run --rm \
		-v $(CURDIR):/workspace:ro \
		-w /workspace/backend \
		$(BACKEND_PYTHON312_IMAGE) \
		sh -c "python --version && python -m venv /tmp/hospital-backend-py312 && . /tmp/hospital-backend-py312/bin/activate && python -m pip install --no-cache-dir --disable-pip-version-check -r requirements-dev.txt && PYTHONDONTWRITEBYTECODE=1 PYTHONPYCACHEPREFIX=/tmp/hospital_pycache python -m pytest $(BACKEND_PYTHON312_TESTS) -q -p no:cacheprovider"

backend-test-db-setup: backend-python-version-check
	cd backend && TEST_DATABASE_URL='$(TEST_DATABASE_URL)' $(BACKEND_PYTHON) -m app.scripts.test_db setup

backend-test-db-migrate: backend-test-db-setup
	cd backend && TEST_DATABASE_URL='$(TEST_DATABASE_URL)' ALEMBIC_DATABASE_URL='$(TEST_DATABASE_URL)' PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.test_db migrate

backend-test-db: backend-test-db-migrate
	cd backend && TEST_DATABASE_URL='$(TEST_DATABASE_URL)' ALEMBIC_DATABASE_URL='$(TEST_DATABASE_URL)' PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m pytest $(DB_BACKED_TESTS) -q -rs

backend-migrate: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m alembic upgrade head

backend-alembic-heads: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m alembic heads

backend-openapi: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.export_openapi --output ../frontend/src/lib/api/openapi.json

seed-dev-staff: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.seed_staff

seed-synthetic-pilot: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.seed_synthetic_pilot

refresh-synthetic-pilot-waits: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.seed_synthetic_pilot --refresh-active-waits

seed-export: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.seed_snapshot export $(SEED_ARGS)

seed-load: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.seed_snapshot load $(SEED_ARGS)

permissions: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.export_permissions --output ../frontend/src/lib/auth/backend-permissions.generated.ts

permissions-check: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.export_permissions --output ../frontend/src/lib/auth/backend-permissions.generated.ts --check

notifications-worker: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.run_notification_outbox --interval 5

frontend-install:
	cd frontend && $(NPM) ci

frontend-test:
	cd frontend && $(NPM) test -- --run

frontend-e2e:
	cd frontend && $(NPM) run test:e2e -- --project=chromium

frontend-typecheck:
	cd frontend && $(NPM) run typecheck

frontend-build:
	cd frontend && $(NPM) run build

api-types: backend-openapi
	cd frontend && $(NPM) run generate:api-types

deployment-config-readiness: backend-python-version-check
	@if [ -z "$(strip $(DEPLOYMENT_CONFIG_ENV_FILE))" ] && [ "$(strip $(DEPLOYMENT_CONFIG_FROM_ENV))" != "1" ]; then \
		printf '%s\n' \
			'Usage: make deployment-config-readiness DEPLOYMENT_CONFIG_ENV_FILE=<path-to-redacted-env-bundle>' \
			'   or: make deployment-config-readiness DEPLOYMENT_CONFIG_FROM_ENV=1' \
			'Optional: DEPLOYMENT_CONFIG_ALLOW_API_DOCS=1 only with explicit release approval.' \
			'The validator prints redacted JSON and exits non-zero on unsafe deployment config.'; \
		exit 2; \
	fi
	@if [ -n "$(strip $(DEPLOYMENT_CONFIG_ENV_FILE))" ] && [ "$(strip $(DEPLOYMENT_CONFIG_FROM_ENV))" = "1" ]; then \
		printf '%s\n' 'Set either DEPLOYMENT_CONFIG_ENV_FILE or DEPLOYMENT_CONFIG_FROM_ENV=1, not both.'; \
		exit 2; \
	fi
	@cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.deployment_config_readiness $(if $(strip $(DEPLOYMENT_CONFIG_ENV_FILE)),--env-file '$(DEPLOYMENT_CONFIG_ENV_FILE)',--from-current-env) $(if $(filter 1,$(strip $(DEPLOYMENT_CONFIG_ALLOW_API_DOCS))),--allow-api-docs,) --json

pilot-smoke: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.pilot_smoke --base-url '$(PILOT_SMOKE_BASE_URL)'

import-price-list: backend-python-version-check
	cd backend && $(BACKEND_PYTHON) -m app.scripts.import_price_list '$(abspath $(PRICE_LIST_CSV))' --actor-email '$(PRICE_LIST_ACTOR)' $(PRICE_LIST_ARGS)

deployment-target-smoke:
	@if ! (cd backend && $(BACKEND_PYTHON) -m app.scripts.check_python_version --required $(BACKEND_SUPPORTED_PYTHON) >/dev/null 2>&1); then \
		printf '%s\n' \
			'{' \
			'  "checks": [],' \
			'  "issues": [' \
			'    {' \
			'      "check": "configuration",' \
			'      "code": "unsupported_backend_python",' \
			'      "field": "BACKEND_PYTHON",' \
			'      "message": "deployment-target-smoke requires Python 3.12; pass BACKEND_PYTHON=/path/to/python3.12 or rebuild backend/.venv."' \
			'    }' \
			'  ],' \
			'  "ok": false,' \
			'  "schema_version": "hospital-system-deployment-target-smoke-v1",' \
			'  "summary": {' \
			'    "redacted": true' \
			'  }' \
			'}'; \
		exit 2; \
	fi
	@cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache BACKEND_BASE_URL='$(BACKEND_BASE_URL)' FRONTEND_ORIGIN='$(FRONTEND_ORIGIN)' DEPLOYMENT_TARGET_SMOKE_TIMEOUT='$(DEPLOYMENT_TARGET_SMOKE_TIMEOUT)' DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS='$(DEPLOYMENT_TARGET_SMOKE_ALLOW_API_DOCS)' REQUEST_MAX_BODY_BYTES='$(REQUEST_MAX_BODY_BYTES)' $(BACKEND_PYTHON) -m app.scripts.deployment_target_smoke --json

security-exception-readiness: backend-python-version-check
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.security_exception_readiness --repo-root .. --json

security-audit: backend-python-version-check security-exception-readiness
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m pip_audit --requirement requirements.txt --progress-spinner off $(PIP_AUDIT_IGNORES)
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m pip_audit --requirement requirements-dev.txt --progress-spinner off $(PIP_AUDIT_IGNORES)
	cd frontend && $(NPM) audit --audit-level=high
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.committed_secret_scan --self-test
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.committed_secret_scan --repo-root ..

production-runtime-dependency-audit: security-exception-readiness
	docker run --rm -v $(CURDIR)/backend:/workspace/backend:ro -w /workspace/backend $(PRODUCTION_RUNTIME_PYTHON_IMAGE) sh -c "python -m pip install --no-cache-dir --disable-pip-version-check 'pip-audit==$(PRODUCTION_RUNTIME_PIP_AUDIT_VERSION)' >/tmp/pip-audit-install.log && python -m pip_audit --requirement requirements.txt --progress-spinner off $(PRODUCTION_RUNTIME_PIP_AUDIT_IGNORES)"

container-security-image:
	docker build --pull --tag $(CONTAINER_SECURITY_IMAGE_TAG) backend

security-exception-applicability: backend-python-version-check security-exception-readiness container-security-image
	mkdir -p $(CONTAINER_SBOM_DIR)
	docker run --rm -v $(CURDIR)/backend:/workspace/backend:ro -v $(CURDIR)/$(CONTAINER_SBOM_DIR):/workspace/$(CONTAINER_SBOM_DIR) -w /workspace/backend $(PRODUCTION_RUNTIME_PYTHON_IMAGE) sh -c 'python -m pip install --no-cache-dir --disable-pip-version-check "pip-audit==$(PRODUCTION_RUNTIME_PIP_AUDIT_VERSION)" >/tmp/pip-audit-install.log && { python -m pip_audit --requirement requirements.txt --format json --output /workspace/$(SECURITY_EXCEPTION_PIP_AUDIT_JSON) --progress-spinner off --desc off --aliases on; status=$$?; [ "$$status" -eq 0 ] || [ "$$status" -eq 1 ]; }'
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v $(TRIVY_CACHE_VOLUME):/root/.cache/trivy -v $(CURDIR)/$(CONTAINER_SBOM_DIR):/workspace/$(CONTAINER_SBOM_DIR) $(TRIVY_IMAGE) image --scanners vuln --severity HIGH,CRITICAL --format json --output /workspace/$(SECURITY_EXCEPTION_TRIVY_JSON) --no-progress --ignorefile /dev/null $(CONTAINER_SECURITY_IMAGE_TAG)
	cd backend && PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache $(BACKEND_PYTHON) -m app.scripts.security_exception_applicability --repo-root .. --pip-audit-json $(SECURITY_EXCEPTION_PIP_AUDIT_JSON) --trivy-json $(SECURITY_EXCEPTION_TRIVY_JSON) --json > ../$(SECURITY_EXCEPTION_APPLICABILITY_JSON); status=$$?; cat ../$(SECURITY_EXCEPTION_APPLICABILITY_JSON); exit $$status

container-security-audit: container-security-image
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v $(TRIVY_CACHE_VOLUME):/root/.cache/trivy -v $(CURDIR)/$(TRIVY_IGNORE_FILE):/workspace/$(TRIVY_IGNORE_FILE):ro $(TRIVY_IMAGE) image --scanners vuln --severity HIGH,CRITICAL --exit-code 1 --no-progress --ignorefile /workspace/$(TRIVY_IGNORE_FILE) $(CONTAINER_SECURITY_IMAGE_TAG)

container-sbom: container-security-image
	mkdir -p $(CONTAINER_SBOM_DIR)
	docker run --rm -v /var/run/docker.sock:/var/run/docker.sock -v $(TRIVY_CACHE_VOLUME):/root/.cache/trivy -v $(CURDIR)/$(CONTAINER_SBOM_DIR):/workspace/$(CONTAINER_SBOM_DIR) $(TRIVY_IMAGE) image --format cyclonedx --output /workspace/$(CONTAINER_SBOM_FILE) --no-progress $(CONTAINER_SECURITY_IMAGE_TAG)
	test -s $(CONTAINER_SBOM_FILE)

container-sbom-manifest: backend-repo-python-version-check
	mkdir -p $(CONTAINER_SBOM_DIR)
	PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache PYTHONPATH=backend $(BACKEND_REPO_PYTHON) -m app.scripts.release_evidence generate --sbom-file $(CONTAINER_SBOM_FILE) --manifest-file $(CONTAINER_SBOM_MANIFEST_FILE) --artifact-name '$(CONTAINER_SBOM_ARTIFACT_NAME)'

container-release-evidence-verify: backend-repo-python-version-check
	PYTHONPYCACHEPREFIX=/private/tmp/hospital_pycache PYTHONPATH=backend $(BACKEND_REPO_PYTHON) -m app.scripts.release_evidence verify --sbom-file $(CONTAINER_SBOM_FILE) --manifest-file $(CONTAINER_SBOM_MANIFEST_FILE) $(RELEASE_EVIDENCE_VERIFY_ARGS)

container-release-evidence: container-security-audit container-sbom
	$(MAKE) container-sbom-manifest
	$(MAKE) container-release-evidence-verify

test: backend-test frontend-test

validate: backend-test backend-alembic-heads permissions-check api-types frontend-test frontend-typecheck frontend-build

validate-full: validate frontend-e2e

compose-up:
	docker compose up --build

compose-down:
	docker compose down

# Database backup/restore (see docs/runbooks/database-backup-restore.md and
# docs/runbooks/backup-restore-rehearsal-2026-08-10.md).
# Container mode: make db-backup DB_CONTAINER=<postgres-container> [DB_NAME=...] [BACKUP_DIR=...]
DB_CONTAINER ?=
DB_NAME ?= hospital_system
DB_USER ?= postgres
BACKUP_DIR ?= backups
RESTORE_FILE ?=

db-backup:
	@if [ -z "$(DB_CONTAINER)" ]; then \
		./scripts/db_backup.sh --local --database $(DB_NAME) --user $(DB_USER) --output-dir $(BACKUP_DIR); \
	else \
		./scripts/db_backup.sh --container $(DB_CONTAINER) --database $(DB_NAME) --user $(DB_USER) --output-dir $(BACKUP_DIR); \
	fi

db-restore:
	@if [ -z "$(RESTORE_FILE)" ]; then echo "Usage: make db-restore RESTORE_FILE=backups/<file>.dump CONFIRM=yes [DB_CONTAINER=...] [DB_NAME=...]"; exit 2; fi
	@if [ "$(CONFIRM)" != "yes" ]; then echo "db-restore DROPS database '$(DB_NAME)'. Re-run with CONFIRM=yes."; exit 3; fi
	@if [ -z "$(DB_CONTAINER)" ]; then \
		./scripts/db_restore.sh --local --backup $(RESTORE_FILE) --database $(DB_NAME) --user $(DB_USER) --yes; \
	else \
		./scripts/db_restore.sh --container $(DB_CONTAINER) --backup $(RESTORE_FILE) --database $(DB_NAME) --user $(DB_USER) --yes; \
	fi
