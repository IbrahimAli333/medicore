"""One structured log record per request.

The logged path is the matched route template (``/api/v1/patients/{patient_id}``),
never the raw URL, so path parameters, query strings and request bodies stay out
of the logs. Requests that match no route are logged as ``UNMATCHED_PATH``.
"""

from __future__ import annotations

import logging
import re
import time
from collections.abc import Awaitable, Callable
from typing import Optional
from uuid import UUID, uuid4

from starlette.requests import Request
from starlette.routing import BaseRoute
from starlette.responses import Response

REQUEST_ID_HEADER = "X-Request-ID"
MAX_REQUEST_ID_LENGTH = 128
# Client-supplied request ids are echoed and logged; keep them to opaque tokens.
REQUEST_ID_PATTERN = re.compile(rf"^[A-Za-z0-9._:-]{{1,{MAX_REQUEST_ID_LENGTH}}}$")
UNMATCHED_PATH = "<unmatched>"

logger = logging.getLogger("app.request")


def set_request_user(request: Request, user_id: UUID) -> None:
    request.state.user_id = str(user_id)


def set_request_hospital(request: Request, hospital_id: UUID) -> None:
    request.state.hospital_id = str(hospital_id)


async def request_logging_middleware(
    request: Request,
    call_next: Callable[[Request], Awaitable[Response]],
) -> Response:
    request_id = _resolve_request_id(request.headers.get(REQUEST_ID_HEADER))
    request.state.request_id = request_id
    started_at = time.perf_counter()

    try:
        response = await call_next(request)
    except Exception:
        duration_ms = _duration_ms(started_at)
        logger.exception(
            "request_failed",
            extra=_log_context(request, request_id=request_id, status_code=500, duration_ms=duration_ms),
        )
        raise

    duration_ms = _duration_ms(started_at)
    response.headers[REQUEST_ID_HEADER] = request_id
    logger.info(
        "request_completed",
        extra=_log_context(request, request_id=request_id, status_code=response.status_code, duration_ms=duration_ms),
    )
    return response


def _resolve_request_id(header_value: str | None) -> str:
    if header_value:
        candidate = header_value.strip()
        if REQUEST_ID_PATTERN.fullmatch(candidate):
            return candidate
    return str(uuid4())


def route_path(request: Request) -> str:
    """The matched route template, including router prefixes, or ``UNMATCHED_PATH``."""
    route = request.scope.get("route")
    if route is None:
        route = _starlette_route_for_endpoint(request)
    if route is None:
        return UNMATCHED_PATH
    # FastAPI keeps the prefixed template of an included router's route here;
    # ``route.path_format`` alone lacks the include prefix. Both are templates.
    fastapi_scope = request.scope.get("fastapi")
    effective_route = fastapi_scope.get("effective_route_context") if isinstance(fastapi_scope, dict) else None
    for candidate in (getattr(effective_route, "path_format", None), getattr(route, "path_format", None)):
        if isinstance(candidate, str) and candidate:
            return candidate
    return UNMATCHED_PATH


def _starlette_route_for_endpoint(request: Request) -> Optional[BaseRoute]:
    # Plain Starlette routes (/docs, /openapi.json) record only the endpoint in the scope.
    endpoint = request.scope.get("endpoint")
    app = request.scope.get("app")
    if endpoint is None or app is None:
        return None
    for route in getattr(app, "routes", ()):
        if getattr(route, "endpoint", None) is endpoint:
            return route
    return None


def _duration_ms(started_at: float) -> float:
    return round((time.perf_counter() - started_at) * 1000, 3)


def _log_context(
    request: Request,
    *,
    request_id: str,
    status_code: int,
    duration_ms: float,
) -> dict[str, object]:
    context: dict[str, object] = {
        "request_id": request_id,
        "http_method": request.method,
        "http_path": route_path(request),
        "http_status": status_code,
        "duration_ms": duration_ms,
    }
    hospital_id = getattr(request.state, "hospital_id", None)
    if hospital_id:
        context["hospital_id"] = hospital_id
    user_id = getattr(request.state, "user_id", None)
    if user_id:
        context["user_id"] = user_id
    return context
