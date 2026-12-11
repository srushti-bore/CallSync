import {
  clearSessionCookies,
  readSessionCookies,
  setSessionCookies,
} from "@/lib/auth/cookies";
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

async function tryRefreshTokens(
  refreshToken: string,
  orgId: string | null
): Promise<{ accessToken: string; refreshToken: string; expiresIn: number; activeOrgId: string | null } | null> {
  const baseUrl = getApiBaseUrl();
  try {
    const res = await fetch(`${baseUrl}/api/v1/auth/refresh`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        ...(orgId ? { "X-Organization-ID": orgId } : {}),
      },
      body: JSON.stringify({ refresh_token: refreshToken }),
      cache: "no-store",
    });
    if (!res.ok) return null;
    const json = (await res.json()) as {
      access_token: string;
      refresh_token: string;
      expires_in: number;
      active_organization_id?: string | null;
    };
    await setSessionCookies({
      accessToken: json.access_token,
      refreshToken: json.refresh_token,
      orgId: json.active_organization_id ?? orgId,
      expiresInSeconds: json.expires_in,
    });
    return {
      accessToken: json.access_token,
      refreshToken: json.refresh_token,
      expiresIn: json.expires_in,
      activeOrgId: json.active_organization_id ?? orgId,
    };
  } catch {
    return null;
  }
}

export async function backendFetch<T = unknown>(
  apiPath: string,
  init: RequestInit & { requireAuth?: boolean } = {}
): Promise<UpstreamResult<T>> {
  const { requireAuth = true, headers: customHeaders, ...rest } = init;
  const baseUrl = getApiBaseUrl();
  const normalizedPath = apiPath.startsWith("/") ? apiPath : `/${apiPath}`;
  const url = `${baseUrl}/api/v1${normalizedPath}`;

  const session = await readSessionCookies();
  let token = session.accessToken;
  let orgId = session.orgId;

  if (requireAuth && !token && session.refreshToken) {
    const refreshed = await tryRefreshTokens(session.refreshToken, orgId);
    if (refreshed) {
      token = refreshed.accessToken;
      orgId = refreshed.activeOrgId;
    }
  }

  if (requireAuth && !token) {
    return {
      ok: false,
      status: 401,
      data: null,
      errorMessage: "Authentication required.",
    };
  }

  const execute = async (bearer: string | null, activeOrg: string | null) => {
    const headers = new Headers(customHeaders);
    if (bearer) {
      headers.set("Authorization", `Bearer ${bearer}`);
    }
    if (activeOrg) {
      headers.set("X-Organization-ID", activeOrg);
    }
    if (
      !headers.has("Content-Type") &&
      rest.body &&
      typeof rest.body === "string"
    ) {
      headers.set("Content-Type", "application/json");
    }

    return fetch(url, {
      ...rest,
      headers,
      cache: "no-store",
    });
  };

  let response: Response;
  try {
    response = await execute(token, orgId);
    if (response.status === 401 && requireAuth && session.refreshToken) {
      const refreshed = await tryRefreshTokens(session.refreshToken, orgId);
      if (refreshed) {
        response = await execute(refreshed.accessToken, refreshed.activeOrgId);
      } else {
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
    };
  }

  return {
    ok: true,
    status: response.status,
    data: (parsed as T) ?? null,
    errorMessage: null,
    rawBody: text,
  };
}

export async function getServerSessionUser(): Promise<MeResponse | null> {
  const res = await backendFetch<MeResponse>("/auth/me", { method: "GET" });
  if (!res.ok || !res.data) return null;
  return res.data;
}
