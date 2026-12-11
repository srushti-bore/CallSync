import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import { clearSessionCookies, readSessionCookies } from "@/lib/auth/cookies";
import { invalidateRefreshTokenCache } from "@/lib/auth/refresh";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;

  const session = await readSessionCookies();
  const body = await request.json().catch(() => null);
  const res = await backendFetch("/auth/change-password", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });

  if (res.ok) {
    invalidateRefreshTokenCache(session.refreshToken);
    invalidateRefreshTokenCache(res.refreshedTokens?.refreshToken);
    await clearSessionCookies();
  }

  return NextResponse.json(
    res.data ?? {
      error: {
        code: res.ok ? "OK" : "PASSWORD_CHANGE_FAILED",
        message: res.errorMessage ?? "Password change failed.",
        correlation_id: "",
        details: [],
      },
    },
    { status: res.status, headers: { "Cache-Control": "no-store" } }
  );
}
