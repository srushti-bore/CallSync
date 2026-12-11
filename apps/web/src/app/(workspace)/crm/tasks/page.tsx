"use client";

import * as React from "react";
import { Plus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect, Textarea } from "@/components/ui/input";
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
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  TaskCreateRequest,
  TaskResponse,
  TaskStatusUpdateRequest,
} from "@/types/api";

export default function TasksPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [tasks, setTasks] = React.useState<TaskResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  const [createOpen, setCreateOpen] = React.useState(false);
  const [title, setTitle] = React.useState("");
  const [description, setDescription] = React.useState("");
  const [dueAt, setDueAt] = React.useState("");
  const [saving, setSaving] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const load = React.useCallback(async (signal?: AbortSignal) => {
    setLoading(true);
    setError(null);
    try {
      const data = await bffFetch<TaskResponse[]>("crm/tasks?limit=50&offset=0", {
        signal,
      });
      if (signal?.aborted) return;
      setTasks(data ?? []);
    } catch (err) {
      if (signal?.aborted) return;
      setTasks([]);
      setError(err instanceof ApiClientError ? err.message : "Failed to load tasks.");
    } finally {
      if (!signal?.aborted) setLoading(false);
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setTasks([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    try {
      await bffFetch<TaskResponse, TaskCreateRequest>("crm/tasks", {
        method: "POST",
        body: {
          title: title.trim(),
          description: description.trim() || null,
          due_at: dueAt ? new Date(dueAt).toISOString() : null,
        },
      });
      setCreateOpen(false);
      setTitle("");
      setDescription("");
      setDueAt("");
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to create task.");
    } finally {
      setSaving(false);
    }
  }

  async function updateStatus(taskId: string, status: string) {
    try {
      const updated = await bffFetch<TaskResponse, TaskStatusUpdateRequest>(
        `crm/tasks/${taskId}`,
        {
        method: "PATCH",
        body: { status },
      });
      setTasks((prev) => prev.map((t) => (t.id === taskId ? updated : t)));
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Failed to update task.");
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Follow-up Tasks</h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Tracks manual CRM tasks and human-accepted AI follow-up suggestions.
          </p>
        </div>
        {canWrite ? (
          <Button onClick={() => setCreateOpen(true)}>
            <Plus className="h-4 w-4" />
            New Task
          </Button>
        ) : null}
      </div>

      {error ? (
        <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
      ) : null}

      {loading ? (
        <Skeleton className="h-48 w-full" />
      ) : tasks.length === 0 ? (
        <EmptyState
          title="No tasks yet"
          description="Create a CRM task or accept an AI-suggested next step after reviewing a call."
        />
      ) : (
        <DataTable>
          <TableHead>
            <tr>
              <TableHeaderCell>Task</TableHeaderCell>
              <TableHeaderCell>Origin</TableHeaderCell>
              <TableHeaderCell>Due Date</TableHeaderCell>
              <TableHeaderCell>Status</TableHeaderCell>
            </tr>
          </TableHead>
          <tbody>
            {tasks.map((task) => (
              <TableRow key={task.id}>
                <TableCell>
                  <p className="font-medium">{task.title}</p>
                  {task.description ? (
                    <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                      {task.description}
                    </p>
                  ) : null}
                </TableCell>
                <TableCell>
                  <Badge variant={task.source.includes("ai") ? "brand" : "neutral"}>
                    {task.source}
                  </Badge>
                </TableCell>
                <TableCell className="tabular-nums text-xs text-[var(--text-secondary)]">
                  {formatDateTime(task.due_at)}
                </TableCell>
                <TableCell>
                  {canWrite ? (
                    <NativeSelect
                      aria-label={`Status for ${task.title}`}
                      value={task.status}
                      onChange={(e) => void updateStatus(task.id, e.target.value)}
                      className="h-8 w-36 text-xs"
                    >
                      <option value="pending">pending</option>
                      <option value="in_progress">in_progress</option>
                      <option value="completed">completed</option>
                    </NativeSelect>
                  ) : (
                    <Badge variant="neutral">{task.status}</Badge>
                  )}
                </TableCell>
              </TableRow>
            ))}
          </tbody>
        </DataTable>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent title="Create CRM Task">
          <form onSubmit={handleCreate} className="space-y-3.5">
            <div>
              <Label htmlFor="task-title">Title *</Label>
              <Input
                id="task-title"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="task-desc">Description</Label>
              <Textarea
                id="task-desc"
                value={description}
                onChange={(e) => setDescription(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="task-due">Due At</Label>
              <Input
                id="task-due"
                type="datetime-local"
                value={dueAt}
                onChange={(e) => setDueAt(e.target.value)}
                className="mt-1"
              />
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={saving}>
                {saving ? "Saving…" : "Create task"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
