"""Recording intake, chunked upload, 14-state lifecycle, and retention/deletion service."""

from __future__ import annotations

import hashlib
import os
import re
import tempfile
import time
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session, selectinload

from backend.modules.audit.application.service import AuditService
from backend.modules.crm.domain.models import Account, Contact, Lead, Opportunity
from backend.modules.organization.application.service import OrganizationService
from backend.modules.recording.domain.lifecycle import (
    RecordingLifecycleState,
    validate_transition,
)
from backend.modules.recording.domain.models import (
    DeletionRequest,
    Recording,
    RecordingMatchCandidate,
    RecordingStateHistory,
    RecordingUploadChunk,
    RecordingUploadSession,
    RetentionPolicy,
)
from backend.modules.recording.ports.storage import SignedUrlResult, StoragePort
from backend.platform.config import Settings
from backend.platform.context import ActorContext
from backend.platform.errors import (
    AuthorizationError,
    ConflictError,
    NotFoundError,
    ValidationAppError,
)
from backend.platform.persistence import TenantQueryGuard

ALLOWED_AUDIO_MIME_EXTENSIONS: dict[str, set[str]] = {
    "audio/mpeg": {".mp3"},
    "audio/mp3": {".mp3"},
    "audio/wav": {".wav"},
    "audio/x-wav": {".wav"},
    "audio/wave": {".wav"},
    "audio/mp4": {".m4a", ".mp4"},
    "audio/m4a": {".m4a"},
    "audio/x-m4a": {".m4a"},
    "audio/aac": {".aac", ".m4a"},
    "audio/ogg": {".ogg", ".opus"},
    "audio/webm": {".webm"},
    "audio/flac": {".flac"},
}

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")

_CRM_LINK_TARGETS: dict[str, tuple[type[Any], str, str]] = {
    "account": (Account, "account_id", "Account"),
    "contact": (Contact, "contact_id", "Contact"),
    "lead": (Lead, "lead_id", "Lead"),
    "opportunity": (Opportunity, "opportunity_id", "Opportunity"),
}


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def _is_valid_audio_magic(data: bytes, mime_type: str) -> bool:
    """Basic header check preventing disguised scripts/executables from entering audio processing."""
    if len(data) < 4:
        return False
    head = data[:16]
    # Explicitly reject PE/ELF/HTML/script signatures
    if head.startswith((b"MZ", b"\x7fELF", b"<!DO", b"<htm", b"<scr", b"#!/")):
        return False
    if mime_type in {"audio/wav", "audio/x-wav", "audio/wave"}:
        return head.startswith(b"RIFF") and b"WAVE" in head[:16]
    if mime_type in {"audio/mpeg", "audio/mp3"}:
        return head.startswith(b"ID3") or (head[0] == 0xFF and (head[1] & 0xE0) == 0xE0)
    if mime_type in {"audio/mp4", "audio/m4a", "audio/x-m4a"}:
        return b"ftyp" in head[4:12]
    if mime_type == "audio/ogg":
        return head.startswith(b"OggS")
    if mime_type == "audio/flac":
        return head.startswith(b"fLaC")
    if mime_type == "audio/webm":
        return head.startswith(b"\x1a\x45\xdf\xa3")
    if mime_type == "audio/aac":
        return head.startswith(b"ADIF") or (head[0] == 0xFF and (head[1] & 0xF0) == 0xF0)
    return False


