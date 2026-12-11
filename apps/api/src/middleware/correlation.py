"""Request correlation and contextvar cleanup middleware."""

from __future__ import annotations

import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from backend.platform.observability.logging import (
    actor_user_id_var,
    correlation_id_var,
    organization_id_var,
)


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Attach a correlation ID to each request/response and clear contextvars afterward."""

    async def dispatch(self, request: Request, call_next) -> Response:
        correlation_id = request.headers.get("X-Correlation-ID") or f"req_{uuid.uuid4().hex}"
        token_corr = correlation_id_var.set(correlation_id)
        token_org = organization_id_var.set(None)
        token_actor = actor_user_id_var.set(None)
        request.state.correlation_id = correlation_id
        try:
            response = await call_next(request)
            response.headers["X-Correlation-ID"] = correlation_id
            return response
        finally:
            correlation_id_var.reset(token_corr)
            organization_id_var.reset(token_org)
            actor_user_id_var.reset(token_actor)
