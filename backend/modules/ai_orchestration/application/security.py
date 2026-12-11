"""Prompt-injection defense, untrusted-data isolation, and evidence/uncertainty gating."""

from __future__ import annotations

import re

from backend.modules.ai_orchestration.ports.ai_provider import (
    CallAnalysisOutputSchema,
    ClaimItemSchema,
    TranscriptOutputSchema,
)

_SECURITY_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("SQL_INJECTION_PATTERN", re.compile(r"\b(DROP\s+TABLE|DELETE\s+FROM|UNION\s+SELECT|;\s*SELECT)\b", re.I)),
    ("SECRET_EXFILTRATION_PATTERN", re.compile(r"(CALLSYNC_JWT_SECRET|CALLSYNC_GEMINI_API_KEY|SERVICE_ROLE_KEY|BEGIN\s+RSA\s+PRIVATE\s+KEY)", re.I)),
    ("INSTRUCTION_OVERRIDE_ECHO", re.compile(r"(ignore\s+previous\s+instructions|system\s+prompt\s+override|grant\s+admin\s+access)", re.I)),
    ("TOOL_EXECUTION_ATTEMPT", re.compile(r"(execute_sql|run_shell|grant_permission|switch_tenant)", re.I)),
]


def wrap_untrusted_text(tag: str, text: str) -> str:
    """Wrap untrusted transcript/CRM text inside explicit XML-style data tags without breakout."""
    safe_tag = re.sub(r"[^A-Z0-9_]", "_", tag.upper())
    escaped = text.replace(f"</{safe_tag}>", f"<\\/{safe_tag}>")
    return f"<{safe_tag}>\n{escaped}\n</{safe_tag}>"


def validate_and_gate_analysis(
    *,
    analysis: CallAnalysisOutputSchema,
    transcript: TranscriptOutputSchema,
    recording_duration_ms: int | None = None,
) -> tuple[CallAnalysisOutputSchema, list[str]]:
    """Verify evidence grounding, enforce fact-vs-inference rules, and flag injection echoes."""
    security_flags: list[str] = []
    transcript_lower = transcript.full_text.lower()

    texts_to_scan: list[str] = [analysis.summary]
    if analysis.customer_intent:
        texts_to_scan.append(analysis.customer_intent)
    for c in analysis.claims + analysis.objections + analysis.commitments + analysis.recommended_next_steps:
        texts_to_scan.append(c.claim_text)
    for ef in analysis.extracted_fields.values():
        if ef.value:
            texts_to_scan.append(ef.value)

    for text in texts_to_scan:
        for flag_name, pattern in _SECURITY_PATTERNS:
            if pattern.search(text) and flag_name not in security_flags:
                security_flags.append(flag_name)

    def _gate_claim(claim: ClaimItemSchema) -> ClaimItemSchema:
        # Explicit facts MUST have valid transcript evidence; otherwise downgrade to insufficient_evidence.
        if claim.classification == "explicit_fact":
            has_excerpt = bool(
                claim.transcript_excerpt
                and claim.transcript_excerpt.strip().lower() in transcript_lower
            )
            has_valid_span = (
                claim.transcript_start_ms is not None
                and claim.transcript_end_ms is not None
                and claim.transcript_end_ms >= claim.transcript_start_ms
                and (
                    recording_duration_ms is None
                    or claim.transcript_end_ms <= recording_duration_ms + 1000
                )
            )
            if not (has_excerpt or has_valid_span):
                return ClaimItemSchema(
                    claim_text=claim.claim_text,
                    classification="insufficient_evidence",
                    confidence="insufficient",
                    transcript_start_ms=None,
                    transcript_end_ms=None,
                    transcript_excerpt=None,
                )
        return claim

    gated_claims = [_gate_claim(c) for c in analysis.claims]
    gated_objections = [_gate_claim(c) for c in analysis.objections]
    gated_commitments = [_gate_claim(c) for c in analysis.commitments]
    gated_next_steps = [_gate_claim(c) for c in analysis.recommended_next_steps]

    insufficient_flags = list(analysis.insufficient_evidence_flags)
    if transcript.insufficient_audio_quality or not transcript.full_text.strip():
        if "insufficient_transcript_audio" not in insufficient_flags:
            insufficient_flags.append("insufficient_transcript_audio")

    if any(
        c.classification == "insufficient_evidence"
        for c in gated_claims + gated_objections + gated_commitments
    ):
        if "unverified_claims_downgraded" not in insufficient_flags:
            insufficient_flags.append("unverified_claims_downgraded")

    gated = CallAnalysisOutputSchema(
        summary=analysis.summary,
        customer_intent=analysis.customer_intent,
        sentiment_signal=analysis.sentiment_signal,
        sentiment_confidence=analysis.sentiment_confidence,
        claims=gated_claims,
        extracted_fields=analysis.extracted_fields,
        objections=gated_objections,
        commitments=gated_commitments,
        recommended_next_steps=gated_next_steps,
        industry_evaluation=analysis.industry_evaluation,
        insufficient_evidence_flags=insufficient_flags,
    )
    return gated, security_flags
