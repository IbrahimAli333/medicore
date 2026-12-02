import os
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.api import deps as deps_module
from app.api.v1.endpoints import auth as auth_endpoint
from app.core.config import settings
from app.core.security import create_access_token, decode_access_token
from app.db.session import get_db
from app.main import app
from app.models.auth_rate_limit import AuthLoginRateLimit
from app.models.enums import UserRole
from app.models.user import User
from app.services.auth_rate_limit import clear_all_login_rate_limits
from app.services import auth_rate_limit

BACKEND_ROOT = Path(__file__).resolve().parents[2]


AUTH_PREFLIGHT_HEADERS = {
    "Access-Control-Request-Method": "POST",
    "Access-Control-Request-Headers": "content-type,x-csrf-token,x-hospital-id",
}


def _test_database_url() -> str:
    database_url = os.getenv("TEST_DATABASE_URL")
    if not database_url:
        pytest.skip("TEST_DATABASE_URL is not configured")
    return database_url


def _upgrade_test_database(database_url: str) -> None:
    config = Config(str(BACKEND_ROOT / "alembic.ini"))
    os.environ["ALEMBIC_DATABASE_URL"] = database_url
    command.upgrade(config, "head")


@pytest.fixture(autouse=True)
def auth_test_state():
    app.dependency_overrides[get_db] = lambda: object()
    clear_all_login_rate_limits()
    yield
    app.dependency_overrides.clear()
    clear_all_login_rate_limits()


def _user(*, active: bool = True) -> User:
    now = datetime.now(timezone.utc)
    return User(
        id=uuid4(),
        email="receptionist@example.com",
        hashed_password="hashed",
        full_name="Reception User",
        role=UserRole.receptionist,
        is_active=active,
        created_at=now,
        updated_at=now,
    )


@pytest.mark.parametrize("origin", ["http://localhost:3000", "http://127.0.0.1:3000"])
def test_auth_login_cors_preflight_allows_local_frontend(origin: str) -> None:
    response = TestClient(app).options(
        "/api/v1/auth/login",
        headers={"Origin": origin, **AUTH_PREFLIGHT_HEADERS},
    )

    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == origin
    assert response.headers["access-control-allow-credentials"] == "true"
    allow_methods = response.headers["access-control-allow-methods"]
    assert "OPTIONS" in allow_methods
    assert "POST" in allow_methods
    allow_headers = response.headers["access-control-allow-headers"].lower()
    assert "content-type" in allow_headers
    assert "x-csrf-token" in allow_headers
    assert "x-hospital-id" in allow_headers


def test_cookie_authenticated_mutations_require_csrf_header() -> None:
    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, "session-token")

    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 403
    assert response.json() == {"detail": "CSRF token missing or invalid"}


def test_cookie_authenticated_mutations_accept_matching_csrf_header() -> None:
    user = _user()
    revoked: list[str] = []
    monkeypatch = pytest.MonkeyPatch()
    monkeypatch.setattr(auth_endpoint, "record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(auth_endpoint, "revoke_auth_session", lambda _db, token_id, *, reason: revoked.append(token_id))
    app.dependency_overrides[deps_module.get_current_user] = lambda: user
    token = create_access_token(uuid4(), additional_claims={"jti": "logout-session"})
    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)
    client.cookies.set(settings.CSRF_COOKIE_NAME, "csrf-token")

    response = client.post(
        "/api/v1/auth/logout",
        headers={settings.CSRF_HEADER_NAME: "csrf-token"},
    )

    assert response.status_code == 204
    assert revoked == ["logout-session"]
    set_cookies = response.headers.get_list("set-cookie")
    assert any(f"{settings.SESSION_COOKIE_NAME}=" in cookie and "Max-Age=0" in cookie for cookie in set_cookies)
    assert any(f"{settings.CSRF_COOKIE_NAME}=" in cookie and "Max-Age=0" in cookie for cookie in set_cookies)
    monkeypatch.undo()


def test_logout_requires_authenticated_session() -> None:
    response = TestClient(app).post("/api/v1/auth/logout")

    assert response.status_code == 401


