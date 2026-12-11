"""Shared fixtures for FastAPI, Alembic, Celery eager worker, storage, AI, and tenant isolation tests."""

from __future__ import annotations

from collections.abc import Generator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from apps.api.src.dependencies import (
    get_email_port,
    get_event_publisher,
    get_storage_port,
)
from apps.api.src.main import create_app
from apps.worker.src.celery_app import celery_app
from apps.worker.src.tasks import WorkerRuntime, configure_worker_runtime
from backend.modules.ai_orchestration.ports.ai_provider import (
    AIProviderPort,
    CallAnalysisOutcome,
    CallAnalysisOutputSchema,
    CallAnalysisRequest,
    ClaimItemSchema,
    ExtractedFieldSchema,
    ProviderUsageMetrics,
    TranscriptOutputSchema,
    TranscriptSegmentSchema,
    TranscriptionOutcome,
    TranscriptionRequest,
)
from backend.modules.notifications.ports.email import EmailPort, EmailSendRequest, EmailSendResult
from backend.modules.recording.ports.storage import (
    SignedUrlResult,
    StoragePort,
    StoredObjectMetadata,
)
from backend.modules.workflow_jobs.adapters.celery_dispatcher import InMemoryEventBus
from backend.platform.config import Settings
from backend.platform.errors import ConflictError
from backend.platform.persistence import create_db_engine, create_session_factory


class FakeEmailAdapter(EmailPort):
    """In-memory EmailPort capturing outgoing transactional emails for tests."""

    def __init__(self) -> None:
        self.sent: list[EmailSendRequest] = []

    def send_email(self, request: EmailSendRequest) -> EmailSendResult:
        self.sent.append(request)
        return EmailSendResult(
            accepted=True,
            provider="brevo-test",
            provider_message_id=f"msg_{len(self.sent)}",
        )


