"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowRight, ChevronRight, Plus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatCurrency, formatDate } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  OpportunityCreateRequest,
  OpportunityResponse,
  OpportunityStageTransitionRequest,
  PipelineResponse,
  PipelineStageResponse,
} from "@/types/api";

export default function OpportunitiesPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [opportunities, setOpportunities] = React.useState<OpportunityResponse[]>([]);
  const [pipelines, setPipelines] = React.useState<PipelineResponse[]>([]);
  const [selectedPipelineId, setSelectedPipelineId] = React.useState<string>("");
  const [includeArchived, setIncludeArchived] = React.useState(false);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);

  // Create opportunity modal
  const [createOpen, setCreateOpen] = React.useState(false);
  const [title, setTitle] = React.useState("");
  const [amount, setAmount] = React.useState("");
  const [currency, setCurrency] = React.useState("INR");
  const [expectedCloseDate, setExpectedCloseDate] = React.useState("");
  const [accountId, setAccountId] = React.useState("");
  const [creating, setCreating] = React.useState(false);

  // Stage transition modal
  const [stageDialogOpp, setStageDialogOpp] =
    React.useState<OpportunityResponse | null>(null);
  const [targetStageId, setTargetStageId] = React.useState("");
  const [lostReason, setLostReason] = React.useState("");
  const [transitionError, setTransitionError] = React.useState<string | null>(null);
  const [transitioning, setTransitioning] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const loadData = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [oppsRes, pipesRes] = await Promise.all([
          bffFetch<OpportunityResponse[]>(
            `crm/opportunities?limit=50&offset=0&include_archived=${includeArchived}`,
            { signal }
          ),
          bffFetch<PipelineResponse[]>("crm/pipelines", { signal }),
        ]);
        if (signal?.aborted) return;
        const nextPipes = pipesRes ?? [];
        setOpportunities(oppsRes ?? []);
        setPipelines(nextPipes);
        setSelectedPipelineId((currentId) => {
          if (currentId && nextPipes.some((p) => p.id === currentId)) {
            return currentId;
          }
          if (nextPipes.length > 0) {
            const def = nextPipes.find((p) => p.is_default) ?? nextPipes[0];
            return def.id;
          }
          return "";
        });
      } catch (err) {
        if (signal?.aborted) return;
        setOpportunities([]);
        setPipelines([]);
        setSelectedPipelineId("");
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Failed to load opportunities."
        );
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [includeArchived]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setOpportunities([]);
    setPipelines([]);
    setSelectedPipelineId("");
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData, orgSwitchEpoch, user.active_organization_id]);

  const activePipeline =
    pipelines.find((p) => p.id === selectedPipelineId) ?? pipelines[0] ?? null;
  const stages: PipelineStageResponse[] = React.useMemo(
    () =>
      activePipeline
        ? [...activePipeline.stages].sort((a, b) => a.position - b.position)
        : [],
    [activePipeline]
  );

  const scopedOpps = activePipeline
    ? opportunities.filter((o) => o.pipeline_id === activePipeline.id)
    : opportunities;

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      await bffFetch<OpportunityResponse, OpportunityCreateRequest>(
        "crm/opportunities",
        {
        method: "POST",
        body: {
          title: title.trim(),
          amount: amount.trim() ? Number(amount) : null,
          currency: currency || "INR",
          expected_close_date: expectedCloseDate || null,
          account_id: accountId.trim() || null,
          pipeline_id: activePipeline?.id ?? null,
        },
      });
      setCreateOpen(false);
      setTitle("");
      setAmount("");
      setExpectedCloseDate("");
      setAccountId("");
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Failed to create opportunity."
      );
    } finally {
      setCreating(false);
    }
  }

  const targetStageObj = stages.find((s) => s.id === targetStageId);

  async function handleStageTransition(e: React.FormEvent) {
    e.preventDefault();
    if (!stageDialogOpp || !targetStageId) return;
    if (targetStageObj?.requires_lost_reason && !lostReason.trim()) {
      setTransitionError("This stage requires a documented lost reason.");
      return;
    }
    setTransitioning(true);
    setTransitionError(null);
    try {
      await bffFetch<OpportunityResponse, OpportunityStageTransitionRequest>(
        `crm/opportunities/${stageDialogOpp.id}/stage`,
        {
        method: "POST",
        body: {
          to_stage_id: targetStageId,
          lost_reason: targetStageObj?.requires_lost_reason
            ? lostReason.trim()
            : null,
        },
      });
      setStageDialogOpp(null);
      setLostReason("");
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      setTransitionError(
        err instanceof ApiClientError
          ? err.message
          : "Stage transition rejected by backend policy."
      );
    } finally {
      setTransitioning(false);
    }
  }

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            Opportunities &amp; Pipeline
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Paginated workspace board (limit 50/page). Organization-wide stage rollup analytics is deferred per V-04.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          {pipelines.length > 0 ? (
            <NativeSelect
              aria-label="Select pipeline"
              value={selectedPipelineId}
              onChange={(e) => setSelectedPipelineId(e.target.value)}
              className="w-48 text-xs"
            >
              {pipelines.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </NativeSelect>
          ) : null}

          <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)] cursor-pointer select-none">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(e) => setIncludeArchived(e.target.checked)}
              className="h-4 w-4 accent-[var(--brand-primary)]"
            />
            Show archived
          </label>

          {canWrite ? (
            <Button onClick={() => setCreateOpen(true)}>
              <Plus className="h-4 w-4" />
              New Opportunity
            </Button>
          ) : null}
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

      {loading ? (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-3">
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
          <Skeleton className="h-56 w-full" />
        </div>
      ) : stages.length === 0 ? (
        <EmptyState
          title="No configured pipelines found"
          description="Create a CRM pipeline before tracking stage-based opportunities."
        />
      ) : (
        <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
          {stages.map((stage) => {
            const stageDeals = scopedOpps.filter((o) => o.stage_id === stage.id);
            return (
              <Card key={stage.id} className="flex flex-col bg-[var(--bg-surface-muted)]/40">
                <CardHeader className="pb-2">
                  <div className="flex items-center justify-between gap-2">
                    <CardTitle className="text-sm">{stage.name}</CardTitle>
                    <Badge
                      variant={
                        stage.is_won ? "positive" : stage.is_lost ? "negative" : "brand"
                      }
                    >
                      {stageDeals.length}
                    </Badge>
                  </div>
                  {stage.required_fields.length > 0 ? (
                    <CardDescription className="text-xs">
                      Required: {stage.required_fields.join(", ")}
                    </CardDescription>
                  ) : null}
                </CardHeader>
                <CardContent className="flex-1 space-y-2.5 pt-2">
                  {stageDeals.length === 0 ? (
                    <p className="rounded-[var(--radius-md)] border border-dashed border-[var(--border-subtle)] p-4 text-center text-xs text-[var(--text-muted)]">
                      No deals in stage
                    </p>
                  ) : (
                    stageDeals.map((opp) => (
                      <div
                        key={opp.id}
                        className="rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface)] p-3 shadow-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <Link
                            href={`/crm/opportunities/${opp.id}`}
                            className="text-sm font-medium text-[var(--text-primary)] hover:text-[var(--claim-stated-text)] hover:underline"
                          >
                            {opp.title}
                          </Link>
                          <Badge variant={opp.archived_at ? "warning" : "neutral"}>
                            {opp.status}
                          </Badge>
                        </div>
                        <p className="mt-1 tabular-nums text-xs font-semibold text-[var(--text-secondary)]">
                          {formatCurrency(opp.amount, opp.currency ?? "INR")}
                        </p>
                        {opp.expected_close_date ? (
                          <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                            Target close: {formatDate(opp.expected_close_date)}
                          </p>
                        ) : null}
                        <div className="mt-3 flex items-center justify-between border-t border-[var(--border-subtle)] pt-2">
                          {canWrite ? (
                            <button
                              type="button"
                              onClick={() => {
                                setStageDialogOpp(opp);
                                setTargetStageId(opp.stage_id);
                                setLostReason(opp.lost_reason ?? "");
                                setTransitionError(null);
                              }}
                              className="inline-flex items-center gap-1 text-xs font-medium text-[var(--claim-stated-text)] hover:underline cursor-pointer"
                            >
                              Move stage
                              <ArrowRight className="h-3 w-3" />
                            </button>
                          ) : (
                            <span />
                          )}
                          <Link
                            href={`/crm/opportunities/${opp.id}`}
                            className="inline-flex items-center gap-0.5 text-xs text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                          >
                            Open
                            <ChevronRight className="h-3 w-3" />
                          </Link>
                        </div>
                      </div>
                    ))
                  )}
                </CardContent>
              </Card>
            );
          })}
        </div>
      )}

      {/* Create Opportunity Dialog */}
      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent title="New Opportunity" description="Create a deal inside the selected pipeline.">
          <form onSubmit={handleCreate} className="space-y-3.5">
            <div>
              <Label htmlFor="opp-title">Deal title *</Label>
              <Input
                id="opp-title"
                required
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Enterprise Voice Licensing — Q3"
                className="mt-1"
              />
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="opp-amount">Amount</Label>
                <Input
                  id="opp-amount"
                  type="number"
                  min={0}
                  step="0.01"
                  value={amount}
                  onChange={(e) => setAmount(e.target.value)}
                  className="mt-1"
                />
              </div>
              <div>
                <Label htmlFor="opp-currency">Currency</Label>
                <Input
                  id="opp-currency"
                  value={currency}
                  onChange={(e) => setCurrency(e.target.value.toUpperCase())}
                  className="mt-1"
                />
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <Label htmlFor="opp-close">Expected close date</Label>
                <Input
                  id="opp-close"
                  type="date"
                  value={expectedCloseDate}
                  onChange={(e) => setExpectedCloseDate(e.target.value)}
                  className="mt-1"
                />
              </div>
              <div>
                <Label htmlFor="opp-acc">Account UUID (optional)</Label>
                <Input
                  id="opp-acc"
                  value={accountId}
                  onChange={(e) => setAccountId(e.target.value)}
                  className="mt-1 font-mono text-xs"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={creating}>
                {creating ? "Creating…" : "Create Opportunity"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>

      {/* Stage Transition Dialog */}
      <Dialog
        open={Boolean(stageDialogOpp)}
        onOpenChange={(open) => {
          if (!open) setStageDialogOpp(null);
        }}
      >
        <DialogContent
          title={`Move Stage: ${stageDialogOpp?.title ?? ""}`}
          description="Validates required fields and lost reason against backend pipeline rules."
        >
          <form onSubmit={handleStageTransition} className="space-y-3.5">
            <div>
              <Label htmlFor="opp-next-stage">Destination Stage</Label>
              <NativeSelect
                id="opp-next-stage"
                value={targetStageId}
                onChange={(e) => setTargetStageId(e.target.value)}
                className="mt-1"
              >
                {stages.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.name}
                    {s.is_won ? " (Won)" : s.is_lost ? " (Lost)" : ""}
                  </option>
                ))}
              </NativeSelect>
            </div>

            {targetStageObj && targetStageObj.required_fields.length > 0 ? (
              <p className="rounded-[var(--radius-sm)] bg-[var(--status-info-bg)] p-2.5 text-xs text-[var(--status-info-text)]">
                Required deal fields for this stage:{" "}
                <strong>{targetStageObj.required_fields.join(", ")}</strong>. Ensure
                they are saved on the deal before moving.
              </p>
            ) : null}

            {targetStageObj?.requires_lost_reason ? (
              <div>
                <Label htmlFor="opp-lost-reason">Lost reason *</Label>
                <Input
                  id="opp-lost-reason"
                  required
                  value={lostReason}
                  onChange={(e) => setLostReason(e.target.value)}
                  placeholder="Budget deferred / selected competitor"
                  className="mt-1"
                />
              </div>
            ) : null}

            {transitionError ? (
              <p className="text-xs text-[var(--status-negative-text)]">
                {transitionError}
              </p>
            ) : null}

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setStageDialogOpp(null)}>
                Cancel
              </Button>
              <Button type="submit" disabled={transitioning}>
                {transitioning ? "Updating…" : "Confirm transition"}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
