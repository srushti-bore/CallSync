import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import { clearSessionCookies, readSessionCookies } from "@/lib/auth/cookies";
import { invalidateRefreshTokenCache } from "@/lib/auth/refresh";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;

  const session = await readSessionCookies();

  if (!session.accessToken && !session.refreshToken) {
    await clearSessionCookies();
    return NextResponse.json(
      { message: "Signed out" },
      { status: 200, headers: { "Cache-Control": "no-store" } }
    );
  }

  // Attempt backend revocation FIRST (allowing expired/missing access token to refresh once)
  // before invalidating local refresh cache entries.
  const res = await backendFetch("/auth/logout", {
    method: "POST",
    body: JSON.stringify({
      refresh_token: session.refreshToken,
      revoke_all_sessions: false,
    }),
    requireAuth: true,
  });

  // Always clear browser cookies so a failed backend logout never strands local credentials.
  await clearSessionCookies();

  if (res.ok || res.status === 401) {
    invalidateRefreshTokenCache(session.refreshToken);
    invalidateRefreshTokenCache(res.refreshedTokens?.refreshToken);
    return NextResponse.json(
      { message: "Signed out" },
      { status: 200, headers: { "Cache-Control": "no-store" } }
    );
  }

  // Do not claim logout succeeded when backend revocation fails transiently (e.g. 503).
  invalidateRefreshTokenCache(session.refreshToken);
  invalidateRefreshTokenCache(res.refreshedTokens?.refreshToken);
  return NextResponse.json(
    {
      error: {
        code: "LOGOUT_BACKEND_FAILED",
        message:
          res.errorMessage ??
          "Backend session revocation failed; local cookies were cleared.",
        correlation_id: "",
        details: [],
      },
    },
    { status: res.status || 503, headers: { "Cache-Control": "no-store" } }
  );
}
