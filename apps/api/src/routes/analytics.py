"""P0 tenant- and role-scoped operational analytics endpoints."""

from __future__ import annotations

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_analytics_service, get_db, require_perm
from backend.modules.analytics.application.service import AnalyticsService
from backend.platform.context import ActorContext

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/dashboard")
def get_dashboard_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    actor: ActorContext = Depends(require_perm("analytics:read")),
    session: Session = Depends(get_db),
    analytics: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, Any]:
    """Return P0 scoped CRM, task, recording, and AI metrics with coverage disclosures."""
    return analytics.get_dashboard_summary(
        session, actor=actor, start_date=start_date, end_date=end_date
    )


@router.get("/members")
def get_member_analytics(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("analytics:read")),
    session: Session = Depends(get_db),
    analytics: AnalyticsService = Depends(get_analytics_service),
) -> dict[str, Any]:
    """Return authorized team/hierarchy/organization member recording counts."""
    return analytics.get_member_activity_summary(
        session,
        actor=actor,
        start_date=start_date,
        end_date=end_date,
        limit=limit,
        offset=offset,
    )
