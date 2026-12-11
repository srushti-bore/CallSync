"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
import type { PasswordResetConfirmRequest } from "@/types/api";

export default function ResetPasswordPage() {
  const router = useRouter();
  const [token, setToken] = React.useState("");
  const [newPassword, setNewPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [done, setDone] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await bffFetch<{ message?: string }, PasswordResetConfirmRequest>(
        "password-reset/confirm",
        {
        method: "POST",
        isAuthRoute: true,
        body: { token: token.trim(), new_password: newPassword },
      });
      setDone(true);
      setTimeout(() => router.push("/sign-in"), 1200);
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Reset confirmation failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Confirm Password Reset</CardTitle>
        <CardDescription>
          Enter the reset token from your email and choose a new password.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label htmlFor="rp-token">Reset token</Label>
            <Input
              id="rp-token"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="mt-1 font-mono text-xs"
            />
          </div>
          <div>
            <Label htmlFor="rp-password">New password</Label>
            <Input
              id="rp-password"
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="mt-1"
            />
          </div>
          {error ? (
            <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
          ) : null}
          {done ? (
            <p className="text-xs text-[var(--status-positive-text)]">
              Password updated. Redirecting to sign in…
            </p>
          ) : null}
          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Updating…" : "Confirm password reset"}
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
