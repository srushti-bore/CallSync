"""Health and readiness endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_db

router = APIRouter(tags=["health"])


@router.get("/health")
def liveness() -> dict[str, str]:
    """Process liveness endpoint."""
    return {"status": "ok", "service": "callsync-api"}


@router.get("/api/v1/health")
def readiness(session: Session = Depends(get_db)) -> dict[str, str]:
    """Readiness check verifying database connectivity."""
    session.execute(text("SELECT 1"))
    return {"status": "ready", "database": "ok"}
