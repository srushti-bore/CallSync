"use client";

import * as React from "react";
import Link from "next/link";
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
import type { PasswordResetAcceptedResponse, PasswordResetRequest } from "@/types/api";

export default function ForgotPasswordPage() {
  const [email, setEmail] = React.useState("");
  const [message, setMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const res = await bffFetch<PasswordResetAcceptedResponse, PasswordResetRequest>(
        "password-reset/request",
        {
        method: "POST",
        isAuthRoute: true,
        body: { email: email.trim() },
      });
      setMessage(
        res?.message ??
          "If that email is registered, a password reset link or token has been dispatched."
      );
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to request reset.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Reset your password</CardTitle>
        <CardDescription>
          Enter your account email to request a password reset token.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label htmlFor="fp-email">Account email</Label>
            <Input
              id="fp-email"
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.in"
              className="mt-1"
            />
          </div>
          {error ? (
            <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
          ) : null}
          {message ? (
            <div className="rounded-[var(--radius-md)] border border-[var(--status-info-border)] bg-[var(--status-info-bg)] p-3 text-xs text-[var(--status-info-text)]">
              {message}{" "}
              <Link href="/reset-password" className="font-semibold underline">
                Enter reset token
              </Link>
            </div>
          ) : null}
          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Sending…" : "Send reset instructions"}
          </Button>
        </form>
        <p className="mt-4 text-center text-xs">
          <Link href="/sign-in" className="text-[var(--claim-stated-text)] hover:underline">
            Return to sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
