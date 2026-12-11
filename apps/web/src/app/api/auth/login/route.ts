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

  const loginRes = await backendFetch<ApiSchemas["TokenResponse"]>("/auth/login", {
    method: "POST",
    body: JSON.stringify(body),
    requireAuth: false,
  });

  if (!loginRes.ok || !loginRes.data) {
    return NextResponse.json(
      loginRes.data ?? {
        error: {
          code: "AUTH_FAILED",
          message: loginRes.errorMessage ?? "Sign-in failed.",
        },
      },
      { status: loginRes.status }
    );
  }

  await setSessionCookies({
    accessToken: loginRes.data.access_token,
    refreshToken: loginRes.data.refresh_token,
    orgId: loginRes.data.active_organization_id ?? null,
    expiresInSeconds: loginRes.data.expires_in,
  });

  const meRes = await backendFetch<ApiSchemas["MeResponse"]>("/auth/me", {
    method: "GET",
  });

  if (!meRes.ok || !meRes.data) {
    return NextResponse.json(
      {
        user_id: loginRes.data.user_id,
        active_organization_id: loginRes.data.active_organization_id ?? null,
      },
      { status: 200 }
    );
  }

  return NextResponse.json(meRes.data, { status: 200 });
}
