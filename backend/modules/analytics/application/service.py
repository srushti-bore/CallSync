"""P0 CRM, recording, and AI operational analytics service per SRS Section 12."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from backend.modules.ai_orchestration.domain.models import AIInsight
from backend.modules.crm.domain.models import Account, Contact, Lead, Opportunity, Task
from backend.modules.organization.application.service import OrganizationService
from backend.modules.recording.domain.lifecycle import RecordingLifecycleState
from backend.modules.recording.domain.models import Recording
from backend.platform.context import ActorContext
from backend.platform.errors import AuthorizationError, ValidationAppError


class AnalyticsService:
    """Computes strictly scoped P0 metrics distinguishing zero, unavailable, and incomplete states."""

    @staticmethod
    def _date_bounds(
        start_date: date | None, end_date: date | None
    ) -> tuple[date, date, datetime, datetime]:
        today = datetime.now(timezone.utc).date()
        resolved_end = end_date or today
        resolved_start = start_date or (resolved_end - timedelta(days=30))
        if resolved_start > resolved_end:
            raise ValidationAppError("start_date cannot be after end_date.")
        start_dt = datetime.combine(resolved_start, time.min, tzinfo=timezone.utc)
        end_dt = datetime.combine(resolved_end, time.max, tzinfo=timezone.utc)
        return resolved_start, resolved_end, start_dt, end_dt

    @staticmethod
    def _scope_crm_condition(session: Session, actor: ActorContext, model: Any):
        if actor.scope == "organization":
            return True
        if actor.scope in {"team", "hierarchy"}:
            units = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            if units:
                return or_(
                    model.owner_membership_id == actor.membership_id,
                    model.org_unit_id.in_(units),
                )
        return model.owner_membership_id == actor.membership_id

    @staticmethod
    def _scope_recording_condition(session: Session, actor: ActorContext):
        if actor.scope == "organization":
            return True
        if actor.scope in {"team", "hierarchy"}:
            units = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            if units:
                return or_(
                    Recording.uploader_membership_id == actor.membership_id,
                    Recording.org_unit_id.in_(units),
                )
        return Recording.uploader_membership_id == actor.membership_id

    def get_dashboard_summary(
        self,
        session: Session,
        *,
        actor: ActorContext,
        start_date: date | None = None,
        end_date: date | None = None,
    ) -> dict[str, Any]:
        """Return P0 scoped operational and CRM dashboard with coverage and data-state disclosures."""
        s_date, e_date, start_dt, end_dt = self._date_bounds(start_date, end_date)
        now = datetime.now(timezone.utc)

        # 1. CRM metrics within authorized scope
        accounts_count = int(
            session.scalar(
                select(func.count(Account.id)).where(
                    Account.organization_id == actor.organization_id,
                    Account.archived_at.is_(None),
                    Account.created_at.between(start_dt, end_dt),
                    self._scope_crm_condition(session, actor, Account),
                )
            )
            or 0
        )
        contacts_count = int(
            session.scalar(
                select(func.count(Contact.id)).where(
                    Contact.organization_id == actor.organization_id,
                    Contact.archived_at.is_(None),
                    Contact.created_at.between(start_dt, end_dt),
                    self._scope_crm_condition(session, actor, Contact),
                )
            )
            or 0
        )
        leads_count = int(
            session.scalar(
                select(func.count(Lead.id)).where(
                    Lead.organization_id == actor.organization_id,
                    Lead.archived_at.is_(None),
                    Lead.created_at.between(start_dt, end_dt),
                    self._scope_crm_condition(session, actor, Lead),
                )
            )
            or 0
        )

        opp_rows = list(
            session.execute(
                select(Opportunity.status, func.count(Opportunity.id), func.sum(Opportunity.amount))
                .where(
                    Opportunity.organization_id == actor.organization_id,
                    Opportunity.archived_at.is_(None),
                    Opportunity.created_at.between(start_dt, end_dt),
                    self._scope_crm_condition(session, actor, Opportunity),
                )
                .group_by(Opportunity.status)
            ).all()
        )
        opp_counts = {"open": 0, "won": 0, "lost": 0}
        open_amount_total: float | None = None
        for status, count_val, sum_val in opp_rows:
            if status in opp_counts:
                opp_counts[status] = int(count_val)
            if status == "open" and sum_val is not None:
                open_amount_total = float(sum_val)

        # 2. Task metrics within authorized scope
        task_rows = list(
            session.execute(
                select(Task.status, func.count(Task.id))
                .where(
                    Task.organization_id == actor.organization_id,
                    Task.created_at.between(start_dt, end_dt),
                    self._scope_crm_condition(session, actor, Task),
                )
                .group_by(Task.status)
            ).all()
        )
        task_by_status = {status: int(cnt) for status, cnt in task_rows}
        overdue_tasks = int(
            session.scalar(
                select(func.count(Task.id)).where(
                    Task.organization_id == actor.organization_id,
                    Task.status.in_(["pending", "in_progress"]),
                    Task.due_at.is_not(None),
                    Task.due_at < now,
                    self._scope_crm_condition(session, actor, Task),
                )
            )
            or 0
        )

        # 3. Recording & AI processing metrics within authorized scope
        rec_rows = list(
            session.execute(
                select(Recording.lifecycle_state, func.count(Recording.id))
                .where(
                    Recording.organization_id == actor.organization_id,
                    Recording.lifecycle_state != RecordingLifecycleState.DELETED.value,
                    Recording.created_at.between(start_dt, end_dt),
                    self._scope_recording_condition(session, actor),
                )
                .group_by(Recording.lifecycle_state)
            ).all()
        )
        rec_by_state = {state: int(cnt) for state, cnt in rec_rows}
        total_recordings = sum(rec_by_state.values())
        ai_completed = (
            rec_by_state.get(RecordingLifecycleState.AI_PROCESSING_COMPLETED.value, 0)
            + rec_by_state.get(RecordingLifecycleState.AWAITING_REVIEW.value, 0)
            + rec_by_state.get(RecordingLifecycleState.REVIEWED_OR_CORRECTED.value, 0)
        )
        reviewed_count = rec_by_state.get(RecordingLifecycleState.REVIEWED_OR_CORRECTED.value, 0)
        failed_recordings = rec_by_state.get(RecordingLifecycleState.FAILED.value, 0)

        # Count insights with insufficient evidence flags inside scope
        scoped_insights = list(
            session.scalars(
                select(AIInsight)
                .join(
                    Recording,
                    (Recording.id == AIInsight.recording_id)
                    & (Recording.organization_id == AIInsight.organization_id),
                )
                .where(
                    AIInsight.organization_id == actor.organization_id,
                    AIInsight.created_at.between(start_dt, end_dt),
                    self._scope_recording_condition(session, actor),
                )
            ).all()
        )
        insufficient_evidence_insights = sum(
            1 for ins in scoped_insights if ins.insufficient_evidence_flags_json
        )

        if total_recordings == 0:
            ai_data_state = "unavailable"
            coverage_ratio: float | None = None
        elif ai_completed < total_recordings:
            ai_data_state = "incomplete"
            coverage_ratio = round(ai_completed / total_recordings, 4)
        else:
            ai_data_state = "measured"
            coverage_ratio = 1.0

        return {
            "scope": actor.scope,
            "organization_id": str(actor.organization_id),
            "period": {
                "start_date": s_date.isoformat(),
                "end_date": e_date.isoformat(),
                "timezone": "UTC",
            },
            "freshness_timestamp": now.isoformat(),
            "crm": {
                "data_state": "measured" if (accounts_count + contacts_count + leads_count + sum(opp_counts.values())) > 0 else "zero",
                "accounts_count": accounts_count,
                "contacts_count": contacts_count,
                "leads_count": leads_count,
                "opportunities_open": opp_counts["open"],
                "opportunities_won": opp_counts["won"],
                "opportunities_lost": opp_counts["lost"],
                "open_pipeline_amount": open_amount_total,
            },
            "tasks": {
                "total": sum(task_by_status.values()),
                "pending": task_by_status.get("pending", 0),
                "in_progress": task_by_status.get("in_progress", 0),
                "completed": task_by_status.get("completed", 0),
                "overdue": overdue_tasks,
            },
            "recordings_and_ai": {
                "data_state": ai_data_state,
                "total_recordings": total_recordings,
                "ai_completed_count": ai_completed,
                "reviewed_count": reviewed_count,
                "failed_count": failed_recordings,
                "insufficient_evidence_insights": insufficient_evidence_insights,
                "coverage_ratio": coverage_ratio,
                "by_state": rec_by_state,
                "limitations": (
                    "Recording coverage reflects only authorized, uploaded audio; "
                    "missing or failed recordings do not represent employee performance."
                ),
            },
        }

    def get_member_activity_summary(
        self,
        session: Session,
        *,
        actor: ActorContext,
        start_date: date | None = None,
        end_date: date | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        """Aggregate recording & task counts per authorized member within caller's scope."""
        if actor.scope in {"self", "assigned"}:
            raise AuthorizationError("Team/member analytics require team, hierarchy, or organization scope.")

        s_date, e_date, start_dt, end_dt = self._date_bounds(start_date, end_date)
        bounded_limit = max(1, min(limit, 100))
        bounded_offset = max(0, offset)

        rec_rows = list(
            session.execute(
                select(
                    Recording.uploader_membership_id,
                    func.count(Recording.id),
                )
                .where(
                    Recording.organization_id == actor.organization_id,
                    Recording.lifecycle_state != RecordingLifecycleState.DELETED.value,
                    Recording.created_at.between(start_dt, end_dt),
                    self._scope_recording_condition(session, actor),
                )
                .group_by(Recording.uploader_membership_id)
                .order_by(Recording.uploader_membership_id)
                .offset(bounded_offset)
                .limit(bounded_limit)
            ).all()
        )
        return {
            "scope": actor.scope,
            "period": {"start_date": s_date.isoformat(), "end_date": e_date.isoformat()},
            "members": [
                {
                    "membership_id": str(mem_id),
                    "uploaded_recordings_count": int(cnt),
                }
                for mem_id, cnt in rec_rows
            ],
            "disclosure": (
                "Counts show uploaded recording volume within authorized scope only; "
                "do not equate recording count with employee performance."
            ),
        }
