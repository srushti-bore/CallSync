"""Google Gemini adapter implementing AIProviderPort via official google-genai SDK."""

from __future__ import annotations

import io
import os
from typing import Any

import httpx
from google import genai
from google.genai import types
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from backend.modules.ai_orchestration.ports.ai_provider import (
    AIProviderPort,
    CallAnalysisOutcome,
    CallAnalysisOutputSchema,
    CallAnalysisRequest,
    ClaimItemSchema,
    ExtractedFieldSchema,
    ProviderUsageMetrics,
    TranscriptionOutcome,
    TranscriptionRequest,
    TranscriptOutputSchema,
)
from backend.platform.errors import DependencyError, RateLimitError, ValidationAppError
from backend.platform.observability import get_logger

logger = get_logger(__name__)


class _GeminiExtractedFieldEntry(BaseModel):
    """Developer-API-compatible key/value representation (avoids additionalProperties)."""

    model_config = ConfigDict(extra="forbid")

    field_key: str = Field(min_length=1, max_length=120)
    field: ExtractedFieldSchema


class _GeminiIndustryEvaluationEntry(BaseModel):
    """Developer-API-compatible key/value entry for industry criteria."""

    model_config = ConfigDict(extra="forbid")

    criterion: str = Field(min_length=1, max_length=200)
    assessment: str = Field(min_length=1, max_length=1000)


