"use client";

import * as React from "react";
import { RotateCcw } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import {
  DataTable,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatDateTime } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import type { AsyncJobRunResponse } from "@/types/api";

export default function ProcessingJobsPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canReplay = hasPermission(user.permissions, "recordings:upload");
  const [jobs, setJobs] = React.useState<AsyncJobRunResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await bffFetch<AsyncJobRunResponse[]>(
        "recordings/jobs?limit=50&offset=0",
        { signal }
      );
      if (signal?.aborted) return;
      setJobs(data ?? []);
    } catch (err) {
      if (signal?.aborted) return;
      setJobs([]);
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load processing jobs."
      );
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setJobs([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleReplay(jobId: string) {
    setError(null);
    setNotice(null);
    try {
      await bffFetch(`recordings/jobs/${jobId}/replay`, { method: "POST" });
      setNotice(`Job ${jobId.slice(0, 8)} re-queued idempotently.`);
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to replay job."
      );
    }
  }

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Async Audio &amp; AI Processing Jobs
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Inspect worker state, dead-letter failures, and safely replay retryable jobs.
        </p>
      </div>

      {error ? (
        <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
      ) : null}
      {notice ? (
        <p className="text-xs text-[var(--status-positive-text)]">{notice}</p>
      ) : null}

      {loading ? (
        <Skeleton className="h-56 w-full" />
      ) : jobs.length === 0 ? (
        <EmptyState
          title="No background jobs recorded"
          description="Uploaded recordings enqueue Celery audio and Gemini intelligence jobs here."
        />
      ) : (
        <DataTable>
          <TableHead>
            <tr>
              <TableHeaderCell>Job Type</TableHeaderCell>
              <TableHeaderCell>Recording</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
              <TableHeaderCell>Attempts</TableHeaderCell>
              <TableHeaderCell>Created</TableHeaderCell>
              <TableHeaderCell className="text-right">Replay</TableHeaderCell>
            </tr>
          </TableHead>
          <tbody>
            {jobs.map((job) => (
              <TableRow key={job.id}>
                <TableCell className="font-medium">{job.job_type}</TableCell>
                <TableCell className="font-mono text-xs text-[var(--text-secondary)]">
                  {job.target_id.slice(0, 8)}
                </TableCell>
                <TableCell>
                  <Badge
                    variant={
                      job.status === "completed"
                        ? "positive"
                        : job.status === "failed" ||
                            job.status === "dead_lettered"
                          ? "negative"
                          : "warning"
                    }
                  >
                    {job.status}
                  </Badge>
                  {job.last_error_code ? (
                    <p className="mt-0.5 text-xs text-[var(--status-negative-text)]">
                      {job.last_error_code}: {job.last_error_message}
                    </p>
                  ) : null}
                </TableCell>
                <TableCell className="tabular-nums text-xs">
                  {job.attempt_count} / {job.max_attempts}
                </TableCell>
                <TableCell className="tabular-nums text-xs text-[var(--text-secondary)]">
                  {formatDateTime(job.created_at)}
                </TableCell>
                <TableCell className="text-right">
                  {canReplay &&
                  (job.status === "failed" ||
                    job.status === "dead_lettered" ||
                    job.dispatch_status === "failed") ? (
                    <Button
                      variant="secondary"
                      size="sm"
                      onClick={() => void handleReplay(job.id)}
                    >
                      <RotateCcw className="h-3.5 w-3.5" />
                      Replay
                    </Button>
                  ) : (
                    <span className="text-xs text-[var(--text-muted)]">—</span>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTable>
      )}
    </div>
  );
}
