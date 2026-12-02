import secrets

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.api.v1.api import api_router
from app.core.config import settings
from app.core.log_config import configure_logging
from app.db.session import TenantScopeError
from app.middleware.request_guardrails import RequestGuardrailsMiddleware
from app.middleware.request_logging import request_logging_middleware

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
HSTS_HEADER_VALUE = "max-age=31536000; includeSubDomains"
CORS_ALLOW_METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"]
CORS_ALLOW_HEADERS = [
    "Accept",
    "Authorization",
    "Content-Type",
    settings.CSRF_HEADER_NAME,
    "X-Hospital-Id",
    "X-Request-ID",
]
CSRF_EXEMPT_PATHS = {
    f"{settings.API_V1_STR}/auth/login",
    f"{settings.API_V1_STR}/auth/csrf-token",
}
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "X-Frame-Options": "DENY",
}


async def csrf_middleware(request: Request, call_next):
    has_session = bool(request.cookies.get(settings.SESSION_COOKIE_NAME))
    if request.method in UNSAFE_METHODS and has_session and request.url.path not in CSRF_EXEMPT_PATHS:
        csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME)
        csrf_header = request.headers.get(settings.CSRF_HEADER_NAME)
        if not csrf_cookie or not csrf_header or not secrets.compare_digest(csrf_cookie, csrf_header):
            return JSONResponse(
                status_code=403,
                content={"detail": "CSRF token missing or invalid"},
            )

    return await call_next(request)


async def security_headers_middleware(request: Request, call_next):
    response = await call_next(request)
    for header, value in SECURITY_HEADERS.items():
        response.headers[header] = value
    if settings.hsts_enabled:
        response.headers["Strict-Transport-Security"] = HSTS_HEADER_VALUE
    return response


def create_app() -> FastAPI:
    configure_logging(settings.LOG_LEVEL)
    docs_enabled = settings.api_docs_enabled
    app = FastAPI(
        title=settings.PROJECT_NAME,
        openapi_url=f"{settings.API_V1_STR}/openapi.json" if docs_enabled else None,
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
    )

    app.include_router(api_router, prefix=settings.API_V1_STR)
    app.middleware("http")(csrf_middleware)
    app.middleware("http")(request_logging_middleware)

    if settings.cors_origins:
        # Keep CORS outside CSRF/routing so browser preflight requests never
        # hit route methods. Guardrails and security headers wrap it below.
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origins,
            allow_credentials=True,
            allow_methods=CORS_ALLOW_METHODS,
            allow_headers=CORS_ALLOW_HEADERS,
        )
    app.add_middleware(
        RequestGuardrailsMiddleware,
        allowed_hosts=settings.allowed_hosts,
        request_max_body_bytes=settings.REQUEST_MAX_BODY_BYTES,
        form_max_body_bytes=settings.FORM_MAX_BODY_BYTES,
    )
    app.middleware("http")(security_headers_middleware)

    @app.exception_handler(TenantScopeError)
    async def tenant_scope_exception_handler(_request: Request, _exc: TenantScopeError):
        return JSONResponse(status_code=403, content={"detail": "Tenant scope violation"})

    return app


app = create_app()
