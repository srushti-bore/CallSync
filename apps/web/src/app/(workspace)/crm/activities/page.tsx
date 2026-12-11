"use client";

import * as React from "react";
import { Badge } from "@/components/ui/badge";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { NativeSelect } from "@/components/ui/input";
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
import type { ActivityResponse } from "@/types/api";

export default function ActivitiesPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const [activities, setActivities] = React.useState<ActivityResponse[]>([]);
  const [entityTypeFilter, setEntityTypeFilter] = React.useState("");
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const load = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const query = new URLSearchParams({ limit: "50", offset: "0" });
        if (entityTypeFilter) query.set("entity_type", entityTypeFilter);
        const data = await bffFetch<ActivityResponse[]>(`crm/activities?${query}`, {
          signal,
        });
        if (signal?.aborted) return;
        setActivities(data ?? []);
      } catch (err) {
        if (signal?.aborted) return;
        setActivities([]);
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load activities."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [entityTypeFilter]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    setActivities([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">CRM Activities</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Tenant- and scope-filtered log of CRM call notes, meetings, and emails.
          </p>
        </div>
        <NativeSelect
          aria-label="Filter by CRM entity type"
          value={entityTypeFilter}
          onChange={(e) => setEntityTypeFilter(e.target.value)}
          className="w-44 text-xs"
        >
          <option value="">All CRM Entities</option>
          <option value="account">Account</option>
          <option value="contact">Contact</option>
          <option value="lead">Lead</option>
          <option value="opportunity">Opportunity</option>
        </NativeSelect>
      </div>

      {error ? (
        <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
      ) : null}

      {loading ? (
        <Skeleton className="h-48 w-full" />
      ) : activities.length === 0 ? (
        <EmptyState
          title="No activities in scope"
          description="Log activities inside any Account, Contact, Lead, or Opportunity record."
        />
      ) : (
        <DataTable>
          <TableHead>
            <tr>
              <TableHeaderCell>Subject</TableHeaderCell>
              <TableHeaderCell>Type</TableHeaderCell>
              <TableHeaderCell>Entity</TableHeaderCell>
              <TableHeaderCell>Occurred At</TableHeaderCell>
            </tr>
          </TableHead>
          <tbody>
            {activities.map((a) => (
              <TableRow key={a.id}>
                <TableCell>
                  <p className="font-medium">{a.subject}</p>
                  {a.body ? (
                    <p className="mt-0.5 text-xs text-[var(--text-muted)]">{a.body}</p>
                  ) : null}
                </TableCell>
                <TableCell>
                  <Badge variant="neutral">{a.activity_type}</Badge>
                </TableCell>
                <TableCell className="text-xs">
                  <Badge variant="brand">{a.entity_type}</Badge>{" "}
                  <span className="font-mono text-xs text-[var(--text-muted)]">
                    {a.entity_id.slice(0, 8)}
                  </span>
                </TableCell>
                <TableCell className="tabular-nums text-xs text-[var(--text-secondary)]">
                  {formatDateTime(a.occurred_at)}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTable>
      )}
    </div>
  );
}
