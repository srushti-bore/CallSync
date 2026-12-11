import { NextRequest } from "next/server";
import { getApiBaseUrl } from "@/lib/api/server";
import {
  buildSetCookieHeaders,
  clearSessionCookies,
  readSessionCookies,
} from "@/lib/auth/cookies";
import {
  refreshSessionSingleFlight,
  type RefreshedSessionTokens,
} from "@/lib/auth/refresh";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const baseUrl = getApiBaseUrl();
  const session = await readSessionCookies();
  let accessToken = session.accessToken;
  let activeOrgId = session.orgId;
  let refreshedTokens: RefreshedSessionTokens | null = null;

  if (!accessToken && session.refreshToken) {
    const refreshed = await refreshSessionSingleFlight({
      refreshToken: session.refreshToken,
      orgId: activeOrgId,
      apiBaseUrl: baseUrl,
    });
    if (refreshed.ok) {
      refreshedTokens = refreshed.tokens;
      accessToken = refreshed.tokens.accessToken;
      activeOrgId = refreshed.tokens.activeOrgId;
    } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
      return new Response("Organization context changed during refresh", {
        status: refreshed.status,
        headers: { "Cache-Control": "no-store" },
      });
    } else if (refreshed.revokedOrInvalid) {
      await clearSessionCookies();
    }
  }

  if (!accessToken) {
    return new Response("Authentication required", {
      status: 401,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const openStream = async (bearer: string, orgId: string | null) => {
    const headers = new Headers();
    headers.set("Authorization", `Bearer ${bearer}`);
    headers.set("Accept", "text/event-stream");
    if (orgId) {
      headers.set("X-Organization-ID", orgId);
    }

    return fetch(`${baseUrl}/api/v1/events/stream`, {
      method: "GET",
      headers,
      signal: request.signal,
      cache: "no-store",
    });
  };

  let upstream: Response;
  try {
    upstream = await openStream(accessToken, activeOrgId);
    if (upstream.status === 401 && session.refreshToken) {
      const refreshed = await refreshSessionSingleFlight({
        refreshToken: session.refreshToken,
        orgId: activeOrgId,
        apiBaseUrl: baseUrl,
      });
      if (refreshed.ok) {
        refreshedTokens = refreshed.tokens;
        upstream = await openStream(
          refreshed.tokens.accessToken,
          refreshed.tokens.activeOrgId
        );
      } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
        return new Response("Organization context changed during refresh", {
          status: refreshed.status,
          headers: { "Cache-Control": "no-store" },
        });
      } else if (refreshed.revokedOrInvalid) {
        await clearSessionCookies();
      }
    }
  } catch {
    return new Response("Event stream upstream unavailable", {
      status: 503,
      headers: { "Cache-Control": "no-store" },
    });
  }

  if (!upstream.ok || !upstream.body) {
    return new Response("Unable to connect to event stream", {
      status: upstream.status || 502,
      headers: { "Cache-Control": "no-store" },
    });
  }

  const responseHeaders = new Headers({
    "Content-Type": "text/event-stream",
    "Cache-Control": "no-cache, no-transform",
    Connection: "keep-alive",
    "X-Accel-Buffering": "no",
  });

  if (refreshedTokens) {
    for (const cookieHeader of buildSetCookieHeaders(refreshedTokens)) {
      responseHeaders.append("Set-Cookie", cookieHeader);
    }
  }

  return new Response(upstream.body, {
    status: 200,
    headers: responseHeaders,
  });
}
