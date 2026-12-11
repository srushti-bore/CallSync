"""Centralized tenant-scoped query guard for SQLAlchemy repositories."""

from __future__ import annotations

import uuid
from typing import Any, TypeVar

from sqlalchemy import Select, select
from sqlalchemy.orm import Session

from backend.platform.errors import AuthorizationError, NotFoundError
from backend.platform.persistence.base import TenantScopedMixin

ModelT = TypeVar("ModelT", bound=TenantScopedMixin)


class TenantQueryGuard:
    """Enforces mandatory organization_id scoping on tenant-owned queries."""

    @staticmethod
    def select_for_org(model: type[ModelT], organization_id: uuid.UUID) -> Select[tuple[ModelT]]:
        """Return a SELECT statement strictly filtered by organization_id."""
        if not issubclass(model, TenantScopedMixin):
            raise TypeError(f"{model.__name__} is not a TenantScopedMixin model.")
        return select(model).where(model.organization_id == organization_id)

    @staticmethod
    def get_for_org_or_none(
        session: Session,
        model: type[ModelT],
        organization_id: uuid.UUID,
        record_id: uuid.UUID,
    ) -> ModelT | None:
        """Fetch a single tenant-owned record or return None safely."""
        stmt = TenantQueryGuard.select_for_org(model, organization_id).where(
            getattr(model, "id") == record_id
        )
        return session.scalar(stmt)

    @staticmethod
    def get_for_org_or_404(
        session: Session,
        model: type[ModelT],
        organization_id: uuid.UUID,
        record_id: uuid.UUID,
        *,
        resource_name: str = "Record",
    ) -> ModelT:
        """Fetch a single tenant-owned record or raise NotFoundError without leaking existence."""
        stmt = TenantQueryGuard.select_for_org(model, organization_id).where(
            getattr(model, "id") == record_id
        )
        instance = session.scalar(stmt)
        if instance is None:
            raise NotFoundError(f"{resource_name} not found.")
        return instance

    @staticmethod
    def assert_same_tenant(record: Any, organization_id: uuid.UUID) -> None:
        """Verify an in-memory tenant-owned model matches the active organization."""
        if getattr(record, "organization_id", None) != organization_id:
            raise AuthorizationError("Cross-tenant resource access is prohibited.")
