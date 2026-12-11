# CallSync API v1 Contract

This directory stores the exported FastAPI OpenAPI v1 specification used by downstream Web (`apps/web/`) and Android (`apps/android/`) clients.

- Specification: `openapi.json` (OpenAPI 3.1.0)
- Regenerate:

```powershell
.\.venv\Scripts\python.exe -m tools.codegen.export_openapi
```
