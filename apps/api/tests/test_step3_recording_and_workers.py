"""Tests for Phase A & B: Recording upload, 14-state lifecycle, storage, Celery workers, and retention."""

from __future__ import annotations

import hashlib
import uuid

import pytest
from fastapi.testclient import TestClient

from apps.worker.src.health import check_worker_health
from apps.worker.src.tasks import process_recording_pipeline_task
from backend.modules.recording.application.service import RecordingService
from backend.modules.recording.domain.lifecycle import (
    RecordingLifecycleState,
    validate_transition,
)
from backend.modules.workflow_jobs.domain.models import AsyncJobRun
from backend.platform.errors import ConflictError, RateLimitError, ValidationAppError


def _make_valid_wav(payload: bytes = b"call-audio-data") -> bytes:
    # Minimal RIFF/WAVE header + payload
    return b"RIFF\x24\x00\x00\x00WAVEfmt " + payload


def _register_org(client: TestClient, *, name: str, email: str) -> dict:
    resp = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "owner_full_name": "Owner",
            "owner_email": email,
            "password": "StrongPass#2026",
            "industry_type": "real_estate",
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def test_chunked_resumable_upload_out_of_order_and_pipeline_execution(client: TestClient) -> None:
    tokens = _register_org(client, name="Wave Realty", email="owner@wave.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    wav_bytes = _make_valid_wav(b"0123456789" * 250)  # > 2KB
    full_sha = hashlib.sha256(wav_bytes).hexdigest()
    chunk_size = 1024

    init_resp = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "android-upload-001",
            "filename": "client_call.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": full_sha,
            "duration_ms": 5000,
            "chunk_size_bytes": chunk_size,
        },
    )
    assert init_resp.status_code == 201
    init_data = init_resp.json()
    rec_id = init_data["recording_id"]
    sess_id = init_data["session_id"]
    assert init_data["total_chunks"] == 3
    assert init_data["lifecycle_state"] == "upload_pending"

    # Idempotent retry on same client_upload_id returns same session
    retry_init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "android-upload-001",
            "filename": "client_call.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": full_sha,
            "chunk_size_bytes": chunk_size,
        },
    )
    assert retry_init.status_code == 201
    assert retry_init.json()["session_id"] == sess_id

    chunks = [wav_bytes[i : i + chunk_size] for i in range(0, len(wav_bytes), chunk_size)]

    # Upload chunk 2 first (out-of-order resume simulation)
    c2_sha = hashlib.sha256(chunks[2]).hexdigest()
    r2 = client.put(
        f"/api/v1/recordings/upload-sessions/{sess_id}/chunks/2",
        headers={**headers, "X-Chunk-SHA256": c2_sha},
        content=chunks[2],
    )
    assert r2.status_code == 200

    # Completing with missing chunks 0 & 1 must fail cleanly (422)
    premature = client.post(
        f"/api/v1/recordings/upload-sessions/{sess_id}/complete", headers=headers
    )
    assert premature.status_code == 422

    # Upload chunk 0 with wrong checksum -> rejected (422)
    bad_chunk = client.put(
        f"/api/v1/recordings/upload-sessions/{sess_id}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": "0" * 64},
        content=chunks[0],
    )
    assert bad_chunk.status_code == 422

    # Upload remaining chunks 0 and 1 validly
    for idx in (0, 1):
        c_sha = hashlib.sha256(chunks[idx]).hexdigest()
        res = client.put(
            f"/api/v1/recordings/upload-sessions/{sess_id}/chunks/{idx}",
            headers={**headers, "X-Chunk-SHA256": c_sha},
            content=chunks[idx],
        )
        assert res.status_code == 200

    # Complete upload -> verifies checksum, stores private object, runs Celery eager AI pipeline
    complete = client.post(
        f"/api/v1/recordings/upload-sessions/{sess_id}/complete", headers=headers
    )
    assert complete.status_code == 200
    assert complete.json()["job_run_id"]

    # Recording reached awaiting_review via 14-state machine
    rec_resp = client.get(f"/api/v1/recordings/{rec_id}", headers=headers)
    assert rec_resp.status_code == 200
    assert rec_resp.json()["lifecycle_state"] == "awaiting_review"

    # Duplicate SHA-256 detection blocks second recording with different client_upload_id
    dup = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "android-upload-dup",
            "filename": "dup.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": full_sha,
            "chunk_size_bytes": chunk_size,
        },
    )
    assert dup.status_code == 409

    # Short-lived private playback URL issued cleanly
    play = client.get(f"/api/v1/recordings/{rec_id}/playback-url", headers=headers)
    assert play.status_code == 200
    assert "signed" in play.json()["url"]
    assert play.json()["expires_in_seconds"] == 300

    # Re-delivering the exact Celery task is idempotent (does not call Gemini again)
    org_id = tokens["active_organization_id"]
    job_id = complete.json()["job_run_id"]
    prev_calls = client.app.state.ai_provider.analysis_calls
    res = process_recording_pipeline_task.apply(args=[job_id, org_id]).get()
    assert res["status"] == "completed"
    assert res["idempotent_skip"] == "true"
    assert client.app.state.ai_provider.analysis_calls == prev_calls


