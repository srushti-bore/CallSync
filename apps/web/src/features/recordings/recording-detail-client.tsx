"use client";

import * as React from "react";
import Link from "next/link";
import {
  ArrowLeft,
  Check,
  Link2,
  Play,
  Shield,
  Sparkles,
  Trash2,
  X,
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
import { Skeleton } from "@/components/ui/empty-state";
import { Input, Label } from "@/components/ui/input";
import {
  buildCrmLinkPayload,
  canReviewMatchCandidate,
} from "@/features/recordings/crm-link";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatBytes, formatDateTime, formatDurationMs } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite, hasPermission } from "@/lib/permissions";
import type {
  MatchCandidateResponse,
  PlaybackUrlResponse,
  RecordingResponse,
} from "@/types/api";

export function RecordingDetailClient({
  recordingId,
}: {
  recordingId: string;
}) {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWriteCrm = canAccessCrmWrite(user.permissions);
  const canDeleteRec = hasPermission(user.permissions, "recordings:delete");
  const canManageHold = hasPermission(user.permissions, [
    "org:update",
    "recordings:delete",
  ]);

  const [recording, setRecording] = React.useState<RecordingResponse | null>(null);
  const [candidates, setCandidates] = React.useState<MatchCandidateResponse[]>(
    []
  );
  const [playbackUrl, setPlaybackUrl] = React.useState<string | null>(null);

  // D-04: Full-replacement state for all 4 CRM link UUIDs
  const [accountId, setAccountId] = React.useState("");
  const [contactId, setContactId] = React.useState("");
  const [leadId, setLeadId] = React.useState("");
  const [opportunityId, setOpportunityId] = React.useState("");
  const [linkReason, setLinkReason] = React.useState("Manual CRM re-link");
  const [deleteReason, setDeleteReason] = React.useState("");

  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [rec, matchList] = await Promise.all([
        bffFetch<RecordingResponse>(`recordings/${recordingId}`),
        bffFetch<MatchCandidateResponse[]>(
          `recordings/${recordingId}/match-candidates`
        ),
      ]);
      setRecording(rec);
      setCandidates(matchList ?? []);
      setAccountId(rec.account_id ?? "");
      setContactId(rec.contact_id ?? "");
      setLeadId(rec.lead_id ?? "");
      setOpportunityId(rec.opportunity_id ?? "");
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to load recording."
      );
    } finally {
      setLoading(false);
    }
  }, [recordingId]);

  React.useEffect(() => {
    void load();
  }, [load, orgSwitchEpoch]);

  async function fetchPlaybackUrl() {
    setError(null);
    try {
      const res = await bffFetch<PlaybackUrlResponse>(
        `recordings/${recordingId}/playback-url`
      );
      setPlaybackUrl(res.url);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Playback URL unavailable."
      );
    }
  }

  async function handleToggleLegalHold() {
    if (!recording) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await bffFetch<RecordingResponse>(
        `recordings/${recordingId}/legal-hold`,
        { method: "PUT", body: { legal_hold: !recording.legal_hold } }
      );
      setRecording(updated);
      setNotice(
        updated.legal_hold ? "Legal hold enabled." : "Legal hold released."
      );
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to update legal hold."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveCrmLink(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const payload = buildCrmLinkPayload({
        accountId,
        contactId,
        leadId,
        opportunityId,
        reason: linkReason,
      });
      const updated = await bffFetch<RecordingResponse>(
        `recordings/${recordingId}/crm-link`,
        { method: "PATCH", body: payload }
      );
      setRecording(updated);
      setNotice("Recording CRM links replaced cleanly (all 4 fields synced).");
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to update CRM links."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleReviewCandidate(
    candidateId: string,
    decision: "selected" | "rejected"
  ) {
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await bffFetch(
        `recordings/${recordingId}/match-candidates/${candidateId}/review`,
        {
          method: "POST",
          body: { decision },
        }
      );
      setNotice(`Match candidate marked ${decision}.`);
      await load();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to review match candidate."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleRequestDelete(e: React.FormEvent) {
    e.preventDefault();
    if (!deleteReason.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await bffFetch(`recordings/${recordingId}/delete`, {
        method: "POST",
        body: { reason: deleteReason.trim() },
      });
      setDeleteReason("");
      setNotice("Deletion request processed.");
      await load();
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Deletion request blocked."
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <Skeleton className="h-72 w-full" />;
  if (!recording) {
    return (
      <p className="text-sm text-[var(--status-negative-text)]">
        {error || "Recording not found."}
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            href="/calls/recordings"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Recordings
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2">
            <h1 className="text-2xl font-semibold tracking-tight">
              {recording.original_filename}
            </h1>
            <Badge variant="brand">{recording.lifecycle_state}</Badge>
            <Badge variant={recording.legal_hold ? "warning" : "neutral"}>
              {recording.legal_hold ? "Legal Hold Active" : "Standard Retention"}
            </Badge>
          </div>
          <p className="mt-1 tabular-nums text-xs text-[var(--text-muted)]">
            {formatDurationMs(recording.duration_ms)} •{" "}
            {formatBytes(recording.file_size_bytes)} • Uploaded{" "}
            {formatDateTime(recording.created_at)}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => void fetchPlaybackUrl()}>
            <Play className="h-3.5 w-3.5" />
            Play Audio
          </Button>
          {canManageHold ? (
            <Button
              variant="secondary"
              size="sm"
              disabled={saving}
              onClick={() => void handleToggleLegalHold()}
            >
              <Shield className="h-3.5 w-3.5" />
              {recording.legal_hold ? "Release Legal Hold" : "Place Legal Hold"}
            </Button>
          ) : null}
          <Button asChild size="sm">
            <Link href={`/calls/recordings/${recording.id}/intelligence`}>
              <Sparkles className="h-3.5 w-3.5" />
              Open AI Intelligence
            </Link>
          </Button>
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
            <audio controls src={playbackUrl} className="w-full" />
          </CardContent>
        </Card>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Manual CRM Link Card (D-04 4-field full replacement) */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Link2 className="h-4 w-4 text-[var(--brand-primary)]" />
              Manual CRM Link Replacement
            </CardTitle>
            <CardDescription>
              Sends all four CRM link fields on every update so unlinking clears omitted fields safely (D-04).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveCrmLink} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <Label htmlFor="link-acc">Account UUID</Label>
                  <Input
                    id="link-acc"
                    disabled={!canWriteCrm}
                    value={accountId}
                    onChange={(e) => setAccountId(e.target.value)}
                    placeholder="Empty clears link"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <div>
                  <Label htmlFor="link-con">Contact UUID</Label>
                  <Input
                    id="link-con"
                    disabled={!canWriteCrm}
                    value={contactId}
                    onChange={(e) => setContactId(e.target.value)}
                    placeholder="Empty clears link"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <div>
                  <Label htmlFor="link-lead">Lead UUID</Label>
                  <Input
                    id="link-lead"
                    disabled={!canWriteCrm}
                    value={leadId}
                    onChange={(e) => setLeadId(e.target.value)}
                    placeholder="Empty clears link"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <div>
                  <Label htmlFor="link-opp">Opportunity UUID</Label>
                  <Input
                    id="link-opp"
                    disabled={!canWriteCrm}
                    value={opportunityId}
                    onChange={(e) => setOpportunityId(e.target.value)}
                    placeholder="Empty clears link"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
              </div>
              <div>
                <Label htmlFor="link-reason">Audit Reason</Label>
                <Input
                  id="link-reason"
                  disabled={!canWriteCrm}
                  value={linkReason}
                  onChange={(e) => setLinkReason(e.target.value)}
                  className="mt-1"
                />
              </div>
              {canWriteCrm ? (
                <Button type="submit" size="sm" disabled={saving}>
                  Save CRM Links
                </Button>
              ) : null}
            </form>
          </CardContent>
        </Card>

        {/* Match Candidates Review Card (D-02 Pending Guard) */}
        <Card>
          <CardHeader>
            <CardTitle className="text-sm">
              Recording Match Candidates ({candidates.length})
            </CardTitle>
            <CardDescription>
              Uncertain matches stay unlinked until explicitly accepted or rejected. Only pending candidates can be reviewed (D-02).
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {candidates.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No automated match candidates generated for this recording.
              </p>
            ) : (
              candidates.map((cand) => {
                const reviewable =
                  canWriteCrm && canReviewMatchCandidate(cand.status);
                return (
                  <div
                    key={cand.id}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--border-subtle)] p-3 text-xs"
                  >
                    <div>
                      <div className="flex items-center gap-2">
                        <Badge variant="brand">{cand.entity_type}</Badge>
                        <span className="font-mono text-[11px]">
                          {cand.entity_id}
                        </span>
                        <Badge
                          variant={
                            cand.status === "selected"
                              ? "positive"
                              : cand.status === "rejected"
                                ? "negative"
                                : "warning"
                          }
                        >
                          {cand.status}
                        </Badge>
                      </div>
                      <p className="mt-1 text-[var(--text-secondary)]">
                        Reason: {cand.match_reason}
                        {cand.confidence_score !== null
                          ? ` • Score: ${cand.confidence_score}`
                          : ""}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <Button
                        size="sm"
                        variant="soft"
                        disabled={!reviewable || saving}
                        onClick={() =>
                          void handleReviewCandidate(cand.id, "selected")
                        }
                      >
                        <Check className="h-3.5 w-3.5" />
                        Select
                      </Button>
                      <Button
                        size="sm"
                        variant="danger"
                        disabled={!reviewable || saving}
                        onClick={() =>
                          void handleReviewCandidate(cand.id, "rejected")
                        }
                      >
                        <X className="h-3.5 w-3.5" />
                        Reject
                      </Button>
                    </div>
                  </div>
                );
              })
            )}
          </CardContent>
        </Card>
      </div>

      {/* Retention & Deletion Governance */}
      {canDeleteRec ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Trash2 className="h-4 w-4 text-[var(--status-negative-text)]" />
              Recording Deletion Request
            </CardTitle>
            <CardDescription>
              Retention status: <strong>{recording.retention_status}</strong>
              {recording.legal_hold
                ? " • Blocked while Legal Hold is active."
                : ""}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form
              onSubmit={handleRequestDelete}
              className="flex flex-wrap items-end gap-3"
            >
              <div className="min-w-[240px] flex-1">
                <Label htmlFor="del-reason">Deletion Reason *</Label>
                <Input
                  id="del-reason"
                  required
                  disabled={recording.legal_hold}
                  value={deleteReason}
                  onChange={(e) => setDeleteReason(e.target.value)}
                  placeholder="Customer erasure request / duplicate import"
                  className="mt-1"
                />
              </div>
              <Button
                type="submit"
                variant="danger"
                disabled={recording.legal_hold || saving}
              >
                Request Recording Deletion
              </Button>
            </form>
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
