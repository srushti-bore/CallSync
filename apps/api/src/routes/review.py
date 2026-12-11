"""AI intelligence view, human corrections, review completion, and usage ledger endpoints."""

from __future__ import annotations

import uuid
from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from apps.api.src.dependencies import get_db, get_review_service, require_perm
from apps.api.src.schemas.crm import TaskResponse
from apps.api.src.schemas.recording import (
    AcceptSuggestedTaskRequest,
    AIUsageLedgerResponse,
    CompleteReviewRequest,
    CorrectionRequest,
    CorrectionResponse,
    ReviewRecordResponse,
)
from backend.modules.ai_orchestration.application.service import AIOrchestrationService
from backend.modules.review.application.service import ReviewService
from backend.platform.context import ActorContext

router = APIRouter(tags=["ai-review"])


@router.get("/recordings/{recording_id}/intelligence")
def get_recording_intelligence(
    recording_id: uuid.UUID,
    actor: ActorContext = Depends(require_perm("ai:read")),
    session: Session = Depends(get_db),
    review_service: ReviewService = Depends(get_review_service),
) -> dict[str, Any]:
    """Return immutable AI transcript/insight separately from human corrections."""
    bundle = review_service.get_recording_ai_bundle(
        session, actor=actor, recording_id=recording_id
    )
    transcript = bundle["transcript"]
    insight = bundle["insight"]
    review_rec = bundle["review_record"]
    corrections = bundle["corrections"]

    return {
        "recording_id": str(bundle["recording"].id),
        "lifecycle_state": bundle["recording"].lifecycle_state,
        "transcript": (
            {
                "id": str(transcript.id),
                "model_id": transcript.model_id,
                "prompt_version": transcript.prompt_version,
                "language_code": transcript.language_code,
                "speaker_attribution_reliable": transcript.speaker_attribution_reliable,
                "full_text": transcript.full_text,
                "segments": transcript.segments_json,
            }
            if transcript
            else None
        ),
        "original_ai_output": {
            "id": str(insight.id),
            "provider_name": insight.provider_name,
            "model_id": insight.model_id,
            "prompt_version": insight.prompt_version,
            "industry_context": insight.industry_context,
            "summary": insight.summary,
            "customer_intent": insight.customer_intent,
            "sentiment_signal": insight.sentiment_signal,
            "sentiment_confidence": insight.sentiment_confidence,
            "extracted_fields": insight.extracted_fields_json,
            "objections": insight.objections_json,
            "commitments": insight.commitments_json,
            "recommended_next_steps": insight.recommended_next_steps_json,
            "industry_evaluation": insight.industry_evaluation_json,
            "insufficient_evidence_flags": insight.insufficient_evidence_flags_json,
            "security_flags": insight.security_flags_json,
            "claims": [
                {
                    "id": str(c.id),
                    "claim_text": c.claim_text,
                    "classification": c.classification,
                    "confidence": c.confidence,
                    "transcript_start_ms": c.transcript_start_ms,
                    "transcript_end_ms": c.transcript_end_ms,
                    "transcript_excerpt": c.transcript_excerpt,
                }
                for c in insight.claims
            ],
        },
        "review": (
            {
                "id": str(review_rec.id),
                "review_status": review_rec.review_status,
                "reviewed_by_user_id": str(review_rec.reviewed_by_user_id)
                if review_rec.reviewed_by_user_id
                else None,
                "reviewer_notes": review_rec.reviewer_notes,
                "reviewed_at": review_rec.reviewed_at.isoformat() if review_rec.reviewed_at else None,
            }
            if review_rec
            else {"review_status": "pending_review"}
        ),
        "human_corrections": [
            {
                "id": str(cor.id),
                "target_category": cor.target_category,
                "field_key": cor.field_key,
                "original_value": cor.original_value_json,
                "corrected_value": cor.corrected_value_json,
                "reviewer_user_id": str(cor.reviewer_user_id),
                "reason": cor.reason,
                "evidence_reference": cor.evidence_reference,
                "created_at": cor.created_at.isoformat(),
            }
            for cor in corrections
        ],
    }


