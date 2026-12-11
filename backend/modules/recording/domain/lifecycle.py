"""Approved 14-state recording lifecycle machine per CallSync SRS Section 9.3."""

from __future__ import annotations

from enum import StrEnum

from backend.platform.errors import ConflictError


class RecordingLifecycleState(StrEnum):
    """Exact 14 approved recording lifecycle states from SRS Section 9.3."""

    SELECTED_LOCALLY = "selected_locally"
    UPLOAD_PENDING = "upload_pending"
    UPLOADING = "uploading"
    UPLOADED = "uploaded"
    VALIDATION_PENDING = "validation_pending"
    VALIDATED = "validated"
    QUEUED_FOR_PROCESSING = "queued_for_processing"
    PROCESSING = "processing"
    AI_PROCESSING_COMPLETED = "ai_processing_completed"
    AWAITING_REVIEW = "awaiting_review"
    REVIEWED_OR_CORRECTED = "reviewed_or_corrected"
    FAILED = "failed"
    DELETION_PENDING = "deletion_pending"
    DELETED = "deleted"


ALLOWED_TRANSITIONS: dict[RecordingLifecycleState, frozenset[RecordingLifecycleState]] = {
    RecordingLifecycleState.SELECTED_LOCALLY: frozenset(
        {
            RecordingLifecycleState.UPLOAD_PENDING,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.UPLOAD_PENDING: frozenset(
        {
            RecordingLifecycleState.UPLOADING,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.UPLOADING: frozenset(
        {
            RecordingLifecycleState.UPLOADED,
            RecordingLifecycleState.FAILED,
        }
    ),
    RecordingLifecycleState.UPLOADED: frozenset(
        {
            RecordingLifecycleState.VALIDATION_PENDING,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.VALIDATION_PENDING: frozenset(
        {
            RecordingLifecycleState.VALIDATED,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.VALIDATED: frozenset(
        {
            RecordingLifecycleState.QUEUED_FOR_PROCESSING,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.QUEUED_FOR_PROCESSING: frozenset(
        {
            RecordingLifecycleState.PROCESSING,
            RecordingLifecycleState.FAILED,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.PROCESSING: frozenset(
        {
            RecordingLifecycleState.AI_PROCESSING_COMPLETED,
            RecordingLifecycleState.FAILED,
        }
    ),
    RecordingLifecycleState.AI_PROCESSING_COMPLETED: frozenset(
        {
            RecordingLifecycleState.AWAITING_REVIEW,
            RecordingLifecycleState.REVIEWED_OR_CORRECTED,
            RecordingLifecycleState.QUEUED_FOR_PROCESSING,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.AWAITING_REVIEW: frozenset(
        {
            RecordingLifecycleState.REVIEWED_OR_CORRECTED,
            RecordingLifecycleState.QUEUED_FOR_PROCESSING,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.REVIEWED_OR_CORRECTED: frozenset(
        {
            RecordingLifecycleState.REVIEWED_OR_CORRECTED,
            RecordingLifecycleState.QUEUED_FOR_PROCESSING,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.FAILED: frozenset(
        {
            RecordingLifecycleState.UPLOAD_PENDING,
            RecordingLifecycleState.VALIDATION_PENDING,
            RecordingLifecycleState.QUEUED_FOR_PROCESSING,
            RecordingLifecycleState.DELETION_PENDING,
        }
    ),
    RecordingLifecycleState.DELETION_PENDING: frozenset(
        {
            RecordingLifecycleState.DELETED,
            RecordingLifecycleState.FAILED,
        }
    ),
    RecordingLifecycleState.DELETED: frozenset(),
}


def validate_transition(
    from_state: RecordingLifecycleState | str,
    to_state: RecordingLifecycleState | str,
) -> tuple[RecordingLifecycleState, RecordingLifecycleState]:
    """Validate and return typed lifecycle states, raising ConflictError on invalid jumps."""
    src = RecordingLifecycleState(from_state)
    dst = RecordingLifecycleState(to_state)
    if dst not in ALLOWED_TRANSITIONS[src]:
        raise ConflictError(
            f"Invalid recording lifecycle transition from '{src.value}' to '{dst.value}'."
        )
    return src, dst
