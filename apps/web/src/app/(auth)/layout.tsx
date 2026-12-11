import * as React from "react";
import Link from "next/link";

export default function AuthLayout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col justify-between bg-[var(--bg-app)] px-4 py-8 sm:px-6">
      <header className="mx-auto flex w-full max-w-md items-center justify-between">
        <Link href="/" className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-[var(--radius-md)] bg-[var(--brand-primary)] text-sm font-bold text-[var(--text-on-brand)]">
            CS
          </span>
          <span className="text-sm font-semibold tracking-tight text-[var(--text-primary)]">
            CallSync
          </span>
        </Link>
        <Link
          href="/"
          className="text-xs font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
        >
          Back to overview
        </Link>
      </header>

      <main className="mx-auto my-8 w-full max-w-md">{children}</main>

      <footer className="mx-auto w-full max-w-md text-center text-[11px] text-[var(--text-muted)]">
        CallSync Multi-Tenant CRM &amp; Evidence-Linked AI Call Intelligence
      </footer>
    </div>
  );
}
