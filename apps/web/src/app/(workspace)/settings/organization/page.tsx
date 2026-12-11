"use client";

import * as React from "react";
import { Building2, Clock, Save, ShieldCheck } from "lucide-react";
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
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatDateTime } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { hasPermission } from "@/lib/permissions";
import type {
  OrganizationResponse,
  RetentionPolicyRequest,
  RetentionPolicyResponse,
  SupportGrantApproveRequest,
  SupportGrantResponse,
  UpdateOrganizationRequest,
} from "@/types/api";

export default function OrganizationSettingsPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canUpdateOrg = hasPermission(user.permissions, "org:update");

  const [org, setOrg] = React.useState<OrganizationResponse | null>(null);
  const [name, setName] = React.useState("");
  const [industryType, setIndustryType] = React.useState("");

  const [retentionDays, setRetentionDays] = React.useState("365");
  const [autoDelete, setAutoDelete] = React.useState(false);

  const [grants, setGrants] = React.useState<SupportGrantResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const load = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const orgData = await bffFetch<OrganizationResponse>(
          "organizations/current",
          { signal }
        );
        if (signal?.aborted) return;
        setOrg(orgData);
        setName(orgData.name);
        setIndustryType(orgData.industry_type ?? "general_b2b");

        if (canUpdateOrg) {
          try {
            const grantList = await bffFetch<SupportGrantResponse[]>(
              "support-access-grants",
              { signal }
            );
            if (!signal?.aborted) setGrants(grantList ?? []);
          } catch {
            if (!signal?.aborted) setGrants([]);
          }
        }
      } catch (err) {
        if (signal?.aborted) return;
        setOrg(null);
        setGrants([]);
        setError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to load organization settings."
        );
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [canUpdateOrg]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setOrg(null);
    setName("");
    setIndustryType("");
    setRetentionDays("365");
    setAutoDelete(false);
    setGrants([]);
    void load(controller.signal);
    return () => controller.abort();
  }, [load, orgSwitchEpoch, user.active_organization_id]);

  async function handleSaveOrg(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      const updated = await bffFetch<OrganizationResponse, UpdateOrganizationRequest>(
        "organizations/current",
        {
          method: "PATCH",
          body: {
            name: name.trim(),
            industry_type: industryType.trim() || null,
          },
        }
      );
      setOrg(updated);
      setNotice("Organization profile updated.");
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to save organization settings."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleSaveRetention(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);
    try {
      await bffFetch<RetentionPolicyResponse, RetentionPolicyRequest>(
        "recordings/retention-policy",
        {
        method: "PUT",
        body: {
          retention_days: Number(retentionDays),
          auto_delete_enabled: autoDelete,
        },
      });
      setNotice("Recording retention policy saved.");
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to save retention policy."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleGrantAction(
    grantId: string,
    action: "approve" | "reject" | "revoke"
  ) {
    setError(null);
    setNotice(null);
    try {
      if (action === "approve") {
        await bffFetch<SupportGrantResponse, SupportGrantApproveRequest>(
          `support-access-grants/${grantId}/approve`,
          { method: "POST", body: { duration_minutes: 60 } }
        );
      } else {
        await bffFetch<SupportGrantResponse>(
          `support-access-grants/${grantId}/${action}`,
          { method: "POST" }
        );
      }
      setNotice(`Support grant ${action}d.`);
      await load(actionAbortRef.current?.signal);
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : `Failed to ${action} support grant.`
      );
    }
  }

  if (loading) return <Skeleton className="h-64 w-full" />;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Organization &amp; Retention Governance
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Tenant configuration, recording retention windows, and owner-approved support access grants.
        </p>
      </div>

      {error ? (
        <div
          role="alert"
          className="rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-4 py-3 text-xs text-[var(--status-negative-text)]"
        >
          {error}
        </div>
      ) : null}
      {notice ? (
        <div className="rounded-[var(--radius-md)] border border-[var(--status-positive-border)] bg-[var(--status-positive-bg)] px-4 py-3 text-xs text-[var(--status-positive-text)]">
          {notice}
        </div>
      ) : null}

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Building2 className="h-4 w-4 text-[var(--brand-primary)]" />
              Organization Profile
            </CardTitle>
            <CardDescription>
              Slug: <span className="font-mono">{org?.slug}</span> • Status:{" "}
              <strong>{org?.status}</strong>
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveOrg} className="space-y-3.5">
              <div>
                <Label htmlFor="org-name">Organization Name</Label>
                <Input
                  id="org-name"
                  required
                  disabled={!canUpdateOrg}
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  className="mt-1"
                />
              </div>
              <div>
                <Label htmlFor="org-ind">Industry Context</Label>
                <Input
                  id="org-ind"
                  disabled={!canUpdateOrg}
                  value={industryType}
                  onChange={(e) => setIndustryType(e.target.value)}
                  className="mt-1"
                />
              </div>
              {canUpdateOrg ? (
                <Button type="submit" size="sm" disabled={saving}>
                  <Save className="h-4 w-4" />
                  Save Organization
                </Button>
              ) : null}
            </form>
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <Clock className="h-4 w-4 text-[var(--brand-primary)]" />
              Recording Retention Policy
            </CardTitle>
            <CardDescription>
              Governs automatic expiry eligibility (recordings on Legal Hold are never deleted).
            </CardDescription>
          </CardHeader>
          <CardContent>
            <form onSubmit={handleSaveRetention} className="space-y-3.5">
              <div>
                <Label htmlFor="ret-days">Retention Window (days)</Label>
                <Input
                  id="ret-days"
                  type="number"
                  min={1}
                  max={3650}
                  disabled={!canUpdateOrg}
                  value={retentionDays}
                  onChange={(e) => setRetentionDays(e.target.value)}
                  className="mt-1"
                />
              </div>
              <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                <input
                  type="checkbox"
                  disabled={!canUpdateOrg}
                  checked={autoDelete}
                  onChange={(e) => setAutoDelete(e.target.checked)}
                  className="h-4 w-4 accent-[var(--brand-primary)]"
                />
                Enable automatic expiry cleanup when retention window elapses
              </label>
              {canUpdateOrg ? (
                <Button type="submit" size="sm" disabled={saving}>
                  Save Retention Policy
                </Button>
              ) : null}
            </form>
          </CardContent>
        </Card>
      </div>

      {/* ADM-001 Support Access Grants */}
      {canUpdateOrg ? (
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <ShieldCheck className="h-4 w-4 text-[var(--brand-primary)]" />
              Platform Support Access Grants (ADM-001)
            </CardTitle>
            <CardDescription>
              Time-limited, reason-coded tenant support access approvals controlled exclusively by organization administrators.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            {grants.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No platform support access requests for this organization.
              </p>
            ) : (
              grants.map((g) => (
                <div
                  key={g.id}
                  className="flex flex-wrap items-center justify-between gap-3 rounded-[var(--radius-md)] border border-[var(--border-subtle)] p-3 text-xs"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <Badge variant="brand">{g.reason_code}</Badge>
                      <Badge
                        variant={
                          g.status === "approved"
                            ? "positive"
                            : g.status === "pending"
                              ? "warning"
                              : "neutral"
                        }
                      >
                        {g.status}
                      </Badge>
                      <span className="tabular-nums text-xs text-[var(--text-muted)]">
                        {g.requested_duration_minutes} min
                      </span>
                    </div>
                    <p className="mt-1 text-[var(--text-primary)]">{g.reason_detail}</p>
                    {g.expires_at ? (
                      <p className="mt-0.5 text-xs text-[var(--text-muted)]">
                        Expires: {formatDateTime(g.expires_at)}
                      </p>
                    ) : null}
                  </div>
                  <div className="flex items-center gap-2">
                    {g.status === "pending" ? (
                      <>
                        <Button
                          size="sm"
                          variant="soft"
                          onClick={() => void handleGrantAction(g.id, "approve")}
                        >
                          Approve
                        </Button>
                        <Button
                          size="sm"
                          variant="danger"
                          onClick={() => void handleGrantAction(g.id, "reject")}
                        >
                          Reject
                        </Button>
                      </>
                    ) : null}
                    {g.status === "approved" ? (
                      <Button
                        size="sm"
                        variant="danger"
                        onClick={() => void handleGrantAction(g.id, "revoke")}
                      >
                        Revoke Now
                      </Button>
                    ) : null}
                  </div>
                </div>
              ))
            )}
          </CardContent>
        </Card>
      ) : null}
    </div>
  );
}
