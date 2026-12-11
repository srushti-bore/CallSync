"use client";

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import {
  DataTable,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatDateTime, formatDurationMs } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import type { AIUsageLedgerResponse, AuditEventResponse } from "@/types/api";

export default function AuditAndUsagePage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const [events, setEvents] = React.useState<AuditEventResponse[]>([]);
  const [usage, setUsage] = React.useState<AIUsageLedgerResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const [ev, usg] = await Promise.all([
        bffFetch<AuditEventResponse[]>("audit-events?limit=50&offset=0", {
          signal,
        }).catch(() => []),
        bffFetch<AIUsageLedgerResponse[]>("ai/usage?limit=50&offset=0", {
          signal,
        }).catch(() => []),
      ]);
      if (signal?.aborted) return;
      setEvents(ev ?? []);
      setUsage(usg ?? []);
    } catch (err) {
      if (signal?.aborted) return;
      setEvents([]);
      setUsage([]);
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load governance logs."
      );
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    setEvents([]);
    setUsage([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-5">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Audit Log &amp; AI Usage Ledger
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Append-only security audit events and metered provider-agnostic AI inference provenance.
        </p>
      </div>

      {error ? (
        <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
      ) : null}

      <Tabs defaultValue="audit">
        <TabsList>
          <TabsTrigger value="audit">Audit Events ({events.length})</TabsTrigger>
          <TabsTrigger value="ai-usage">AI Usage Ledger ({usage.length})</TabsTrigger>
        </TabsList>

        <TabsContent value="audit" className="mt-4">
          {events.length === 0 ? (
            <EmptyState
              title="No audit events accessible"
              description="Requires audit:read permission or no events recorded in the active organization yet."
            />
          ) : (
            <DataTable>
              <TableHead>
                <tr>
                  <TableHeaderCell>Action</TableHeaderCell>
                  <TableHeaderCell>Target</TableHeaderCell>
                  <TableHeaderCell>Outcome</TableHeaderCell>
                  <TableHeaderCell>Timestamp</TableHeaderCell>
                </tr>
              </TableHead>
              <tbody>
                {events.map((ev) => (
                  <TableRow key={ev.id}>
                    <TableCell className="font-mono text-xs font-medium">
                      {ev.action}
                    </TableCell>
                    <TableCell className="text-xs text-[var(--text-secondary)]">
                      {ev.target_type}
                      {ev.target_id ? ` (${ev.target_id.slice(0, 8)})` : ""}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          ev.outcome === "success" ? "positive" : "negative"
                        }
                      >
                        {ev.outcome}
                      </Badge>
                    </TableCell>
                    <TableCell className="tabular-nums text-xs text-[var(--text-muted)]">
                      {formatDateTime(ev.created_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </tbody>
            </DataTable>
          )}
        </TabsContent>

        <TabsContent value="ai-usage" className="mt-4">
          {usage.length === 0 ? (
            <EmptyState
              title="No AI usage ledger entries"
              description="AI transcription and insight processing attempts log usage metrics here."
            />
          ) : (
            <DataTable>
              <TableHead>
                <tr>
                  <TableHeaderCell>Provider &amp; Model</TableHeaderCell>
                  <TableHeaderCell>Category</TableHeaderCell>
                  <TableHeaderCell>Tokens (In / Out)</TableHeaderCell>
                  <TableHeaderCell>Audio</TableHeaderCell>
                  <TableHeaderCell>Status</TableHeaderCell>
                  <TableHeaderCell>Created</TableHeaderCell>
                </tr>
              </TableHead>
              <tbody>
                {usage.map((u) => (
                  <TableRow key={u.id}>
                    <TableCell className="text-xs font-medium">
                      {u.provider_name} •{" "}
                      <span className="font-mono">{u.model_id}</span>
                    </TableCell>
                    <TableCell>
                      <Badge variant="brand">{u.processing_category}</Badge>
                    </TableCell>
                    <TableCell className="tabular-nums text-xs">
                      {u.input_tokens ?? "—"} / {u.output_tokens ?? "—"}
                    </TableCell>
                    <TableCell className="tabular-nums text-xs">
                      {formatDurationMs(u.audio_duration_ms)}
                    </TableCell>
                    <TableCell>
                      <Badge
                        variant={
                          u.status === "completed" || u.status === "succeeded"
                            ? "positive"
                            : "negative"
                        }
                      >
                        {u.status}
                      </Badge>
                    </TableCell>
                    <TableCell className="tabular-nums text-xs text-[var(--text-muted)]">
                      {formatDateTime(u.created_at)}
                    </TableCell>
                  </TableRow>
                ))}
              </tbody>
            </DataTable>
          )}
        </TabsContent>
      </Tabs>
    </div>
  );
}
