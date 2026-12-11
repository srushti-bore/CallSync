import * as React from "react";
import {
  Database,
  HelpCircle,
  Lightbulb,
  MessageSquareQuote,
  Sparkles,
} from "lucide-react";
import { cn } from "@/lib/utils";

export type ClaimKind =
  | "stated"
  | "extracted"
  | "inferred"
  | "recommendation"
  | "unknown";

const CLAIM_META: Record<
  ClaimKind,
  {
    label: string;
    style: string;
    Icon: React.ComponentType<{ className?: string; "aria-hidden"?: boolean }>;
  }
> = {
  stated: {
    label: "Explicit Fact",
    style:
      "bg-[var(--claim-stated-bg)] text-[var(--claim-stated-text)] border-[var(--claim-stated-border)]",
    Icon: MessageSquareQuote,
  },
  extracted: {
    label: "Extracted Fact",
    style:
      "bg-[var(--claim-extracted-bg)] text-[var(--claim-extracted-text)] border-[var(--claim-extracted-border)]",
    Icon: Database,
  },
  inferred: {
    label: "Inference",
    style:
      "bg-[var(--claim-inferred-bg)] text-[var(--claim-inferred-text)] border-[var(--claim-inferred-border)]",
    Icon: Sparkles,
  },
  recommendation: {
    label: "Recommendation",
    style:
      "bg-[var(--claim-recommendation-bg)] text-[var(--claim-recommendation-text)] border-[var(--claim-recommendation-border)]",
    Icon: Lightbulb,
  },
  unknown: {
    label: "Insufficient Evidence",
    style:
      "bg-[var(--claim-unknown-bg)] text-[var(--claim-unknown-text)] border-[var(--claim-unknown-border)]",
    Icon: HelpCircle,
  },
};

export function normalizeClaimKind(raw?: string | null): ClaimKind {
  switch ((raw ?? "").toLowerCase()) {
    case "explicit_fact":
    case "stated":
    case "explicitly_stated":
      return "stated";
    case "extracted":
    case "extracted_fact":
      return "extracted";
    case "inferred":
    case "inference":
      return "inferred";
    case "recommendation":
    case "coaching":
    case "coaching_suggestion":
      return "recommendation";
    default:
      return "unknown";
  }
}

export function ClaimBadge({
  kind,
  className,
}: {
  kind: ClaimKind | string;
  className?: string;
}) {
  const normalized = normalizeClaimKind(kind);
  const meta = CLAIM_META[normalized];
  const Icon = meta.Icon;

  return (
    <span
      data-claim-kind={normalized}
      className={cn(
        "inline-flex items-center gap-1 rounded-[var(--radius-pill)] border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        meta.style,
        className
      )}
    >
      <Icon className="h-3.5 w-3.5 shrink-0" aria-hidden />
      <span>{meta.label}</span>
    </span>
  );
}

export type SignalKind = "positive" | "neutral" | "caution" | "negative";

const SIGNAL_STYLES: Record<SignalKind, { label: string; style: string }> = {
  positive: {
    label: "Positive Signal",
    style: "bg-[var(--signal-positive-bg)] text-[var(--signal-positive-text)]",
  },
  neutral: {
    label: "Neutral Signal",
    style: "bg-[var(--signal-neutral-bg)] text-[var(--signal-neutral-text)]",
  },
  caution: {
    label: "Caution Signal",
    style: "bg-[var(--signal-caution-bg)] text-[var(--signal-caution-text)]",
  },
  negative: {
    label: "Negative Signal",
    style: "bg-[var(--signal-negative-bg)] text-[var(--signal-negative-text)]",
  },
};

export function SignalBadge({
  signal,
  labelOverride,
  className,
}: {
  signal?: string | null;
  labelOverride?: string | null;
  className?: string;
}) {
  const normalized = (signal ?? "neutral").toLowerCase();
  const key: SignalKind =
    normalized === "positive"
      ? "positive"
      : normalized === "caution" || normalized === "mixed"
        ? "caution"
        : normalized === "negative"
          ? "negative"
          : "neutral";
  const meta = SIGNAL_STYLES[key];

  return (
    <span
      className={cn(
        "inline-flex items-center rounded-[var(--radius-pill)] px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
        meta.style,
        className
      )}
    >
      {labelOverride || meta.label}
    </span>
  );
}
