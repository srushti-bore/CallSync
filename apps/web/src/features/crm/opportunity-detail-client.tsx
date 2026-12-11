"use client";

import * as React from "react";
import { Archive, ArchiveRestore, ArrowLeft, Save } from "lucide-react";
import Link from "next/link";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Skeleton } from "@/components/ui/empty-state";
import { Input, Label } from "@/components/ui/input";
import { CustomFieldsInputs } from "@/features/crm/custom-fields-editor";
import { CrmTimelineAndActivityPanel } from "@/features/crm/timeline-activities";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatCurrency } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  CustomFieldResponse,
  OpportunityResponse,
  OpportunityUpdateRequest,
} from "@/types/api";

export function OpportunityDetailClient({
  opportunityId,
}: {
  opportunityId: string;
}) {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [opp, setOpp] = React.useState<OpportunityResponse | null>(null);
  const [customFields, setCustomFields] = React.useState<CustomFieldResponse[]>([]);
  const [title, setTitle] = React.useState("");
  const [amount, setAmount] = React.useState("");
  const [currency, setCurrency] = React.useState("INR");
  const [expectedCloseDate, setExpectedCloseDate] = React.useState("");
  const [accountId, setAccountId] = React.useState("");
  const [primaryContactId, setPrimaryContactId] = React.useState("");
  const [customValues, setCustomValues] = React.useState<Record<string, unknown>>({});

  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const load = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [rec, cf] = await Promise.all([
          bffFetch<OpportunityResponse>(
            `crm/opportunities/${opportunityId}?include_archived=true`,
            { signal }
          ),
          bffFetch<CustomFieldResponse[]>(
            "crm/custom-fields?entity_type=opportunity",
            { signal }
          ),
        ]);
        if (signal?.aborted) return;
        setOpp(rec);
        setCustomFields(cf ?? []);
        setTitle(rec.title);
        setAmount(rec.amount ?? "");
        setCurrency(rec.currency ?? "INR");
        setExpectedCloseDate(
          rec.expected_close_date ? rec.expected_close_date.slice(0, 10) : ""
        );
        setAccountId(rec.account_id ?? "");
        setPrimaryContactId(rec.primary_contact_id ?? "");
        setCustomValues(rec.custom_fields ?? {});
      } catch (err) {
        if (signal?.aborted) return;
        setOpp(null);
        setCustomFields([]);
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load opportunity."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [opportunityId]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    setOpp(null);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await bffFetch<OpportunityResponse, OpportunityUpdateRequest>(
        `crm/opportunities/${opportunityId}`,
        {
          method: "PATCH",
          body: {
            title: title.trim(),
            amount: amount.trim() ? Number(amount) : null,
            currency: currency.trim() || "INR",
            expected_close_date: expectedCloseDate || null,
            account_id: accountId.trim() || null,
            primary_contact_id: primaryContactId.trim() || null,
            custom_fields: customValues,
          },
        }
      );
      setOpp(updated);
      setNotice("Opportunity saved.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to update deal.");
    } finally {
      setSaving(false);
    }
  }

  async function toggleArchive() {
    if (!opp) return;
    setSaving(true);
    const action = opp.archived_at ? "unarchive" : "archive";
    try {
      const updated = await bffFetch<OpportunityResponse>(
        `crm/opportunities/${opportunityId}/${action}`,
        { method: "POST" }
      );
      setOpp(updated);
      setNotice(action === "archive" ? "Opportunity archived." : "Opportunity restored.");
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Action failed.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) return <Skeleton className="h-64 w-full" />;
  if (!opp) {
    return (
      <p className="text-sm text-[var(--status-negative-text)]">
        {error || "Opportunity not found."}
      </p>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            href="/crm/opportunities"
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Pipeline
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-tight">{opp.title}</h1>
            <Badge variant="brand">{opp.status}</Badge>
            <Badge variant="neutral">
              {formatCurrency(opp.amount, opp.currency ?? "INR")}
            </Badge>
          </div>
          {opp.lost_reason ? (
            <p className="mt-1 text-xs text-[var(--status-negative-text)]">
              Lost reason: {opp.lost_reason}
            </p>
          ) : null}
        </div>
        {canWrite ? (
          <Button variant="secondary" disabled={saving} onClick={() => void toggleArchive()}>
            {opp.archived_at ? (
              <>
                <ArchiveRestore className="h-4 w-4" />
                Unarchive
              </>
            ) : (
              <>
                <Archive className="h-4 w-4" />
                Archive
              </>
            )}
          </Button>
        ) : null}
      </div>

      {error ? <p className="text-xs text-[var(--status-negative-text)]">{error}</p> : null}
      {notice ? <p className="text-xs text-[var(--status-positive-text)]">{notice}</p> : null}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">Opportunity Fields</CardTitle>
              <CardDescription>PATCH /crm/opportunities/{opp.id}</CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSave} className="space-y-3.5">
                <div>
                  <Label htmlFor="oppd-title">Title</Label>
                  <Input
                    id="oppd-title"
                    disabled={!canWrite}
                    required
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    className="mt-1"
                  />
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label htmlFor="oppd-amount">Amount</Label>
                    <Input
                      id="oppd-amount"
                      disabled={!canWrite}
                      type="number"
                      step="0.01"
                      value={amount}
                      onChange={(e) => setAmount(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                  <div>
                    <Label htmlFor="oppd-curr">Currency</Label>
                    <Input
                      id="oppd-curr"
                      disabled={!canWrite}
                      value={currency}
                      onChange={(e) => setCurrency(e.target.value)}
                      className="mt-1"
                    />
                  </div>
                </div>
                <div>
                  <Label htmlFor="oppd-close">Expected Close Date</Label>
                  <Input
                    id="oppd-close"
                    disabled={!canWrite}
                    type="date"
                    value={expectedCloseDate}
                    onChange={(e) => setExpectedCloseDate(e.target.value)}
                    className="mt-1"
                  />
                </div>
                <div>
                  <Label htmlFor="oppd-acc">Account UUID</Label>
                  <Input
                    id="oppd-acc"
                    disabled={!canWrite}
                    value={accountId}
                    onChange={(e) => setAccountId(e.target.value)}
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <div>
                  <Label htmlFor="oppd-con">Primary Contact UUID</Label>
                  <Input
                    id="oppd-con"
                    disabled={!canWrite}
                    value={primaryContactId}
                    onChange={(e) => setPrimaryContactId(e.target.value)}
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <CustomFieldsInputs
                  definitions={customFields}
                  values={customValues}
                  onChange={setCustomValues}
                  disabled={!canWrite}
                />
                {canWrite ? (
                  <div className="flex justify-end pt-2">
                    <Button type="submit" disabled={saving}>
                      <Save className="h-4 w-4" />
                      {saving ? "Saving…" : "Save changes"}
                    </Button>
                  </div>
                ) : null}
              </form>
            </CardContent>
          </Card>
        </div>
        <div className="xl:col-span-7">
          <CrmTimelineAndActivityPanel entityType="opportunity" entityId={opportunityId} />
        </div>
      </div>
    </div>
  );
}
