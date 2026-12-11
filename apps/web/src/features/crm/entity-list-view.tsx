"use client";

import * as React from "react";
import Link from "next/link";
import { Archive, ChevronRight, Plus } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent } from "@/components/ui/dialog";
import { EmptyState, Skeleton } from "@/components/ui/empty-state";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import {
  DataTable,
  TableCell,
  TableHead,
  TableHeaderCell,
  TableRow,
} from "@/components/ui/table";
import { CustomFieldsInputs } from "@/features/crm/custom-fields-editor";
import {
  CRM_ENTITY_CONFIGS,
  type DirectoryEntityKey,
} from "@/features/crm/entity-config";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import { useSessionContext } from "@/lib/organization-context/provider";
import { canAccessCrmWrite } from "@/lib/permissions";
import type {
  AccountCreateRequest,
  ContactCreateRequest,
  CustomFieldResponse,
  LeadCreateRequest,
} from "@/types/api";

type CrmRecordRow = {
  id: string;
  archived_at?: string | null;
  custom_fields?: Record<string, unknown>;
  [key: string]: unknown;
};

export function CrmDirectoryView({ entityKey }: { entityKey: DirectoryEntityKey }) {
  const cfg = CRM_ENTITY_CONFIGS[entityKey];
  const { user, orgSwitchEpoch } = useSessionContext();
  const canWrite = canAccessCrmWrite(user.permissions);

  const [rows, setRows] = React.useState<CrmRecordRow[]>([]);
  const [customFields, setCustomFields] = React.useState<CustomFieldResponse[]>([]);
  const [loading, setLoading] = React.useState(true);
  const [error, setError] = React.useState<string | null>(null);
  const [includeArchived, setIncludeArchived] = React.useState(false);

  const [createOpen, setCreateOpen] = React.useState(false);
  const [formValues, setFormValues] = React.useState<Record<string, string>>({});
  const [customValues, setCustomValues] = React.useState<Record<string, unknown>>({});
  const [allowDuplicate, setAllowDuplicate] = React.useState(false);
  const [duplicateConflict, setDuplicateConflict] = React.useState<string | null>(null);
  const [creating, setCreating] = React.useState(false);
  const actionAbortRef = React.useRef<AbortController | null>(null);

  const loadData = React.useCallback(
    async (signal?: AbortSignal) => {
      setLoading(true);
      setError(null);
      try {
        const [listRes, cfRes] = await Promise.all([
          bffFetch<CrmRecordRow[]>(
            `crm/${cfg.apiSegment}?limit=50&offset=0&include_archived=${includeArchived}`,
            { signal }
          ),
          bffFetch<CustomFieldResponse[]>(
            `crm/custom-fields?entity_type=${entityKey}`,
            { signal }
          ),
        ]);
        if (signal?.aborted) return;
        setRows(listRes ?? []);
        setCustomFields(cfRes ?? []);
      } catch (err) {
        if (signal?.aborted) return;
        setRows([]);
        setCustomFields([]);
        setError(
          err instanceof ApiClientError
            ? err.message
            : `Failed to load ${cfg.pluralLabel.toLowerCase()}.`
        );
      } finally {
        if (!signal?.aborted) {
          setLoading(false);
        }
      }
    },
    [cfg.apiSegment, cfg.pluralLabel, entityKey, includeArchived]
  );

  React.useEffect(() => {
    const controller = new AbortController();
    actionAbortRef.current?.abort();
    actionAbortRef.current = controller;
    setRows([]);
    setCustomFields([]);
    void loadData(controller.signal);
    return () => controller.abort();
  }, [loadData, orgSwitchEpoch, user.active_organization_id]);

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    setCreating(true);
    setDuplicateConflict(null);
    setError(null);

    const payload: Record<string, unknown> = {
      allow_duplicate: allowDuplicate,
      custom_fields: customValues,
    };
    for (const field of cfg.fields) {
      const raw = (formValues[field.key] ?? "").trim();
      if (raw) {
        payload[field.key] = raw;
      }
    }

    try {
      if (entityKey === "account") {
        await bffFetch<CrmRecordRow, AccountCreateRequest>(`crm/${cfg.apiSegment}`, {
          method: "POST",
          body: payload as unknown as AccountCreateRequest,
        });
      } else if (entityKey === "contact") {
        await bffFetch<CrmRecordRow, ContactCreateRequest>(`crm/${cfg.apiSegment}`, {
          method: "POST",
          body: payload as unknown as ContactCreateRequest,
        });
      } else {
        await bffFetch<CrmRecordRow, LeadCreateRequest>(`crm/${cfg.apiSegment}`, {
          method: "POST",
          body: payload as unknown as LeadCreateRequest,
        });
      }
      setCreateOpen(false);
      setFormValues({});
      setCustomValues({});
      setAllowDuplicate(false);
      await loadData(actionAbortRef.current?.signal);
    } catch (err) {
      if (err instanceof ApiClientError && err.status === 409) {
        setDuplicateConflict(
          err.message || "Potential duplicate record detected. Review before overriding."
        );
      } else {
        setError(
          err instanceof ApiClientError
            ? err.message
            : `Failed to create ${cfg.singularLabel.toLowerCase()}.`
        );
      }
    } finally {
      setCreating(false);
    }
  }

  const tableFields = cfg.fields.filter((f) => f.showInTable);

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight text-[var(--text-primary)]">
            {cfg.pluralLabel}
          </h1>
          <p className="mt-1 text-xs text-[var(--text-muted)]">
            Scoped CRM directory for your active organization.
          </p>
        </div>

        <div className="flex items-center gap-3">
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
              New {cfg.singularLabel}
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
        <div className="space-y-2">
          <Skeleton className="h-10 w-full" />
          <Skeleton className="h-14 w-full" />
          <Skeleton className="h-14 w-full" />
        </div>
      ) : rows.length === 0 ? (
        <EmptyState
          title={`No ${cfg.pluralLabel.toLowerCase()} in this view`}
          description={`Create your first ${cfg.singularLabel.toLowerCase()} or adjust the archived filter.`}
          action={
            canWrite ? (
              <Button onClick={() => setCreateOpen(true)}>
                <Plus className="h-4 w-4" />
                Create {cfg.singularLabel}
              </Button>
            ) : undefined
          }
        />
      ) : (
        <DataTable>
          <TableHead>
            <tr>
              {tableFields.map((f) => (
                <TableHeaderCell key={f.key}>{f.label}</TableHeaderCell>
              ))}
              <TableHeaderCell>Record State</TableHeaderCell>
              <TableHeaderCell className="text-right">Details</TableHeaderCell>
            </tr>
          </TableHead>
          <tbody>
            {rows.map((row) => {
              const archived = Boolean(row.archived_at);
              return (
                <TableRow key={row.id}>
                  {tableFields.map((f, idx) => {
                    const val = row[f.key];
                    return (
                      <TableCell
                        key={f.key}
                        className={idx === 0 ? "font-medium" : "text-[var(--text-secondary)]"}
                      >
                        {f.key === "status" && val ? (
                          <Badge variant="brand">{String(val)}</Badge>
                        ) : val ? (
                          String(val)
                        ) : (
                          "—"
                        )}
                      </TableCell>
                    );
                  })}
                  <TableCell>
                    {archived ? (
                      <Badge variant="warning">
                        <Archive className="h-3 w-3" />
                        Archived
                      </Badge>
                    ) : (
                      <Badge variant="positive">Active</Badge>
                    )}
                  </TableCell>
                  <TableCell className="text-right">
                    <Link
                      href={`/crm/${cfg.routeSegment}/${row.id}`}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
                    >
                      Inspect
                      <ChevronRight className="h-3.5 w-3.5" />
                    </Link>
                  </TableCell>
                </TableRow>
              );
            })}
          </tbody>
        </DataTable>
      )}

      <Dialog open={createOpen} onOpenChange={setCreateOpen}>
        <DialogContent
          title={`Create ${cfg.singularLabel}`}
          description={`Saves a new ${cfg.singularLabel.toLowerCase()} in the current active organization.`}
        >
          <form onSubmit={handleCreate} className="space-y-3.5">
            {cfg.fields.map((field) => (
              <div key={field.key}>
                <Label htmlFor={`create-${field.key}`}>
                  {field.label}
                  {field.required ? " *" : ""}
                </Label>
                {field.type === "select" ? (
                  <NativeSelect
                    id={`create-${field.key}`}
                    value={formValues[field.key] ?? field.options?.[0] ?? ""}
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
                    id={`create-${field.key}`}
                    type={field.type ?? "text"}
                    required={field.required}
                    placeholder={field.placeholder}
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
            />

            {duplicateConflict ? (
              <div className="rounded-[var(--radius-md)] border border-[var(--status-warning-border)] bg-[var(--status-warning-bg)] p-3 text-xs text-[var(--status-warning-text)]">
                <p className="font-medium">{duplicateConflict}</p>
                <label className="mt-2 flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={allowDuplicate}
                    onChange={(e) => setAllowDuplicate(e.target.checked)}
                    className="h-4 w-4 accent-[var(--brand-primary)]"
                  />
                  Confirm creation anyway (allow duplicate)
                </label>
              </div>
            ) : null}

            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setCreateOpen(false)}>
                Cancel
              </Button>
              <Button type="submit" disabled={creating}>
                {creating ? "Creating…" : `Create ${cfg.singularLabel}`}
              </Button>
            </div>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