def test_disguised_executable_rejected_and_invalid_state_transitions_blocked(
    client: TestClient,
) -> None:
    tokens = _register_org(client, name="Safe Guard", email="owner@safeguard.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    fake_audio = b"MZ\x90\x00" + b"malicious-pe-header" * 100
    sha = hashlib.sha256(fake_audio).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "bad-magic-1",
            "filename": "payload.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(fake_audio),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": sha},
        content=fake_audio,
    )
    client.post(f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=headers)

    rec = client.get(f"/api/v1/recordings/{init['recording_id']}", headers=headers).json()
    assert rec["lifecycle_state"] == "failed"
    assert rec["failure_is_retryable"] is False
    assert rec["failure_code"] == "UNSAFE_OR_CORRUPT_AUDIO"

    # Direct state machine check: invalid jump rejected
    with pytest.raises(ConflictError):
        validate_transition(
            RecordingLifecycleState.UPLOAD_PENDING,
            RecordingLifecycleState.AI_PROCESSING_COMPLETED,
        )


def test_worker_retry_exhaustion_to_dead_letter_and_replay(client: TestClient) -> None:
    tokens = _register_org(client, name="Retry Ops", email="owner@retry.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    wav_bytes = _make_valid_wav(b"retry-test-bytes" * 100)
    sha = hashlib.sha256(wav_bytes).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "retry-1",
            "filename": "retry.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav_bytes),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": sha},
        content=wav_bytes,
    )

    # Queue 5 retryable RateLimitErrors -> bounded retry exhaustion reaches dead_lettered
    client.app.state.ai_provider.error_queue = [RateLimitError("429 quota exceeded") for _ in range(5)]
    comp = client.post(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=headers
    ).json()

    jobs = client.get("/api/v1/recordings/jobs", headers=headers).json()
    assert len(jobs) == 1
    assert jobs[0]["status"] == "dead_lettered"
    assert jobs[0]["attempt_count"] == 5

    failed_rec = client.get(f"/api/v1/recordings/{init['recording_id']}", headers=headers).json()
    assert failed_rec["lifecycle_state"] == "failed"

    # Replay dead-lettered job succeeds once provider recovers
    replay = client.post(
        f"/api/v1/recordings/jobs/{comp['job_run_id']}/replay", headers=headers
    )
    assert replay.status_code == 200
    assert replay.json()["status"] in {"queued", "completed"}

    # Verify recording transitioned from failed -> queued -> processing -> ai_processing_completed -> awaiting_review
    rec = client.get(f"/api/v1/recordings/{init['recording_id']}", headers=headers).json()
    assert rec["lifecycle_state"] == "awaiting_review"


