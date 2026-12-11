"""Human review and correction service preserving original AI outputs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.modules.ai_orchestration.domain.models import AIInsight, AITranscript
from backend.modules.audit.application.service import AuditService
from backend.modules.crm.domain.models import Task
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.lifecycle import RecordingLifecycleState
from backend.modules.review.domain.models import (
    AICorrection,
    AIReviewRecord,
    AISuggestionAcceptance,
)
from backend.platform.context import ActorContext
from backend.platform.errors import ConflictError, NotFoundError, ValidationAppError
from backend.platform.persistence import TenantQueryGuard

_VALID_TARGET_CATEGORIES = {
    "transcript_text",
    "summary",
    "customer_intent",
    "extracted_field",
    "objection",
    "commitment",
    "next_step",
}

_VALID_REVIEW_STATUSES = {
    "approved",
    "corrected",
    "rejected_insufficient_evidence",
}


class ReviewService:
    """Manages human verification, corrections, and explicit task acceptance."""

    def __init__(self, recording_service: RecordingService) -> None:
        self._recording_service = recording_service

    def get_recording_ai_bundle(
        self, session: Session, *, actor: ActorContext, recording_id: uuid.UUID
    ) -> dict[str, Any]:
        """Return immutable AI transcript/insight alongside separate human corrections."""
        rec = self._recording_service.get_recording_or_404(
            session, actor=actor, recording_id=recording_id
        )
        transcript = session.scalar(
            TenantQueryGuard.select_for_org(AITranscript, actor.organization_id)
            .where(AITranscript.recording_id == rec.id)
            .order_by(AITranscript.created_at.desc())
        )
        insight = session.scalar(
            TenantQueryGuard.select_for_org(AIInsight, actor.organization_id)
            .options(selectinload(AIInsight.claims))
            .where(AIInsight.recording_id == rec.id)
            .order_by(AIInsight.created_at.desc())
        )
        if insight is None:
            raise NotFoundError("No AI analysis available for this recording yet.")

        review_rec = session.scalar(
            TenantQueryGuard.select_for_org(AIReviewRecord, actor.organization_id).where(
                AIReviewRecord.insight_id == insight.id
            )
        )
        corrections = list(
            session.scalars(
                TenantQueryGuard.select_for_org(AICorrection, actor.organization_id)
                .where(AICorrection.insight_id == insight.id)
                .order_by(AICorrection.created_at.asc())
            ).all()
        )
        return {
            "recording": rec,
            "transcript": transcript,
            "insight": insight,
            "review_record": review_rec,
            "corrections": corrections,
        }

    def submit_correction(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        target_category: str,
        corrected_value: Any,
        reason: str,
        field_key: str | None = None,
        evidence_reference: str | None = None,
    ) -> AICorrection:
        """Record a human correction separately without overwriting original AI output."""
        if target_category not in _VALID_TARGET_CATEGORIES:
            raise ValidationAppError(f"Unsupported correction category: {target_category}.")
        if target_category == "extracted_field" and not (field_key and field_key.strip()):
            raise ValidationAppError("field_key is required when correcting an extracted_field.")

        bundle = self.get_recording_ai_bundle(session, actor=actor, recording_id=recording_id)
        rec = bundle["recording"]
        transcript: AITranscript | None = bundle["transcript"]
        insight: AIInsight = bundle["insight"]

        original_value: Any = None
        if target_category == "transcript_text":
            original_value = transcript.full_text if transcript else None
        elif target_category == "summary":
            original_value = insight.summary
        elif target_category == "customer_intent":
            original_value = insight.customer_intent
        elif target_category == "extracted_field":
            original_value = insight.extracted_fields_json.get(field_key or "")
        elif target_category == "objection":
            original_value = insight.objections_json
        elif target_category == "commitment":
            original_value = insight.commitments_json
        elif target_category == "next_step":
            original_value = insight.recommended_next_steps_json

        correction = AICorrection(
            organization_id=actor.organization_id,
            recording_id=rec.id,
            insight_id=insight.id,
            transcript_id=transcript.id if transcript else None,
            target_category=target_category,
            field_key=field_key.strip() if field_key else None,
            original_value_json=original_value,
            corrected_value_json=corrected_value,
            reviewer_user_id=actor.user_id,
            reviewer_membership_id=actor.membership_id,
            reason=reason.strip(),
            evidence_reference=evidence_reference.strip() if evidence_reference else None,
        )
        session.add(correction)
        session.flush()

        self._upsert_review_record(
            session,
            actor=actor,
            recording_id=rec.id,
            insight_id=insight.id,
            status="corrected",
            notes=reason.strip(),
        )
        if rec.lifecycle_state in {
            RecordingLifecycleState.AI_PROCESSING_COMPLETED.value,
            RecordingLifecycleState.AWAITING_REVIEW.value,
            RecordingLifecycleState.REVIEWED_OR_CORRECTED.value,
        }:
            self._recording_service.transition_state(
                session,
                organization_id=actor.organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.REVIEWED_OR_CORRECTED,
                actor_user_id=actor.user_id,
                reason=f"Human correction recorded ({target_category})",
                correlation_id=actor.correlation_id,
                commit=False,
            )

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="ai.correction_submitted",
            target_type="ai_correction",
            target_id=str(correction.id),
            correlation_id=actor.correlation_id,
            metadata={
                "recording_id": str(rec.id),
                "insight_id": str(insight.id),
                "target_category": target_category,
                "field_key": field_key,
            },
        )
        session.commit()
        return correction

    def complete_review(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        review_status: str,
        reviewer_notes: str | None = None,
    ) -> AIReviewRecord:
        if review_status not in _VALID_REVIEW_STATUSES:
            raise ValidationAppError(f"Unsupported review status: {review_status}.")

        bundle = self.get_recording_ai_bundle(session, actor=actor, recording_id=recording_id)
        rec = bundle["recording"]
        insight: AIInsight = bundle["insight"]

        review_rec = self._upsert_review_record(
            session,
            actor=actor,
            recording_id=rec.id,
            insight_id=insight.id,
            status=review_status,
            notes=reviewer_notes.strip() if reviewer_notes else None,
        )
        if rec.lifecycle_state in {
            RecordingLifecycleState.AI_PROCESSING_COMPLETED.value,
            RecordingLifecycleState.AWAITING_REVIEW.value,
            RecordingLifecycleState.REVIEWED_OR_CORRECTED.value,
        }:
            self._recording_service.transition_state(
                session,
                organization_id=actor.organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.REVIEWED_OR_CORRECTED,
                actor_user_id=actor.user_id,
                reason=f"Human review completed: {review_status}",
                correlation_id=actor.correlation_id,
                commit=False,
            )

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="ai.review_completed",
            target_type="ai_review_record",
            target_id=str(review_rec.id),
            correlation_id=actor.correlation_id,
            metadata={"recording_id": str(rec.id), "review_status": review_status},
        )
        session.commit()
        return review_rec

    def accept_suggested_task(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        suggestion_index: int,
        title_override: str | None = None,
        due_at: datetime | None = None,
    ) -> Task:
        """Create a CRM task from an AI suggestion only upon explicit human acceptance (never auto-created)."""
        bundle = self.get_recording_ai_bundle(session, actor=actor, recording_id=recording_id)
        rec = bundle["recording"]
        insight: AIInsight = bundle["insight"]

        steps = insight.recommended_next_steps_json
        if suggestion_index < 0 or suggestion_index >= len(steps):
            raise NotFoundError("AI next-step suggestion index not found.")

        existing = session.scalar(
            select(AISuggestionAcceptance).where(
                AISuggestionAcceptance.insight_id == insight.id,
                AISuggestionAcceptance.suggestion_index == suggestion_index,
            )
        )
        if existing is not None:
            task = TenantQueryGuard.get_for_org_or_404(
                session, Task, actor.organization_id, existing.task_id, resource_name="Task"
            )
            return task

        step_data = steps[suggestion_index]
        task_title = (title_override or step_data.get("claim_text") or "Follow up").strip()[:200]
        entity_type = None
        entity_id = None
        if rec.opportunity_id:
            entity_type, entity_id = "opportunity", rec.opportunity_id
        elif rec.lead_id:
            entity_type, entity_id = "lead", rec.lead_id
        elif rec.contact_id:
            entity_type, entity_id = "contact", rec.contact_id
        elif rec.account_id:
            entity_type, entity_id = "account", rec.account_id

        # Preserve CRM-004: never fabricate due_at if human did not supply one.
        task = Task(
            organization_id=actor.organization_id,
            entity_type=entity_type,
            entity_id=entity_id,
            title=task_title,
            description=f"Accepted from recording {rec.id}",
            status="pending",
            due_at=due_at,
            owner_membership_id=rec.uploader_membership_id,
            org_unit_id=rec.org_unit_id,
            source="ai_accepted",
        )
        session.add(task)
        session.flush()

        session.add(
            AISuggestionAcceptance(
                organization_id=actor.organization_id,
                recording_id=rec.id,
                insight_id=insight.id,
                suggestion_index=suggestion_index,
                task_id=task.id,
                accepted_by_user_id=actor.user_id,
            )
        )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="ai.task_suggestion_accepted",
            target_type="task",
            target_id=str(task.id),
            correlation_id=actor.correlation_id,
            metadata={"recording_id": str(rec.id), "suggestion_index": suggestion_index},
        )
        session.commit()
        return task

    @staticmethod
    def _upsert_review_record(
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        insight_id: uuid.UUID,
        status: str,
        notes: str | None,
    ) -> AIReviewRecord:
        existing = session.scalar(
            TenantQueryGuard.select_for_org(AIReviewRecord, actor.organization_id).where(
                AIReviewRecord.insight_id == insight_id
            )
        )
        now = datetime.now(timezone.utc)
        if existing is None:
            existing = AIReviewRecord(
                organization_id=actor.organization_id,
                recording_id=recording_id,
                insight_id=insight_id,
                review_status=status,
                reviewed_by_user_id=actor.user_id,
                reviewer_notes=notes,
                reviewed_at=now,
            )
            session.add(existing)
        else:
            existing.review_status = status
            existing.reviewed_by_user_id = actor.user_id
            if notes is not None:
                existing.reviewer_notes = notes
            existing.reviewed_at = now
        session.flush()
        return existing
