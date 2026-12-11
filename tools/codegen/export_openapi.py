"""Export and validate the CallSync FastAPI OpenAPI v1 specification."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool

from apps.api.src.main import create_app
from backend.platform.config import Settings

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUTPUT = REPO_ROOT / "contracts" / "api" / "v1" / "openapi.json"


def build_openapi_document() -> dict[str, Any]:
    """Build OpenAPI document from FastAPI without connecting to external cloud services."""
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    settings = Settings(env="test", celery_task_always_eager=True)
    app = create_app(settings=settings, engine=engine)
    return app.openapi()


def export_openapi(output_path: Path = DEFAULT_OUTPUT) -> Path:
    """Write deterministic formatted OpenAPI JSON to contracts/api/v1/openapi.json."""
    spec = build_openapi_document()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    serialized = json.dumps(spec, indent=2, sort_keys=True) + "\n"
    output_path.write_text(serialized, encoding="utf-8")
    return output_path


if __name__ == "__main__":
    written = export_openapi()
    print(f"Exported OpenAPI contract to {written}")
