"use client";

import * as React from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowLeft,
  CheckCircle2,
  Edit3,
  Play,
  ShieldAlert,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { ClaimBadge, SignalBadge } from "@/components/ui/claim-badge";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import {
  buildCompleteReviewPayload,
  buildCorrectionPayload,
  REVIEW_STATUS_LABELS,
  VALID_CORRECTION_CATEGORIES,
  VALID_REVIEW_STATUSES,
  type CorrectionTargetCategory,
  type ValidReviewStatus,
} from "@/features/intelligence/contracts";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import {
  formatDateTime,
  formatDurationMs,
  formatPercent,
} from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite, canReviewAi } from "@/lib/permissions";
import { cn } from "@/lib/utils";
import type {
  AcceptSuggestedTaskRequest,
  CallIntelligenceBundle,
  CompleteReviewRequest,
  CorrectionRequest,
  CorrectionResponse,
  PlaybackUrlResponse,
  RecordingResponse,
  ReviewRecordResponse,
  TaskResponse,
} from "@/types/api";

export function IntelligenceWorkspace({
  recordingId,
}: {
  recordingId: string;
}) {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canReview = canReviewAi(user.permissions);
  const canAcceptSuggestedTask = canReview && canAccessCrmWrite(user.permissions);

  const [bundle, setBundle] = React.useState<CallIntelligenceBundle | null>(null);
  const [recording, setRecording] = React.useState<RecordingResponse | null>(null);
  const [playbackUrl, setPlaybackUrl] = React.useState<string | null>(null);
  const [activeTimestampMs, setActiveTimestampMs] = React.useState<number | null>(
    null
  );
  const audioRef = React.useRef<HTMLAudioElement | null>(null);

  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  // Correction modal
  const [corrOpen, setCorrOpen] = React.useState(false);
  const [corrCategory, setCorrCategory] =
    React.useState<CorrectionTargetCategory>("extracted_field");
  const [corrKey, setCorrKey] = React.useState("");
  const [corrValue, setCorrValue] = React.useState("");
  const [corrReason, setCorrReason] = React.useState("");
  const [corrEvidence, setCorrEvidence] = React.useState("");
  const [submittingCorr, setSubmittingCorr] = React.useState(false);

  // Suggested task modal
  const [acceptIdx, setAcceptIdx] = React.useState<number | null>(null);
  const [acceptTitle, setAcceptTitle] = React.useState("");
  const [acceptDue, setAcceptDue] = React.useState("");
  const [acceptingTask, setAcceptingTask] = React.useState(false);

  // Review completion
  const [reviewStatus, setReviewStatus] =
    React.useState<ValidReviewStatus>("approved");
  const [reviewNotes, setReviewNotes] = React.useState("");
  const [submittingReview, setSubmittingReview] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);
  const epochRef = React.useRef(orgSwitchEpoch);
  epochRef.current = orgSwitchEpoch;

  const loadData = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [intel, rec] = await Promise.all([
          bffFetch<CallIntelligenceBundle>(
            `recordings/${recordingId}/intelligence`,
            { signal }
          ),
          bffFetch<RecordingResponse>(`recordings/${recordingId}`, { signal }),
        ]);
        if (signal?.aborted) return;
        setBundle(intel);
        setRecording(rec);
      } catch (err) {
        if (signal?.aborted) return;
        setBundle(null);
        setRecording(null);
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load AI call intelligence."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [recordingId]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setBundle(null);
    setRecording(null);
    setPlaybackUrl(null);
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData, orgSwitchEpoch, user.active_organization_id]);

  async function loadAudioUrl() {
    setError(null);
    const requestEpoch = epochRef.current;
    const signal = actionAbortRef.current?.signal;
    try {
      const res = await bffFetch<PlaybackUrlResponse>(
        `recordings/${recordingId}/playback-url`,
        { signal }
      );
      if (signal?.aborted || requestEpoch !== epochRef.current) return;
      setPlaybackUrl(res.url);
    } catch (err) {
      if (signal?.aborted || requestEpoch !== epochRef.current) return;
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to obtain authorized playback URL."
      );
    }
  }

  function jumpToTimestamp(ms?: number | null) {
    if (ms === null || ms === undefined) return;
    setActiveTimestampMs(ms);
    if (audioRef.current) {
      audioRef.current.currentTime = Math.max(0, ms / 1000);
      void audioRef.current.play().catch(() => {});
    }
  }

  async function handleSubmitCorrection(e: React.FormEvent) {
    e.preventDefault();
    setSubmittingCorr(true);
    setError(null);
    setNotice(null);
    try {
      const payload = buildCorrectionPayload({
        targetCategory: corrCategory,
        fieldKey: corrKey,
        correctedValue: corrValue,
        reason: corrReason,
        evidenceReference: corrEvidence,
      });
      await bffFetch<CorrectionResponse, CorrectionRequest>(
        `recordings/${recordingId}/corrections`,
        {
          method: "POST",
          body: payload,
        }
      );
      setCorrOpen(false);
      setCorrKey("");
      setCorrValue("");
      setCorrReason("");
      setCorrEvidence("");
      setNotice("Human correction saved with immutable AI provenance preserved.");
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to save correction."
      );
    } finally {
      setSubmittingCorr(false);
    }
  }

  async function handleAcceptSuggestedTask(e: React.FormEvent) {
    e.preventDefault();
    if (acceptIdx === null) return;
    setAcceptingTask(true);
    setError(null);
    setNotice(null);
    try {
      await bffFetch<TaskResponse, AcceptSuggestedTaskRequest>(
        `recordings/${recordingId}/suggested-tasks/${acceptIdx}/accept`,
        {
          method: "POST",
          body: {
            title_override: acceptTitle.trim() || null,
            due_at: acceptDue ? new Date(acceptDue).toISOString() : null,
          },
        }
      );
      setAcceptIdx(null);
      setAcceptTitle("");
      setAcceptDue("");
      setNotice("Suggested follow-up converted into an authorized CRM task.");
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to accept suggested task."
      );
    } finally {
      setAcceptingTask(false);
    }
  }

  async function handleCompleteReview(e: React.FormEvent) {
    e.preventDefault();
    setSubmittingReview(true);
    setError(null);
    setNotice(null);
    try {
      const payload = buildCompleteReviewPayload({
        reviewStatus,
        reviewerNotes: reviewNotes,
      });
      await bffFetch<ReviewRecordResponse, CompleteReviewRequest>(
        `recordings/${recordingId}/review`,
        {
          method: "POST",
          body: payload,
        }
      );
      setNotice("Human review decision recorded.");
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : err instanceof Error
            ? err.message
            : "Failed to complete review."
      );
    } finally {
      setSubmittingReview(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-10 w-72" />
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
          <Skeleton className="h-96 lg:col-span-7" />
          <Skeleton className="h-96 lg:col-span-5" />
        </div>
      </div>
    );
  }

  if (!bundle) {
    return (
      <EmptyState
        title="AI intelligence unavailable"
        description={error || "Recording analysis is not available yet."}
      />
    );
  }

  const ai = bundle.original_ai_output;
  const transcript = bundle.transcript;

  return (
    <div className="space-y-6">
      {/* Top Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            href={`/calls/recordings/${recordingId}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Recording Detail
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-tight">
              AI Transcript &amp; Evidence Workspace
            </h1>
            <Badge variant="brand">{bundle.lifecycle_state}</Badge>
            <Badge variant="neutral">
              Review: {bundle.review.review_status}
            </Badge>
          </div>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            {recording?.original_filename ?? recordingId}
            {ai ? ` • Provider: ${ai.provider_name} (${ai.model_id})` : ""}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {!playbackUrl ? (
            <Button variant="secondary" size="sm" onClick={() => void loadAudioUrl()}>
              <Play className="h-3.5 w-3.5" />
              Load Audio Player
            </Button>
          ) : null}
          {canReview ? (
            <Button size="sm" onClick={() => setCorrOpen(true)}>
              <Edit3 className="h-3.5 w-3.5" />
              Add Human Correction
            </Button>
          ) : null}
        </div>
      </div>

      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-4 py-3 text-xs text-[var(--status-negative-text)]"
        >
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-[var(--radius-md)] border border-[var(--status-positive-border)] bg-[var(--status-positive-bg)] px-4 py-3 text-xs text-[var(--status-positive-text)]">
          {notice}
        </div>
      ) : null}

      {playbackUrl ? (
        <Card>
          <CardContent className="p-4">
            <audio
              ref={audioRef}
              controls
              src={playbackUrl}
              className="w-full"
            />
          </CardContent>
        </Card>
      ) : null}

      {/* Two-Column Analysis Workspace */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        {/* Left: Transcript Viewer */}
        <Card className="lg:col-span-6">
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <CardTitle className="text-sm">Timestamped Transcript</CardTitle>
                <CardDescription>
                  {transcript
                    ? `Model ${transcript.model_id} (${transcript.prompt_version}) • Language: ${transcript.language_code ?? "auto"}`
                    : "Transcript unavailable"}
                </CardDescription>
              </div>
              {transcript ? (
                <Badge
                  variant={
                    transcript.speaker_attribution_reliable ? "positive" : "warning"
                  }
                >
                  {transcript.speaker_attribution_reliable
                    ? "Speaker attribution reliable"
                    : "Speaker attribution uncertain"}
                </Badge>
              ) : null}
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {transcript && !transcript.speaker_attribution_reliable ? (
              <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-3 text-xs text-[var(--status-warning-text)]">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>
                  Speaker diarization confidence is marked uncertain for this audio;
                  verify who stated each claim before committing CRM updates.
                </span>
              </div>
            ) : null}

            {!transcript ? (
              <p className="text-xs text-[var(--text-muted)]">
                No transcript generated yet for this recording.
              </p>
            ) : transcript.segments && transcript.segments.length > 0 ? (
              <div className="max-h-[640px] space-y-2.5 overflow-y-auto pr-1">
                {transcript.segments.map((seg, idx) => {
                  const isHighlighted =
                    activeTimestampMs !== null &&
                    seg.start_ms !== undefined &&
                    seg.start_ms !== null &&
                    Math.abs(seg.start_ms - activeTimestampMs) < 3000;
                  return (
                    <div
                      key={`${idx}-${seg.start_ms ?? "na"}`}
                      className={cn(
                        "rounded-[var(--radius-md)] border p-3 text-xs transition-colors",
                        isHighlighted
                          ? "border-[var(--brand-primary)] bg-[var(--brand-primary-tint)]"
                          : "border-[var(--border-subtle)] bg-[var(--bg-surface-muted)]/50"
                      )}
                    >
                      <div className="mb-1 flex items-center justify-between gap-2">
                        <span className="font-semibold text-[var(--text-primary)]">
                          {seg.speaker_label || seg.speaker || `Turn ${idx + 1}`}
                        </span>
                        <button
                          type="button"
                          onClick={() => jumpToTimestamp(seg.start_ms)}
                          className="tabular-nums font-mono text-xs text-[var(--claim-stated-text)] hover:underline cursor-pointer"
                        >
                          {formatDurationMs(seg.start_ms)}
                          {seg.end_ms ? ` – ${formatDurationMs(seg.end_ms)}` : ""}
                        </button>
                      </div>
                      <p className="leading-relaxed text-[var(--text-secondary)]">
                        {seg.text}
                      </p>
                    </div>
                  );
                })}
              </div>
            ) : (
              <pre className="max-h-[560px] overflow-y-auto whitespace-pre-wrap rounded-[var(--radius-md)] bg-[var(--bg-surface-muted)] p-4 font-sans text-xs leading-relaxed text-[var(--text-secondary)]">
                {transcript.full_text}
              </pre>
            )}
          </CardContent>
        </Card>

        {/* Right: Immutable AI Output + Evidence Claims + Human Corrections */}
        <div className="space-y-5 lg:col-span-6">
          <Tabs defaultValue="claims">
            <TabsList className="w-full flex-wrap justify-start">
              <TabsTrigger value="claims">Summary &amp; Claims</TabsTrigger>
              <TabsTrigger value="fields">
                CRM Fields &amp; Corrections ({bundle.human_corrections.length})
              </TabsTrigger>
              <TabsTrigger value="actions">Next Steps &amp; Review</TabsTrigger>
            </TabsList>

            <TabsContent value="claims" className="mt-4 space-y-4">
              {!ai ? (
                <Card>
                  <CardContent className="p-5 text-xs text-[var(--text-muted)]">
                    No AI insight output exists for this recording yet.
                  </CardContent>
                </Card>
              ) : (
                <>
                  <Card>
                    <CardHeader>
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <CardTitle className="text-sm">
                          Immutable Original AI Summary
                        </CardTitle>
                        <div className="flex items-center gap-2">
                          <SignalBadge signal={ai.sentiment_signal} />
                          {ai.sentiment_confidence !== null ? (
                            <span className="tabular-nums text-xs text-[var(--text-muted)]">
                              Confidence: {formatPercent(ai.sentiment_confidence)}
                            </span>
                          ) : null}
                        </div>
                      </div>
                      <CardDescription>
                        Context: {ai.industry_context ?? "org-default"} • Prompt{" "}
                        {ai.prompt_version}
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-3 text-xs leading-relaxed text-[var(--text-secondary)]">
                      <p>{ai.summary}</p>
                      {ai.customer_intent ? (
                        <div className="rounded-[var(--radius-md)] bg-[var(--bg-surface-muted)] p-3">
                          <span className="font-semibold text-[var(--text-primary)]">
                            Customer Intent:{" "}
                          </span>
                          {ai.customer_intent}
                        </div>
                      ) : null}

                      {ai.insufficient_evidence_flags.length > 0 ? (
                        <div className="rounded-[var(--radius-md)] border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-3 text-[var(--status-warning-text)]">
                          <p className="font-semibold">
                            Insufficient Evidence Disclosures
                          </p>
                          <ul className="mt-1 list-disc pl-4">
                            {ai.insufficient_evidence_flags.map((flag, i) => (
                              <li key={i}>{flag}</li>
                            ))}
                          </ul>
                        </div>
                      ) : null}

                      {ai.security_flags.length > 0 ? (
                        <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] p-3 text-[var(--status-negative-text)]">
                          <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0" />
                          <div>
                            <p className="font-semibold">Security / Safety Flags</p>
                            <p>{ai.security_flags.join(", ")}</p>
                          </div>
                        </div>
                      ) : null}
                    </CardContent>
                  </Card>

                  <Card>
                    <CardHeader>
                      <CardTitle className="text-sm">
                        Evidence-Linked Claims ({ai.claims.length})
                      </CardTitle>
                      <CardDescription>
                        Distinguishes explicitly stated, extracted, inferred, recommended, and unknown items.
                      </CardDescription>
                    </CardHeader>
                    <CardContent className="space-y-2.5">
                      {ai.claims.length === 0 ? (
                        <p className="text-xs text-[var(--text-muted)]">
                          No structured claims returned.
                        </p>
                      ) : (
                        ai.claims.map((claim) => (
                          <div
                            key={claim.id}
                            className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] p-3 text-xs"
                          >
                            <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                              <ClaimBadge kind={claim.classification} />
                              <div className="flex items-center gap-2">
                                {claim.confidence !== null &&
                                claim.confidence !== undefined ? (
                                  <span className="tabular-nums text-xs text-[var(--text-muted)]">
                                    {formatPercent(claim.confidence)}
                                  </span>
                                ) : null}
                                {claim.transcript_start_ms !== null &&
                                claim.transcript_start_ms !== undefined ? (
                                  <button
                                    type="button"
                                    onClick={() =>
                                      jumpToTimestamp(claim.transcript_start_ms)
                                    }
                                    className="font-mono text-xs text-[var(--claim-stated-text)] hover:underline cursor-pointer"
                                  >
                                    @ {formatDurationMs(claim.transcript_start_ms)}
                                  </button>
                                ) : null}
                              </div>
                            </div>
                            <p className="font-medium text-[var(--text-primary)]">
                              {claim.claim_text}
                            </p>
                            {claim.transcript_excerpt ? (
                              <blockquote className="mt-1.5 border-l-2 border-[var(--brand-primary)] pl-2.5 text-xs italic text-[var(--text-muted)]">
                                &ldquo;{claim.transcript_excerpt}&rdquo;
                              </blockquote>
                            ) : null}
                          </div>
                        ))
                      )}
                    </CardContent>
                  </Card>
                </>
              )}
            </TabsContent>

            <TabsContent value="fields" className="mt-4 space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">
                    Extracted CRM Fields (Unapproved until Human Review)
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {!ai || Object.keys(ai.extracted_fields).length === 0 ? (
                    <p className="text-xs text-[var(--text-muted)]">
                      No structured CRM fields extracted.
                    </p>
                  ) : (
                    <dl className="divide-y divide-[var(--border-subtle)] text-xs">
                      {Object.entries(ai.extracted_fields).map(([key, value]) => (
                        <div
                          key={key}
                          className="flex items-center justify-between gap-4 py-2"
                        >
                          <dt className="font-mono text-[var(--text-muted)]">{key}</dt>
                          <dd className="font-medium text-[var(--text-primary)]">
                            {typeof value === "object"
                              ? JSON.stringify(value)
                              : String(value ?? "—")}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">
                    Industry Evaluation Criteria
                  </CardTitle>
                </CardHeader>
                <CardContent>
                  {!ai || Object.keys(ai.industry_evaluation).length === 0 ? (
                    <p className="text-xs text-[var(--text-muted)]">
                      No industry-specific evaluation entries recorded.
                    </p>
                  ) : (
                    <pre className="overflow-x-auto rounded-[var(--radius-md)] bg-[var(--bg-surface-muted)] p-3 font-mono text-xs text-[var(--text-secondary)]">
                      {JSON.stringify(ai.industry_evaluation, null, 2)}
                    </pre>
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Human Correction Audit Log</CardTitle>
                  <CardDescription>
                    Original AI output remains untouched; reviewer overrides are layered separately.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {bundle.human_corrections.length === 0 ? (
                    <p className="text-xs text-[var(--text-muted)]">
                      No human corrections logged yet.
                    </p>
                  ) : (
                    bundle.human_corrections.map((c) => (
                      <div
                        key={c.id}
                        className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface-muted)]/60 p-3 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <Badge variant="brand">
                            {c.target_category}: {c.field_key}
                          </Badge>
                          <span className="tabular-nums text-xs text-[var(--text-muted)]">
                            {formatDateTime(c.created_at)}
                          </span>
                        </div>
                        <p className="mt-1.5 text-[var(--text-primary)]">
                          Corrected value:{" "}
                          <strong className="font-mono">
                            {JSON.stringify(c.corrected_value)}
                          </strong>
                        </p>
                        <p className="mt-0.5 text-[var(--text-secondary)]">
                          Reason: {c.reason}
                        </p>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            </TabsContent>

            <TabsContent value="actions" className="mt-4 space-y-4">
              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">
                    AI-Suggested Next Steps (Human Approval Required)
                  </CardTitle>
                  <CardDescription>
                    Accepting creates a real CRM task via POST /recordings/{recordingId}/suggested-tasks/&#123;idx&#125;/accept.
                  </CardDescription>
                </CardHeader>
                <CardContent className="space-y-2.5">
                  {!ai || ai.recommended_next_steps.length === 0 ? (
                    <p className="text-xs text-[var(--text-muted)]">
                      No follow-up steps suggested.
                    </p>
                  ) : (
                    ai.recommended_next_steps.map((step, idx) => {
                      const label =
                        typeof step === "string"
                          ? step
                          : step.title || step.description || JSON.stringify(step);
                      return (
                        <div
                          key={idx}
                          className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--border-subtle)] p-3 text-xs"
                        >
                          <div className="min-w-0 flex-1">
                            <ClaimBadge kind="recommendation" className="mb-1" />
                            <p className="font-medium text-[var(--text-primary)]">
                              {label}
                            </p>
                          </div>
                          {canAcceptSuggestedTask ? (
                            <Button
                              variant="soft"
                              size="sm"
                              onClick={() => {
                                setAcceptIdx(idx);
                                setAcceptTitle(label);
                              }}
                            >
                              <CheckCircle2 className="h-3.5 w-3.5" />
                              Accept as Task
                            </Button>
                          ) : null}
                        </div>
                      );
                    })
                  )}
                </CardContent>
              </Card>

              <Card>
                <CardHeader>
                  <CardTitle className="text-sm">Reviewer Sign-Off</CardTitle>
                  <CardDescription>
                    Current state: <strong>{bundle.review.review_status}</strong>
                    {bundle.review.reviewed_at
                      ? ` • ${formatDateTime(bundle.review.reviewed_at)}`
                      : ""}
                  </CardDescription>
                </CardHeader>
                <CardContent>
                  {!canReview ? (
                    <p className="text-xs text-[var(--text-muted)]">
                      Requires <code className="font-mono">ai:review</code> permission to approve or modify review status.
                    </p>
                  ) : (
                    <form onSubmit={handleCompleteReview} className="space-y-3">
                      <div>
                        <Label htmlFor="rev-status">Review Outcome</Label>
                        <NativeSelect
                          id="rev-status"
                          value={reviewStatus}
                          onChange={(e) =>
                            setReviewStatus(e.target.value as ValidReviewStatus)
                          }
                          className="mt-1"
                        >
                          {VALID_REVIEW_STATUSES.map((statusOption) => (
                            <option key={statusOption} value={statusOption}>
                              {REVIEW_STATUS_LABELS[statusOption]}
                            </option>
                          ))}
                        </NativeSelect>
                      </div>
                      <div>
                        <Label htmlFor="rev-notes">Reviewer Notes</Label>
                        <Textarea
                          id="rev-notes"
                          value={reviewNotes}
                          onChange={(e) => setReviewNotes(e.target.value)}
                          placeholder="Verified transcript accuracy and follow-up commitment…"
                          className="mt-1"
                        />
                      </div>
                      <Button type="submit" disabled={submittingReview}>
                        {submittingReview ? "Recording…" : "Submit Human Review"}
                      </Button>
                    </form>
                  )}
                </CardContent>
              </Card>
            </TabsContent>
          </Tabs>
        </div>
      </div>

      {/* Add Human Correction Modal */}
      <Dialog open={corrOpen} onOpenChange={setCorrOpen}>
        <DialogContent
          title="Add Human Correction"
          description="Appends an audited correction without overwriting original_ai_output."
        >
          <form onSubmit={handleSubmitCorrection} className="space-y-3">
            <div>
              <Label htmlFor="corr-cat">Target Category</Label>
              <NativeSelect
                id="corr-cat"
                value={corrCategory}
                onChange={(e) =>
                  setCorrCategory(e.target.value as CorrectionTargetCategory)
                }
                className="mt-1"
              >
                {VALID_CORRECTION_CATEGORIES.map((category) => (
                  <option key={category} value={category}>
                    {category}
                  </option>
                ))}
              </NativeSelect>
            </div>
            <div>
              <Label htmlFor="corr-key">
                Field Key {corrCategory === "extracted_field" ? "*" : "(optional)"}
              </Label>
              <Input
                id="corr-key"
                required={corrCategory === "extracted_field"}
                value={corrKey}
                onChange={(e) => setCorrKey(e.target.value)}
                placeholder="budget_inr"
                className="mt-1 font-mono text-xs"
              />
            </div>
            <div>
              <Label htmlFor="corr-val">Corrected Value *</Label>
              <Input
                id="corr-val"
                required
                value={corrValue}
                onChange={(e) => setCorrValue(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="corr-reason">Reason *</Label>
              <Textarea
                id="corr-reason"
                required
                value={corrReason}
                onChange={(e) => setCorrReason(e.target.value)}
                placeholder="Speaker clarified annual vs monthly figure at 02:14"
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="corr-ev">Transcript Evidence Reference (optional)</Label>
              <Input
                id="corr-ev"
                value={corrEvidence}
                onChange={(e) => setCorrEvidence(e.target.value)}
                placeholder="02:14"
                className="mt-1"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCorrOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={submittingCorr}>
                {submittingCorr ? "Saving…" : "Submit correction"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Accept Suggested Task Modal */}
      <Dialog
        open={acceptIdx !== null}
        onOpenChange={(open) => {
          if (!open) setAcceptIdx(null);
        }}
      >
        <DialogContent
          title="Accept AI-Suggested Follow-up Task"
          description="Confirm task title and due date before adding to CRM Tasks."
        >
          <form onSubmit={handleAcceptSuggestedTask} className="space-y-3">
            <div>
              <Label htmlFor="ast-title">Task Title</Label>
              <Input
                id="ast-title"
                required
                value={acceptTitle}
                onChange={(e) => setAcceptTitle(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="ast-due">Due Date &amp; Time</Label>
              <Input
                id="ast-due"
                type="datetime-local"
                value={acceptDue}
                onChange={(e) => setAcceptDue(e.target.value)}
                className="mt-1"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setAcceptIdx(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={acceptingTask}>
                {acceptingTask ? "Creating…" : "Create CRM Task"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
