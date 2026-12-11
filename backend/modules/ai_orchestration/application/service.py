"""AI orchestration service driving transcription, analysis, evidence gating, and usage accounting."""

from __future__ import annotations

import os
import tempfile
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from backend.modules.ai_orchestration.application.prompts import (
    build_analysis_prompts,
    build_transcription_prompts,
)
from backend.modules.ai_orchestration.application.security import validate_and_gate_analysis
from backend.modules.ai_orchestration.application.segmentation import (
    build_audio_segments,
    merge_segmented_transcripts,
)
from backend.modules.ai_orchestration.domain.models import (
    AIClaimEvidence,
    AIInsight,
    AITranscript,
    AIUsageLedger,
)
from backend.modules.ai_orchestration.ports.ai_provider import (
    AIProviderPort,
    CallAnalysisRequest,
    TranscriptionRequest,
)
from backend.modules.audit.application.service import AuditService
from backend.modules.identity_access.domain.models import Organization
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.lifecycle import RecordingLifecycleState
from backend.modules.recording.domain.models import Recording
from backend.modules.recording.ports.storage import StoragePort
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.errors import DependencyError, RateLimitError, ValidationAppError
from backend.platform.observability import redact_mapping
from backend.platform.persistence import TenantQueryGuard


class AIOrchestrationService:
    """Executes tenant-validated, industry-aware, evidence-linked AI processing."""

    def __init__(
        self,
        settings: Settings,
        ai_provider: AIProviderPort,
        storage: StoragePort,
        recording_service: RecordingService,
    ) -> None:
        self._settings = settings
        self._ai = ai_provider
        self._storage = storage
        self._recording_service = recording_service

    def process_recording(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        recording_id: uuid.UUID,
        job_run_id: uuid.UUID | None = None,
        attempt_number: int = 1,
        actor_user_id: uuid.UUID | None = None,
        crm_context_note: str | None = None,
        correlation_id: str | None = None,
    ) -> AIInsight:
        """Run validation (if needed), Gemini STT, industry-aware analysis, and usage ledger."""
        org = session.get(Organization, organization_id)
        if org is None or org.status != "active":
            raise ValidationAppError("Organization is invalid or inactive.")

        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, organization_id, recording_id, resource_name="Recording"
        )

        # Idempotent return if this job_run already produced an insight
        if job_run_id is not None:
            existing_insight = session.scalar(
                TenantQueryGuard.select_for_org(AIInsight, organization_id)
                .options(selectinload(AIInsight.claims))
                .where(AIInsight.job_run_id == job_run_id)
            )
            if existing_insight is not None:
                return existing_insight

        if rec.retention_status in {"deletion_pending", "deleted"} or rec.failure_code == "DELETION_FAILED":
            raise ValidationAppError("Deletion-pending or deletion-failed recordings cannot be processed.")

        if rec.lifecycle_state == RecordingLifecycleState.FAILED.value:
            target_state = (
                RecordingLifecycleState.VALIDATION_PENDING
                if rec.failure_code in {"STORAGE_OBJECT_INVALID", "CHECKSUM_MISMATCH", "SIZE_MISMATCH"}
                else RecordingLifecycleState.QUEUED_FOR_PROCESSING
            )
            rec = self._recording_service.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=target_state,
                actor_user_id=actor_user_id,
                reason="Replaying failed recording job",
                correlation_id=correlation_id,
                commit=True,
            )

        if rec.lifecycle_state == RecordingLifecycleState.VALIDATION_PENDING.value:
            rec = self._recording_service.validate_recording_object(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                actor_user_id=actor_user_id,
                correlation_id=correlation_id,
            )
            if rec.lifecycle_state == RecordingLifecycleState.FAILED.value:
                raise ValidationAppError(rec.failure_reason or "Recording failed integrity validation.")

        if rec.lifecycle_state == RecordingLifecycleState.VALIDATED.value:
            rec = self._recording_service.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.QUEUED_FOR_PROCESSING,
                actor_user_id=actor_user_id,
                reason="Queued for Gemini AI processing",
                correlation_id=correlation_id,
                commit=True,
            )

        if rec.lifecycle_state == RecordingLifecycleState.QUEUED_FOR_PROCESSING.value:
            rec = self._recording_service.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.PROCESSING,
                actor_user_id=actor_user_id,
                reason="AI processing started",
                correlation_id=correlation_id,
                commit=True,
            )

        # Step 1: Stream audio to temporary file once & execute segmented Gemini STT
        stt_sys, stt_user = build_transcription_prompts()
        attempt_key = max(attempt_number, 1)
        stt_idem = f"usage:{job_run_id or rec.id}:attempt:{attempt_key}:transcription"
        ext = os.path.splitext(rec.original_filename or "")[1] or ".bin"
        tmp_fd, tmp_audio_path = tempfile.mkstemp(prefix="callsync_ai_", suffix=ext)
        os.close(tmp_fd)
        plan = None
        try:
            self._storage.download_to_file(rec.storage_object_key, tmp_audio_path)
            plan = build_audio_segments(
                tmp_audio_path,
                mime_type=rec.mime_type,
                declared_duration_ms=rec.duration_ms,
                segment_duration_ms=self._settings.gemini_segment_duration_ms,
                overlap_ms=self._settings.gemini_segment_overlap_ms,
            )

            batch_outcomes = []
            stt_model_used = self._settings.gemini_transcription_model
            stt_provider_used = "google_gemini"
            all_tokens_present = True
            total_in_tokens = 0
            total_out_tokens = 0

            for chunk in plan.segments:
                seg_size = os.path.getsize(chunk.file_path)
                inline_bytes: bytes | None = None
                if seg_size <= self._settings.gemini_inline_audio_max_bytes:
                    with open(chunk.file_path, "rb") as fp:
                        inline_bytes = fp.read()

                seg_outcome = self._ai.transcribe_audio(
                    TranscriptionRequest(
                        audio_bytes=inline_bytes,
                        audio_file_path=chunk.file_path,
                        duration_ms=(
                            (chunk.end_offset_ms - chunk.start_offset_ms)
                            if chunk.end_offset_ms is not None
                            else rec.duration_ms
                        ),
                        mime_type=chunk.mime_type,
                        model_id=self._settings.gemini_transcription_model,
                        system_instruction=stt_sys,
                        prompt_text=stt_user,
                    )
                )
                stt_model_used = seg_outcome.model_id
                stt_provider_used = seg_outcome.provider_name
                if (
                    seg_outcome.usage.input_tokens is None
                    or seg_outcome.usage.output_tokens is None
                ):
                    all_tokens_present = False
                else:
                    total_in_tokens += seg_outcome.usage.input_tokens
                    total_out_tokens += seg_outcome.usage.output_tokens
                batch_outcomes.append((chunk, seg_outcome.output))

            merged_transcript = merge_segmented_transcripts(
                batch_outcomes, overlap_ms=self._settings.gemini_segment_overlap_ms
            )
            self._record_usage(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                job_run_id=job_run_id,
                attempt_number=attempt_key,
                idempotency_key=stt_idem,
                provider_name=stt_provider_used,
                model_id=stt_model_used,
                category="transcription",
                duration_ms=plan.detected_duration_ms or rec.duration_ms,
                input_tokens=total_in_tokens if all_tokens_present else None,
                output_tokens=total_out_tokens if all_tokens_present else None,
                status="completed",
            )
        except (DependencyError, RateLimitError, ValidationAppError) as exc:
            retryable = isinstance(exc, (DependencyError, RateLimitError))
            self._record_usage(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                job_run_id=job_run_id,
                attempt_number=attempt_key,
                idempotency_key=stt_idem,
                provider_name="google_gemini",
                model_id=self._settings.gemini_transcription_model,
                category="transcription",
                duration_ms=rec.duration_ms,
                status="failed",
                error_code=exc.code,
                error_message=exc.message,
            )
            self._recording_service.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.FAILED,
                actor_user_id=actor_user_id,
                failure_is_retryable=retryable,
                failure_code=exc.code,
                failure_reason=exc.message,
                correlation_id=correlation_id,
                commit=True,
            )
            raise
        finally:
            if plan is not None:
                plan.cleanup()
            try:
                os.remove(tmp_audio_path)
            except FileNotFoundError:
                pass

        transcript_row = AITranscript(
            organization_id=organization_id,
            recording_id=rec.id,
            job_run_id=job_run_id,
            provider_name=stt_provider_used,
            model_id=stt_model_used,
            prompt_version=self._settings.gemini_prompt_version,
            language_code=merged_transcript.language_code,
            speaker_attribution_reliable=merged_transcript.speaker_attribution_reliable,
            full_text=merged_transcript.full_text,
            segments_json=[s.model_dump() for s in merged_transcript.segments],
        )
        session.add(transcript_row)
        session.flush()

        # Step 2: Industry-aware Call Intelligence Analysis
        ana_sys, ana_user = build_analysis_prompts(
            industry_type=org.industry_type,
            terminology=org.terminology_json,
            transcript=merged_transcript,
            crm_context_note=crm_context_note,
        )
        ana_idem = f"usage:{job_run_id or rec.id}:attempt:{attempt_key}:call_intelligence"
        try:
            ana_outcome = self._ai.analyze_call(
                CallAnalysisRequest(
                    model_id=self._settings.gemini_analysis_model,
                    system_instruction=ana_sys,
                    prompt_text=ana_user,
                )
            )
            self._record_usage(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                job_run_id=job_run_id,
                attempt_number=attempt_key,
                idempotency_key=ana_idem,
                provider_name=ana_outcome.provider_name,
                model_id=ana_outcome.model_id,
                category="call_intelligence",
                duration_ms=rec.duration_ms,
                input_tokens=ana_outcome.usage.input_tokens,
                output_tokens=ana_outcome.usage.output_tokens,
                status="completed",
            )
        except (DependencyError, RateLimitError, ValidationAppError) as exc:
            retryable = isinstance(exc, (DependencyError, RateLimitError))
            self._record_usage(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                job_run_id=job_run_id,
                attempt_number=attempt_key,
                idempotency_key=ana_idem,
                provider_name="google_gemini",
                model_id=self._settings.gemini_analysis_model,
                category="call_intelligence",
                duration_ms=rec.duration_ms,
                status="failed",
                error_code=exc.code,
                error_message=exc.message,
            )
            self._recording_service.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.FAILED,
                actor_user_id=actor_user_id,
                failure_is_retryable=retryable,
                failure_code=exc.code,
                failure_reason=exc.message,
                correlation_id=correlation_id,
                commit=True,
            )
            raise

        effective_duration = (plan.detected_duration_ms if plan else None) or rec.duration_ms
        gated_output, security_flags = validate_and_gate_analysis(
            analysis=ana_outcome.output,
            transcript=merged_transcript,
            recording_duration_ms=effective_duration,
        )
        if plan and plan.diarization_limitation_note:
            if "segmented_multi_batch_diarization" not in gated_output.insufficient_evidence_flags:
                gated_output.insufficient_evidence_flags.append("segmented_multi_batch_diarization")
        if security_flags:
            AuditService.record(
                session,
                organization_id=organization_id,
                actor_user_id=actor_user_id,
                action="ai.security_flag_detected",
                target_type="recording",
                target_id=str(rec.id),
                outcome="flagged",
                correlation_id=correlation_id,
                metadata={"flags": security_flags},
            )

        insight = AIInsight(
            organization_id=organization_id,
            recording_id=rec.id,
            transcript_id=transcript_row.id,
            job_run_id=job_run_id,
            provider_name=ana_outcome.provider_name,
            model_id=ana_outcome.model_id,
            prompt_version=self._settings.gemini_prompt_version,
            industry_context=(org.industry_type or "universal"),
            summary=gated_output.summary,
            customer_intent=gated_output.customer_intent,
            sentiment_signal=gated_output.sentiment_signal,
            sentiment_confidence=gated_output.sentiment_confidence,
            extracted_fields_json={
                k: v.model_dump() for k, v in gated_output.extracted_fields.items()
            },
            objections_json=[o.model_dump() for o in gated_output.objections],
            commitments_json=[c.model_dump() for c in gated_output.commitments],
            recommended_next_steps_json=[
                n.model_dump() for n in gated_output.recommended_next_steps
            ],
            industry_evaluation_json=gated_output.industry_evaluation,
            insufficient_evidence_flags_json=gated_output.insufficient_evidence_flags,
            security_flags_json=security_flags,
        )
        session.add(insight)
        session.flush()

        for claim in (
            gated_output.claims
            + gated_output.objections
            + gated_output.commitments
            + gated_output.recommended_next_steps
        ):
            session.add(
                AIClaimEvidence(
                    organization_id=organization_id,
                    recording_id=rec.id,
                    insight_id=insight.id,
                    claim_text=claim.claim_text,
                    classification=claim.classification,
                    confidence=claim.confidence,
                    transcript_start_ms=claim.transcript_start_ms,
                    transcript_end_ms=claim.transcript_end_ms,
                    transcript_excerpt=claim.transcript_excerpt,
                )
            )

        rec = self._recording_service.transition_state(
            session,
            organization_id=organization_id,
            recording_id=rec.id,
            to_state=RecordingLifecycleState.AI_PROCESSING_COMPLETED,
            actor_user_id=actor_user_id,
            reason="Gemini transcription and call intelligence completed",
            correlation_id=correlation_id,
            commit=False,
        )
        self._recording_service.transition_state(
            session,
            organization_id=organization_id,
            recording_id=rec.id,
            to_state=RecordingLifecycleState.AWAITING_REVIEW,
            actor_user_id=actor_user_id,
            reason="Ready for human review",
            correlation_id=correlation_id,
            commit=True,
        )
        return session.scalar(
            TenantQueryGuard.select_for_org(AIInsight, organization_id)
            .options(selectinload(AIInsight.claims))
            .where(AIInsight.id == insight.id)
        )  # type: ignore[return-value]

    @staticmethod
    def list_usage_for_actor(
        session: Session,
        *,
        actor: ActorContext,
        limit: int = 50,
        offset: int = 0,
    ) -> list[AIUsageLedger]:
        """Return AI usage ledger rows strictly bounded by tenant and actor RBAC scope."""
        stmt = TenantQueryGuard.select_for_org(AIUsageLedger, actor.organization_id)
        if actor.scope != "organization":
            rec_cond = RecordingService.scope_filter_condition(session, actor)
            stmt = stmt.join(
                Recording,
                (AIUsageLedger.organization_id == Recording.organization_id)
                & (AIUsageLedger.recording_id == Recording.id),
            ).where(rec_cond)
        return list(
            session.scalars(
                stmt.order_by(AIUsageLedger.created_at.desc())
                .offset(offset)
                .limit(min(limit, 100))
            ).all()
        )

    @staticmethod
    def _record_usage(
        session: Session,
        *,
        organization_id: uuid.UUID,
        recording_id: uuid.UUID,
        job_run_id: uuid.UUID | None,
        attempt_number: int = 1,
        idempotency_key: str,
        provider_name: str,
        model_id: str,
        category: str,
        duration_ms: int | None,
        input_tokens: int | None = None,
        output_tokens: int | None = None,
        status: str = "completed",
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> AIUsageLedger:
        existing = session.scalar(
            select(AIUsageLedger).where(
                AIUsageLedger.organization_id == organization_id,
                AIUsageLedger.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            return existing

        redacted = redact_mapping({"error": error_message or ""}).get("error") if error_message else None
        row = AIUsageLedger(
            organization_id=organization_id,
            recording_id=recording_id,
            job_run_id=job_run_id,
            attempt_number=attempt_number,
            idempotency_key=idempotency_key,
            provider_name=provider_name,
            model_id=model_id,
            processing_category=category,
            audio_duration_ms=duration_ms,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            status=status,
            error_code=error_code,
            redacted_error_message=str(redacted)[:500] if redacted else None,
        )
        session.add(row)
        session.flush()
        return row
