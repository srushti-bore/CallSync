import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import { setSessionCookies } from "@/lib/auth/cookies";
import type { ApiSchemas } from "@/types/api";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: { code: "INVALID_JSON", message: "Invalid JSON request body." } },
      { status: 400 }
    );
  }

  const res = await backendFetch<ApiSchemas["TokenResponse"]>(
    "/auth/register-organization",
    {
      method: "POST",
      body: JSON.stringify(body),
      requireAuth: false,
    }
  );

  if (!res.ok || !res.data) {
    return NextResponse.json(
      res.data ?? {
        error: {
          code: "REGISTER_FAILED",
          message: res.errorMessage ?? "Organization registration failed.",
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

  const meRes = await backendFetch<ApiSchemas["MeResponse"]>("/auth/me", {
    method: "GET",
  });

  return NextResponse.json(
    meRes.ok && meRes.data
      ? meRes.data
      : {
          user_id: res.data.user_id,
          active_organization_id: res.data.active_organization_id ?? null,
        },
    { status: 201 }
  );
}
