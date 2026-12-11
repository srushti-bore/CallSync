"""Provider-independent AIProviderPort interface and strict Pydantic output schemas."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field


class TranscriptSegmentSchema(BaseModel):
    """Strict schema for a single timestamped transcript segment."""

    model_config = ConfigDict(extra="forbid")

    start_ms: int = Field(ge=0)
    end_ms: int = Field(ge=0)
    speaker_label: str = Field(default="unknown", max_length=80)
    text: str = Field(min_length=1)
    confidence: Literal["high", "medium", "low", "insufficient"] = "medium"


class TranscriptOutputSchema(BaseModel):
    """Strict schema expected from speech-to-text providers."""

    model_config = ConfigDict(extra="forbid")

    language_code: str | None = Field(default=None, max_length=24)
    speaker_attribution_reliable: bool = False
    insufficient_audio_quality: bool = False
    full_text: str = Field(default="")
    segments: list[TranscriptSegmentSchema] = Field(default_factory=list)


class ClaimItemSchema(BaseModel):
    """Strict schema for an individual evidence-linked AI claim."""

    model_config = ConfigDict(extra="forbid")

    claim_text: str = Field(min_length=1, max_length=1000)
    classification: Literal[
        "explicit_fact", "inference", "recommendation", "insufficient_evidence"
    ]
    confidence: Literal["high", "medium", "low", "insufficient"]
    transcript_start_ms: int | None = Field(default=None, ge=0)
    transcript_end_ms: int | None = Field(default=None, ge=0)
    transcript_excerpt: str | None = Field(default=None, max_length=600)


class ExtractedFieldSchema(BaseModel):
    """Strict schema for an extracted structured field with explicit evidence status."""

    model_config = ConfigDict(extra="forbid")

    value: str | None = Field(default=None, max_length=500)
    status: Literal["extracted", "inferred", "insufficient_evidence"]
    confidence: Literal["high", "medium", "low", "insufficient"]
    evidence_excerpt: str | None = Field(default=None, max_length=400)


class CallAnalysisOutputSchema(BaseModel):
    """Strict Pydantic schema rejecting unexpected/unauthorized fields from AI output."""

    model_config = ConfigDict(extra="forbid")

    summary: str = Field(min_length=1, max_length=3000)
    customer_intent: str | None = Field(default=None, max_length=240)
    sentiment_signal: Literal[
        "positive", "neutral", "concerned", "negative", "mixed", "insufficient_evidence"
    ] = "insufficient_evidence"
    sentiment_confidence: Literal["high", "medium", "low", "insufficient"] = "insufficient"
    claims: list[ClaimItemSchema] = Field(default_factory=list)
    extracted_fields: dict[str, ExtractedFieldSchema] = Field(default_factory=dict)
    objections: list[ClaimItemSchema] = Field(default_factory=list)
    commitments: list[ClaimItemSchema] = Field(default_factory=list)
    recommended_next_steps: list[ClaimItemSchema] = Field(default_factory=list)
    industry_evaluation: dict[str, str] = Field(default_factory=dict)
    insufficient_evidence_flags: list[str] = Field(default_factory=list)


@dataclass(frozen=True)
class ProviderUsageMetrics:
    """Actual token usage reported by provider (None if unavailable — never fabricated)."""

    input_tokens: int | None = None
    output_tokens: int | None = None


@dataclass(frozen=True)
class TranscriptionRequest:
    mime_type: str
    model_id: str
    system_instruction: str
    prompt_text: str
    audio_bytes: bytes | None = None
    audio_file_path: str | None = None
    duration_ms: int | None = None


@dataclass(frozen=True)
class TranscriptionOutcome:
    provider_name: str
    model_id: str
    output: TranscriptOutputSchema
    usage: ProviderUsageMetrics = field(default_factory=ProviderUsageMetrics)


@dataclass(frozen=True)
class CallAnalysisRequest:
    model_id: str
    system_instruction: str
    prompt_text: str


@dataclass(frozen=True)
class CallAnalysisOutcome:
    provider_name: str
    model_id: str
    output: CallAnalysisOutputSchema
    usage: ProviderUsageMetrics = field(default_factory=ProviderUsageMetrics)


class AIProviderPort(Protocol):
    """Approved provider-independent backend adapter port (implemented by GeminiAIAdapter)."""

    def transcribe_audio(self, request: TranscriptionRequest) -> TranscriptionOutcome:
        """Transcribe audio bytes into strict TranscriptOutputSchema."""
        ...

    def analyze_call(self, request: CallAnalysisRequest) -> CallAnalysisOutcome:
        """Analyze transcript and industry context into strict CallAnalysisOutputSchema."""
        ...