def test_login_sets_session_and_csrf_cookies(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    sessions: list[dict[str, object]] = []
    audits: list[str] = []

    monkeypatch.setattr(auth_endpoint, "authenticate_user", lambda _db, email, password: user)
    monkeypatch.setattr(
        auth_endpoint,
        "create_auth_session",
        lambda _db, **kwargs: sessions.append(kwargs),
    )
    monkeypatch.setattr(
        auth_endpoint,
        "record_audit_log",
        lambda _db, **kwargs: audits.append(kwargs["action"]),
    )

    response = TestClient(app).post(
        "/api/v1/auth/login",
        data={"username": user.email, "password": "Password123!"},
    )

    assert response.status_code == 200
    assert response.json()["email"] == user.email
    set_cookies = response.headers.get_list("set-cookie")
    assert any(f"{settings.SESSION_COOKIE_NAME}=" in cookie and "HttpOnly" in cookie for cookie in set_cookies)
    assert any(f"{settings.CSRF_COOKIE_NAME}=" in cookie and "HttpOnly" not in cookie for cookie in set_cookies)
    assert sessions and sessions[0]["user_id"] == user.id
    assert sessions[0]["token_id"]
    assert audits == ["login_success"]


def test_jwt_encode_decode_preserves_auth_session_claims() -> None:
    user_id = uuid4()

    token = create_access_token(user_id, additional_claims={"jti": "session-id", "role": "admin"})
    payload = decode_access_token(token)

    assert payload["sub"] == str(user_id)
    assert payload["jti"] == "session-id"
    assert payload["role"] == "admin"
    assert payload["exp"]


def test_auth_me_accepts_active_session_cookie(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    token = create_access_token(user.id, additional_claims={"jti": "active-session", "role": user.role.value})

    monkeypatch.setattr(deps_module, "get_user", lambda _db, user_id: user if user_id == user.id else None)
    monkeypatch.setattr(deps_module, "is_auth_session_active", lambda _db, token_id: token_id == "active-session")

    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 200
    assert response.json()["id"] == str(user.id)


def test_auth_me_rejects_expired_session_token(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    token = create_access_token(
        user.id,
        expires_delta=timedelta(seconds=-1),
        additional_claims={"jti": "expired-session", "role": user.role.value},
    )

    monkeypatch.setattr(deps_module, "get_user", lambda _db, user_id: user)
    monkeypatch.setattr(deps_module, "is_auth_session_active", lambda _db, token_id: True)

    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_auth_me_rejects_invalid_session_token_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    token = create_access_token(user.id, additional_claims={"jti": "active-session", "role": user.role.value})
    header, payload, signature = token.rsplit(".", 2)
    invalid_signature = f"{'a' if signature[0] != 'a' else 'b'}{signature[1:]}"
    invalid_token = ".".join([header, payload, invalid_signature])

    monkeypatch.setattr(deps_module, "get_user", lambda _db, user_id: user)
    monkeypatch.setattr(deps_module, "is_auth_session_active", lambda _db, token_id: True)

    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, invalid_token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_auth_me_rejects_session_token_without_jti(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    token = create_access_token(user.id, additional_claims={"role": user.role.value})

    monkeypatch.setattr(deps_module, "get_user", lambda _db, user_id: user)
    monkeypatch.setattr(deps_module, "is_auth_session_active", lambda _db, token_id: True)

    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_auth_me_rejects_revoked_or_unknown_session(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    token = create_access_token(user.id, additional_claims={"jti": "revoked-session", "role": user.role.value})

    monkeypatch.setattr(deps_module, "get_user", lambda _db, user_id: user)
    monkeypatch.setattr(deps_module, "is_auth_session_active", lambda _db, token_id: False)

    client = TestClient(app)
    client.cookies.set(settings.SESSION_COOKIE_NAME, token)

    response = client.get("/api/v1/auth/me")

    assert response.status_code == 401


def test_login_failures_are_rate_limited(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_endpoint, "authenticate_user", lambda _db, email, password: None)
    monkeypatch.setattr(auth_endpoint, "record_audit_log", lambda *args, **kwargs: None)
    monkeypatch.setattr(auth_endpoint, "record_login_failure", lambda *args, **kwargs: None)
    client = TestClient(app)

    for _ in range(settings.AUTH_LOGIN_RATE_LIMIT_ATTEMPTS):
        response = client.post(
            "/api/v1/auth/login",
            data={"username": "missing@example.com", "password": "WrongPassword123!"},
        )
        assert response.status_code == 401

    response = client.post(
        "/api/v1/auth/login",
        data={"username": "missing@example.com", "password": "WrongPassword123!"},
    )

    assert response.status_code == 429


def test_login_rate_limit_auto_backend_is_database_outside_local(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_rate_limit.settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(auth_rate_limit.settings, "AUTH_LOGIN_RATE_LIMIT_BACKEND", "auto")

    assert auth_rate_limit._backend_name() == "database"


def test_database_login_rate_limit_blocks_across_service_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    class FakeRateLimitDb:
        def __init__(self) -> None:
            self.buckets = {}
            self.commits = 0

        def get(self, _model, identifier, with_for_update=False):
            return self.buckets.get(identifier)

        def add(self, bucket) -> None:
            self.buckets[bucket.identifier] = bucket

        def delete(self, bucket) -> None:
            self.buckets.pop(bucket.identifier, None)

        def commit(self) -> None:
            self.commits += 1

    monkeypatch.setattr(auth_rate_limit.settings, "AUTH_LOGIN_RATE_LIMIT_BACKEND", "database")
    monkeypatch.setattr(auth_rate_limit.settings, "AUTH_LOGIN_RATE_LIMIT_ATTEMPTS", 2)
    db = FakeRateLimitDb()
    request = SimpleNamespace(client=SimpleNamespace(host="203.0.113.10"))

    auth_rate_limit.record_failed_login(db, request, "risk@example.com")
    auth_rate_limit.record_failed_login(db, request, "risk@example.com")

    with pytest.raises(HTTPException) as exc:
        auth_rate_limit.check_login_rate_limit(db, request, "risk@example.com")
    assert exc.value.status_code == 429
    assert db.commits == 2


def test_database_login_rate_limit_persists_and_clears_with_postgres(monkeypatch: pytest.MonkeyPatch) -> None:
    database_url = _test_database_url()
    _upgrade_test_database(database_url)

    monkeypatch.setattr(auth_rate_limit.settings, "AUTH_LOGIN_RATE_LIMIT_BACKEND", "database")
    monkeypatch.setattr(auth_rate_limit.settings, "AUTH_LOGIN_RATE_LIMIT_ATTEMPTS", 2)
    engine = create_engine(database_url, pool_pre_ping=True)
    email = f"rate-limit-{uuid4()}@example.com"
    request = SimpleNamespace(client=SimpleNamespace(host="203.0.113.44"))
    identifier = auth_rate_limit._identifier(request, email)
    try:
        with Session(engine) as session:
            auth_rate_limit.record_failed_login(session, request, email)
            auth_rate_limit.record_failed_login(session, request, email)

        with Session(engine) as verify_session:
            bucket = verify_session.get(AuthLoginRateLimit, identifier)
            assert bucket is not None
            assert bucket.attempts == 2

            with pytest.raises(HTTPException) as exc:
                auth_rate_limit.check_login_rate_limit(verify_session, request, email)
            assert exc.value.status_code == 429

            auth_rate_limit.clear_login_rate_limit(verify_session, request, email)

        with Session(engine) as verify_session:
            assert verify_session.get(AuthLoginRateLimit, identifier) is None
    finally:
        engine.dispose()


def test_bootstrap_admin_rejects_production_without_setup_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth_endpoint.settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(auth_endpoint.settings, "BOOTSTRAP_ADMIN_SETUP_TOKEN", None)
    monkeypatch.setattr(auth_endpoint, "create_first_admin", lambda *_args: pytest.fail("setup must not run"))

    response = TestClient(app).post(
        "/api/v1/auth/bootstrap-admin",
        json={
            "email": "admin@example.com",
            "full_name": "Admin User",
            "password": "Password123!",
            "role": "receptionist",
            "is_active": True,
        },
    )

    assert response.status_code == 403


def test_runtime_auth_code_does_not_import_jose() -> None:
    forbidden_fragments = ("from " + "jose", "import " + "jose", "python-" + "jose")
    runtime_paths = [
        BACKEND_ROOT / "app",
        BACKEND_ROOT / "requirements.txt",
    ]
    matches: list[str] = []
    for path in runtime_paths:
        files = [path] if path.is_file() else path.rglob("*.py")
        for file_path in files:
            text = file_path.read_text()
            if any(fragment in text for fragment in forbidden_fragments):
                matches.append(str(file_path.relative_to(BACKEND_ROOT)))

    assert matches == []


def test_bootstrap_admin_accepts_valid_setup_token_in_production(monkeypatch: pytest.MonkeyPatch) -> None:
    user = _user()
    user.role = UserRole.admin
    fake_db = type("FakeDB", (), {"scalar": lambda self, _statement: None})()
    app.dependency_overrides[get_db] = lambda: fake_db
    monkeypatch.setattr(auth_endpoint.settings, "ENVIRONMENT", "production")
    monkeypatch.setattr(auth_endpoint.settings, "BOOTSTRAP_ADMIN_SETUP_TOKEN", "setup-secret")
    monkeypatch.setattr(auth_endpoint, "create_first_admin", lambda _db, payload: (user, None))
    monkeypatch.setattr(auth_endpoint, "record_audit_log", lambda *args, **kwargs: None)

    response = TestClient(app).post(
        "/api/v1/auth/bootstrap-admin",
        headers={auth_endpoint.settings.BOOTSTRAP_ADMIN_SETUP_TOKEN_HEADER: "setup-secret"},
        json={
            "email": "admin@example.com",
            "full_name": "Admin User",
            "password": "Password123!",
            "role": "receptionist",
            "is_active": True,
        },
    )

    assert response.status_code == 201
    assert response.json()["role"] == "admin"
