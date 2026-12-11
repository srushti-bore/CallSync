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
import { ApiClientError, bffFetch } from "@/lib/api/client";
import {
  formatBytes,
  formatDateTime,
  formatDurationMs,
} from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import type { ApiSchemas, RecordingResponse } from "@/types/api";

async function sha256Hex(buffer: ArrayBuffer): Promise<string> {
  const digest = await crypto.subtle.digest("SHA-256", buffer);
  return Array.from(new Uint8Array(digest))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

export default function RecordingsListPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canUpload = hasPermission(user.permissions, "recordings:upload");

  const [recordings, setRecordings] = React.useState<RecordingResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  // Manual audio upload modal state
  const [uploadOpen, setUploadOpen] = React.useState(false);
  const [file, setFile] = React.useState<File | null>(null);
  const [durationMs, setDurationMs] = React.useState("");
  const [uploadProgress, setUploadProgress] = React.useState<string | null>(null);
  const [uploading, setUploading] = React.useState(false);

  const load = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const list = await bffFetch<RecordingResponse[]>(
        "recordings?limit=50&offset=0"
      );
      setRecordings(list ?? []);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to load recordings."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    void load();
  }, [load, orgSwitchEpoch]);

  async function handleManualImport(e: React.FormEvent) {
    e.preventDefault();
    if (!file) return;
    setUploading(true);
    setError(null);
    setUploadProgress("Computing checksum…");

    try {
      const fullBuffer = await file.arrayBuffer();
      const sha256 = await sha256Hex(fullBuffer);
      const idempotencyKey = `web-${Date.now()}-${sha256.slice(0, 12)}`;

      setUploadProgress("Creating chunked upload session…");
      const session = await bffFetch<ApiSchemas["InitiateUploadResponse"]>(
        "recordings/upload-sessions",
        {
          method: "POST",
          body: {
            idempotency_key: idempotencyKey,
            original_filename: file.name,
            mime_type: file.type || "audio/mpeg",
            file_size_bytes: file.size,
            sha256_checksum: sha256,
            duration_ms: durationMs.trim() ? Number(durationMs) : null,
          },
        }
      );

      const chunkSize = Math.max(65536, session.chunk_size_bytes || 1048576);
      const totalChunks = Math.ceil(fullBuffer.byteLength / chunkSize);

      for (let idx = 0; idx < totalChunks; idx += 1) {
        const start = idx * chunkSize;
        const end = Math.min(fullBuffer.byteLength, start + chunkSize);
        const slice = fullBuffer.slice(start, end);
        const chunkHash = await sha256Hex(slice);

        setUploadProgress(`Uploading chunk ${idx + 1} of ${totalChunks}…`);
        await bffFetch(
          `recordings/upload-sessions/${session.session_id}/chunks/${idx}`,
          {
            method: "PUT",
            body: slice,
            headers: {
              "Content-Type": "application/octet-stream",
              "X-Chunk-SHA256": chunkHash,
            },
          }
        );
      }

      setUploadProgress("Finalizing recording and queueing processing…");
      await bffFetch(`recordings/upload-sessions/${session.session_id}/complete`, {
        method: "POST",
      });

      setUploadOpen(false);
      setFile(null);
      setDurationMs("");
      setUploadProgress(null);
      await load();
    } catch (err) {
      setUploadProgress(null);
      setError(
        err instanceof ApiClientError ? err.message : "Audio import failed."
      );
    } finally {
      setUploading(false);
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
                  <p className="mt-0.5 tabular-nums text-[11px] text-[var(--text-muted)]">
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
                accept="audio/*"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
                className="mt-1 pt-1.5"
              />
            </div>
            <div>
              <Label htmlFor="rec-dur">Duration in milliseconds (optional)</Label>
              <Input
                id="rec-dur"
                type="number"
                min={0}
                value={durationMs}
                onChange={(e) => setDurationMs(e.target.value)}
                placeholder="180000"
                className="mt-1"
              />
            </div>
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
