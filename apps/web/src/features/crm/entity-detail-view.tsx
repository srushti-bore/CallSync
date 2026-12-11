"use client";

import * as React from "react";
import Link from "next/link";
import { Archive, ArchiveRestore, ArrowLeft, Save } from "lucide-react";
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
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { CustomFieldsInputs } from "@/features/crm/custom-fields-editor";
import {
  CRM_ENTITY_CONFIGS,
  type DirectoryEntityKey,
} from "@/features/crm/entity-config";
import { CrmTimelineAndActivityPanel } from "@/features/crm/timeline-activities";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { formatDateTime } from "@/lib/formatting";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  AccountUpdateRequest,
  ContactUpdateRequest,
  CustomFieldResponse,
  LeadUpdateRequest,
} from "@/types/api";

type RecordDetail = {
  id: string;
  archived_at?: string | null;
  custom_fields?: Record<string, unknown>;
  [key: string]: unknown;
};

export function CrmDetailView({
  entityKey,
  recordId,
}: {
  entityKey: DirectoryEntityKey;
  recordId: string;
}) {
  const cfg = CRM_ENTITY_CONFIGS[entityKey];
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [record, setRecord] = React.useState<RecordDetail | null>(null);
  const [customFields, setCustomFields] = React.useState<CustomFieldResponse[]>([]);
  const [formValues, setFormValues] = React.useState<Record<string, string>>({});
  const [customValues, setCustomValues] = React.useState<Record<string, unknown>>({});
  const [allowDuplicate, setAllowDuplicate] = React.useState(false);

  const [loading, setLoading] = React.useState(true);
  const [saving, setSaving] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice, setNotice] = React.useState<string | null>(null);

  const loadRecord = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [rec, cf] = await Promise.all([
          bffFetch<RecordDetail>(
            `crm/${cfg.apiSegment}/${recordId}?include_archived=true`,
            { signal }
          ),
          bffFetch<CustomFieldResponse[]>(
            `crm/custom-fields?entity_type=${entityKey}`,
            { signal }
          ),
        ]);
        if (signal?.aborted) return;
        setRecord(rec);
        setCustomFields(cf ?? []);
        const mapped: Record<string, string> = {};
        for (const f of cfg.fields) {
          const val = rec[f.key];
          mapped[f.key] = val === null || val === undefined ? "" : String(val);
        }
        setFormValues(mapped);
        setCustomValues(rec.custom_fields ?? {});
      } catch (err) {
        if (signal?.aborted) return;
        setRecord(null);
        setCustomFields([]);
        setError(
          err instanceof ApiClientError ? err.message : "Failed to load CRM record."
        );
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [cfg.apiSegment, cfg.fields, entityKey, recordId]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    setRecord(null);
    void loadRecord(controller.signal);
    return () => controller.abort();
  }, [loadRecord, orgSwitchEpoch, user.active_organization_id]);

  async function handleSave(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError(null);
    setNotice(null);

    const payload: Record<string, unknown> = {
      allow_duplicate: allowDuplicate,
      custom_fields: customValues,
    };
    for (const f of cfg.fields) {
      const val = (formValues[f.key] ?? "").trim();
      payload[f.key] = val || null;
    }

    try {
      const updated =
        entityKey === "account"
          ? await bffFetch<RecordDetail, AccountUpdateRequest>(
              `crm/${cfg.apiSegment}/${recordId}`,
              { method: "PATCH", body: payload as unknown as AccountUpdateRequest }
            )
          : entityKey === "contact"
            ? await bffFetch<RecordDetail, ContactUpdateRequest>(
                `crm/${cfg.apiSegment}/${recordId}`,
                { method: "PATCH", body: payload as unknown as ContactUpdateRequest }
              )
            : await bffFetch<RecordDetail, LeadUpdateRequest>(
                `crm/${cfg.apiSegment}/${recordId}`,
                { method: "PATCH", body: payload as unknown as LeadUpdateRequest }
              );
      setRecord(updated);
      setNotice("Record updated.");
      setAllowDuplicate(false);
    } catch (err) {
      setError(
        err instanceof ApiClientError ? err.message : "Unable to save changes."
      );
    } finally {
      setSaving(false);
    }
  }

  async function handleArchiveToggle() {
    if (!record) return;
    setSaving(true);
    setError(null);
    setNotice(null);
    const action = record.archived_at ? "unarchive" : "archive";
    try {
      const updated = await bffFetch<RecordDetail>(
        `crm/${cfg.apiSegment}/${recordId}/${action}`,
        { method: "POST" }
      );
      setRecord(updated);
      setNotice(action === "archive" ? "Record archived." : "Record restored.");
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : `Unable to ${action} record.`
      );
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-56" />
        <Skeleton className="h-64 w-full" />
      </div>
    );
  }

  if (!record) {
    return (
      <div className="space-y-4">
        <Link
          href={`/crm/${cfg.routeSegment}`}
          className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
        >
          <ArrowLeft className="h-3.5 w-3.5" />
          Back to {cfg.pluralLabel}
        </Link>
        <p className="text-sm text-[var(--status-negative-text)]">
          {error || `${cfg.singularLabel} not found or outside your permission scope.`}
        </p>
      </div>
    );
  }

  const title = String(record[cfg.primaryField] ?? cfg.singularLabel);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link
            href={`/crm/${cfg.routeSegment}`}
            className="inline-flex items-center gap-1.5 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to {cfg.pluralLabel}
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-2.5">
            <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
              {title}
            </h1>
            {record.archived_at ? (
              <Badge variant="warning">
                Archived {formatDateTime(String(record.archived_at))}
              </Badge>
            ) : (
              <Badge variant="positive">Active</Badge>
            )}
          </div>
          <p className="mt-1 font-mono text-xs text-[var(--text-muted)]">
            {record.id}
          </p>
        </div>

        {canWrite ? (
          <Button
            variant="secondary"
            disabled={saving}
            onClick={() => void handleArchiveToggle()}
          >
            {record.archived_at ? (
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

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-5">
          <Card>
            <CardHeader>
              <CardTitle className="text-sm">{cfg.singularLabel} Details</CardTitle>
              <CardDescription>
                Changes persist via PATCH /crm/{cfg.apiSegment}/{record.id}.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <form onSubmit={handleSave} className="space-y-3.5">
                {cfg.fields.map((field) => (
                  <div key={field.key}>
                    <Label htmlFor={`edit-${field.key}`}>{field.label}</Label>
                    {field.type === "select" ? (
                      <NativeSelect
                        id={`edit-${field.key}`}
                        disabled={!canWrite}
                        value={formValues[field.key] ?? ""}
                        onChange={(e) =>
                          setFormValues((prev) => ({
                            ...prev,
                            [field.key]: e.target.value,
                          }))
                        }
                        className="mt-1"
                      >
                        {(field.options ?? []).map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </NativeSelect>
                    ) : (
                      <Input
                        id={`edit-${field.key}`}
                        type={field.type ?? "text"}
                        disabled={!canWrite}
                        required={field.required}
                        value={formValues[field.key] ?? ""}
                        onChange={(e) =>
                          setFormValues((prev) => ({
                            ...prev,
                            [field.key]: e.target.value,
                          }))
                        }
                        className="mt-1"
                      />
                    )}
                  </div>
                ))}

                <CustomFieldsInputs
                  definitions={customFields}
                  values={customValues}
                  onChange={setCustomValues}
                  disabled={!canWrite}
                />

                {error && error.toLowerCase().includes("duplicate") ? (
                  <label className="flex items-center gap-2 text-xs text-[var(--status-warning-text)] cursor-pointer">
                    <input
                      type="checkbox"
                      checked={allowDuplicate}
                      onChange={(e) => setAllowDuplicate(e.target.checked)}
                      className="h-4 w-4 accent-[var(--brand-primary)]"
                    />
                    Override duplicate protection on save
                  </label>
                ) : null}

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
          <CrmTimelineAndActivityPanel entityType={entityKey} entityId={recordId} />
        </div>
      </div>
    </div>
  );
}
