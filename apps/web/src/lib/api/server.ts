import { headers as nextHeaders } from "next/headers";
import { sanitizeInternalRedirectPath } from "@/lib/auth/csrf";
import {
  clearSessionCookies,
  readSessionCookies,
  setSessionCookies,
} from "@/lib/auth/cookies";
import {
  refreshSessionSingleFlight,
  type RefreshedSessionTokens,
} from "@/lib/auth/refresh";
import type { MeResponse } from "@/types/api";

export function getApiBaseUrl(): string {
  return (process.env.CALLSYNC_API_BASE_URL ?? "http://localhost:8000").replace(
    /\/+$/,
    ""
  );
}

export interface UpstreamResult<T = unknown> {
  ok: boolean;
  status: number;
  data: T | null;
  errorMessage: string | null;
  rawBody?: string;
  needsRefresh?: boolean;
  refreshedTokens?: RefreshedSessionTokens;
}

export function extractErrorMessage(payload: unknown, fallback: string): string {
  if (!payload || typeof payload !== "object") return fallback;
  const obj = payload as Record<string, unknown>;
  if (obj.error && typeof obj.error === "object") {
    const errObj = obj.error as Record<string, unknown>;
    if (typeof errObj.message === "string" && errObj.message.trim()) {
      return errObj.message;
    }
  }
  if (typeof obj.detail === "string" && obj.detail.trim()) {
    return obj.detail;
  }
  if (typeof obj.message === "string" && obj.message.trim()) {
    return obj.message;
  }
  return fallback;
}

export async function backendFetch<T = unknown>(
  apiPath: string,
  init: RequestInit & {
    requireAuth?: boolean;
    allowCookieMutation?: boolean;
  } = {}
): Promise<UpstreamResult<T>> {
  const {
    requireAuth = true,
    allowCookieMutation = true,
    headers: customHeaders,
    ...rest
  } = init;
  const baseUrl = getApiBaseUrl();
  const normalizedPath = apiPath.startsWith("/") ? apiPath : `/${apiPath}`;
  const url = `${baseUrl}/api/v1${normalizedPath}`;

  const session = await readSessionCookies();
  let token = session.accessToken;
  let orgId = session.orgId;
  let refreshedTokens: RefreshedSessionTokens | undefined;

  if (requireAuth && !token && session.refreshToken) {
    if (!allowCookieMutation) {
      return {
        ok: false,
        status: 401,
        data: null,
        errorMessage: "Session refresh required.",
        needsRefresh: true,
      };
    }

    const refreshed = await refreshSessionSingleFlight({
      refreshToken: session.refreshToken,
      orgId,
      apiBaseUrl: baseUrl,
    });
    if (refreshed.ok) {
      refreshedTokens = refreshed.tokens;
      token = refreshed.tokens.accessToken;
      orgId = refreshed.tokens.activeOrgId;
      await setSessionCookies({
        accessToken: token,
        refreshToken: refreshed.tokens.refreshToken,
        orgId,
        expiresInSeconds: refreshed.tokens.expiresIn,
      });
    } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
      return {
        ok: false,
        status: refreshed.status,
        data: null,
        errorMessage: "Session organization context changed during token refresh.",
      };
    } else if (refreshed.revokedOrInvalid) {
      await clearSessionCookies();
    }
  }

  if (requireAuth && !token) {
    return {
      ok: false,
      status: 401,
      data: null,
      errorMessage: "Authentication required.",
      needsRefresh: false,
    };
  }

  const execute = async (bearer: string | null, activeOrg: string | null) => {
    const reqHeaders = new Headers(customHeaders);
    if (bearer) {
      reqHeaders.set("Authorization", `Bearer ${bearer}`);
    }
    if (activeOrg) {
      reqHeaders.set("X-Organization-ID", activeOrg);
    }
    if (
      !reqHeaders.has("Content-Type") &&
      rest.body &&
      typeof rest.body === "string"
    ) {
      reqHeaders.set("Content-Type", "application/json");
    }

    return fetch(url, {
      ...rest,
      headers: reqHeaders,
      cache: "no-store",
    });
  };

  let response: Response;
  try {
    response = await execute(token, orgId);
    if (response.status === 401 && requireAuth && session.refreshToken) {
      if (!allowCookieMutation) {
        return {
          ok: false,
          status: 401,
          data: null,
          errorMessage: "Session refresh required.",
          needsRefresh: true,
        };
      }

      const refreshed = await refreshSessionSingleFlight({
        refreshToken: session.refreshToken,
        orgId,
        apiBaseUrl: baseUrl,
      });
      if (refreshed.ok) {
        refreshedTokens = refreshed.tokens;
        await setSessionCookies({
          accessToken: refreshed.tokens.accessToken,
          refreshToken: refreshed.tokens.refreshToken,
          orgId: refreshed.tokens.activeOrgId,
          expiresInSeconds: refreshed.tokens.expiresIn,
        });
        response = await execute(
          refreshed.tokens.accessToken,
          refreshed.tokens.activeOrgId
        );
      } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
        return {
          ok: false,
          status: refreshed.status,
          data: null,
          errorMessage: "Session organization context changed during token refresh.",
        };
      } else if (refreshed.revokedOrInvalid) {
        await clearSessionCookies();
      }
    }
  } catch (err) {
    return {
      ok: false,
      status: 503,
      data: null,
      errorMessage:
        err instanceof Error
          ? `Unable to reach CallSync API: ${err.message}`
          : "Unable to reach CallSync API.",
    };
  }

  const text = await response.text();
  let parsed: unknown = null;
  if (text) {
    try {
      parsed = JSON.parse(text);
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    return {
      ok: false,
      status: response.status,
      data: (parsed as T) ?? null,
      errorMessage: extractErrorMessage(
        parsed,
        `Request failed (${response.status})`
      ),
      rawBody: text,
      refreshedTokens,
    };
  }

  return {
    ok: true,
    status: response.status,
    data: (parsed as T) ?? null,
    errorMessage: null,
    rawBody: text,
    refreshedTokens,
  };
}

export interface ServerSessionState {
  user: MeResponse | null;
  needsRefresh: boolean;
  pathname: string;
}

/**
 * Strictly read-only session check safe for Next.js 15 Server Components.
 * Never mutates cookies during rendering; signals needsRefresh when a Route Handler redirect is needed.
 */
export async function getServerSessionState(): Promise<ServerSessionState> {
  const headerStore = await nextHeaders();
  const pathname = sanitizeInternalRedirectPath(
    headerStore.get("x-callsync-pathname"),
    "/dashboard"
  );

  const res = await backendFetch<MeResponse>("/auth/me", {
    method: "GET",
    allowCookieMutation: false,
  });

  if (res.ok && res.data) {
    return { user: res.data, needsRefresh: false, pathname };
  }

  return {
    user: null,
    needsRefresh: Boolean(res.needsRefresh),
    pathname,
  };
}

export async function getServerSessionUser(): Promise<MeResponse | null> {
  const state = await getServerSessionState();
  return state.user;
}
