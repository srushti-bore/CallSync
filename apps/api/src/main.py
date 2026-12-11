"""CallSync FastAPI application factory and entrypoint."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.openapi.utils import get_openapi
from sqlalchemy import Engine

from apps.api.src.middleware.correlation import CorrelationMiddleware
from apps.api.src.middleware.error_handling import register_exception_handlers
from apps.api.src.routes.analytics import router as analytics_router
from apps.api.src.routes.audit import router as audit_router
from apps.api.src.routes.auth import router as auth_router
from apps.api.src.routes.crm import router as crm_router
from apps.api.src.routes.events import router as events_router
from apps.api.src.routes.health import router as health_router
from apps.api.src.routes.organization import router as org_router
from apps.api.src.routes.platform_ops import router as platform_ops_router
from apps.api.src.routes.recordings import router as recordings_router
from apps.api.src.routes.review import router as review_router
from backend.platform.config import Settings, get_settings
from backend.platform.observability import configure_logging
from backend.platform.persistence import create_db_engine, create_session_factory
from backend.platform.security import SlidingWindowRateLimiter


def create_app(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
) -> FastAPI:
    """Create and configure the CallSync FastAPI application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    db_engine = engine or create_db_engine(cfg)
    session_factory = create_session_factory(db_engine)

    app = FastAPI(
        title=cfg.app_name,
        version="0.1.0",
        docs_url="/docs" if cfg.env != "production" else None,
        redoc_url="/redoc" if cfg.env != "production" else None,
    )
    app.state.settings = cfg
    app.state.engine = db_engine
    app.state.session_factory = session_factory
    app.state.rate_limiter = SlidingWindowRateLimiter(
        max_attempts=cfg.auth_rate_limit_max_attempts,
        window_seconds=cfg.auth_rate_limit_window_seconds,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.add_middleware(CorrelationMiddleware)
    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(auth_router, prefix=cfg.api_v1_prefix)
    app.include_router(audit_router, prefix=cfg.api_v1_prefix)
    app.include_router(org_router, prefix=cfg.api_v1_prefix)
    app.include_router(crm_router, prefix=cfg.api_v1_prefix)
    app.include_router(recordings_router, prefix=cfg.api_v1_prefix)
    app.include_router(events_router, prefix=cfg.api_v1_prefix)
    app.include_router(review_router, prefix=cfg.api_v1_prefix)
    app.include_router(analytics_router, prefix=cfg.api_v1_prefix)
    app.include_router(platform_ops_router, prefix=cfg.api_v1_prefix)

    def custom_openapi() -> dict[str, Any]:
        if app.openapi_schema:
            return app.openapi_schema
        schema = get_openapi(
            title=app.title,
            version=app.version,
            description=(
                "CallSync Multi-Tenant CRM & AI Call-Intelligence API. "
                "All protected routes enforce Bearer JWT authentication, explicit "
                "organization context (JWT org claim or X-Organization-ID header), "
                "RBAC permissions, and tenant isolation."
            ),
            routes=app.routes,
        )
        components = schema.setdefault("components", {})
        schemas = components.setdefault("schemas", {})
        schemas.setdefault(
            "ErrorDetail",
            {
                "title": "ErrorDetail",
                "type": "object",
                "properties": {
                    "field": {"type": "string"},
                    "message": {"type": "string"},
                    "type": {"type": "string"},
                },
                "additionalProperties": True,
            },
        )
        schemas.setdefault(
            "ErrorBody",
            {
                "title": "ErrorBody",
                "type": "object",
                "required": ["code", "message", "correlation_id", "details"],
                "properties": {
                    "code": {"type": "string"},
                    "message": {"type": "string"},
                    "correlation_id": {"type": "string"},
                    "details": {
                        "type": "array",
                        "items": {"$ref": "#/components/schemas/ErrorDetail"},
                    },
                },
            },
        )
        schemas.setdefault(
            "ErrorEnvelope",
            {
                "title": "ErrorEnvelope",
                "type": "object",
                "required": ["error"],
                "properties": {
                    "error": {"$ref": "#/components/schemas/ErrorBody"},
                },
            },
        )
        sec_schemes = components.setdefault("securitySchemes", {})
        sec_schemes.setdefault(
            "HTTPBearer",
            {
                "type": "http",
                "scheme": "bearer",
                "bearerFormat": "JWT",
                "description": "Custom FastAPI short-lived JWT access token.",
            },
        )
        error_ref = {"$ref": "#/components/schemas/ErrorEnvelope"}
        for path_item in schema.get("paths", {}).values():
            for operation in path_item.values():
                if not isinstance(operation, dict):
                    continue
                responses = operation.setdefault("responses", {})
                responses.setdefault(
                    "422",
                    {
                        "description": "Validation Error",
                        "content": {"application/json": {"schema": error_ref}},
                    },
                )
                if operation.get("security"):
                    for status_code, desc in (
                        ("401", "Authentication Failed"),
                        ("403", "Authorization Denied"),
                        ("404", "Resource Not Found"),
                    ):
                        responses.setdefault(
                            status_code,
                            {
                                "description": desc,
                                "content": {"application/json": {"schema": error_ref}},
                            },
                        )
        app.openapi_schema = schema
        return schema

    app.openapi = custom_openapi  # type: ignore[method-assign]
    return app


app = create_app()