def test_retention_policy_legal_hold_and_deletion_cleanup(client: TestClient) -> None:
    from unittest.mock import patch
    from backend.modules.recording.domain.models import Recording

    tokens = _register_org(client, name="Delete Lifecycle", email="owner@del.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    pol = client.put(
        "/api/v1/recordings/retention-policy",
        headers=headers,
        json={"retention_days": 30, "auto_delete_enabled": True},
    )
    assert pol.status_code == 200
    assert pol.json()["retention_days"] == 30

    wav = _make_valid_wav(b"delete-me-audio" * 100)
    sha = hashlib.sha256(wav).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "del-1",
            "filename": "del.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": sha},
        content=wav,
    )
    client.post(f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=headers)

    rec_id = init["recording_id"]
    assert len(client.app.state.storage_port.objects) == 1

    # Enable legal hold directly in DB to verify deletion protection holds the request safely
    with client.app.state.session_factory() as db:
        rec_obj = db.get(Recording, uuid.UUID(rec_id))
        assert rec_obj is not None
        rec_obj.legal_hold = True
        db.commit()

    held_resp = client.post(
        f"/api/v1/recordings/{rec_id}/delete",
        headers=headers,
        json={"reason": "Should be held under legal hold"},
    )
    assert held_resp.status_code == 202
    assert held_resp.json()["status"] == "held"
    assert len(client.app.state.storage_port.objects) == 1
    assert client.get(f"/api/v1/recordings/{rec_id}", headers=headers).status_code == 200

    # Release legal hold and perform authorized erasure
    with client.app.state.session_factory() as db:
        rec_obj = db.get(Recording, uuid.UUID(rec_id))
        assert rec_obj is not None
        rec_obj.legal_hold = False
        db.commit()

    del_resp = client.post(
        f"/api/v1/recordings/{rec_id}/delete",
        headers=headers,
        json={"reason": "Customer erasure request"},
    )
    assert del_resp.status_code == 202

    # Storage object and derived AI data deleted, recording returns 404
    assert len(client.app.state.storage_port.objects) == 0
    assert client.get(f"/api/v1/recordings/{rec_id}", headers=headers).status_code == 404

    # Audit trail preserves deletion lineage
    audits = client.get("/api/v1/audit-events", headers=headers).json()
    assert any(a["action"] == "recording.deleted" for a in audits)


def test_supabase_storage_adapter_private_headers_and_error_redaction() -> None:
    import httpx
    from unittest.mock import patch
    from backend.modules.recording.adapters.supabase_storage import SupabaseStorageAdapter
    from backend.platform.errors import DependencyError

    seen_headers: list[dict[str, str]] = []
    secret_key = "super-secret-service-role-token"

    def handler(request: httpx.Request) -> httpx.Response:
        seen_headers.append(dict(request.headers))
        if request.url.path.endswith("/sign/recordings/org1/rec1.wav"):
            return httpx.Response(200, json={"signedURL": "/object/sign/recordings/org1/rec1.wav?token=abc"})
        if request.method == "POST" and "duplicate" in request.url.path:
            return httpx.Response(409, json={"error": "Duplicate"})
        if request.method == "POST":
            return httpx.Response(200, json={"Key": "recordings/org1/rec1.wav"})
        return httpx.Response(500, text=f"internal error {secret_key}")

    transport = httpx.MockTransport(handler)
    orig_client = httpx.Client

    def mock_client_factory(*args, **kwargs):
        kwargs["transport"] = transport
        return orig_client(*args, **kwargs)

    adapter = SupabaseStorageAdapter(
        supabase_url="https://example.supabase.co",
        service_role_key=secret_key,
        bucket_name="recordings",
    )

    with patch("backend.modules.recording.adapters.supabase_storage.httpx.Client", side_effect=mock_client_factory):
        meta = adapter.upload_bytes("org1/rec1.wav", b"RIFF", content_type="audio/wav", upsert=False)
        assert meta.bucket == "recordings"
        assert seen_headers[0]["x-upsert"] == "false"

        signed = adapter.create_signed_download_url("org1/rec1.wav", expires_in_seconds=120)
        assert "token=abc" in signed.url
        assert secret_key not in signed.url

        with pytest.raises(ConflictError):
            adapter.upload_bytes("org1/duplicate.wav", b"RIFF", content_type="audio/wav", upsert=False)

        with pytest.raises(DependencyError) as exc_info:
            adapter.download_bytes("org1/missing.wav")
        assert secret_key not in exc_info.value.message


