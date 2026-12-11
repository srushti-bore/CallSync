"use client";

import * as React from "react";
import { Activity, Clock, PhoneCall, Plus, StickyNote } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatDateTime } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  ActivityCreateRequest,
  ActivityResponse,
  TimelineEntry,
} from "@/types/api";

export function CrmTimelineAndActivityPanel({
  entityType,
  entityId,
}: {
  entityType: "account" | "contact" | "lead" | "opportunity";
  entityId: string;
}) {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [timeline, setTimeline] = React.useState<TimelineEntry[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [activityType, setActivityType] = React.useState("call_note");
  const [subject, setSubject] = React.useState("");
  const [body, setBody] = React.useState("");
  const [saving, setSaving] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const loadTimeline = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const items = await bffFetch<TimelineEntry[]>(
          `crm/timeline/${entityType}/${entityId}`,
          { signal }
        );
        if (signal?.aborted) return;
        setTimeline(items ?? []);
      } catch (err) {
        if (signal?.aborted) return;
        setTimeline([]);
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load timeline."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [entityId, entityType]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setTimeline([]);
    void loadTimeline(controller.signal);
    return () => controller.abort();
  }, [loadTimeline, orgSwitchEpoch, user.active_organization_id]);

  async function handleLogActivity(e: React.FormEvent) {
    e.preventDefault();
    if (!subject.trim()) return;
    setSaving(true);
    setError(null);
    try {
      await bffFetch<ActivityResponse, ActivityCreateRequest>("crm/activities", {
        method: "POST",
        body: {
          entity_type: entityType,
          entity_id: entityId,
          activity_type: activityType,
          subject: subject.trim(),
          body: body.trim() || null,
        },
      });
      setSubject("");
      setBody("");
      await loadTimeline(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to log activity."
      );
    } finally {
      setSaving(false);
    }
  }

  return (
    <div className="space-y-4">
      {canWrite ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Plus className="h-4 w-4 text-[var(--brand-primary)]" />
              Log Activity or Note
            </CardTitle>
            <CardDescription>
              Recorded in the tenant-scoped CRM timeline via POST /crm/activities.
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleLogActivity} className="space-y-3">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <Label htmlFor="act-type">Activity Type</Label>
                  <NativeSelect
                    id="act-type"
                    value={activityType}
                    onChange={(e) => setActivityType(e.target.value)}
                    className="mt-1"
                  >
                    <option value="call_note">Call Note</option>
                    <option value="meeting">Meeting</option>
                    <option value="email">Email Log</option>
                    <option value="note">Internal Note</option>
                  </NativeSelect>
                </div>
                <div className="sm:col-span-2">
                  <Label htmlFor="act-subject">Subject</Label>
                  <Input
                    id="act-subject"
                    required
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    placeholder="Discussed Q3 onboarding timeline"
                    className="mt-1"
                  />
                </div>
              </div>
              <div>
                <Label htmlFor="act-body">Details</Label>
                <Textarea
                  id="act-body"
                  value={body}
                  onChange={(e) => setBody(e.target.value)}
                  placeholder="Key takeaways or customer confirmation notes…"
                  className="mt-1"
                />
              </div>
              <div className="flex justify-end">
                <Button type="submit" size="sm" disabled={saving}>
                  {saving ? "Saving…" : "Log activity"}
                </Button>
              </div>
            </form>
          </CardContent>
        </Card>
      ) : null}

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2 text-sm">
            <Activity className="h-4 w-4 text-[var(--brand-primary)]" />
            Unified Activity &amp; Recording Timeline
          </CardTitle>
        </CardHeader>
        <CardContent>
          {error ? (
            <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
          ) : loading ? (
            <p className="text-xs text-[var(--text-muted)]">Loading timeline…</p>
          ) : timeline.length === 0 ? (
            <p className="text-xs text-[var(--text-muted)]">
              No activities, tasks, or linked calls recorded yet.
            </p>
          ) : (
            <ol className="space-y-3">
              {timeline.map((item) => (
                <li
                  key={`${item.kind}-${item.id}`}
                  className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface-muted)]/60 p-3"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      {item.kind.includes("recording") ? (
                        <PhoneCall className="h-3.5 w-3.5 text-[var(--brand-primary)]" />
                      ) : (
                        <StickyNote className="h-3.5 w-3.5 text-[var(--text-secondary)]" />
                      )}
                      <Badge variant="neutral">{item.kind}</Badge>
                      <span className="text-xs font-semibold text-[var(--text-primary)]">
                        {item.title || "Timeline event"}
                      </span>
                    </div>
                    <span className="flex items-center gap-1 tabular-nums text-xs text-[var(--text-muted)]">
                      <Clock className="h-3 w-3" />
                      {formatDateTime(item.timestamp)}
                    </span>
                  </div>
                  {item.summary ? (
                    <p className="mt-1.5 text-xs text-[var(--text-secondary)]">
                      {item.summary}
                    </p>
                  ) : null}
                </li>
              ))}
            </ol>
          )}
        </CardContent>
      </Card>
    </div>
  );
}