class RecordingService:
    """Manages recording registration, chunked upload, state transitions, signed access, and deletion."""

    def __init__(self, settings: Settings, storage: StoragePort) -> None:
        self._settings = settings
        self._storage = storage

    # --- Scope & Access Helpers ---

    @staticmethod
    def scope_filter_condition(session: Session, actor: ActorContext) -> Any:
        """Return SQLAlchemy predicate restricting Recording queries to actor's RBAC scope."""
        if actor.scope == "organization":
            return True
        if actor.scope in {"team", "hierarchy"}:
            visible_units = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            if visible_units:
                return or_(
                    Recording.uploader_membership_id == actor.membership_id,
                    Recording.org_unit_id.in_(visible_units),
                )
        return Recording.uploader_membership_id == actor.membership_id

    @staticmethod
    def _apply_scope(session: Session, actor: ActorContext, stmt: Any) -> Any:
        predicate = RecordingService.scope_filter_condition(session, actor)
        if predicate is True:
            return stmt
        return stmt.where(predicate)

    @staticmethod
    def is_recording_visible_to_actor(
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        include_deleted: bool = False,
    ) -> bool:
        """Return True iff recording belongs to actor's tenant and authorized scope."""
        rec = session.scalar(
            TenantQueryGuard.select_for_org(Recording, actor.organization_id).where(
                Recording.id == recording_id
            )
        )
        if rec is None:
            return False
        if not include_deleted and rec.lifecycle_state == RecordingLifecycleState.DELETED.value:
            return False
        if actor.scope == "organization":
            return True
        if rec.uploader_membership_id == actor.membership_id:
            return True
        if actor.scope in {"team", "hierarchy"} and rec.org_unit_id is not None:
            visible = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            return rec.org_unit_id in visible
        return False

    @staticmethod
    def _assert_visible(session: Session, actor: ActorContext, recording: Recording) -> None:
        TenantQueryGuard.assert_same_tenant(recording, actor.organization_id)
        if actor.scope == "organization":
            return
        if recording.uploader_membership_id == actor.membership_id:
            return
        if actor.scope in {"team", "hierarchy"} and recording.org_unit_id is not None:
            visible = OrganizationService.get_visible_unit_ids(
                session,
                organization_id=actor.organization_id,
                membership_id=actor.membership_id,
            )
            if recording.org_unit_id in visible:
                return
        raise AuthorizationError("Recording is outside your authorized scope.")

    def get_recording_or_404(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        include_deleted: bool = False,
    ) -> Recording:
        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, actor.organization_id, recording_id, resource_name="Recording"
        )
        if not include_deleted and rec.lifecycle_state == RecordingLifecycleState.DELETED.value:
            raise NotFoundError("Recording not found.")
        self._assert_visible(session, actor, rec)
        return rec

    def list_recordings(
        self, session: Session, *, actor: ActorContext, limit: int = 50, offset: int = 0
    ) -> list[Recording]:
        stmt = self._apply_scope(
            session,
            actor,
            TenantQueryGuard.select_for_org(Recording, actor.organization_id).where(
                Recording.lifecycle_state != RecordingLifecycleState.DELETED.value
            ),
        )
        return list(
            session.scalars(
                stmt.order_by(Recording.created_at.desc()).offset(offset).limit(limit)
            ).all()
        )

    # --- State Machine (Concurrency-Safe Optimistic Locking) ---

    def transition_state(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        recording_id: uuid.UUID,
        to_state: RecordingLifecycleState | str,
        actor_user_id: uuid.UUID | None = None,
        reason: str | None = None,
        correlation_id: str | None = None,
        failure_is_retryable: bool = False,
        failure_code: str | None = None,
        failure_reason: str | None = None,
        commit: bool = True,
    ) -> Recording:
        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, organization_id, recording_id, resource_name="Recording"
        )
        src, dst = validate_transition(rec.lifecycle_state, to_state)

        updates: dict[str, Any] = {
            "lifecycle_state": dst.value,
            "state_version": rec.state_version + 1,
        }
        if dst in {
            RecordingLifecycleState.UPLOAD_PENDING,
            RecordingLifecycleState.UPLOADING,
        }:
            updates["upload_status"] = dst.value
            updates["failure_is_retryable"] = False
            updates["failure_code"] = None
            updates["failure_reason"] = None
        elif dst == RecordingLifecycleState.UPLOADED:
            updates["upload_status"] = "completed"
        elif dst == RecordingLifecycleState.VALIDATION_PENDING:
            updates["processing_status"] = "validation_pending"
        elif dst == RecordingLifecycleState.VALIDATED:
            updates["processing_status"] = "validated"
        elif dst == RecordingLifecycleState.QUEUED_FOR_PROCESSING:
            updates["processing_status"] = "queued"
            updates["ai_status"] = "queued"
            updates["failure_is_retryable"] = False
            updates["failure_code"] = None
            updates["failure_reason"] = None
        elif dst == RecordingLifecycleState.PROCESSING:
            updates["processing_status"] = "processing"
            updates["ai_status"] = "processing"
        elif dst == RecordingLifecycleState.AI_PROCESSING_COMPLETED:
            updates["processing_status"] = "completed"
            updates["ai_status"] = "completed"
            updates["review_status"] = "pending_review"
        elif dst == RecordingLifecycleState.AWAITING_REVIEW:
            updates["review_status"] = "awaiting_review"
        elif dst == RecordingLifecycleState.REVIEWED_OR_CORRECTED:
            updates["review_status"] = "reviewed_or_corrected"
        elif dst == RecordingLifecycleState.FAILED:
            updates["processing_status"] = "failed"
            updates["failure_is_retryable"] = failure_is_retryable
            updates["failure_code"] = failure_code
            updates["failure_reason"] = failure_reason or reason
        elif dst == RecordingLifecycleState.DELETION_PENDING:
            updates["retention_status"] = "deletion_pending"
        elif dst == RecordingLifecycleState.DELETED:
            updates["retention_status"] = "deleted"
            updates["deleted_at"] = datetime.now(timezone.utc)

        result = session.execute(
            update(Recording)
            .where(
                Recording.id == rec.id,
                Recording.organization_id == organization_id,
                Recording.state_version == rec.state_version,
            )
            .values(**updates)
        )
        if result.rowcount != 1:
            raise ConflictError("Concurrent modification detected while updating recording state.")

        session.add(
            RecordingStateHistory(
                organization_id=organization_id,
                recording_id=rec.id,
                from_state=src.value,
                to_state=dst.value,
                actor_user_id=actor_user_id,
                reason=reason or failure_reason,
                correlation_id=correlation_id,
            )
        )
        AuditService.record(
            session,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="recording.state_changed",
            target_type="recording",
            target_id=str(rec.id),
            correlation_id=correlation_id,
            metadata={"from_state": src.value, "to_state": dst.value, "reason": reason},
        )
        if commit:
            session.commit()
        else:
            session.flush()
        session.expire(rec)
        return TenantQueryGuard.get_for_org_or_404(
            session, Recording, organization_id, rec.id, resource_name="Recording"
        )

    # --- Upload Initiation, Chunked Upload & Completion ---

    def initiate_upload(
        self,
        session: Session,
        *,
        actor: ActorContext,
        client_upload_id: str,
        filename: str,
        mime_type: str,
        file_size_bytes: int,
        sha256_checksum: str,
        duration_ms: int | None = None,
        chunk_size_bytes: int = 1_048_576,
        source_type: str = "manual_android_import",
        account_id: uuid.UUID | None = None,
        contact_id: uuid.UUID | None = None,
        lead_id: uuid.UUID | None = None,
        opportunity_id: uuid.UUID | None = None,
    ) -> tuple[Recording, RecordingUploadSession]:
        clean_client_id = client_upload_id.strip()
        clean_mime = mime_type.strip().lower()
        clean_sha = sha256_checksum.strip().lower()
        ext = os.path.splitext(filename.strip())[1].lower()

        if clean_mime not in ALLOWED_AUDIO_MIME_EXTENSIONS:
            raise ValidationAppError(f"Unsupported audio MIME type: {clean_mime}.")
        if ext not in ALLOWED_AUDIO_MIME_EXTENSIONS[clean_mime]:
            raise ValidationAppError(
                f"File extension '{ext}' does not match MIME type '{clean_mime}'."
            )
        if file_size_bytes <= 0 or file_size_bytes > self._settings.max_recording_size_bytes:
            raise ValidationAppError(
                f"Recording file size must be between 1 and {self._settings.max_recording_size_bytes} bytes."
            )
        if duration_ms is not None and (
            duration_ms <= 0 or duration_ms > self._settings.max_recording_duration_ms
        ):
            raise ValidationAppError("Recording duration is outside permitted limits.")
        if not _SHA256_RE.match(clean_sha):
            raise ValidationAppError("sha256_checksum must be a 64-character lowercase hex digest.")
        if chunk_size_bytes <= 0 or chunk_size_bytes > self._settings.max_chunk_size_bytes:
            raise ValidationAppError(
                f"chunk_size_bytes must be between 1 and {self._settings.max_chunk_size_bytes}."
            )

        # Idempotent retry on client_upload_id
        existing_by_client = session.scalar(
            TenantQueryGuard.select_for_org(Recording, actor.organization_id)
            .options(selectinload(Recording.upload_sessions))
            .where(Recording.client_upload_id == clean_client_id)
        )
        if existing_by_client is not None:
            active_session = next(
                (s for s in existing_by_client.upload_sessions if s.status in {"initiated", "in_progress"}),
                existing_by_client.upload_sessions[-1] if existing_by_client.upload_sessions else None,
            )
            if active_session is None:
                raise ConflictError("Recording upload already exists with no active session.")
            return existing_by_client, active_session

        # SHA-256 duplicate protection across organization
        existing_dup = session.scalar(
            TenantQueryGuard.select_for_org(Recording, actor.organization_id).where(
                Recording.sha256_checksum == clean_sha,
                Recording.lifecycle_state != RecordingLifecycleState.DELETED.value,
            )
        )
        if existing_dup is not None:
            raise ConflictError(
                "Duplicate recording detected by SHA-256 checksum.",
                details=[{"existing_recording_id": str(existing_dup.id)}],
            )

        # Validate optional CRM links belong strictly to actor's organization
        crm_checks: list[tuple[Any, uuid.UUID | None, str]] = [
            (Account, account_id, "Account"),
            (Contact, contact_id, "Contact"),
            (Lead, lead_id, "Lead"),
            (Opportunity, opportunity_id, "Opportunity"),
        ]
        for model, rec_id, label in crm_checks:
            if rec_id is not None:
                TenantQueryGuard.get_for_org_or_404(
                    session, model, actor.organization_id, rec_id, resource_name=label
                )

        # Derive uploader's primary org unit (if assigned) cleanly
        from backend.modules.organization.domain.models import OrgUnitMember

        unit_id = session.scalar(
            select(OrgUnitMember.org_unit_id)
            .where(
                OrgUnitMember.organization_id == actor.organization_id,
                OrgUnitMember.membership_id == actor.membership_id,
            )
            .limit(1)
        )

        rec_id = uuid.uuid4()
        object_key = f"orgs/{actor.organization_id}/recordings/{rec_id}/audio{ext}"
        total_chunks = (file_size_bytes + chunk_size_bytes - 1) // chunk_size_bytes

        policy = session.scalar(
            TenantQueryGuard.select_for_org(RetentionPolicy, actor.organization_id)
        )
        retention_days = policy.retention_days if policy else self._settings.default_retention_days

        recording = Recording(
            id=rec_id,
            organization_id=actor.organization_id,
            uploader_membership_id=actor.membership_id,
            org_unit_id=unit_id,
            account_id=account_id,
            contact_id=contact_id,
            lead_id=lead_id,
            opportunity_id=opportunity_id,
            client_upload_id=clean_client_id,
            source_type=source_type,
            original_filename=os.path.basename(filename.strip())[:255],
            mime_type=clean_mime,
            file_size_bytes=file_size_bytes,
            duration_ms=duration_ms,
            sha256_checksum=clean_sha,
            storage_bucket=self._storage.bucket_name,
            storage_object_key=object_key,
            lifecycle_state=RecordingLifecycleState.SELECTED_LOCALLY.value,
            match_status=(
                "manually_linked"
                if any((account_id, contact_id, lead_id, opportunity_id))
                else "unlinked"
            ),
            retention_expires_at=datetime.now(timezone.utc) + timedelta(days=retention_days),
        )
        session.add(recording)
        session.flush()

        session.add(
            RecordingStateHistory(
                organization_id=actor.organization_id,
                recording_id=recording.id,
                from_state=None,
                to_state=RecordingLifecycleState.SELECTED_LOCALLY.value,
                actor_user_id=actor.user_id,
                reason="Recording registered",
                correlation_id=actor.correlation_id,
            )
        )
        recording = self.transition_state(
            session,
            organization_id=actor.organization_id,
            recording_id=recording.id,
            to_state=RecordingLifecycleState.UPLOAD_PENDING,
            actor_user_id=actor.user_id,
            reason="Upload session initiated",
            correlation_id=actor.correlation_id,
            commit=False,
        )

        upload_session = RecordingUploadSession(
            organization_id=actor.organization_id,
            recording_id=recording.id,
            uploader_membership_id=actor.membership_id,
            chunk_size_bytes=chunk_size_bytes,
            total_chunks=total_chunks,
            expected_size_bytes=file_size_bytes,
            expected_sha256=clean_sha,
            status="initiated",
            expires_at=datetime.now(timezone.utc)
            + timedelta(hours=self._settings.upload_session_ttl_hours),
        )
        session.add(upload_session)
        session.flush()
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="recording.upload_initiated",
            target_type="recording",
            target_id=str(recording.id),
            correlation_id=actor.correlation_id,
            metadata={"total_chunks": total_chunks, "mime_type": clean_mime},
        )
        session.commit()
        return recording, upload_session

    def upload_chunk(
        self,
        session: Session,
        *,
        actor: ActorContext,
        session_id: uuid.UUID,
        chunk_index: int,
        chunk_bytes: bytes,
        chunk_sha256: str,
    ) -> RecordingUploadChunk:
        upload_session = session.scalar(
            TenantQueryGuard.select_for_org(RecordingUploadSession, actor.organization_id)
            .options(selectinload(RecordingUploadSession.recording))
            .where(RecordingUploadSession.id == session_id)
        )
        if upload_session is None:
            raise NotFoundError("Upload session not found.")
        if upload_session.uploader_membership_id != actor.membership_id and actor.scope != "organization":
            raise AuthorizationError("Only the recording uploader or org admin can upload chunks.")
        if upload_session.status in {"completing", "completed", "abandoned", "expired"}:
            raise ConflictError(f"Upload session is '{upload_session.status}'.")
        if _ensure_utc(upload_session.expires_at) <= datetime.now(timezone.utc):
            upload_session.status = "expired"
            upload_session.status_version += 1
            session.commit()
            raise ConflictError("Upload session has expired.")
        if chunk_index < 0 or chunk_index >= upload_session.total_chunks:
            raise ValidationAppError(
                f"chunk_index must be between 0 and {upload_session.total_chunks - 1}."
            )
        if not chunk_bytes:
            raise ValidationAppError("Chunk payload cannot be empty.")
        max_allowed_chunk = min(upload_session.chunk_size_bytes, self._settings.max_chunk_size_bytes)
        if len(chunk_bytes) > max_allowed_chunk:
            raise ValidationAppError(
                f"Chunk size {len(chunk_bytes)} exceeds permitted maximum of {max_allowed_chunk} bytes."
            )

        clean_sha = chunk_sha256.strip().lower()
        actual_sha = hashlib.sha256(chunk_bytes).hexdigest()
        if actual_sha != clean_sha:
            raise ValidationAppError("Chunk SHA-256 checksum mismatch.")

        existing_chunk = session.scalar(
            TenantQueryGuard.select_for_org(RecordingUploadChunk, actor.organization_id).where(
                RecordingUploadChunk.session_id == upload_session.id,
                RecordingUploadChunk.chunk_index == chunk_index,
            )
        )
        if existing_chunk is not None:
            if existing_chunk.chunk_sha256 == clean_sha:
                return existing_chunk
            raise ConflictError(
                f"Chunk index {chunk_index} already uploaded with a different checksum."
            )

        chunk_key = f"orgs/{actor.organization_id}/recordings/{upload_session.recording_id}/chunks/{upload_session.id}/{chunk_index:06d}.part"
        self._storage.upload_bytes(
            chunk_key, chunk_bytes, content_type="application/octet-stream", upsert=False
        )

        chunk_row = RecordingUploadChunk(
            organization_id=actor.organization_id,
            session_id=upload_session.id,
            chunk_index=chunk_index,
            chunk_size_bytes=len(chunk_bytes),
            chunk_sha256=clean_sha,
            storage_chunk_key=chunk_key,
        )
        session.add(chunk_row)
        if upload_session.status == "initiated":
            claimed = session.execute(
                update(RecordingUploadSession)
                .where(
                    RecordingUploadSession.id == upload_session.id,
                    RecordingUploadSession.organization_id == actor.organization_id,
                    RecordingUploadSession.status == "initiated",
                    RecordingUploadSession.status_version == upload_session.status_version,
                )
                .values(
                    status="in_progress",
                    status_version=upload_session.status_version + 1,
                )
            )
            if claimed.rowcount != 1:
                session.refresh(upload_session)
                if upload_session.status in {"completing", "completed", "abandoned", "expired"}:
                    raise ConflictError(f"Upload session is '{upload_session.status}'.")

        if upload_session.recording.lifecycle_state == RecordingLifecycleState.UPLOAD_PENDING.value:
            try:
                self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=upload_session.recording_id,
                    to_state=RecordingLifecycleState.UPLOADING,
                    actor_user_id=actor.user_id,
                    reason="First chunk received",
                    correlation_id=actor.correlation_id,
                    commit=False,
                )
            except ConflictError:
                session.expire(upload_session.recording)

        session.commit()
        return chunk_row

    def complete_upload(
        self,
        session: Session,
        *,
        actor: ActorContext,
        session_id: uuid.UUID,
    ) -> Recording:
        upload_session = session.scalar(
            TenantQueryGuard.select_for_org(RecordingUploadSession, actor.organization_id)
            .options(
                selectinload(RecordingUploadSession.chunks),
                selectinload(RecordingUploadSession.recording),
            )
            .where(RecordingUploadSession.id == session_id)
        )
        if upload_session is None:
            raise NotFoundError("Upload session not found.")
        if upload_session.uploader_membership_id != actor.membership_id and actor.scope != "organization":
            raise AuthorizationError("Only the recording uploader or org admin can complete upload.")
        if upload_session.status == "completed":
            return upload_session.recording

        chunks_by_idx = {c.chunk_index: c for c in upload_session.chunks}
        missing = [i for i in range(upload_session.total_chunks) if i not in chunks_by_idx]
        if missing:
            raise ValidationAppError(
                f"Cannot complete upload; missing chunk(s): {missing[:10]}"
            )

        # Acquire optimistic session lock so concurrent /complete calls never race or 409
        claim = session.execute(
            update(RecordingUploadSession)
            .where(
                RecordingUploadSession.id == upload_session.id,
                RecordingUploadSession.organization_id == actor.organization_id,
                RecordingUploadSession.status.in_(["initiated", "in_progress"]),
                RecordingUploadSession.status_version == upload_session.status_version,
            )
            .values(
                status="completing",
                status_version=upload_session.status_version + 1,
            )
        )
        session.commit()

        if claim.rowcount != 1:
            # Another concurrent request won the lock or already finished; wait briefly for completion
            for _ in range(100):
                session.expire_all()
                current = TenantQueryGuard.get_for_org_or_404(
                    session, RecordingUploadSession, actor.organization_id, session_id, resource_name="Upload session"
                )
                if current.status == "completed":
                    return TenantQueryGuard.get_for_org_or_404(
                        session, Recording, actor.organization_id, current.recording_id, resource_name="Recording"
                    )
                if current.status in {"abandoned", "expired"}:
                    raise ConflictError(f"Upload session is '{current.status}'.")
                if current.status != "completing":
                    break
                time.sleep(0.05)
            raise ConflictError("Concurrent upload completion already in progress; please retry shortly.")

        # Reload with claimed version
        session.expire_all()
        upload_session = session.scalar(
            TenantQueryGuard.select_for_org(RecordingUploadSession, actor.organization_id)
            .options(
                selectinload(RecordingUploadSession.chunks),
                selectinload(RecordingUploadSession.recording),
            )
            .where(RecordingUploadSession.id == session_id)
        )  # type: ignore[assignment]
        chunks_by_idx = {c.chunk_index: c for c in upload_session.chunks}

        tmp_fd, tmp_path = tempfile.mkstemp(prefix="callsync_asm_", suffix=".part")
        os.close(tmp_fd)
        try:
            hasher = hashlib.sha256()
            total_bytes = 0
            with open(tmp_path, "wb") as asm_fp:
                for idx in range(upload_session.total_chunks):
                    chunk = chunks_by_idx[idx]
                    chunk_tmp = tmp_path + f".c{idx}"
                    try:
                        c_size = self._storage.download_to_file(chunk.storage_chunk_key, chunk_tmp)
                        with open(chunk_tmp, "rb") as c_fp:
                            while True:
                                buf = c_fp.read(262_144)
                                if not buf:
                                    break
                                hasher.update(buf)
                                asm_fp.write(buf)
                        total_bytes += c_size
                    finally:
                        try:
                            os.remove(chunk_tmp)
                        except FileNotFoundError:
                            pass

            if total_bytes != upload_session.expected_size_bytes:
                self._reset_completing_session(session, actor.organization_id, upload_session.id, "in_progress")
                self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=upload_session.recording_id,
                    to_state=RecordingLifecycleState.FAILED,
                    actor_user_id=actor.user_id,
                    failure_is_retryable=True,
                    failure_code="SIZE_MISMATCH",
                    failure_reason="Assembled upload byte size does not match expected size.",
                    correlation_id=actor.correlation_id,
                    commit=True,
                )
                raise ValidationAppError("Assembled upload size does not match declared file size.")

            actual_sha = hasher.hexdigest()
            if actual_sha != upload_session.expected_sha256:
                self._reset_completing_session(session, actor.organization_id, upload_session.id, "in_progress")
                self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=upload_session.recording_id,
                    to_state=RecordingLifecycleState.FAILED,
                    actor_user_id=actor.user_id,
                    failure_is_retryable=True,
                    failure_code="CHECKSUM_MISMATCH",
                    failure_reason="Assembled SHA-256 checksum does not match declared checksum.",
                    correlation_id=actor.correlation_id,
                    commit=True,
                )
                raise ValidationAppError("Assembled file SHA-256 checksum mismatch.")

            rec = upload_session.recording
            try:
                self._storage.upload_file(
                    rec.storage_object_key, tmp_path, content_type=rec.mime_type, upsert=False
                )
            except ConflictError:
                # If a prior crashed attempt already wrote the identical final object, verify before continuing
                existing_meta = self._storage.head_object(rec.storage_object_key)
                if existing_meta is None or existing_meta.size_bytes != upload_session.expected_size_bytes:
                    raise

            for chunk in upload_session.chunks:
                self._storage.delete_object(chunk.storage_chunk_key)

            session.execute(
                update(RecordingUploadSession)
                .where(
                    RecordingUploadSession.id == upload_session.id,
                    RecordingUploadSession.organization_id == actor.organization_id,
                )
                .values(
                    status="completed",
                    status_version=upload_session.status_version + 1,
                    completed_at=datetime.now(timezone.utc),
                )
            )

            if rec.lifecycle_state == RecordingLifecycleState.UPLOAD_PENDING.value:
                rec = self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=rec.id,
                    to_state=RecordingLifecycleState.UPLOADING,
                    actor_user_id=actor.user_id,
                    reason="Upload assembling",
                    correlation_id=actor.correlation_id,
                    commit=False,
                )
            if rec.lifecycle_state == RecordingLifecycleState.UPLOADING.value:
                rec = self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=rec.id,
                    to_state=RecordingLifecycleState.UPLOADED,
                    actor_user_id=actor.user_id,
                    reason="All chunks verified and stored in private bucket",
                    correlation_id=actor.correlation_id,
                    commit=False,
                )
            if rec.lifecycle_state == RecordingLifecycleState.UPLOADED.value:
                rec = self.transition_state(
                    session,
                    organization_id=actor.organization_id,
                    recording_id=rec.id,
                    to_state=RecordingLifecycleState.VALIDATION_PENDING,
                    actor_user_id=actor.user_id,
                    reason="Ready for server audio validation",
                    correlation_id=actor.correlation_id,
                    commit=True,
                )
            else:
                session.commit()
            return rec
        except Exception:
            session.rollback()
            # Ensure session does not stay orphaned in 'completing' on unexpected errors
            try:
                cur = session.scalar(
                    TenantQueryGuard.select_for_org(RecordingUploadSession, actor.organization_id).where(
                        RecordingUploadSession.id == session_id
                    )
                )
                if cur is not None and cur.status == "completing":
                    self._reset_completing_session(session, actor.organization_id, cur.id, "in_progress")
            except Exception:
                pass
            raise
        finally:
            try:
                os.remove(tmp_path)
            except FileNotFoundError:
                pass

    @staticmethod
    def _reset_completing_session(
        session: Session, organization_id: uuid.UUID, session_id: uuid.UUID, target_status: str
    ) -> None:
        session.execute(
            update(RecordingUploadSession)
            .where(
                RecordingUploadSession.id == session_id,
                RecordingUploadSession.organization_id == organization_id,
                RecordingUploadSession.status == "completing",
            )
            .values(
                status=target_status,
                status_version=RecordingUploadSession.status_version + 1,
            )
        )
        session.commit()

    def validate_recording_object(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        recording_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> Recording:
        """Verify stored object integrity and audio signature via disk-streamed hashing."""
        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, organization_id, recording_id, resource_name="Recording"
        )
        if rec.lifecycle_state == RecordingLifecycleState.VALIDATED.value:
            return rec

        meta = self._storage.head_object(rec.storage_object_key)
        if meta is None or meta.size_bytes != rec.file_size_bytes:
            return self.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.FAILED,
                actor_user_id=actor_user_id,
                failure_is_retryable=True,
                failure_code="STORAGE_OBJECT_INVALID",
                failure_reason="Private storage object is missing or size mismatch.",
                correlation_id=correlation_id,
                commit=True,
            )

        tmp_fd, tmp_path = tempfile.mkstemp(prefix="callsync_val_", suffix=".bin")
        os.close(tmp_fd)
        try:
            self._storage.download_to_file(rec.storage_object_key, tmp_path)
            with open(tmp_path, "rb") as fp:
                head = fp.read(64)
                fp.seek(0)
                digest = hashlib.file_digest(fp, "sha256").hexdigest()
        finally:
            try:
                os.remove(tmp_path)
            except FileNotFoundError:
                pass

        if digest != rec.sha256_checksum or not _is_valid_audio_magic(head, rec.mime_type):
            return self.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.FAILED,
                actor_user_id=actor_user_id,
                failure_is_retryable=False,
                failure_code="UNSAFE_OR_CORRUPT_AUDIO",
                failure_reason="File failed audio integrity or magic-byte verification.",
                correlation_id=correlation_id,
                commit=True,
            )

        return self.transition_state(
            session,
            organization_id=organization_id,
            recording_id=rec.id,
            to_state=RecordingLifecycleState.VALIDATED,
            actor_user_id=actor_user_id,
            reason="Audio integrity verified",
            correlation_id=correlation_id,
            commit=True,
        )

    def get_authorized_playback_url(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
    ) -> SignedUrlResult:
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        if rec.lifecycle_state in {
            RecordingLifecycleState.SELECTED_LOCALLY.value,
            RecordingLifecycleState.UPLOAD_PENDING.value,
            RecordingLifecycleState.DELETION_PENDING.value,
            RecordingLifecycleState.DELETED.value,
        }:
            raise ConflictError(f"Recording audio is unavailable in state '{rec.lifecycle_state}'.")

        signed = self._storage.create_signed_download_url(
            rec.storage_object_key,
            expires_in_seconds=self._settings.storage_signed_url_ttl_seconds,
        )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="recording.playback_url_issued",
            target_type="recording",
            target_id=str(rec.id),
            correlation_id=actor.correlation_id,
            metadata={"expires_in_seconds": signed.expires_in_seconds},
        )
        session.commit()
        return signed

    def cleanup_abandoned_uploads(
        self, session: Session, *, organization_id: uuid.UUID | None = None
    ) -> int:
        now = datetime.now(timezone.utc)
        stmt = (
            select(RecordingUploadSession)
            .options(selectinload(RecordingUploadSession.chunks))
            .where(
                RecordingUploadSession.status.in_(["initiated", "in_progress"]),
                RecordingUploadSession.expires_at <= now,
            )
        )
        if organization_id is not None:
            stmt = stmt.where(RecordingUploadSession.organization_id == organization_id)
        sessions = list(session.scalars(stmt).all())
        cleaned = 0
        for upload_session in sessions:
            res = session.execute(
                update(RecordingUploadSession)
                .where(
                    RecordingUploadSession.id == upload_session.id,
                    RecordingUploadSession.organization_id == upload_session.organization_id,
                    RecordingUploadSession.status.in_(["initiated", "in_progress"]),
                    RecordingUploadSession.status_version == upload_session.status_version,
                )
                .values(
                    status="abandoned",
                    status_version=upload_session.status_version + 1,
                )
            )
            if res.rowcount != 1:
                continue
            for chunk in upload_session.chunks:
                self._storage.delete_object(chunk.storage_chunk_key)
            cleaned += 1
        if cleaned:
            session.commit()
        return cleaned

    # --- Retention & Deletion Lifecycle ---

    def configure_retention_policy(
        self,
        session: Session,
        *,
        actor: ActorContext,
        retention_days: int,
        auto_delete_enabled: bool = False,
    ) -> RetentionPolicy:
        if retention_days < 1 or retention_days > 3650:
            raise ValidationAppError("retention_days must be between 1 and 3650.")
        policy = session.scalar(
            TenantQueryGuard.select_for_org(RetentionPolicy, actor.organization_id)
        )
        if policy is None:
            policy = RetentionPolicy(
                organization_id=actor.organization_id,
                retention_days=retention_days,
                auto_delete_enabled=auto_delete_enabled,
                updated_by_user_id=actor.user_id,
            )
            session.add(policy)
        else:
            policy.retention_days = retention_days
            policy.auto_delete_enabled = auto_delete_enabled
            policy.updated_by_user_id = actor.user_id

        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="retention_policy.updated",
            target_type="retention_policy",
            target_id=str(actor.organization_id),
            correlation_id=actor.correlation_id,
            metadata={"retention_days": retention_days, "auto_delete_enabled": auto_delete_enabled},
        )
        session.commit()
        return policy

    def request_deletion(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        reason: str,
    ) -> DeletionRequest:
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        if rec.lifecycle_state in {
            RecordingLifecycleState.UPLOADING.value,
            RecordingLifecycleState.PROCESSING.value,
        }:
            raise ConflictError(
                f"Cannot delete recording while actively '{rec.lifecycle_state}'."
            )
        if rec.legal_hold:
            req = DeletionRequest(
                organization_id=actor.organization_id,
                recording_id=rec.id,
                requested_by_user_id=actor.user_id,
                reason=reason.strip(),
                status="held",
            )
            session.add(req)
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="recording.deletion_held",
                target_type="recording",
                target_id=str(rec.id),
                correlation_id=actor.correlation_id,
            )
            session.commit()
            return req

        if rec.lifecycle_state != RecordingLifecycleState.DELETION_PENDING.value:
            self.transition_state(
                session,
                organization_id=actor.organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.DELETION_PENDING,
                actor_user_id=actor.user_id,
                reason=reason.strip(),
                correlation_id=actor.correlation_id,
                commit=False,
            )

        req = DeletionRequest(
            organization_id=actor.organization_id,
            recording_id=rec.id,
            requested_by_user_id=actor.user_id,
            reason=reason.strip(),
            status="queued",
        )
        session.add(req)
        session.commit()
        return req

    def execute_deletion(
        self,
        session: Session,
        *,
        organization_id: uuid.UUID,
        deletion_request_id: uuid.UUID,
        actor_user_id: uuid.UUID | None = None,
        correlation_id: str | None = None,
    ) -> DeletionRequest:
        """Idempotently delete storage objects and derived AI artifacts without dropping audit lineage."""
        req = TenantQueryGuard.get_for_org_or_404(
            session,
            DeletionRequest,
            organization_id,
            deletion_request_id,
            resource_name="Deletion request",
        )
        if req.status == "completed":
            return req

        rec = TenantQueryGuard.get_for_org_or_404(
            session, Recording, organization_id, req.recording_id, resource_name="Recording"
        )
        if rec.legal_hold:
            req.status = "held"
            session.commit()
            return req

        req.status = "in_progress"
        session.flush()

        # Delete raw audio & any leftover chunks from private storage
        storage_deleted = self._storage.delete_object(rec.storage_object_key)

        # Clean up derived AI transcripts/insights/evidence while preserving audit & usage ledger
        derived_counts: dict[str, int] = {"storage_object_deleted": 1 if storage_deleted else 0}
        try:
            from backend.modules.ai_orchestration.domain.models import (
                AIClaimEvidence,
                AIInsight,
                AITranscript,
            )

            del_evidence = session.query(AIClaimEvidence).filter(
                AIClaimEvidence.organization_id == organization_id,
                AIClaimEvidence.recording_id == rec.id,
            ).delete(synchronize_session=False)
            del_insights = session.query(AIInsight).filter(
                AIInsight.organization_id == organization_id,
                AIInsight.recording_id == rec.id,
            ).delete(synchronize_session=False)
            del_transcripts = session.query(AITranscript).filter(
                AITranscript.organization_id == organization_id,
                AITranscript.recording_id == rec.id,
            ).delete(synchronize_session=False)
            derived_counts.update(
                {
                    "ai_claim_evidence": int(del_evidence),
                    "ai_insights": int(del_insights),
                    "ai_transcripts": int(del_transcripts),
                }
            )
        except ImportError:
            pass

        if rec.lifecycle_state != RecordingLifecycleState.DELETED.value:
            self.transition_state(
                session,
                organization_id=organization_id,
                recording_id=rec.id,
                to_state=RecordingLifecycleState.DELETED,
                actor_user_id=actor_user_id,
                reason="Recording and derived AI content deleted",
                correlation_id=correlation_id,
                commit=False,
            )

        req.status = "completed"
        req.derived_cleanup_json = derived_counts
        req.completed_at = datetime.now(timezone.utc)
        AuditService.record(
            session,
            organization_id=organization_id,
            actor_user_id=actor_user_id,
            action="recording.deleted",
            target_type="deletion_request",
            target_id=str(req.id),
            correlation_id=correlation_id,
            metadata={"recording_id": str(rec.id), "derived_cleanup": derived_counts},
        )
        session.commit()
        return req

    # --- Legal Hold, Match Candidates, & CRM Re-link (REC-003 / REC-004) ---

    def set_legal_hold(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        legal_hold: bool,
        reason: str,
    ) -> Recording:
        """Apply or release legal hold on a recording with strict tenant & audit controls."""
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        if rec.lifecycle_state == RecordingLifecycleState.DELETED.value:
            raise ConflictError("Cannot update legal hold on a deleted recording.")
        clean_reason = reason.strip()
        if not clean_reason:
            raise ValidationAppError("reason is required for legal hold updates.")
        if rec.legal_hold == legal_hold:
            return rec
        rec.legal_hold = legal_hold
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="recording.legal_hold_changed",
            target_type="recording",
            target_id=str(rec.id),
            correlation_id=actor.correlation_id,
            metadata={"legal_hold": legal_hold, "reason": clean_reason},
        )
        session.commit()
        return rec

    @staticmethod
    def _validate_crm_target(
        session: Session,
        *,
        actor: ActorContext,
        entity_type: str,
        entity_id: uuid.UUID,
    ) -> tuple[Any, str]:
        spec = _CRM_LINK_TARGETS.get(entity_type)
        if spec is None:
            raise ValidationAppError("entity_type must be account, contact, lead, or opportunity.")
        _, column_name, label = spec
        from backend.modules.crm.application.service import CRMService

        target = CRMService().get_record(
            session,
            actor=actor,
            entity_type=entity_type,
            entity_id=entity_id,
            include_archived=True,
        )
        if getattr(target, "archived_at", None) is not None:
            raise ConflictError(f"Cannot link recording to an archived {label}.")
        return target, column_name

    def create_match_candidate(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        entity_type: str,
        entity_id: uuid.UUID,
        match_reason: str,
        confidence_score: float | None = None,
    ) -> RecordingMatchCandidate:
        """Register a CRM match candidate for human review without auto-linking."""
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        self._validate_crm_target(session, actor=actor, entity_type=entity_type, entity_id=entity_id)
        if confidence_score is not None and not (0.0 <= confidence_score <= 1.0):
            raise ValidationAppError("confidence_score must be between 0.0 and 1.0.")

        cand = RecordingMatchCandidate(
            organization_id=actor.organization_id,
            recording_id=rec.id,
            entity_type=entity_type,
            entity_id=entity_id,
            confidence_score=confidence_score,
            match_reason=match_reason.strip(),
            status="pending",
        )
        session.add(cand)
        if rec.match_status == "unlinked":
            rec.match_status = "pending_review"
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="recording.match_candidate_added",
            target_type="recording",
            target_id=str(rec.id),
            correlation_id=actor.correlation_id,
            metadata={
                "entity_type": entity_type,
                "entity_id": str(entity_id),
                "confidence_score": confidence_score,
            },
        )
        session.commit()
        return cand

    def list_match_candidates(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
    ) -> list[RecordingMatchCandidate]:
        """List proposed CRM match candidates scoped to the authorized recording."""
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        return list(
            session.scalars(
                TenantQueryGuard.select_for_org(RecordingMatchCandidate, actor.organization_id)
                .where(RecordingMatchCandidate.recording_id == rec.id)
                .order_by(
                    RecordingMatchCandidate.confidence_score.desc().nullslast(),
                    RecordingMatchCandidate.created_at.asc(),
                )
            ).all()
        )

    def review_match_candidate(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        candidate_id: uuid.UUID,
        decision: str,
    ) -> RecordingMatchCandidate:
        """Select or reject a proposed CRM match candidate."""
        if decision not in {"select", "reject"}:
            raise ValidationAppError("decision must be 'select' or 'reject'.")
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        cand = TenantQueryGuard.get_for_org_or_404(
            session,
            RecordingMatchCandidate,
            actor.organization_id,
            candidate_id,
            resource_name="Match candidate",
        )
        if cand.recording_id != rec.id:
            raise NotFoundError("Match candidate not found for this recording.")
        if cand.status != "pending":
            raise ConflictError(
                f"Match candidate has already been reviewed with status '{cand.status}'."
            )

        now = datetime.now(timezone.utc)
        if decision == "select":
            _, col_name = self._validate_crm_target(
                session, actor=actor, entity_type=cand.entity_type, entity_id=cand.entity_id
            )
            session.execute(
                update(RecordingMatchCandidate)
                .where(
                    RecordingMatchCandidate.organization_id == actor.organization_id,
                    RecordingMatchCandidate.recording_id == rec.id,
                    RecordingMatchCandidate.id != cand.id,
                    RecordingMatchCandidate.status == "pending",
                )
                .values(status="rejected", decided_by_user_id=actor.user_id, decided_at=now)
            )
            cand.status = "selected"
            cand.decided_by_user_id = actor.user_id
            cand.decided_at = now
            setattr(rec, col_name, cand.entity_id)
            rec.match_status = "matched"
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="recording.match_candidate_selected",
                target_type="recording",
                target_id=str(rec.id),
                correlation_id=actor.correlation_id,
                metadata={
                    "candidate_id": str(cand.id),
                    "entity_type": cand.entity_type,
                    "entity_id": str(cand.entity_id),
                },
            )
        else:
            cand.status = "rejected"
            cand.decided_by_user_id = actor.user_id
            cand.decided_at = now
            remaining_pending = session.scalar(
                select(RecordingMatchCandidate.id).where(
                    RecordingMatchCandidate.organization_id == actor.organization_id,
                    RecordingMatchCandidate.recording_id == rec.id,
                    RecordingMatchCandidate.id != cand.id,
                    RecordingMatchCandidate.status == "pending",
                )
            )
            if remaining_pending is None and not any(
                (rec.account_id, rec.contact_id, rec.lead_id, rec.opportunity_id)
            ):
                rec.match_status = "unlinked"
            AuditService.record(
                session,
                organization_id=actor.organization_id,
                actor_user_id=actor.user_id,
                action="recording.match_candidate_rejected",
                target_type="recording",
                target_id=str(rec.id),
                correlation_id=actor.correlation_id,
                metadata={"candidate_id": str(cand.id)},
            )
        session.commit()
        return cand

    def relink_crm(
        self,
        session: Session,
        *,
        actor: ActorContext,
        recording_id: uuid.UUID,
        account_id: uuid.UUID | None = None,
        contact_id: uuid.UUID | None = None,
        lead_id: uuid.UUID | None = None,
        opportunity_id: uuid.UUID | None = None,
        reason: str = "Manual CRM re-link",
    ) -> Recording:
        """Manually link or re-link a recording to authorized same-tenant CRM entities."""
        rec = self.get_recording_or_404(session, actor=actor, recording_id=recording_id)
        for etype, eid in (
            ("account", account_id),
            ("contact", contact_id),
            ("lead", lead_id),
            ("opportunity", opportunity_id),
        ):
            if eid is not None:
                self._validate_crm_target(session, actor=actor, entity_type=etype, entity_id=eid)

        rec.account_id = account_id
        rec.contact_id = contact_id
        rec.lead_id = lead_id
        rec.opportunity_id = opportunity_id
        has_link = any((account_id, contact_id, lead_id, opportunity_id))
        rec.match_status = "manually_linked" if has_link else "unlinked"

        now = datetime.now(timezone.utc)
        session.execute(
            update(RecordingMatchCandidate)
            .where(
                RecordingMatchCandidate.organization_id == actor.organization_id,
                RecordingMatchCandidate.recording_id == rec.id,
                RecordingMatchCandidate.status == "pending",
            )
            .values(status="rejected", decided_by_user_id=actor.user_id, decided_at=now)
        )
        AuditService.record(
            session,
            organization_id=actor.organization_id,
            actor_user_id=actor.user_id,
            action="recording.crm_relinked",
            target_type="recording",
            target_id=str(rec.id),
            correlation_id=actor.correlation_id,
            metadata={
                "account_id": str(account_id) if account_id else None,
                "contact_id": str(contact_id) if contact_id else None,
                "lead_id": str(lead_id) if lead_id else None,
                "opportunity_id": str(opportunity_id) if opportunity_id else None,
                "reason": reason.strip(),
            },
        )
        session.commit()
        return rec
