"use client";

import * as React from "react";
import { Input, Label, NativeSelect } from "@/components/ui/input";
import type { CustomFieldResponse } from "@/types/api";

export function CustomFieldsInputs({
  definitions,
  values,
  onChange,
  disabled,
}: {
  definitions: CustomFieldResponse[];
  values: Record<string, unknown>;
  onChange: (next: Record<string, unknown>) => void;
  disabled?: boolean;
}) {
  if (definitions.length === 0) return null;

  return (
    <div className="space-y-3 rounded-[var(--radius-md)] border border-[var(--border-subtle)] bg-[var(--bg-surface-muted)]/50 p-3">
      <p className="text-xs font-semibold text-[var(--text-secondary)]">
        Organization Custom Fields
      </p>
      <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
        {definitions.map((field) => {
          const current = values[field.field_key];
          const strVal =
            current === undefined || current === null ? "" : String(current);
          const inputId = `cf-${field.field_key}`;

          return (
            <div key={field.id}>
              <Label htmlFor={inputId}>
                {field.label}
                {field.is_required ? " *" : ""}
              </Label>
              {field.field_type === "boolean" ? (
                <NativeSelect
                  id={inputId}
                  disabled={disabled}
                  value={strVal === "true" ? "true" : strVal === "false" ? "false" : ""}
                  onChange={(e) =>
                    onChange({
                      ...values,
                      [field.field_key]:
                        e.target.value === "" ? null : e.target.value === "true",
                    })
                  }
                  className="mt-1"
                >
                  <option value="">Select…</option>
                  <option value="true">Yes</option>
                  <option value="false">No</option>
                </NativeSelect>
              ) : (
                <Input
                  id={inputId}
                  disabled={disabled}
                  type={field.field_type === "number" ? "number" : "text"}
                  required={field.is_required}
                  value={strVal}
                  onChange={(e) =>
                    onChange({
                      ...values,
                      [field.field_key]:
                        field.field_type === "number" && e.target.value !== ""
                          ? Number(e.target.value)
                          : e.target.value,
                    })
                  }
                  className="mt-1"
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}
