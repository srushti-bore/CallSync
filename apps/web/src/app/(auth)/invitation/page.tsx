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
import type { AcceptInvitationRequest } from "@/types/api";

export default function AcceptInvitationPage() {
  const router = useRouter();
  const [token, setToken] = React.useState("");
  const [fullName, setFullName] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await bffFetch<unknown, AcceptInvitationRequest>("accept-invitation", {
        method: "POST",
        isAuthRoute: true,
        body: {
          token: token.trim(),
          ...(fullName.trim() ? { full_name: fullName.trim() } : {}),
          ...(password ? { password } : {}),
        },
      });
      router.replace("/dashboard");
      router.refresh();
    } catch (err) {
      setError(err instanceof ApiClientError ? err.message : "Unable to accept invitation.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Accept Workspace Invitation</CardTitle>
        <CardDescription>
          Join an organization using your invitation token.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-4">
          <div>
            <Label htmlFor="inv-token">Invitation token</Label>
            <Input
              id="inv-token"
              required
              value={token}
              onChange={(e) => setToken(e.target.value)}
              className="mt-1 font-mono text-xs"
            />
          </div>
          <div>
            <Label htmlFor="inv-name">Full name (if new account)</Label>
            <Input
              id="inv-name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="mt-1"
            />
          </div>
          <div>
            <Label htmlFor="inv-password">Password (if new account)</Label>
            <Input
              id="inv-password"
              type="password"
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1"
            />
          </div>
          {error ? (
            <p className="text-xs text-[var(--status-negative-text)]">{error}</p>
          ) : null}
          <Button type="submit" className="w-full" disabled={submitting}>
            {submitting ? "Joining…" : "Accept invitation"}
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