def test_worker_health_and_sse_stream_connection(client: TestClient) -> None:
    tokens = _register_org(client, name="Health SSE", email="owner@sse.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    health = check_worker_health(
        client.app.state.settings, engine=client.app.state.engine, check_redis=False
    )
    assert health["status"] == "ok"
    assert health["database"] == "ok"

    sse = client.get("/api/v1/events/stream?once=true", headers=headers)
    assert sse.status_code == 200
    assert "event: connected" in sse.text
    assert tokens["active_organization_id"] in sse.text


def test_oversized_chunk_rejected_and_concurrent_completion_idempotent(client: TestClient) -> None:
    """Verify E1 chunk-size limit enforcement and E2 concurrent duplicate /complete idempotency."""
    from concurrent.futures import ThreadPoolExecutor

    tokens = _register_org(client, name="Chunk Limit Org", email="owner@chunklim.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    wav = _make_valid_wav(b"chunk-concurrency-payload" * 120)
    sha = hashlib.sha256(wav).hexdigest()

    # Reject declared chunk_size_bytes > configured max_chunk_size_bytes
    bad_init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "too-big-chunk-init",
            "filename": "big.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": client.app.state.settings.max_chunk_size_bytes + 1024,
        },
    )
    assert bad_init.status_code == 422

    # Initiate with 1024-byte chunks, then attempt oversized chunk upload + invalid chunk index
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "conc-complete-1",
            "filename": "conc.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": 1024,
        },
    ).json()
    sid = init["session_id"]

    oversized = b"x" * 2048
    assert (
        client.put(
            f"/api/v1/recordings/upload-sessions/{sid}/chunks/0",
            headers={**headers, "X-Chunk-SHA256": hashlib.sha256(oversized).hexdigest()},
            content=oversized,
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/v1/recordings/upload-sessions/{sid}/chunks/{init['total_chunks'] + 1}",
            headers={**headers, "X-Chunk-SHA256": sha},
            content=wav[:100],
        ).status_code
        == 422
    )

    for idx in range(init["total_chunks"]):
        part = wav[idx * 1024 : (idx + 1) * 1024]
        assert (
            client.put(
                f"/api/v1/recordings/upload-sessions/{sid}/chunks/{idx}",
                headers={**headers, "X-Chunk-SHA256": hashlib.sha256(part).hexdigest()},
                content=part,
            ).status_code
            == 200
        )

    # Concurrent duplicate /complete calls on the same session must all return 200 without ConflictError
    def _complete_once(_n: int):
        return client.post(f"/api/v1/recordings/upload-sessions/{sid}/complete", headers=headers)

    with ThreadPoolExecutor(max_workers=2) as pool:
        resps = list(pool.map(_complete_once, [1, 2]))
    assert all(r.status_code == 200 for r in resps)
    job_ids = {r.json()["job_run_id"] for r in resps}
    assert len(job_ids) == 1


