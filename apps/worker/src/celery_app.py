"""Celery initialization, queue routing, maintenance schedules, and shutdown hooks."""

from __future__ import annotations

from celery import Celery
from celery.signals import worker_process_shutdown, worker_ready

from backend.platform.config import Settings, get_settings
from backend.platform.observability import configure_logging, get_logger

logger = get_logger(__name__)


def create_celery_app(settings: Settings | None = None) -> Celery:
    """Create and configure the CallSync Celery application."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)

    broker = cfg.celery_broker_url or cfg.redis_url
    backend = cfg.celery_result_backend or cfg.redis_url

    app = Celery("callsync_worker", broker=broker, backend=backend)
    app.conf.update(
        task_always_eager=cfg.celery_task_always_eager,
        task_eager_propagates=False,
        task_acks_late=True,
        task_reject_on_worker_lost=True,
        worker_prefetch_multiplier=1,
        task_serializer="json",
        result_serializer="json",
        accept_content=["json"],
        timezone="UTC",
        enable_utc=True,
        task_default_queue="ai_processing",
        task_routes={
            "callsync.process_recording_pipeline": {"queue": "ai_processing"},
            "callsync.recover_unpublished_jobs": {"queue": "ai_processing"},
            "callsync.execute_recording_deletion": {"queue": "retention_deletion"},
            "callsync.cleanup_abandoned_uploads": {"queue": "retention_deletion"},
        },
        beat_schedule={
            "recover-unpublished-outbox-jobs": {
                "task": "callsync.recover_unpublished_jobs",
                "schedule": 60.0,
            },
            "cleanup-abandoned-upload-sessions": {
                "task": "callsync.cleanup_abandoned_uploads",
                "schedule": 900.0,
            },
        },
        include=["apps.worker.src.tasks"],
    )
    return app


celery_app = create_celery_app()


@worker_ready.connect
def _on_worker_ready(**_kwargs) -> None:
    logger.info("CallSync Celery worker is ready")


@worker_process_shutdown.connect
def _on_worker_shutdown(**_kwargs) -> None:
    logger.info("CallSync Celery worker shutting down cleanly")