@router.post("/recordings/{recording_id}/corrections", response_model=CorrectionResponse, status_code=201)
def submit_correction(
    recording_id: uuid.UUID,
    payload: CorrectionRequest,
    actor: ActorContext = Depends(require_perm("ai:review")),
    session: Session = Depends(get_db),
    review_service: ReviewService = Depends(get_review_service),
) -> CorrectionResponse:
    cor = review_service.submit_correction(
        session,
        actor=actor,
        recording_id=recording_id,
        target_category=payload.target_category,
        field_key=payload.field_key,
        corrected_value=payload.corrected_value,
        reason=payload.reason,
        evidence_reference=payload.evidence_reference,
    )
    return CorrectionResponse(
        id=cor.id,
        target_category=cor.target_category,
        field_key=cor.field_key,
        original_value=cor.original_value_json,
        corrected_value=cor.corrected_value_json,
        reviewer_user_id=cor.reviewer_user_id,
        reason=cor.reason,
        evidence_reference=cor.evidence_reference,
        created_at=cor.created_at,
    )


@router.post("/recordings/{recording_id}/review", response_model=ReviewRecordResponse)
def complete_review(
    recording_id: uuid.UUID,
    payload: CompleteReviewRequest,
    actor: ActorContext = Depends(require_perm("ai:review")),
    session: Session = Depends(get_db),
    review_service: ReviewService = Depends(get_review_service),
) -> ReviewRecordResponse:
    rev = review_service.complete_review(
        session,
        actor=actor,
        recording_id=recording_id,
        review_status=payload.review_status,
        reviewer_notes=payload.reviewer_notes,
    )
    return ReviewRecordResponse(
        id=rev.id,
        recording_id=rev.recording_id,
        insight_id=rev.insight_id,
        review_status=rev.review_status,
        reviewed_by_user_id=rev.reviewed_by_user_id,
        reviewer_notes=rev.reviewer_notes,
        reviewed_at=rev.reviewed_at,
    )


@router.post(
    "/recordings/{recording_id}/suggested-tasks/{suggestion_index}/accept",
    response_model=TaskResponse,
    status_code=201,
)
def accept_suggested_task(
    recording_id: uuid.UUID,
    suggestion_index: int,
    payload: AcceptSuggestedTaskRequest,
    actor: ActorContext = Depends(require_perm("ai:review")),
    _crm_actor: ActorContext = Depends(require_perm("crm:write")),
    session: Session = Depends(get_db),
    review_service: ReviewService = Depends(get_review_service),
) -> TaskResponse:
    task = review_service.accept_suggested_task(
        session,
        actor=actor,
        recording_id=recording_id,
        suggestion_index=suggestion_index,
        title_override=payload.title_override,
        due_at=payload.due_at,
    )
    return TaskResponse(
        id=task.id,
        entity_type=task.entity_type,
        entity_id=task.entity_id,
        title=task.title,
        description=task.description,
        status=task.status,
        due_at=task.due_at,
        owner_membership_id=task.owner_membership_id,
        source=task.source,
        completed_at=task.completed_at,
    )


@router.get("/ai/usage", response_model=list[AIUsageLedgerResponse])
def list_ai_usage(
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    actor: ActorContext = Depends(require_perm("analytics:read")),
    session: Session = Depends(get_db),
) -> list[AIUsageLedgerResponse]:
    rows = AIOrchestrationService.list_usage_for_actor(
        session, actor=actor, limit=limit, offset=offset
    )
    return [
        AIUsageLedgerResponse(
            id=r.id,
            recording_id=r.recording_id,
            attempt_number=r.attempt_number,
            provider_name=r.provider_name,
            model_id=r.model_id,
            processing_category=r.processing_category,
            audio_duration_ms=r.audio_duration_ms,
            input_tokens=r.input_tokens,
            output_tokens=r.output_tokens,
            status=r.status,
            error_code=r.error_code,
            created_at=r.created_at,
        )
        for r in rows
    ]
