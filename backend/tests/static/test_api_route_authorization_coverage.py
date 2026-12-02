from __future__ import annotations

from fastapi.routing import APIRoute

from app.api import deps
from app.core.config import settings
from app.main import app

AuthRouteKey = tuple[str, str]


PUBLIC_API_ROUTES: dict[AuthRouteKey, str] = {
    # Public liveness probe for load balancers and uptime checks.
    ("GET", f"{settings.API_V1_STR}/health"): "liveness probe",
    # Public readiness probe; it exposes only a coarse database status.
    ("GET", f"{settings.API_V1_STR}/health/db"): "database readiness probe",
    # Login must be public so unauthenticated users can establish a session.
    ("POST", f"{settings.API_V1_STR}/auth/login"): "session login",
    # CSRF token minting must be public before a cookie-authenticated unsafe request.
    ("GET", f"{settings.API_V1_STR}/auth/csrf-token"): "CSRF token minting",
    # Initial bootstrap is route-public, but test_auth_api verifies the local/setup-token guard.
    ("POST", f"{settings.API_V1_STR}/auth/bootstrap-admin"): "guarded initial admin bootstrap",
}

AUTH_DEPENDENCIES = {
    deps.get_current_user,
    deps.get_current_active_user,
    deps.get_current_hospital,
}
AUTH_DEPENDENCY_QUALNAMES = {
    "require_roles.<locals>.dependency",
    "require_permissions.<locals>.dependency",
}


def _api_route_keys(route: APIRoute, path: str) -> list[AuthRouteKey]:
    return [(method, path) for method in sorted(route.methods or []) if method not in {"HEAD", "OPTIONS"}]


def _iter_api_routes(routes, *, prefix: str = ""):
    for route in routes:
        if isinstance(route, APIRoute):
            path = f"{prefix}{route.path}"
            if path.startswith(settings.API_V1_STR):
                yield route, path
            continue

        include_context = getattr(route, "include_context", None)
        original_router = getattr(route, "original_router", None)
        if include_context is not None and original_router is not None:
            yield from _iter_api_routes(
                original_router.routes,
                prefix=f"{prefix}{include_context.prefix}",
            )


def _has_auth_dependency(dependant) -> bool:
    call = dependant.call
    if call in AUTH_DEPENDENCIES:
        return True
    if (
        getattr(call, "__module__", None) == deps.__name__
        and getattr(call, "__qualname__", None) in AUTH_DEPENDENCY_QUALNAMES
    ):
        return True
    return any(_has_auth_dependency(child) for child in dependant.dependencies)


def test_api_routes_are_explicitly_public_or_auth_protected() -> None:
    registered_routes: set[AuthRouteKey] = set()
    uncovered_routes: list[str] = []

    for route, path in _iter_api_routes(app.routes):
        for key in _api_route_keys(route, path):
            registered_routes.add(key)
            if key in PUBLIC_API_ROUTES:
                continue
            if not _has_auth_dependency(route.dependant):
                method, path = key
                uncovered_routes.append(f"{method} {path} ({route.name})")

    stale_public_allowlist = sorted(set(PUBLIC_API_ROUTES) - registered_routes)

    assert stale_public_allowlist == []
    assert uncovered_routes == []