def test_deletion_failure_cannot_be_replayed_as_ai_processing_job(client: TestClient) -> None:
    """Verify A3/A4: deletion failure sets DELETION_FAILED and cannot replay as AI processing."""
    from backend.modules.recording.domain.models import Recording

    tokens = _register_org(client, name="Del Fail Gate", email="owner@delfail.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    wav = _make_valid_wav(b"delete-failure-replay-guard" * 50)
    sha = hashlib.sha256(wav).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "delfail-1",
            "filename": "df.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": sha},
        content=wav,
    )
    comp = client.post(f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=headers).json()

    # Simulate a recording deletion failure
    with client.app.state.session_factory() as db:
        rec = db.get(Recording, uuid.UUID(init["recording_id"]))
        assert rec is not None
        rec.retention_status = "deletion_pending"
        rec.failure_code = "DELETION_FAILED"
        rec.lifecycle_state = RecordingLifecycleState.FAILED.value
        db.commit()
        job = db.get(AsyncJobRun, uuid.UUID(comp["job_run_id"]))
        assert job is not None
        job.status = "failed"
        db.commit()

    replay_resp = client.post(f"/api/v1/recordings/jobs/{comp['job_run_id']}/replay", headers=headers)
    assert replay_resp.status_code == 409


def test_outbox_durability_broker_failure_and_recovery(client: TestClient) -> None:
    """Verify Section C: broker publication failure preserves queued job in DB and recovers safely."""
    from backend.modules.workflow_jobs.application.service import WorkflowJobService
    from backend.modules.workflow_jobs.ports.dispatcher import JobDispatcherPort
    from backend.modules.workflow_jobs.adapters.celery_dispatcher import CeleryJobDispatcher

    tokens = _register_org(client, name="Outbox Org", email="owner@outbox.example.com")
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    wav = _make_valid_wav(b"outbox-recovery-audio" * 50)
    sha = hashlib.sha256(wav).hexdigest()
    init = client.post(
        "/api/v1/recordings/upload-sessions",
        headers=headers,
        json={
            "client_upload_id": "outbox-1",
            "filename": "outbox.wav",
            "mime_type": "audio/wav",
            "file_size_bytes": len(wav),
            "sha256_checksum": sha,
            "chunk_size_bytes": 4096,
        },
    ).json()
    client.put(
        f"/api/v1/recordings/upload-sessions/{init['session_id']}/chunks/0",
        headers={**headers, "X-Chunk-SHA256": sha},
        content=wav,
    )

    class _FailingDispatcher(JobDispatcherPort):
        def dispatch_recording_pipeline(self, *, job_run_id, organization_id) -> str:
            raise ConnectionError("Redis broker unreachable")

        def dispatch_recording_deletion(self, *, job_run_id, organization_id, deletion_request_id) -> str:
            raise ConnectionError("Redis broker unreachable")

    from apps.api.src.dependencies import get_workflow_job_service

    client.app.dependency_overrides[get_workflow_job_service] = lambda: WorkflowJobService(
        _FailingDispatcher(), None
    )
    try:
        comp = client.post(
            f"/api/v1/recordings/upload-sessions/{init['session_id']}/complete", headers=headers
        )
        assert comp.status_code == 200
        body = comp.json()
        assert body["job_status"] == "queued"

        jobs = client.get("/api/v1/recordings/jobs", headers=headers).json()
        assert len(jobs) == 1
        assert jobs[0]["dispatch_status"] == "dispatch_failed"
        assert jobs[0]["dispatch_attempts"] == 1
    finally:
        client.app.dependency_overrides.pop(get_workflow_job_service, None)

    # Outbox recovery task dispatches the stranded job without duplicating side effects
    with client.app.state.session_factory() as db:
        recover_svc = WorkflowJobService(CeleryJobDispatcher(), None)
        stats = recover_svc.recover_unpublished_jobs(db)
        assert stats["scanned"] == 1
        assert stats["dispatched"] == 1
        # Second recovery pass finds 0 orphaned jobs
        assert recover_svc.recover_unpublished_jobs(db)["scanned"] == 0

    rec = client.get(f"/api/v1/recordings/{init['recording_id']}", headers=headers).json()
    assert rec["lifecycle_state"] == "awaiting_review"


