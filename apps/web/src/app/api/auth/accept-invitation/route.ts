import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import { setSessionCookies } from "@/lib/auth/cookies";
import type { ApiSchemas } from "@/types/api";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;
  const body = await request.json().catch(() => null);
  const res = await backendFetch<ApiSchemas["TokenResponse"]>(
    "/organizations/invitations/accept",
    {
      method: "POST",
      body: JSON.stringify(body ?? {}),
      requireAuth: false,
    }
  );
  if (!res.ok || !res.data) {
    return NextResponse.json(
      res.data ?? {
        error: {
          code: "INVITE_FAILED",
          message: res.errorMessage ?? "Failed to accept invitation.",
        },
      },
      { status: res.status }
    );
  }
  await setSessionCookies({
    accessToken: res.data.access_token,
    refreshToken: res.data.refresh_token,
    orgId: res.data.active_organization_id ?? null,
    expiresInSeconds: res.data.expires_in,
  });
  return NextResponse.json(
    {
      user_id: res.data.user_id,
      active_organization_id: res.data.active_organization_id ?? null,
    },
    { status: 200 }
  );
}
