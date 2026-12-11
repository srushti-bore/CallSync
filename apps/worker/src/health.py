"""Worker health check verifying database and Redis broker reachability."""

from __future__ import annotations

from typing import Any

import redis
from sqlalchemy import text
from sqlalchemy.engine import Engine

from backend.platform.config import Settings, get_settings
from backend.platform.persistence import create_db_engine


def check_worker_health(
    settings: Settings | None = None,
    *,
    engine: Engine | None = None,
    check_redis: bool = True,
) -> dict[str, Any]:
    """Verify database connectivity and Redis broker reachability without exposing secrets."""
    cfg = settings or get_settings()
    db_ok = False
    redis_ok: bool | None = None

    db_engine = engine or create_db_engine(cfg)
    try:
        with db_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
            db_ok = True
    except Exception:
        db_ok = False
    finally:
        if engine is None:
            db_engine.dispose()

    if check_redis:
        try:
            client = redis.Redis.from_url(
                cfg.celery_broker_url or cfg.redis_url,
                socket_connect_timeout=1.5,
                socket_timeout=1.5,
            )
            redis_ok = bool(client.ping())
            client.close()
        except Exception:
            redis_ok = False

    status = "ok" if (db_ok and (redis_ok is not False)) else "degraded"
    return {
        "status": status,
        "database": "ok" if db_ok else "unreachable",
        "redis": "ok" if redis_ok else ("skipped" if redis_ok is None else "unreachable"),
    }
