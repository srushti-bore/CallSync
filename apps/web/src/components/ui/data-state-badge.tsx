import * as React from "react";
import {
  AlertTriangle,
  CheckCircle2,
  Clock,
  MinusCircle,
  Slash,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type DataState =
  | "measured"
  | "incomplete"
  | "unavailable"
  | "stale"
  | "zero";

const DATA_STATE_META: Record<
  DataState,
  {
    label: string;
    description: string;
    style: string;
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  measured: {
    label: "Measured",
    description: "Complete records verified for this reporting window.",
    style:
      "bg-[var(--data-state-measured-bg)] text-[var(--data-state-measured-text)] border-[var(--data-state-measured-border)]",
    Icon: CheckCircle2,
  },
  incomplete: {
    label: "Incomplete",
    description: "Partial coverage; some recordings or links are pending.",
    style:
      "bg-[var(--data-state-incomplete-bg)] text-[var(--data-state-incomplete-text)] border-[var(--data-state-incomplete-border)]",
    Icon: AlertTriangle,
  },
  unavailable: {
    label: "Unavailable",
    description: "Metric cannot be computed safely for this scope.",
    style:
      "bg-[var(--data-state-unavailable-bg)] text-[var(--data-state-unavailable-text)] border-[var(--data-state-unavailable-border)]",
    Icon: Slash,
  },
  stale: {
    label: "Stale",
    description: "Snapshot is older than the target freshness window.",
    style:
      "bg-[var(--data-state-stale-bg)] text-[var(--data-state-stale-text)] border-[var(--data-state-stale-border)]",
    Icon: Clock,
  },
  zero: {
    label: "Zero (0)",
    description: "Measured count is genuinely zero for this scope.",
    style:
      "bg-[var(--data-state-zero-bg)] text-[var(--data-state-zero-text)] border-[var(--data-state-zero-border)]",
    Icon: MinusCircle,
  },
};

export function normalizeDataState(raw?: string | null): DataState {
  switch ((raw ?? "").toLowerCase()) {
    case "measured":
    case "complete":
      return "measured";
    case "incomplete":
    case "partial":
      return "incomplete";
    case "stale":
      return "stale";
    case "zero":
      return "zero";
    default:
      return "unavailable";
  }
}

export function DataStateBadge({
  state,
  className,
}: {
  state: DataState | string;
  className?: string;
}) {
  const normalized = normalizeDataState(state);
  const meta = DATA_STATE_META[normalized];
  const Icon = meta.Icon;

  return (
    <span
      title={meta.description}
      data-data-state={normalized}
      className={cn(
        "inline-flex items-center gap-1.5 rounded-[var(--radius-pill)] border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        meta.style,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
      <span>{meta.label}</span>
    </span>
  );
}
