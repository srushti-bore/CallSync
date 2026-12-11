"use client";

import * as React from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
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

const CHART_TOOLTIP_STYLE: React.CSSProperties = {
  backgroundColor: "var(--bg-surface)",
  borderColor: "var(--border-strong)",
  borderRadius: "12px",
  color: "var(--text-primary)",
  fontSize: "12px",
};

const SERIES_COLORS = [
  "var(--chart-series-1)",
  "var(--chart-series-2)",
  "var(--chart-series-3)",
  "var(--chart-series-4)",
  "var(--chart-series-5)",
];

const SERIES_PATTERN_LABELS = [
  "Solid fill",
  "Diagonal hatch",
  "Dot matrix",
  "Horizontal stripe",
  "Cross-hatch",
] as const;

function ChartPatternDefs({ prefix }: { prefix: string }) {
  return (
    <defs>
      <pattern id={`${prefix}-pat-0`} width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill={SERIES_COLORS[0]} />
      </pattern>
      <pattern id={`${prefix}-pat-1`} width="8" height="8" patternUnits="userSpaceOnUse" patternTransform="rotate(45)">
        <rect width="8" height="8" fill={SERIES_COLORS[1]} />
        <line x1="0" y1="0" x2="0" y2="8" stroke="var(--bg-surface)" strokeWidth="2.5" strokeOpacity="0.45" />
      </pattern>
      <pattern id={`${prefix}-pat-2`} width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill={SERIES_COLORS[2]} />
        <circle cx="4" cy="4" r="1.5" fill="var(--bg-surface)" fillOpacity="0.6" />
      </pattern>
      <pattern id={`${prefix}-pat-3`} width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill={SERIES_COLORS[3]} />
        <line x1="0" y1="4" x2="8" y2="4" stroke="var(--bg-surface)" strokeWidth="2" strokeOpacity="0.5" />
      </pattern>
      <pattern id={`${prefix}-pat-4`} width="8" height="8" patternUnits="userSpaceOnUse">
        <rect width="8" height="8" fill={SERIES_COLORS[4]} />
        <path d="M 0 0 L 8 8 M 8 0 L 0 8" stroke="var(--bg-surface)" strokeWidth="1.25" strokeOpacity="0.45" />
      </pattern>
    </defs>
  );
}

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
  const [hiddenRecCategories, setHiddenRecCategories] = React.useState<string[]>([]);
  const [hiddenTaskCategories, setHiddenTaskCategories] = React.useState<string[]>([]);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const canQueryMembers = ["team", "hierarchy", "organization"].includes(
    user.active_scope ?? ""
  );

  const loadAnalytics = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      setMemberRestrictionNote(null);

      const qs = new URLSearchParams();
      if (startDate) qs.set("start_date", startDate);
      if (endDate) qs.set("end_date", endDate);

      try {
        const dash = await bffFetch<DashboardAnalyticsResponse>(
          `analytics/dashboard?${qs}`,
          { signal }
        );
        if (signal?.aborted) return;
        setDashboard(dash);

        if (canQueryMembers) {
          try {
            const mem = await bffFetch<MemberAnalyticsResponse>(
              `analytics/members?${qs}&limit=50&offset=0`,
              { signal }
            );
            if (signal?.aborted) return;
            setMembers(mem);
          } catch (mErr) {
            if (signal?.aborted) return;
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
        if (signal?.aborted) return;
        setDashboard(null);
        setMembers(null);
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load analytics metrics."
        );
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [canQueryMembers, endDate, startDate]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setDashboard(null);
    setMembers(null);
    void loadAnalytics(controller.signal);
    return () => controller.abort();
  }, [loadAnalytics, orgSwitchEpoch, user.active_organization_id]);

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

  const visibleRecordingSeries = React.useMemo(
    () =>
      recordingStateSeries
        .map((entry, idx) => ({ ...entry, seriesIdx: idx % SERIES_COLORS.length }))
        .filter((entry) => !hiddenRecCategories.includes(entry.label)),
    [hiddenRecCategories, recordingStateSeries]
  );

  const visibleTaskSeries = React.useMemo(
    () =>
      taskStatusSeries
        .map((entry, idx) => ({ ...entry, seriesIdx: idx % SERIES_COLORS.length }))
        .filter((entry) => !hiddenTaskCategories.includes(entry.label)),
    [hiddenTaskCategories, taskStatusSeries]
  );

  function toggleCategory(
    label: string,
    setter: React.Dispatch<React.SetStateAction<string[]>>
  ) {
    setter((prev) =>
      prev.includes(label) ? prev.filter((item) => item !== label) : [...prev, label]
    );
  }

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
            void loadAnalytics(actionAbortRef.current?.signal);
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
                  <div
                    role="img"
                    aria-label="Bar chart showing recording count by backend processing lifecycle state"
                    className="h-64 w-full"
                  >
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={visibleRecordingSeries} margin={{ top: 18, right: 8, left: 0, bottom: 4 }}>
                        <ChartPatternDefs prefix="rec" />
                        <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                        <XAxis dataKey="label" tick={{ fontSize: 12, fill: "var(--text-secondary)" }} />
                        <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "var(--text-secondary)" }} />
                        <Tooltip
                          contentStyle={CHART_TOOLTIP_STYLE}
                          itemStyle={{ color: "var(--text-primary)" }}
                          labelStyle={{ color: "var(--text-secondary)" }}
                        />
                        <Bar dataKey="count" name="Recordings" radius={[6, 6, 0, 0]}>
                          <LabelList dataKey="count" position="top" fill="var(--text-primary)" fontSize={12} />
                          {visibleRecordingSeries.map((entry) => (
                            <Cell
                              key={entry.label}
                              fill={`url(#rec-pat-${entry.seriesIdx})`}
                              stroke={SERIES_COLORS[entry.seriesIdx]}
                              strokeWidth={1.5}
                            />
                          ))}
                        </Bar>
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                )}
                {recordingStateSeries.length > 0 ? (
                  <ul className="mt-3 flex flex-wrap gap-2 text-xs text-[var(--text-secondary)]">
                    {recordingStateSeries.map((entry, idx) => {
                      const seriesIdx = idx % SERIES_COLORS.length;
                      const isVisible = !hiddenRecCategories.includes(entry.label);
                      return (
                        <li key={entry.label}>
                          <button
                            type="button"
                            aria-pressed={isVisible}
                            onClick={() => toggleCategory(entry.label, setHiddenRecCategories)}
                            className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--border-subtle)] px-2 py-1 text-xs transition-opacity cursor-pointer hover:border-[var(--border-strong)]"
                            style={{ opacity: isVisible ? 1 : 0.45 }}
                            title={`${SERIES_PATTERN_LABELS[seriesIdx]} — click to ${isVisible ? "hide" : "show"}`}
                          >
                            <svg width="12" height="12" aria-hidden="true" className="shrink-0 rounded-xs">
                              <ChartPatternDefs prefix={`rec-leg-${seriesIdx}`} />
                              <rect
                                width="12"
                                height="12"
                                rx="2"
                                fill={`url(#rec-leg-${seriesIdx}-pat-${seriesIdx})`}
                                stroke={SERIES_COLORS[seriesIdx]}
                                strokeWidth="1"
                              />
                            </svg>
                            <span>
                              {entry.label}: <strong className="tabular-nums text-[var(--text-primary)]">{entry.count}</strong>
                            </span>
                          </button>
                        </li>
                      );
                    })}
                  </ul>
                ) : null}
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
                <div
                  role="img"
                  aria-label="Bar chart showing follow-up task distribution across pending, in progress, completed, and overdue"
                  className="h-64 w-full"
                >
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={visibleTaskSeries} margin={{ top: 18, right: 8, left: 0, bottom: 4 }}>
                      <ChartPatternDefs prefix="task" />
                      <CartesianGrid strokeDasharray="3 3" stroke="var(--border-subtle)" />
                      <XAxis dataKey="label" tick={{ fontSize: 12, fill: "var(--text-secondary)" }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 12, fill: "var(--text-secondary)" }} />
                      <Tooltip
                        contentStyle={CHART_TOOLTIP_STYLE}
                        itemStyle={{ color: "var(--text-primary)" }}
                        labelStyle={{ color: "var(--text-secondary)" }}
                      />
                      <Bar dataKey="count" name="Tasks" radius={[6, 6, 0, 0]}>
                        <LabelList dataKey="count" position="top" fill="var(--text-primary)" fontSize={12} />
                        {visibleTaskSeries.map((entry) => (
                          <Cell
                            key={entry.label}
                            fill={`url(#task-pat-${entry.seriesIdx})`}
                            stroke={SERIES_COLORS[entry.seriesIdx]}
                            strokeWidth={1.5}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
                <ul className="mt-3 flex flex-wrap gap-2 text-xs text-[var(--text-secondary)]">
                  {taskStatusSeries.map((entry, idx) => {
                    const seriesIdx = idx % SERIES_COLORS.length;
                    const isVisible = !hiddenTaskCategories.includes(entry.label);
                    return (
                      <li key={entry.label}>
                        <button
                          type="button"
                          aria-pressed={isVisible}
                          onClick={() => toggleCategory(entry.label, setHiddenTaskCategories)}
                          className="inline-flex items-center gap-1.5 rounded-[var(--radius-sm)] border border-[var(--border-subtle)] px-2 py-1 text-xs transition-opacity cursor-pointer hover:border-[var(--border-strong)]"
                          style={{ opacity: isVisible ? 1 : 0.45 }}
                          title={`${SERIES_PATTERN_LABELS[seriesIdx]} — click to ${isVisible ? "hide" : "show"}`}
                        >
                          <svg width="12" height="12" aria-hidden="true" className="shrink-0 rounded-xs">
                            <ChartPatternDefs prefix={`task-leg-${seriesIdx}`} />
                            <rect
                              width="12"
                              height="12"
                              rx="2"
                              fill={`url(#task-leg-${seriesIdx}-pat-${seriesIdx})`}
                              stroke={SERIES_COLORS[seriesIdx]}
                              strokeWidth="1"
                            />
                          </svg>
                          <span>
                            {entry.label}: <strong className="tabular-nums text-[var(--text-primary)]">{entry.count}</strong>
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ul>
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