class InMemoryStorageAdapter(StoragePort):
    """In-memory private bucket implementation of StoragePort for tests."""

    def __init__(self, bucket_name: str = "callsync-recordings-test") -> None:
        self.bucket_name = bucket_name
        self.objects: dict[str, tuple[bytes, str]] = {}

    def create_signed_download_url(
        self, object_key: str, *, expires_in_seconds: int
    ) -> SignedUrlResult:
        return SignedUrlResult(
            url=f"https://private.supabase.local/signed/{self.bucket_name}/{object_key}?ttl={expires_in_seconds}",
            expires_in_seconds=expires_in_seconds,
            object_key=object_key,
        )

    def upload_bytes(
        self,
        object_key: str,
        data: bytes,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        if not upsert and object_key in self.objects:
            raise ConflictError("Storage object already exists.")
        self.objects[object_key] = (data, content_type)
        return StoredObjectMetadata(
            bucket=self.bucket_name,
            object_key=object_key,
            size_bytes=len(data),
            content_type=content_type,
        )

    def download_bytes(self, object_key: str) -> bytes:
        if object_key not in self.objects:
            raise FileNotFoundError(object_key)
        return self.objects[object_key][0]

    def upload_file(
        self,
        object_key: str,
        file_path: str,
        *,
        content_type: str,
        upsert: bool = False,
    ) -> StoredObjectMetadata:
        with open(file_path, "rb") as fp:
            data = fp.read()
        return self.upload_bytes(object_key, data, content_type=content_type, upsert=upsert)

    def download_to_file(self, object_key: str, dest_path: str) -> int:
        data = self.download_bytes(object_key)
        with open(dest_path, "wb") as fp:
            fp.write(data)
        return len(data)

    def head_object(self, object_key: str) -> StoredObjectMetadata | None:
        if object_key not in self.objects:
            return None
        data, ctype = self.objects[object_key]
        return StoredObjectMetadata(
            bucket=self.bucket_name,
            object_key=object_key,
            size_bytes=len(data),
            content_type=ctype,
        )

    def delete_object(self, object_key: str) -> bool:
        return self.objects.pop(object_key, None) is not None


class MockAIProvider(AIProviderPort):
    """Deterministic mocked AIProviderPort for testing Gemini orchestration."""

    def __init__(self) -> None:
        self.transcription_calls = 0
        self.analysis_calls = 0
        self.last_analysis_request: CallAnalysisRequest | None = None
        self.next_error: Exception | None = None
        self.error_queue: list[Exception] = []
        self.transcript_text = "Customer asked for a 3BHK property viewing on Saturday."
        self.analysis_override: CallAnalysisOutputSchema | None = None

    def _pop_error(self) -> Exception | None:
        if self.error_queue:
            return self.error_queue.pop(0)
        if self.next_error is not None:
            err = self.next_error
            self.next_error = None
            return err
        return None

    def transcribe_audio(self, request: TranscriptionRequest) -> TranscriptionOutcome:
        self.transcription_calls += 1
        err = self._pop_error()
        if err is not None:
            raise err
        return TranscriptionOutcome(
            provider_name="google_gemini",
            model_id=request.model_id,
            output=TranscriptOutputSchema(
                language_code="en-IN",
                speaker_attribution_reliable=True,
                insufficient_audio_quality=False,
                full_text=self.transcript_text,
                segments=[
                    TranscriptSegmentSchema(
                        start_ms=0,
                        end_ms=4500,
                        speaker_label="customer",
                        text=self.transcript_text,
                        confidence="high",
                    )
                ],
            ),
            usage=ProviderUsageMetrics(input_tokens=120, output_tokens=45),
        )

    def analyze_call(self, request: CallAnalysisRequest) -> CallAnalysisOutcome:
        self.analysis_calls += 1
        self.last_analysis_request = request
        err = self._pop_error()
        if err is not None:
            raise err

        output = self.analysis_override or CallAnalysisOutputSchema(
            summary="Customer requested a Saturday 3BHK viewing.",
            customer_intent="Schedule property viewing",
            sentiment_signal="positive",
            sentiment_confidence="high",
            claims=[
                ClaimItemSchema(
                    claim_text="Customer wants a 3BHK property viewing on Saturday.",
                    classification="explicit_fact",
                    confidence="high",
                    transcript_start_ms=0,
                    transcript_end_ms=4500,
                    transcript_excerpt="3BHK property viewing on Saturday",
                )
            ],
            extracted_fields={
                "budget": ExtractedFieldSchema(
                    value=None,
                    status="insufficient_evidence",
                    confidence="insufficient",
                    evidence_excerpt=None,
                )
            },
            objections=[],
            commitments=[],
            recommended_next_steps=[
                ClaimItemSchema(
                    claim_text="Confirm Saturday viewing slot with customer",
                    classification="recommendation",
                    confidence="medium",
                )
            ],
            industry_evaluation={"fit": "3BHK inquiry aligned with inventory"},
            insufficient_evidence_flags=["budget_not_mentioned"],
        )
        return CallAnalysisOutcome(
            provider_name="google_gemini",
            model_id=request.model_id,
            output=output,
            usage=ProviderUsageMetrics(input_tokens=300, output_tokens=110),
        )


@pytest.fixture()
def test_db_url(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> str:
    """Create an isolated database per test and run real Alembic migrations."""
    db_file = tmp_path / "callsync_test.db"
    url = f"sqlite+pysqlite:///{db_file.as_posix()}"
    monkeypatch.setenv("CALLSYNC_DATABASE_URL", url)
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", url)
    command.upgrade(alembic_cfg, "head")
    return url


@pytest.fixture()
def test_settings(test_db_url: str) -> Settings:
    """Build deterministic test Settings with Celery eager execution."""
    return Settings(
        env="test",
        database_url=test_db_url,
        jwt_secret="test-only-32-byte-secret-key-for-callsync-step3",
        access_token_expire_minutes=15,
        refresh_token_expire_days=30,
        log_level="WARNING",
        celery_task_always_eager=True,
        celery_max_retries=2,
    )


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    """Provide a FastAPI TestClient wired with test storage, email, event bus, and Celery worker."""
    email_port = FakeEmailAdapter()
    storage_port = InMemoryStorageAdapter()
    ai_provider = MockAIProvider()
    event_bus = InMemoryEventBus()

    engine = create_db_engine(test_settings)
    session_factory = create_session_factory(engine)
    app = create_app(test_settings, engine=engine)
    app.dependency_overrides[get_email_port] = lambda: email_port
    app.dependency_overrides[get_storage_port] = lambda: storage_port
    app.dependency_overrides[get_event_publisher] = lambda: event_bus
    app.state.fake_email_port = email_port
    app.state.storage_port = storage_port
    app.state.ai_provider = ai_provider
    app.state.event_bus = event_bus

    celery_app.conf.task_always_eager = True
    celery_app.conf.task_eager_propagates = False
    configure_worker_runtime(
        WorkerRuntime(
            settings=test_settings,
            session_factory=session_factory,
            storage=storage_port,
            ai_provider=ai_provider,
            event_publisher=event_bus,
        )
    )

    with TestClient(app) as test_client:
        yield test_client

    configure_worker_runtime(None)
    app.dependency_overrides.clear()
    engine.dispose()
