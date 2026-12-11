"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertCircle, Calendar, Info, ShieldAlert } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { DataStateBadge } from "@/components/ui/data-state-badge";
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
  formatCurrency,
  formatDateTime,
  formatPercent,
} from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import type {
  DashboardAnalyticsResponse,
  MemberAnalyticsResponse,
} from "@/types/api";

const SERIES_COLORS = [
  "var(--chart-series-1)",
  "var(--chart-series-2)",
  "var(--chart-series-3)",
  "var(--chart-series-4)",
  "var(--chart-series-5)",
];

function defaultDateRange() {
  const end = new Date();
  const start = new Date();
  start.setUTCDate(end.getUTCDate() - 30);
  return {
    startDate: start.toISOString().slice(0, 10),
    endDate: end.toISOString().slice(0, 10),
  };
}

export function AnalyticsWorkspaceView({
  mode = "dashboard",
}: {
  mode?: "dashboard" | "analytics";
}) {
  const { user, orgSwitchEpoch } = useSessionContext();
  const defaults = React.useMemo(() => defaultDateRange(), []);

  const [startDate, setStartDate] = React.useState(defaults.startDate);
  const [endDate, setEndDate] = React.useState(defaults.endDate);
  const [dashboard, setDashboard] =
    React.useState<DashboardAnalyticsResponse | null>(null);
  const [members, setMembers] = React.useState<MemberAnalyticsResponse | null>(
    null
  );
  const [memberRestrictionNote, setMemberRestrictionNote] = React.useState<
    string | null
  >(null);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const canQueryMembers = ["team", "hierarchy", "organization"].includes(
    user.active_scope ?? ""
  );

  const loadAnalytics = React.useCallback(async () => {
    setLoading(true);
    setError(null);
    setMemberRestrictionNote(null);

    const qs = new URLSearchParams();
    if (startDate) qs.set("start_date", startDate);
    if (endDate) qs.set("end_date", endDate);

    try {
      const dash = await bffFetch<DashboardAnalyticsResponse>(
        `analytics/dashboard?${qs}`
      );
      setDashboard(dash);

      if (canQueryMembers) {
        try {
          const mem = await bffFetch<MemberAnalyticsResponse>(
            `analytics/members?${qs}&limit=50&offset=0`
          );
          setMembers(mem);
        } catch (mErr) {
          if (mErr instanceof ApiClientError && mErr.status === 403) {
            setMemberRestrictionNote(mErr.message);
          }
          setMembers(null);
        }
      } else {
        setMembers(null);
        setMemberRestrictionNote(
          "Team member activity rollup requires team, hierarchy, or organization scope."
        );
      }
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to load analytics metrics."
      );
    } finally {
      setLoading(false);
    }
  }, [canQueryMembers, endDate, startDate]);

  React.useEffect(() => {
    void loadAnalytics();
  }, [loadAnalytics, orgSwitchEpoch]);

  const recordingStateSeries = React.useMemo(() => {
    if (!dashboard) return [];
    return Object.entries(dashboard.recordings_and_ai.by_state).map(
      ([state, count]) => ({
        label: state.replace(/_/g, " "),
        count,
      })
    );
  }, [dashboard]);

  const taskStatusSeries = React.useMemo(() => {
    if (!dashboard) return [];
    return [
      { label: "Pending", count: dashboard.tasks.pending },
      { label: "In Progress", count: dashboard.tasks.in_progress },
      { label: "Completed", count: dashboard.tasks.completed },
      { label: "Overdue", count: dashboard.tasks.overdue },
    ];
  }, [dashboard]);

  return (
    <div className="space-y-6">
      {/* Header + Date Controls */}
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            {mode === "dashboard" ? "Executive Overview" : "Operational Analytics"}
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Scope:{" "}
            <strong className="text-[var(--text-secondary)]">
              {dashboard?.scope ?? user.active_scope ?? "unknown"}
            </strong>{" "}
            {dashboard?.freshness_timestamp
              ? `• Freshness: ${formatDateTime(dashboard.freshness_timestamp)}`
              : null}
          </p>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            void loadAnalytics();
          }}
          className="flex flex-wrap items-end gap-2.5"
        >
          <div>
            <Label htmlFor="an-start">Start Date</Label>
            <Input
              id="an-start"
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              className="mt-1 w-38 text-xs"
            />
          </div>
          <div>
            <Label htmlFor="an-end">End Date</Label>
            <Input
              id="an-end"
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              className="mt-1 w-38 text-xs"
            />
          </div>
          <Button type="submit" variant="secondary" size="md">
            <Calendar className="h-4 w-4" />
            Apply
          </Button>
        </form>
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
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
          <Skeleton className="h-32 w-full" />
        </div>
      ) : !dashboard ? (
        <EmptyState
          title="Analytics unavailable"
          description="Verify your active organization and analytics:read permission."
        />
      ) : (
        <>
          {/* KPI Row with explicit DataStateBadge on every section */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Open Pipeline Value</CardDescription>
                <DataStateBadge
                  state={
                    dashboard.crm.opportunities_open === 0 &&
                    dashboard.crm.data_state === "zero"
                      ? "zero"
                      : dashboard.crm.data_state
                  }
                />
              </CardHeader>
              <CardContent>
                <p className="tabular-nums text-2xl font-semibold text-[var(--text-primary)]">
                  {formatCurrency(dashboard.crm.open_pipeline_amount)}
                </p>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {dashboard.crm.opportunities_open} open •{" "}
                  {dashboard.crm.opportunities_won} won •{" "}
                  {dashboard.crm.opportunities_lost} lost
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>CRM Directory Volume</CardDescription>
                <DataStateBadge state={dashboard.crm.data_state} />
              </CardHeader>
              <CardContent>
                <p className="tabular-nums text-2xl font-semibold text-[var(--text-primary)]">
                  {dashboard.crm.accounts_count +
                    dashboard.crm.contacts_count +
                    dashboard.crm.leads_count}
                </p>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {dashboard.crm.accounts_count} accounts •{" "}
                  {dashboard.crm.contacts_count} contacts •{" "}
                  {dashboard.crm.leads_count} leads
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>AI Recording Coverage</CardDescription>
                <DataStateBadge state={dashboard.recordings_and_ai.data_state} />
              </CardHeader>
              <CardContent>
                <p className="tabular-nums text-2xl font-semibold text-[var(--text-primary)]">
                  {dashboard.recordings_and_ai.coverage_ratio === null
                    ? "Unavailable"
                    : formatPercent(dashboard.recordings_and_ai.coverage_ratio)}
                </p>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {dashboard.recordings_and_ai.ai_completed_count} of{" "}
                  {dashboard.recordings_and_ai.total_recordings} recordings AI-processed (
                  {dashboard.recordings_and_ai.reviewed_count} reviewed)
                </p>
              </CardContent>
            </Card>

            <Card>
              <CardHeader className="flex flex-row items-center justify-between pb-2">
                <CardDescription>Follow-up Tasks</CardDescription>
                <DataStateBadge
                  state={dashboard.tasks.total === 0 ? "zero" : "measured"}
                />
              </CardHeader>
              <CardContent>
                <p className="tabular-nums text-2xl font-semibold text-[var(--text-primary)]">
                  {dashboard.tasks.total}
                </p>
                <p className="mt-1 text-xs text-[var(--text-muted)]">
                  {dashboard.tasks.pending} pending •{" "}
                  {dashboard.tasks.in_progress} active •{" "}
                  <span
                    className={
                      dashboard.tasks.overdue > 0
                        ? "font-semibold text-[var(--status-negative-text)]"
                        : undefined
                    }
                  >
                    {dashboard.tasks.overdue} overdue
                  </span>
                </p>
              </CardContent>
            </Card>
          </div>

          {/* Mandatory Limitations Banner from Backend AnalyticsService */}
          <div className="flex items-start gap-3 rounded-[var(--radius-lg)] border border-[var(--data-state-incomplete-border)] bg-[var(--data-state-incomplete-bg)] p-4 text-xs text-[var(--data-state-incomplete-text)]">
            <Info className="mt-0.5 h-4 w-4 shrink-0" />
            <div className="space-y-1">
              <p className="font-semibold">
                Coverage &amp; Evidence Disclosure (AI Insufficient Evidence Insights:{" "}
                {dashboard.recordings_and_ai.insufficient_evidence_insights})
              </p>
              <p>{dashboard.recordings_and_ai.limitations}</p>
            </div>
          </div>

          {/* Charts Grid */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-6">
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-sm">Recording Lifecycle Breakdown</CardTitle>
                  <CardDescription>
                    Count per backend processing state (failures: {dashboard.recordings_and_ai.failed_count})
                  </CardDescription>
                </div>
                <DataStateBadge state={dashboard.recordings_and_ai.data_state} />
              </CardHeader>
              <CardContent>
                {recordingStateSeries.length === 0 ? (
                  <p className="py-10 text-center text-xs text-[var(--text-muted)]">
                    No recordings uploaded in this period (coverage unavailable).
                  </p>
                ) : (
                  <div className="h-64 w-full">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={recordingStateSeries}>
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                        <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                        <Tooltip />
                        <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                          {recordingStateSeries.map((entry, idx) => (
                            <Cell
                              key={entry.label}
                              fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
              </CardContent>
            </Card>

            <Card className="lg:col-span-6">
              <CardHeader className="flex flex-row items-center justify-between">
                <div>
                  <CardTitle className="text-sm">Task Execution Distribution</CardTitle>
                  <CardDescription>
                    Includes manual CRM tasks and human-accepted AI next steps
                  </CardDescription>
                </div>
                <DataStateBadge state={dashboard.tasks.total === 0 ? "zero" : "measured"} />
              </CardHeader>
              <CardContent>
                <div className="h-64 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={taskStatusSeries}>
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                      <XAxis dataKey="label" tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11, fill: "var(--text-muted)" }} />
                      <Tooltip />
                      <Bar dataKey="count" radius={[6, 6, 0, 0]}>
                        {taskStatusSeries.map((entry, idx) => (
                          <Cell
                            key={entry.label}
                            fill={SERIES_COLORS[idx % SERIES_COLORS.length]}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </CardContent>
            </Card>
          </div>

          {/* V-04.A Deferred Notice + Member Volume Table */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <Card className="lg:col-span-5">
              <CardHeader>
                <div className="flex items-center justify-between">
                  <CardTitle className="text-sm">Organization Pipeline-Stage Funnel</CardTitle>
                  <DataStateBadge state="unavailable" />
                </div>
                <CardDescription>Explicitly deferred backend dependency (V-04.A)</CardDescription>
              </CardHeader>
              <CardContent className="space-y-3 text-xs text-[var(--text-secondary)]">
                <div className="flex items-start gap-2.5 rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface-muted)] p-3">
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-[var(--status-warning-text)]" />
                  <p>
                    Organization-wide stage funnel rollups are deferred until a dedicated
                    server-side aggregation endpoint exists. CallSync intentionally avoids
                    computing org-wide funnel percentages from paginated 100-item opportunity lists.
                  </p>
                </div>
                <Link
                  href="/crm/opportunities"
                  className="inline-flex text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
                >
                  Inspect paginated stage pipeline board →
                </Link>
              </CardContent>
            </Card>

            <Card className="lg:col-span-7">
              <CardHeader>
                <div className="flex items-center justify-between gap-2">
                  <div>
                    <CardTitle className="text-sm">Authorized Member Upload Volume</CardTitle>
                    <CardDescription>
                      Strictly scoped recording counts (non-leaderboard operational view)
                    </CardDescription>
                  </div>
                  <DataStateBadge
                    state={
                      members
                        ? members.members.length === 0
                          ? "zero"
                          : "measured"
                        : "unavailable"
                    }
                  />
                </div>
              </CardHeader>
              <CardContent className="space-y-3">
                {memberRestrictionNote ? (
                  <p className="text-xs text-[var(--text-muted)]">{memberRestrictionNote}</p>
                ) : null}

                {members ? (
                  <>
                    <div className="flex items-start gap-2 rounded-[var(--radius-md)] border border-[var(--status-info-border)] bg-[var(--status-info-bg)] p-3 text-xs text-[var(--status-info-text)]">
                      <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                      <span>{members.disclosure}</span>
                    </div>
                    {members.members.length === 0 ? (
                      <p className="text-xs text-[var(--text-muted)]">
                        Zero member recording uploads recorded in the selected date window.
                      </p>
                    ) : (
                      <DataTable>
                        <TableHead>
                          <tr>
                            <TableHeaderCell>Membership ID</TableHeaderCell>
                            <TableHeaderCell className="text-right">
                              Uploaded Recordings
                            </TableHeaderCell>
                          </tr>
                        </TableHead>
                        <tbody>
                          {members.members.map((m) => (
                            <TableRow key={m.membership_id}>
                              <TableCell className="font-mono text-xs">
                                {m.membership_id}
                              </TableCell>
                              <TableCell className="text-right tabular-nums">
                                <Badge variant="neutral">
                                  {m.uploaded_recordings_count}
                                </Badge>
                              </TableCell>
                            </TableRow>
                          ))}
                        </tbody>
                      </DataTable>
                    )}
                  </>
                ) : null}
              </CardContent>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
