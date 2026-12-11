import { cookies } from "next/headers";

export const ACCESS_TOKEN_COOKIE = "callsync_access_token";
export const REFRESH_TOKEN_COOKIE = "callsync_refresh_token";
export const ORG_ID_COOKIE = "callsync_org_id";

export interface SessionCookies {
  accessToken: string | null;
  refreshToken: string | null;
  orgId: string | null;
}

function isSecureCookieEnvironment(): boolean {
  return process.env.NODE_ENV === "production";
}

export async function readSessionCookies(): Promise<SessionCookies> {
  const store = await cookies();
  return {
    accessToken: store.get(ACCESS_TOKEN_COOKIE)?.value ?? null,
    refreshToken: store.get(REFRESH_TOKEN_COOKIE)?.value ?? null,
    orgId: store.get(ORG_ID_COOKIE)?.value ?? null,
  };
}

export async function setSessionCookies(params: {
  accessToken: string;
  refreshToken?: string | null;
  orgId?: string | null;
  expiresInSeconds?: number;
}) {
  const store = await cookies();
  const secure = isSecureCookieEnvironment();
  const accessMaxAge = Math.max(60, params.expiresInSeconds ?? 900);

  store.set(ACCESS_TOKEN_COOKIE, params.accessToken, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: accessMaxAge,
  });

  if (params.refreshToken) {
    store.set(REFRESH_TOKEN_COOKIE, params.refreshToken, {
      httpOnly: true,
      secure,
      sameSite: "lax",
      path: "/",
      maxAge: 60 * 60 * 24 * 30,
    });
  }

  if (params.orgId !== undefined) {
    if (params.orgId) {
      store.set(ORG_ID_COOKIE, params.orgId, {
        httpOnly: true,
        secure,
        sameSite: "lax",
        path: "/",
        maxAge: 60 * 60 * 24 * 30,
      });
    } else {
      store.delete(ORG_ID_COOKIE);
    }
  }
}

export async function clearSessionCookies() {
  const store = await cookies();
  store.delete(ACCESS_TOKEN_COOKIE);
  store.delete(REFRESH_TOKEN_COOKIE);
  store.delete(ORG_ID_COOKIE);
}
