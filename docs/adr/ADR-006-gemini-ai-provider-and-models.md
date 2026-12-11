# ADR-006: Provider-Independent AI Adapter and Google Gemini

- **Status:** Confirmed (Adapter & Initial Provider) / **Open** (Exact Model & Quality Thresholds)
- **Date:** 9 December 2026
- **Linked SRS Decisions:** `DEC-006`, `DEC-016`

## Context
CallSync uses Google Gemini and Gemini audio capabilities for transcription and call intelligence while keeping core CRM and review logic decoupled from vendor-specific APIs.

## Decision
1. Define a **provider-independent backend adapter interface (`AIProviderPort`)** inside `backend/modules/ai-orchestration/ports/`.
2. Implement `GeminiAIAdapter` using the official **`google-genai`** Python SDK (legacy `google-generativeai` and `gemini-1.5-*` / `gemini-2.0-*` models are prohibited).
3. Replace deprecated `gemini-3.7-flash` (deprecated Oct 8, 2026 per `ai.google.dev`) with **`gemini-3.8-flash`** for structured call intelligence (verified with `google-genai` 3.8.0 without `additionalProperties`), evaluate `gemini-3.5-transcribe` against a representative pilot audio dataset before locking final production thresholds (`DEC-016`), use Gemini Files API (`client.files.upload`) above `CALLSYNC_GEMINI_INLINE_AUDIO_MAX_BYTES` (18 MB), and preserve CallSync's 120-minute recording duration via overlapping batch segmentation (`CALLSYNC_GEMINI_SEGMENT_DURATION_MS`).

## Consequences
- Core call-intelligence, evidence-linking, and human-correction workflows remain isolated from Gemini SDK schemas.
- Model/format/cost limits are explicitly benchmarked on pilot audio rather than assumed.
