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
import { Input, Label, NativeSelect } from "@/components/ui/input";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import type { MeResponse, RegisterOrganizationRequest } from "@/types/api";

const INDUSTRIES = [
  "general_b2b",
  "financial_services",
  "real_estate",
  "edtech",
  "healthcare_services",
  "automotive",
  "saas",
];

export default function RegisterOrganizationPage() {
  const router = useRouter();
  const [organizationName, setOrganizationName] = React.useState("");
  const [organizationSlug, setOrganizationSlug] = React.useState("");
  const [industryType, setIndustryType] = React.useState("general_b2b");
  const [ownerFullName, setOwnerFullName] = React.useState("");
  const [ownerEmail, setOwnerEmail] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      await bffFetch<MeResponse, RegisterOrganizationRequest>(
        "register-organization",
        {
        method: "POST",
        isAuthRoute: true,
        body: {
          organization_name: organizationName.trim(),
          ...(organizationSlug.trim()
            ? { organization_slug: organizationSlug.trim() }
            : {}),
          industry_type: industryType,
          owner_full_name: ownerFullName.trim(),
          owner_email: ownerEmail.trim(),
          password,
          device_info: "CallSync Web Onboarding",
        },
      });
      router.replace("/dashboard");
      router.refresh();
    } catch (err) {
      setError(
        err instanceof ApiClientError
          ? err.message
          : "Organization registration failed."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle className="text-xl">Register Organization</CardTitle>
        <CardDescription>
          Provision a tenant-isolated workspace with industry-configured CRM and AI context.
        </CardDescription>
      </CardHeader>
      <CardContent>
        <form onSubmit={onSubmit} className="space-y-3.5">
          <div>
            <Label htmlFor="reg-org-name">Organization name</Label>
            <Input
              id="reg-org-name"
              required
              placeholder="Acme Solutions India"
              value={organizationName}
              onChange={(e) => setOrganizationName(e.target.value)}
              className="mt-1"
            />
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div>
              <Label htmlFor="reg-org-slug">Slug (optional)</Label>
              <Input
                id="reg-org-slug"
                placeholder="acme-india"
                value={organizationSlug}
                onChange={(e) => setOrganizationSlug(e.target.value)}
                className="mt-1"
              />
            </div>
            <div>
              <Label htmlFor="reg-industry">Industry</Label>
              <NativeSelect
                id="reg-industry"
                value={industryType}
                onChange={(e) => setIndustryType(e.target.value)}
                className="mt-1"
              >
                {INDUSTRIES.map((ind) => (
                  <option key={ind} value={ind}>
                    {ind}
                  </option>
                ))}
              </NativeSelect>
            </div>
          </div>

          <div>
            <Label htmlFor="reg-owner-name">Owner full name</Label>
            <Input
              id="reg-owner-name"
              required
              placeholder="Aarav Sharma"
              value={ownerFullName}
              onChange={(e) => setOwnerFullName(e.target.value)}
              className="mt-1"
            />
          </div>

          <div>
            <Label htmlFor="reg-owner-email">Owner email</Label>
            <Input
              id="reg-owner-email"
              type="email"
              required
              placeholder="aarav@acme.in"
              value={ownerEmail}
              onChange={(e) => setOwnerEmail(e.target.value)}
              className="mt-1"
            />
          </div>

          <div>
            <Label htmlFor="reg-password">Password</Label>
            <Input
              id="reg-password"
              type="password"
              required
              minLength={8}
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1"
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
            {submitting ? "Creating workspace…" : "Create workspace"}
          </Button>
        </form>

        <p className="mt-4 text-center text-xs text-[var(--text-secondary)]">
          Already have an account?{" "}
          <Link href="/sign-in" className="font-semibold text-[var(--claim-stated-text)] hover:underline">
            Sign in
          </Link>
        </p>
      </CardContent>
    </Card>
  );
}