class _GeminiCallAnalysisWireSchema(BaseModel):
    """Strict structured-output schema accepted by Gemini Developer API without additionalProperties."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=3000)
    customer_intent: str | None = Field(default=None, max_length=240)
    sentiment_signal: str = "insufficient_evidence"
    sentiment_confidence: str = "insufficient"
    claims: list[ClaimItemSchema] = Field(default_factory=list)
    extracted_fields: list[_GeminiExtractedFieldEntry] = Field(default_factory=list)
    objections: list[ClaimItemSchema] = Field(default_factory=list)
    commitments: list[ClaimItemSchema] = Field(default_factory=list)
    recommended_next_steps: list[ClaimItemSchema] = Field(default_factory=list)
    industry_evaluation: list[_GeminiIndustryEvaluationEntry] = Field(default_factory=list)
    insufficient_evidence_flags: list[str] = Field(default_factory=list)

    def to_canonical(self) -> CallAnalysisOutputSchema:
        """Convert list-encoded maps back into canonical CallAnalysisOutputSchema."""
        return CallAnalysisOutputSchema(
            summary=self.summary,
            customer_intent=self.customer_intent,
            sentiment_signal=self.sentiment_signal,  # type: ignore[arg-type]
            sentiment_confidence=self.sentiment_confidence,  # type: ignore[arg-type]
            claims=self.claims,
            extracted_fields={e.field_key: e.field for e in self.extracted_fields},
            objections=self.objections,
            commitments=self.commitments,
            recommended_next_steps=self.recommended_next_steps,
            industry_evaluation={e.criterion: e.assessment for e in self.industry_evaluation},
            insufficient_evidence_flags=self.insufficient_evidence_flags,
        )


def _extract_usage(response: Any) -> ProviderUsageMetrics:
    """Read token counts only when genuinely returned by the provider."""
    usage_meta = getattr(response, "usage_metadata", None)
    if usage_meta is None:
        return ProviderUsageMetrics()
    prompt_tokens = getattr(usage_meta, "prompt_token_count", None)
    candidate_tokens = getattr(usage_meta, "candidates_token_count", None)
    return ProviderUsageMetrics(
        input_tokens=int(prompt_tokens) if isinstance(prompt_tokens, int) else None,
        output_tokens=int(candidate_tokens) if isinstance(candidate_tokens, int) else None,
    )


def _map_provider_exception(exc: Exception) -> DependencyError | RateLimitError:
    msg = str(exc).lower()
    if (
        isinstance(exc, (TimeoutError, httpx.TimeoutException))
        or "timeout" in msg
        or "timed out" in msg
        or "deadline" in msg
    ):
        return DependencyError("AI provider request timed out.", code="AI_PROVIDER_TIMEOUT")
    if "429" in msg or "rate" in msg or "quota" in msg or "resource_exhausted" in msg:
        return RateLimitError("AI provider rate limit exceeded.")
    return DependencyError(f"AI provider call failed: {type(exc).__name__}.")


class GeminiAIAdapter(AIProviderPort):
    """Official google-genai SDK implementation of AIProviderPort."""

    def __init__(
        self,
        *,
        api_key: str | None,
        timeout_seconds: float = 60.0,
        inline_audio_max_bytes: int = 18_000_000,
        client: Any | None = None,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("gemini timeout_seconds must be positive.")
        if inline_audio_max_bytes <= 0:
            raise ValueError("inline_audio_max_bytes must be positive.")
        self._api_key = api_key
        self._timeout_seconds = timeout_seconds
        self._inline_audio_max_bytes = inline_audio_max_bytes
        self._injected_client = client

    def _get_client(self) -> Any:
        if self._injected_client is not None:
            return self._injected_client
        if not self._api_key:
            raise DependencyError("Google Gemini API key is not configured.")
        return genai.Client(
            api_key=self._api_key,
            http_options=types.HttpOptions(timeout=max(1, int(self._timeout_seconds * 1000))),
        )

    @staticmethod
    def _resolve_audio_size(request: TranscriptionRequest) -> int:
        if request.audio_file_path:
            return os.path.getsize(request.audio_file_path)
        if request.audio_bytes is not None:
            return len(request.audio_bytes)
        raise ValidationAppError("TranscriptionRequest requires audio_bytes or audio_file_path.")

    def transcribe_audio(self, request: TranscriptionRequest) -> TranscriptionOutcome:
        client = self._get_client()
        audio_size = self._resolve_audio_size(request)

        config_kwargs: dict[str, Any] = {
            "system_instruction": request.system_instruction,
            "response_mime_type": "application/json",
            "response_schema": TranscriptOutputSchema,
            "temperature": 0.0,
        }
        if "transcribe" in request.model_id:
            config_kwargs["audio_transcription_config"] = types.AudioTranscriptionConfig(
                diarization=True
            )
        config = types.GenerateContentConfig(**config_kwargs)

        uploaded_file: Any | None = None
        try:
            if audio_size <= self._inline_audio_max_bytes:
                if request.audio_bytes is not None:
                    raw = request.audio_bytes
                else:
                    with open(request.audio_file_path, "rb") as fp:  # type: ignore[arg-type]
                        raw = fp.read()
                media_part = types.Part.from_bytes(data=raw, mime_type=request.mime_type)
            else:
                # Exceeds Gemini inline limit -> upload via Gemini Files API cleanly
                source: Any = (
                    request.audio_file_path
                    if request.audio_file_path
                    else io.BytesIO(request.audio_bytes or b"")
                )
                uploaded_file = client.files.upload(
                    file=source,
                    config=types.UploadFileConfig(mime_type=request.mime_type),
                )
                media_part = uploaded_file

            try:
                response = client.models.generate_content(
                    model=request.model_id,
                    contents=[request.prompt_text, media_part],
                    config=config,
                )
            except Exception as exc:
                raise _map_provider_exception(exc) from exc
        finally:
            if uploaded_file is not None and getattr(uploaded_file, "name", None):
                try:
                    client.files.delete(name=uploaded_file.name)
                except Exception:
                    logger.warning("Failed to clean up temporary Gemini Files API artifact.")

        raw_text = getattr(response, "text", None) or ""
        try:
            parsed = TranscriptOutputSchema.model_validate_json(raw_text)
        except ValidationError as exc:
            raise ValidationAppError("AI transcription output failed schema validation.") from exc

        return TranscriptionOutcome(
            provider_name="google_gemini",
            model_id=request.model_id,
            output=parsed,
            usage=_extract_usage(response),
        )

    def analyze_call(self, request: CallAnalysisRequest) -> CallAnalysisOutcome:
        client = self._get_client()
        config = types.GenerateContentConfig(
            system_instruction=request.system_instruction,
            response_mime_type="application/json",
            response_schema=_GeminiCallAnalysisWireSchema,
            temperature=0.1,
        )
        try:
            response = client.models.generate_content(
                model=request.model_id,
                contents=request.prompt_text,
                config=config,
            )
        except Exception as exc:
            raise _map_provider_exception(exc) from exc

        raw_text = getattr(response, "text", None) or ""
        try:
            wire_parsed = _GeminiCallAnalysisWireSchema.model_validate_json(raw_text)
            parsed = wire_parsed.to_canonical()
        except ValidationError:
            try:
                parsed = CallAnalysisOutputSchema.model_validate_json(raw_text)
            except ValidationError as exc:
                raise ValidationAppError("AI analysis output failed schema validation.") from exc

        return CallAnalysisOutcome(
            provider_name="google_gemini",
            model_id=request.model_id,
            output=parsed,
            usage=_extract_usage(response),
        )
