import { NextRequest, NextResponse } from "next/server";
import { getApiBaseUrl } from "@/lib/api/server";
import { sanitizeInternalRedirectPath } from "@/lib/auth/csrf";
import {
  applySessionCookiesToResponse,
  clearSessionCookiesOnResponse,
  readSessionCookies,
} from "@/lib/auth/cookies";
import { refreshSessionSingleFlight } from "@/lib/auth/refresh";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const safeNext = sanitizeInternalRedirectPath(
    request.nextUrl.searchParams.get("next"),
    "/dashboard"
  );
  const session = await readSessionCookies();

  if (!session.refreshToken) {
    const res = NextResponse.redirect(new URL("/sign-in", request.url));
    clearSessionCookiesOnResponse(res);
    return res;
  }

  const refreshed = await refreshSessionSingleFlight({
    refreshToken: session.refreshToken,
    orgId: session.orgId,
    apiBaseUrl: getApiBaseUrl(),
  });

  if (!refreshed.ok) {
    if (refreshed.revokedOrInvalid) {
      const res = NextResponse.redirect(new URL("/sign-in", request.url));
      clearSessionCookiesOnResponse(res);
      return res;
    }
    // Preserve valid cookies during transient upstream 503 outages instead of clearing session state
    return new NextResponse(
      "CallSync API is temporarily unavailable. Please retry shortly.",
      {
        status: refreshed.status || 503,
        headers: {
          "Content-Type": "text/plain; charset=utf-8",
          "Cache-Control": "no-store",
          "Retry-After": "5",
        },
      }
    );
  }

  const res = NextResponse.redirect(new URL(safeNext, request.url));
  applySessionCookiesToResponse(res, refreshed.tokens);
  return res;
}