def test_concurrent_outbox_enqueue_barrier_pipeline_and_deletion(
    test_settings, monkeypatch
) -> None:
    """Deterministic Barrier(2) concurrency proof for pipeline & deletion outbox + stale claim recovery."""
    import threading
    import time
    from concurrent.futures import ThreadPoolExecutor
    from datetime import datetime, timedelta, timezone

    from sqlalchemy import func, select
    from sqlalchemy.exc import IntegrityError

    from backend.modules.audit.domain.models import AuditEvent
    from backend.modules.identity_access.domain.models import Organization
    from backend.modules.workflow_jobs.adapters.celery_dispatcher import InMemoryEventBus
    from backend.modules.workflow_jobs.application.service import WorkflowJobService
    from backend.modules.workflow_jobs.domain.models import AsyncJobRun
    from backend.modules.workflow_jobs.ports.dispatcher import JobDispatcherPort
    from backend.platform.persistence import create_db_engine, create_session_factory

    engine = create_db_engine(test_settings)
    SessionLocal = create_session_factory(engine)
    org_id = uuid.uuid4()
    rec_id = uuid.uuid4()
    del_req_id = uuid.uuid4()

    with SessionLocal() as db:
        db.add(
            Organization(
                id=org_id,
                name="Barrier Org",
                slug=f"barrier-{org_id.hex[:8]}",
                industry_type="sales",
                status="active",
            )
        )
        db.commit()

    class _CountingSlowDispatcher(JobDispatcherPort):
        def __init__(self) -> None:
            self.lock = threading.Lock()
            self.pipeline_calls = 0
            self.deletion_calls = 0

        def dispatch_recording_pipeline(self, *, job_run_id, organization_id) -> str:
            time.sleep(0.08)
            with self.lock:
                self.pipeline_calls += 1
                return f"pipe_task_{self.pipeline_calls}"

        def dispatch_recording_deletion(
            self, *, job_run_id, organization_id, deletion_request_id
        ) -> str:
            time.sleep(0.08)
            with self.lock:
                self.deletion_calls += 1
                return f"del_task_{self.deletion_calls}"

    dispatcher = _CountingSlowDispatcher()
    events = InMemoryEventBus()
    svc = WorkflowJobService(dispatcher, events)

    orig_lookup = WorkflowJobService._get_by_idempotency_key
    lookup_barrier = threading.Barrier(2, timeout=5)
    barrier_calls = 0
    barrier_lock = threading.Lock()

    def _barrier_lookup(session, oid, key):
        nonlocal barrier_calls
        res = orig_lookup(session, oid, key)
        if res is None:
            with barrier_lock:
                should_wait = barrier_calls < 2
                barrier_calls += 1
            if should_wait:
                lookup_barrier.wait()
        return res

    monkeypatch.setattr(WorkflowJobService, "_get_by_idempotency_key", staticmethod(_barrier_lookup))

    def _run_pipeline(_n: int) -> uuid.UUID:
        with SessionLocal() as db:
            job = svc.enqueue_recording_pipeline(
                db,
                organization_id=org_id,
                recording_id=rec_id,
                requested_by_user_id=None,
                idempotency_key=f"rec_pipeline:{rec_id}:sha",
            )
            return job.id

    with ThreadPoolExecutor(max_workers=2) as pool:
        pipe_ids = list(pool.map(_run_pipeline, [1, 2]))

    assert pipe_ids[0] == pipe_ids[1]
    assert dispatcher.pipeline_calls == 1
    assert len(events.events_by_org.get(org_id, [])) == 1

    with SessionLocal() as db:
        job_count = db.scalar(
            select(func.count(AsyncJobRun.id)).where(
                AsyncJobRun.organization_id == org_id,
                AsyncJobRun.idempotency_key == f"rec_pipeline:{rec_id}:sha",
            )
        )
        audit_count = db.scalar(
            select(func.count(AuditEvent.id)).where(
                AuditEvent.organization_id == org_id,
                AuditEvent.action == "workflow_job.queued",
            )
        )
        job_row = db.get(AsyncJobRun, pipe_ids[0])
        assert job_count == 1
        assert audit_count == 1
        assert job_row is not None
        assert job_row.dispatch_status == "dispatched"
        assert job_row.dispatch_attempts == 1

    # Reset barrier for concurrent deletion enqueue
    lookup_barrier = threading.Barrier(2, timeout=5)
    barrier_calls = 0

    def _run_deletion(_n: int) -> uuid.UUID:
        with SessionLocal() as db:
            job = svc.enqueue_recording_deletion(
                db,
                organization_id=org_id,
                deletion_request_id=del_req_id,
                recording_id=rec_id,
                requested_by_user_id=None,
                idempotency_key=f"rec_delete:{del_req_id}",
            )
            return job.id

    with ThreadPoolExecutor(max_workers=2) as pool:
        del_ids = list(pool.map(_run_deletion, [1, 2]))

    assert del_ids[0] == del_ids[1]
    assert dispatcher.deletion_calls == 1
    with SessionLocal() as db:
        del_job_count = db.scalar(
            select(func.count(AsyncJobRun.id)).where(
                AsyncJobRun.organization_id == org_id,
                AsyncJobRun.idempotency_key == f"rec_delete:{del_req_id}",
            )
        )
        del_audit_count = db.scalar(
            select(func.count(AuditEvent.id)).where(
                AuditEvent.organization_id == org_id,
                AuditEvent.action == "workflow_job.deletion_queued",
            )
        )
        assert del_job_count == 1
        assert del_audit_count == 1

    # Restore original lookup & verify unrelated IntegrityError is re-raised (not swallowed)
    monkeypatch.undo()
    with SessionLocal() as db:
        import pytest as _pytest

        with _pytest.raises(IntegrityError):
            svc.enqueue_recording_pipeline(
                db,
                organization_id=uuid.uuid4(),  # Missing FK -> unrelated IntegrityError
                recording_id=rec_id,
                requested_by_user_id=None,
                idempotency_key="nonexistent-org-fk-fail",
            )

    # Verify stale vs active 'dispatching' claim recovery
    stale_job_id = uuid.uuid4()
    active_job_id = uuid.uuid4()
    now = datetime.now(timezone.utc)
    with SessionLocal() as db:
        db.add_all(
            [
                AsyncJobRun(
                    id=stale_job_id,
                    organization_id=org_id,
                    job_type="recording_ai_pipeline",
                    idempotency_key="stale-dispatch-claim",
                    queue_name="ai_processing",
                    target_type="recording",
                    target_id=rec_id,
                    status="queued",
                    dispatch_status="dispatching",
                    dispatch_attempts=1,
                    updated_at=now - timedelta(seconds=120),
                ),
                AsyncJobRun(
                    id=active_job_id,
                    organization_id=org_id,
                    job_type="recording_ai_pipeline",
                    idempotency_key="fresh-dispatch-claim",
                    queue_name="ai_processing",
                    target_type="recording",
                    target_id=rec_id,
                    status="queued",
                    dispatch_status="dispatching",
                    dispatch_attempts=1,
                    updated_at=now,
                ),
            ]
        )
        db.commit()

        stats = svc.recover_unpublished_jobs(db, stale_dispatch_seconds=60)
        assert stats == {"scanned": 1, "dispatched": 1, "failed": 0}
        stale_row = db.get(AsyncJobRun, stale_job_id)
        active_row = db.get(AsyncJobRun, active_job_id)
        assert stale_row is not None and stale_row.dispatch_status == "dispatched"
        assert stale_row.dispatch_attempts == 2
        assert active_row is not None and active_row.dispatch_status == "dispatching"
        assert active_row.dispatch_attempts == 1
    engine.dispose()
