import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-[var(--radius-pill)] border px-2.5 py-0.5 text-xs font-medium whitespace-nowrap",
  {
    variants: {
      variant: {
        neutral:
          "bg-[var(--bg-surface-muted)] text-[var(--text-secondary)] border-[var(--border-subtle)]",
        brand:
          "bg-[var(--brand-primary-soft)] text-[var(--claim-stated-text)] border-[var(--border-strong)]",
        positive:
          "bg-[var(--status-positive-bg)] text-[var(--status-positive-text)] border-[var(--status-positive-border)]",
        warning:
          "bg-[var(--status-warning-bg)] text-[var(--status-warning-text)] border-[var(--status-warning-border)]",
        negative:
          "bg-[var(--status-negative-bg)] text-[var(--status-negative-text)] border-[var(--status-negative-border)]",
        info:
          "bg-[var(--status-info-bg)] text-[var(--status-info-text)] border-[var(--status-info-border)]",
      },
    },
    defaultVariants: {
      variant: "neutral",
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}
