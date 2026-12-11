"use client";

import * as React from "react";
import { GitMerge, Plus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmMerge, hasPermission } from "@/lib/permissions";
import type {
  CustomFieldCreateRequest,
  CustomFieldResponse,
  MergeLineageResponse,
  MergeRecordsRequest,
} from "@/types/api";

export default function MergeAndCustomFieldsPage() {
  const { user, orgSwitchEpoch } = useSessionContext();
  const canMerge = canAccessCrmMerge(user.permissions);
  const canConfigureFields = hasPermission(user.permissions, "org:update");

  // Merge state
  const [entityType, setEntityType] = React.useState<"account" | "contact" | "lead">(
    "contact"
  );
  const [sourceId, setSourceId] = React.useState("");
  const [targetId, setTargetId] = React.useState("");
  const [merging, setMerging] = React.useState(false);
  const [mergeResult, setMergeResult] = React.useState<MergeLineageResponse | null>(
    null
  );
  const [mergeError, setMergeError] = React.useState<string | null>(null);

  // Custom fields state
  const [fields, setFields] = React.useState<CustomFieldResponse[]>([]);
  const [cfEntity, setCfEntity] = React.useState("lead");
  const [cfKey, setCfKey] = React.useState("");
  const [cfLabel, setCfLabel] = React.useState("");
  const [cfType, setCfType] = React.useState("text");
  const [cfRequired, setCfRequired] = React.useState(false);
  const [cfSaving, setCfSaving] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const loadCustomFields = React.useCallback(async (signal?: AbortSignal) => {
    try {
      const list = await bffFetch<CustomFieldResponse[]>("crm/custom-fields", {
        signal,
      });
      if (signal?.aborted) return;
      setFields(list ?? []);
    } catch {
      if (!signal?.aborted) setFields([]);
    }
  }, []);

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setFields([]);
    setMergeResult(null);
    void loadCustomFields(controller.signal);
    return () => controller.abort();
  }, [loadCustomFields, orgSwitchEpoch, user.active_organization_id]);

  async function handleMerge(e: React.FormEvent) {
    e.preventDefault();
    setMerging(true);
    setMergeError(null);
    setMergeResult(null);
    try {
      const lineage = await bffFetch<MergeLineageResponse, MergeRecordsRequest>(
        "crm/merge",
        {
        method: "POST",
        body: {
          entity_type: entityType,
          source_id: sourceId.trim(),
          target_id: targetId.trim(),
        },
      });
      setMergeResult(lineage);
      setSourceId("");
      setTargetId("");
    } catch (err) {
      setMergeError(
        err instanceof ApiClientError ? err.message : "Record merge failed."
      );
    } finally {
      setMerging(false);
    }
  }

  async function handleCreateField(e: React.FormEvent) {
    e.preventDefault();
    setCfSaving(true);
    try {
      await bffFetch<CustomFieldResponse, CustomFieldCreateRequest>(
        "crm/custom-fields",
        {
        method: "POST",
        body: {
          entity_type: cfEntity,
          field_key: cfKey.trim(),
          label: cfLabel.trim(),
          field_type: cfType,
          is_required: cfRequired,
          options: [],
        },
      });
      setCfKey("");
      setCfLabel("");
      setCfRequired(false);
      await loadCustomFields(actionAbortRef.current?.signal);
    } catch (err) {
      setMergeError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to create custom field."
      );
    } finally {
      setCfSaving(false);
    }
  }

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">
          Duplicate Merge &amp; Custom CRM Schema
        </h1>
        <p className="mt-1 text-xs text-[var(--text-muted)]">
          Explicit review-driven record merge with preserved lineage (never silent overwrite) and tenant custom fields.
        </p>
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2 text-sm">
              <GitMerge className="h-4 w-4 text-[var(--brand-primary)]" />
              Controlled Record Merge
            </CardTitle>
            <CardDescription>
              Archives the source record into the surviving target record and logs MergeLineage.
            </CardDescription>
          </CardHeader>
          <CardContent>
            {!canMerge ? (
              <p className="text-xs text-[var(--text-muted)]">
                Requires <code className="font-mono">crm:merge</code> permission.
              </p>
            ) : (
              <form onSubmit={handleMerge} className="space-y-3.5">
                <div>
                  <Label htmlFor="m-type">Entity Type</Label>
                  <NativeSelect
                    id="m-type"
                    value={entityType}
                    onChange={(e) =>
                      setEntityType(
                        e.target.value as "account" | "contact" | "lead"
                      )
                    }
                    className="mt-1"
                  >
                    <option value="account">Account</option>
                    <option value="contact">Contact</option>
                    <option value="lead">Lead</option>
                  </NativeSelect>
                </div>
                <div>
                  <Label htmlFor="m-source">Source Record UUID (archived)</Label>
                  <Input
                    id="m-source"
                    required
                    value={sourceId}
                    onChange={(e) => setSourceId(e.target.value)}
                    placeholder="Duplicate record UUID"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                <div>
                  <Label htmlFor="m-target">Target Record UUID (surviving)</Label>
                  <Input
                    id="m-target"
                    required
                    value={targetId}
                    onChange={(e) => setTargetId(e.target.value)}
                    placeholder="Primary record UUID"
                    className="mt-1 font-mono text-xs"
                  />
                </div>
                {mergeError ? (
                  <p className="text-xs text-[var(--status-negative-text)]">
                    {mergeError}
                  </p>
                ) : null}
                {mergeResult ? (
                  <div className="rounded-[var(--radius-md)] border border-[var(--status-positive-border)] bg-[var(--status-positive-bg)] p-3 text-xs text-[var(--status-positive-text)]">
                    Merged cleanly. Lineage ID:{" "}
                    <span className="font-mono">{mergeResult.id}</span>
                  </div>
                ) : null}
                <Button type="submit" disabled={merging}>
                  {merging ? "Merging…" : "Execute controlled merge"}
                </Button>
              </form>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle className="text-sm">Organization Custom Fields</CardTitle>
            <CardDescription>
              Configured industry fields rendered dynamically on CRM record forms.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-4">
            {fields.length === 0 ? (
              <p className="text-xs text-[var(--text-muted)]">
                No custom fields defined for this organization yet.
              </p>
            ) : (
              <ul className="space-y-2 text-xs">
                {fields.map((f) => (
                  <li
                    key={f.id}
                    className="flex items-center justify-between rounded-[var(--radius-sm)] border border-[var(--border-subtle)] px-3 py-2"
                  >
                    <div>
                      <span className="font-medium text-[var(--text-primary)]">
                        {f.label}
                      </span>{" "}
                      <span className="font-mono text-xs text-[var(--text-muted)]">
                        ({f.field_key})
                      </span>
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Badge variant="brand">{f.entity_type}</Badge>
                      <Badge variant="neutral">{f.field_type}</Badge>
                    </div>
                  </li>
                ))}
              </ul>
            )}

            {canConfigureFields ? (
              <form
                onSubmit={handleCreateField}
                className="space-y-3 border-t border-[var(--border-subtle)] pt-4"
              >
                <p className="text-xs font-semibold text-[var(--text-secondary)]">
                  Add Custom Field
                </p>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label htmlFor="cf-entity">Entity</Label>
                    <NativeSelect
                      id="cf-entity"
                      value={cfEntity}
                      onChange={(e) => setCfEntity(e.target.value)}
                      className="mt-1"
                    >
                      <option value="account">Account</option>
                      <option value="contact">Contact</option>
                      <option value="lead">Lead</option>
                      <option value="opportunity">Opportunity</option>
                    </NativeSelect>
                  </div>
                  <div>
                    <Label htmlFor="cf-type">Type</Label>
                    <NativeSelect
                      id="cf-type"
                      value={cfType}
                      onChange={(e) => setCfType(e.target.value)}
                      className="mt-1"
                    >
                      <option value="text">Text</option>
                      <option value="number">Number</option>
                      <option value="boolean">Boolean</option>
                    </NativeSelect>
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div>
                    <Label htmlFor="cf-key">Field Key *</Label>
                    <Input
                      id="cf-key"
                      required
                      value={cfKey}
                      onChange={(e) => setCfKey(e.target.value)}
                      placeholder="gst_number"
                      className="mt-1 font-mono text-xs"
                    />
                  </div>
                  <div>
                    <Label htmlFor="cf-label">Label *</Label>
                    <Input
                      id="cf-label"
                      required
                      value={cfLabel}
                      onChange={(e) => setCfLabel(e.target.value)}
                      placeholder="GSTIN"
                      className="mt-1"
                    />
                  </div>
                </div>
                <label className="flex items-center gap-2 text-xs text-[var(--text-secondary)]">
                  <input
                    type="checkbox"
                    checked={cfRequired}
                    onChange={(e) => setCfRequired(e.target.checked)}
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Required field
                </label>
                <Button type="submit" size="sm" disabled={cfSaving}>
                  <Plus className="h-4 w-4" />
                  {cfSaving ? "Adding…" : "Add Custom Field"}
                </Button>
              </form>
            ) : null}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}
