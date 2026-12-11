"use client";

import * as React from "react";
import Link from "next/link";
import { ChevronRight, Shield, Upload } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label } from "@/components/ui/input";
import {
  DataTable,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";
import {
  buildInitiateUploadPayload,
  buildUploadFileSignature,
  classifyUploadConflict,
  clearUploadAttempt,
  computeBlobSha256Hex,
  computeBytesSha256Hex,
  DEFAULT_CHUNK_SIZE_BYTES,
  getOrCreateUploadAttempt,
  MAX_RECORDING_SIZE_BYTES,
  parseValidatedDurationMs,
  readBlobSliceAsArrayBuffer,
  resolveAudioMimeType,
  saveUploadAttempt,
} from "@/features/recordings/upload";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import {
  formatBytes,
  formatDateTime,
  formatDurationMs,
} from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import type {
  InitiateUploadRequest,
  InitiateUploadResponse,
  RecordingCompleteResponse,
  RecordingResponse,
} from "@/types/api";

export default function RecordingsListPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canUpload = hasPermission(user.permissions, "recordings:upload");

  const [recordings, setRecordings] = React.useState<RecordingResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  // Manual audio upload modal state
  const [uploadOpen, setUploadOpen] = React.useState(false);
  const [file, setFile] = React.useState<File | null>(null);
  const [durationMs, setDurationMs] = React.useState("");
  const [uploadProgress, setUploadProgress] = React.useState<string | null>(null);
  const [uploadError, setUploadError] = React.useState<string | null>(null);
  const [uploading, setUploading] = React.useState(false);

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const list = await bffFetch<RecordingResponse[]>(
        "recordings?limit=50&offset=0",
        { signal }
      );
      if (signal?.aborted) return;
      setRecordings(list ?? []);
    } catch (err) {
      if (signal?.aborted) return;
      setRecordings([]);
      setError(
        err instanceof ApiClientError ? err.message : "Unable to load recordings."
      );
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setRecordings([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleManualImport(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    const orgId = user.active_organization_id ?? "org";
    const fileSig = buildUploadFileSignature(file);
    const signal = actionAbortRef.current?.signal;

    setUploading(true);
    setUploadError(null);
    setError(null);

    try {
      // Validate file metadata & duration before slicing file bytes
      if (file.size < 1 || file.size > MAX_RECORDING_SIZE_BYTES) {
        throw new Error("Audio file must be between 1 byte and 100 MiB.");
      }
      resolveAudioMimeType(file.name, file.type);
      parseValidatedDurationMs(durationMs);

      const attempt = getOrCreateUploadAttempt(orgId, fileSig);

      setUploadProgress("Computing checksum (streaming 1 MiB slices)…");
      const sha256 = await computeBlobSha256Hex(file, DEFAULT_CHUNK_SIZE_BYTES, signal);
      if (signal?.aborted) return;

      const initiatePayload = buildInitiateUploadPayload({
        filename: file.name,
        browserMime: file.type,
        fileSizeBytes: file.size,
        sha256Checksum: sha256,
        durationInput: durationMs,
        organizationId: orgId,
        attemptToken: attempt.attemptId,
      });

      setUploadProgress("Creating chunked upload session…");
      const session = await bffFetch<InitiateUploadResponse, InitiateUploadRequest>(
        "recordings/upload-sessions",
        {
          method: "POST",
          body: initiatePayload,
          signal,
        }
      );
      if (signal?.aborted) return;

      const chunkSize = Math.max(1024, session.chunk_size_bytes || DEFAULT_CHUNK_SIZE_BYTES);
      const totalChunks = Math.ceil(file.size / chunkSize);
      const confirmedSet = new Set(
        attempt.sessionId === session.session_id ? attempt.uploadedChunks : []
      );
      saveUploadAttempt({
        ...attempt,
        sessionId: session.session_id,
        chunkSizeBytes: chunkSize,
        totalChunks,
        uploadedChunks: Array.from(confirmedSet),
        expiresAt: session.expires_at,
      });

      for (let idx = 0; idx < totalChunks; idx += 1) {
        if (signal?.aborted) return;
        if (confirmedSet.has(idx)) {
          setUploadProgress(`Skipping confirmed chunk ${idx + 1} of ${totalChunks}…`);
          continue;
        }
        const start = idx * chunkSize;
        const end = Math.min(file.size, start + chunkSize);
        const sliceBuf = await readBlobSliceAsArrayBuffer(file.slice(start, end));
        const chunkHash = await computeBytesSha256Hex(new Uint8Array(sliceBuf));

        setUploadProgress(`Uploading chunk ${idx + 1} of ${totalChunks}…`);
        await bffFetch(
          `recordings/upload-sessions/${session.session_id}/chunks/${idx}`,
          {
            method: "PUT",
            body: sliceBuf,
            headers: {
              "Content-Type": "application/octet-stream",
              "X-Chunk-SHA256": chunkHash,
            },
            signal,
          }
        );

        confirmedSet.add(idx);
        saveUploadAttempt({
          ...attempt,
          sessionId: session.session_id,
          chunkSizeBytes: chunkSize,
          totalChunks,
          uploadedChunks: Array.from(confirmedSet),
          expiresAt: session.expires_at,
        });
      }

      setUploadProgress("Finalizing recording and queueing processing…");
      await bffFetch<RecordingCompleteResponse>(
        `recordings/upload-sessions/${session.session_id}/complete`,
        {
          method: "POST",
          signal,
        }
      );

      clearUploadAttempt(orgId, fileSig);
      setUploadOpen(false);
      setFile(null);
      setDurationMs("");
      setUploadProgress(null);
      setUploadError(null);
      await load(signal);
    } catch (err) {
      if (signal?.aborted) return;
      setUploadProgress(null);
      if (err instanceof ApiClientError && err.status === 409) {
        const conflict = classifyUploadConflict(err.message);
        clearUploadAttempt(orgId, fileSig);
        setUploadError(conflict.userMessage);
        setError(conflict.userMessage);
      } else {
        const msg =
          err instanceof ApiClientError
            ? err.message
            : err instanceof Error
              ? err.message
              : "Audio import failed.";
        setUploadError(msg);
        setError(msg);
      }
    } finally {
      if (!signal?.aborted) setUploading(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">
            Recordings &amp; Manual Audio Import
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Truthful lifecycle states for authorized Android imports and manual web audio uploads.
          </p>
        </div>

        {canUpload ? (
          <Button onClick={() => setUploadOpen(true)}>
            <Upload className="h-4 w-4" />
            Manual Audio Import
          </Button>
        ) : null}
      </div>

      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-4 py-3 text-xs text-[var(--status-negative-text)]"
        >
          {error}
        </div>
      ) : null}

      {loading ? (
        <Skeleton className="h-64 w-full" />
      ) : recordings.length === 0 ? (
        <EmptyState
          title="No recordings uploaded yet"
          description="Use manual audio import or synchronize recordings from the Android field app."
          action={
            canUpload ? (
              <Button onClick={() => setUploadOpen(true)}>
                <Upload className="h-4 w-4" />
                Import Audio File
              </Button>
            ) : undefined
          }
        />
      ) : (
        <DataTable>
          <TableHead>
            <tr>
              <TableHeaderCell>File</TableHeaderCell>
              <TableHeaderCell>Lifecycle</TableHeaderCell>
              <TableHeaderCell>AI &amp; Review</TableHeaderCell>
              <TableHeaderCell>Match Status</TableHeaderCell>
              <TableHeaderCell>Uploaded</TableHeaderCell>
              <TableHeaderCell className="text-right">Actions</TableHeaderCell>
            </tr>
          </TableHead>
          <tbody>
            {recordings.map((rec) => (
              <TableRow key={rec.id}>
                <TableCell>
                  <p className="font-medium text-[var(--text-primary)]">
                    {rec.original_filename}
                  </p>
                  <p className="mt-0.5 tabular-nums text-xs text-[var(--text-muted)]">
                    {formatDurationMs(rec.duration_ms)} •{" "}
                    {formatBytes(rec.file_size_bytes)} • {rec.source_type}
                  </p>
                </TableCell>
                <TableCell>
                  <div className="flex flex-wrap items-center gap-1.5">
                    <Badge
                      variant={
                        rec.lifecycle_state === "failed"
                          ? "negative"
                          : rec.lifecycle_state.includes("completed") ||
                              rec.lifecycle_state.includes("reviewed")
                            ? "positive"
                            : "brand"
                      }
                    >
                      {rec.lifecycle_state}
                    </Badge>
                    {rec.legal_hold ? (
                      <Badge variant="warning">
                        <Shield className="h-3 w-3" />
                        Legal Hold
                      </Badge>
                    ) : null}
                  </div>
                </TableCell>
                <TableCell className="text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    <Badge variant="neutral">AI: {rec.ai_status}</Badge>
                    <Badge variant="neutral">Review: {rec.review_status}</Badge>
                  </div>
                </TableCell>
                <TableCell>
                  <Badge
                    variant={
                      rec.match_status === "matched" ||
                      rec.match_status === "manually_linked"
                        ? "positive"
                        : "warning"
                    }
                  >
                    {rec.match_status}
                  </Badge>
                </TableCell>
                <TableCell className="tabular-nums text-xs text-[var(--text-secondary)]">
                  {formatDateTime(rec.created_at)}
                </TableCell>
                <TableCell className="text-right">
                  <div className="inline-flex items-center gap-3">
                    <Link
                      href={`/calls/recordings/${rec.id}/intelligence`}
                      className="text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
                    >
                      AI Analysis
                    </Link>
                    <Link
                      href={`/calls/recordings/${rec.id}`}
                      className="inline-flex items-center gap-0.5 text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                    >
                      Manage
                      <ChevronRight className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTable>
      )}

      <Dialog open={uploadOpen} onOpenChange={setUploadOpen}>
        <DialogContent
          title="Manual Audio Recording Import"
          description="Uploads authorized audio in verified SHA-256 chunks to private Supabase Storage via BFF."
        >
          <form onSubmit={handleManualImport} className="space-y-4">
            <div>
              <Label htmlFor="rec-file">Audio File *</Label>
              <Input
                id="rec-file"
                type="file"
                required
                accept=".mp3,.wav,.m4a,.mp4,.aac,.ogg,.opus,.webm,.flac,audio/*"
                onChange={(e) => {
                  setFile(e.target.files?.[0] ?? null);
                  setUploadError(null);
                }}
                className="mt-1 pt-1.5"
              />
            </div>
            <div>
              <Label htmlFor="rec-dur">Duration in milliseconds (optional)</Label>
              <Input
                id="rec-dur"
                type="number"
                min={1}
                max={7200000}
                step={1}
                value={durationMs}
                onChange={(e) => setDurationMs(e.target.value)}
                placeholder="180000"
                className="mt-1"
              />
            </div>
            {uploadError ? (
              <p
                role="alert"
                className="rounded-[var(--radius-sm)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] p-2.5 text-xs text-[var(--status-negative-text)]"
              >
                {uploadError}
              </p>
            ) : null}
            {uploadProgress ? (
              <p className="rounded-[var(--radius-sm)] bg-[var(--status-info-bg)] p-2.5 text-xs text-[var(--status-info-text)]">
                {uploadProgress}
              </p>
            ) : null}
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setUploadOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={!file || uploading}>
                {uploading ? "Uploading…" : "Start Manual Import"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
