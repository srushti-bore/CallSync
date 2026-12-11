"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Lock, Mail } from "lucide-react";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { Input, Label } from "@/components/ui/input";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import type { LoginRequest, MeResponse } from "@/types/api";

export default function SignInPage() {
  const router = useRouter();
  const [email, setEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [organizationId, setOrganizationId] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await bffFetch<MeResponse, LoginRequest>("login", {
        method: "POST",
        isAuthRoute: true,
        body: {
          email: email.trim(),
          password,
          ...(organizationId.trim()
            ? { organization_id: organizationId.trim() }
            : {}),
          device_info: "CallSync Web Admin",
        },
      });
      router.replace("/dashboard");
      router.refresh();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Unable to sign in. Verify your credentials."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Sign in to CallSync</CardTitle>
        <CardDescription>
          Sessions use HTTP-only server cookies; tokens are never stored in browser storage.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label htmlFor="signin-email">Work email</Label>
            <div className="relative mt-1">
              <Mail className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                id="signin-email"
                type="email"
                required
                autoComplete="email"
                placeholder="manager@company.in"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <Label htmlFor="signin-password">Password</Label>
              <Link
                href="/forgot-password"
                className="text-xs font-medium text-[var(--claim-stated-text)] hover:underline"
              >
                Forgot password?
              </Link>
            </div>
            <div className="relative mt-1">
              <Lock className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-[var(--text-muted)]" />
              <Input
                id="signin-password"
                type="password"
                required
                autoComplete="current-password"
                placeholder="Enter your password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="pl-9"
              />
            </div>
          </div>

          <div>
            <Label htmlFor="signin-org">Organization ID (optional)</Label>
            <Input
              id="signin-org"
              type="text"
              placeholder="UUID if selecting a specific workspace upfront"
              value={organizationId}
              onChange={(e) => setOrganizationId(e.target.value)}
              className="mt-1 font-mono text-xs"
            />
          </div>

          {error ? (
            <div
              role="alert"
              className="rounded-[var(--radius-md)] border border-[var(--status-negative-border)] bg-[var(--status-negative-bg)] px-3 py-2 text-xs text-[var(--status-negative-text)]"
            >
              {error}
            </div>
          ) : null}

          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Signing in…" : "Sign in"}
          </Button>
        </form>

        <div className="mt-5 border-t border-[var(--border-subtle)] pt-4 text-center text-xs text-[var(--text-secondary)]">
          New organization?{" "}
          <Link
            href="/register-organization"
            className="font-semibold text-[var(--claim-stated-text)] hover:underline"
          >
            Create workspace
          </Link>
        </div>
      </CardContent>
    </Card>
  );
}
