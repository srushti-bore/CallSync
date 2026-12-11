import { NextRequest, NextResponse } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { buildWorkspaceCsp } from "@/middleware";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import {
  applySessionCookiesToResponse,
  buildSetCookieHeaders,
} from "@/lib/auth/cookies";
import { resetRefreshCoordinatorForTests } from "@/lib/auth/refresh";

const mockCookieStore = {
  values: new Map<string, string>(),
  setCalls: [] as Array<{ name: string; value: string }>,
  deleteCalls: [] as string[],
  get(name: string) {
    const val = this.values.get(name);
    return val ? { name, value: val } : undefined;
  },
  set(name: string, value: string) {
    this.setCalls.push({ name, value });
    this.values.set(name, value);
  },
  delete(name: string) {
    this.deleteCalls.push(name);
    this.values.delete(name);
  },
};

vi.mock("next/headers", () => ({
  cookies: async () => mockCookieStore,
  headers: async () => ({
    get: () => null,
  }),
}));

function makeLogoutRequest() {
  return new NextRequest("http://localhost:3000/api/auth/logout", {
    method: "POST",
    headers: { origin: "http://localhost:3000", "sec-fetch-site": "same-origin" },
  });
}

describe("P0-R1 Stage A (F-01 & F-06): Logout Revocation, Transient Outages, CSRF & CSP", () => {
  beforeEach(() => {
    mockCookieStore.values.clear();
    mockCookieStore.setCalls = [];
    mockCookieStore.deleteCalls = [];
    resetRefreshCoordinatorForTests();
    vi.restoreAllMocks();
  });

  it("F-01 #1: valid access token logout revokes backend session and clears cookies + cache", async () => {
    mockCookieStore.values.set("callsync_access_token", "valid-jwt");
    mockCookieStore.values.set("callsync_refresh_token", "ref-valid-1");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    const fetchMock = vi.fn().mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledTimes(1);
    expect(fetchMock.mock.calls[0]?.[0]).toContain("/api/v1/auth/logout");
    expect(mockCookieStore.deleteCalls).toEqual(
      expect.arrayContaining([
        "callsync_access_token",
        "callsync_refresh_token",
        "callsync_org_id",
      ])
    );
  });

  it("F-01 #2 & #7: expired access token refreshes first, revokes backend, then invalidates BOTH old & rotated tokens", async () => {
    mockCookieStore.values.set("callsync_access_token", "expired-jwt");
    mockCookieStore.values.set("callsync_refresh_token", "ref-old");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    const callOrder: string[] = [];
    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/logout")) {
        const auth = (init?.headers as Headers).get("Authorization");
        callOrder.push(`logout:${auth}`);
        if (auth === "Bearer expired-jwt") {
          return new Response(JSON.stringify({ detail: "Expired" }), { status: 401 });
        }
        if (auth === "Bearer fresh-jwt") {
          return new Response(null, { status: 204 });
        }
      }
      if (url.endsWith("/auth/refresh")) {
        callOrder.push("refresh");
        return new Response(
          JSON.stringify({
            access_token: "fresh-jwt",
            refresh_token: "ref-rotated",
            expires_in: 900,
            active_organization_id: "org-a",
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 500 });
    });
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(200);
    expect(callOrder).toEqual([
      "logout:Bearer expired-jwt",
      "refresh",
      "logout:Bearer fresh-jwt",
    ]);
    expect(mockCookieStore.values.size).toBe(0);

    // Confirm BOTH old & rotated refresh tokens are now marked revoked in local cache
    const { refreshSessionSingleFlight } = await import("@/lib/auth/refresh");
    const oldRetry = await refreshSessionSingleFlight({
      refreshToken: "ref-old",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });
    const rotRetry = await refreshSessionSingleFlight({
      refreshToken: "ref-rotated",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(oldRetry.ok).toBe(false);
    expect(rotRetry.ok).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(3); // no upstream calls after invalidation
  });

  it("F-01 #3: missing access token with valid refresh token refreshes then revokes backend", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-only");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "refreshed-jwt",
            refresh_token: "ref-new-2",
            expires_in: 900,
            active_organization_id: "org-a",
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(new Response(null, { status: 204 }));
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(200);
    expect(fetchMock).toHaveBeenCalledTimes(2);
    expect(String(fetchMock.mock.calls[0]?.[0])).toContain("/auth/refresh");
    expect(String(fetchMock.mock.calls[1]?.[0])).toContain("/auth/logout");
    expect(mockCookieStore.values.size).toBe(0);
  });

  it("F-01 #4: already revoked refresh token clears cookies and finishes cleanly", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-already-revoked");

    const fetchMock = vi.fn().mockResolvedValueOnce(
      new Response(JSON.stringify({ detail: "Revoked" }), { status: 401 })
    );
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(200);
    expect(mockCookieStore.deleteCalls).toContain("callsync_refresh_token");
  });

  it("F-01 #5: backend unavailable (503) returns failure status without claiming success, yet clears local cookies", async () => {
    mockCookieStore.values.set("callsync_access_token", "valid-jwt");
    mockCookieStore.values.set("callsync_refresh_token", "ref-valid");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new Error("ECONNREFUSED")));

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(503);
    const body = (await res.json()) as { error?: { code?: string } };
    expect(body.error?.code).toBe("LOGOUT_BACKEND_FAILED");
    expect(mockCookieStore.values.size).toBe(0);
    expect(mockCookieStore.deleteCalls).toEqual(
      expect.arrayContaining(["callsync_access_token", "callsync_refresh_token"])
    );
  });

  it("F-01 #6: repeated logout with empty cookies succeeds idempotently without calling backend", async () => {
    const fetchMock = vi.fn();
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/logout/route");
    const res = await POST(makeLogoutRequest());

    expect(res.status).toBe(200);
    expect(fetchMock).not.toHaveBeenCalled();
    expect(mockCookieStore.deleteCalls).toContain("callsync_refresh_token");
  });

  it("F-06: session-refresh preserves valid cookies on transient 503 and clears callsync_org_id when activeOrgId is null", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-live");
    mockCookieStore.values.set("callsync_org_id", "org-stale");

    vi.stubGlobal("fetch", vi.fn().mockRejectedValueOnce(new Error("connect timeout")));

    const { GET } = await import("@/app/api/auth/session-refresh/route");
    const res = await GET(new NextRequest("http://localhost:3000/api/auth/session-refresh?next=/dashboard"));

    expect(res.status).toBe(503);
    expect(res.headers.getSetCookie()).toHaveLength(0);

    // Null activeOrgId deletes callsync_org_id on both NextResponse and raw headers
    const nextRes = NextResponse.json({ ok: true });
    applySessionCookiesToResponse(nextRes, {
      accessToken: "acc",
      refreshToken: "ref",
      expiresIn: 900,
      activeOrgId: null,
    });
    expect(
      nextRes.headers.getSetCookie().some((c) => c.startsWith("callsync_org_id=;") || c.includes("callsync_org_id=;"))
    ).toBe(true);
    expect(
      buildSetCookieHeaders({
        accessToken: "acc",
        refreshToken: "ref",
        expiresIn: 900,
        activeOrgId: null,
      }).some((c) => c.startsWith("callsync_org_id=;") && c.includes("Max-Age=0"))
    ).toBe(true);
  });

  it("F-06: change-password invalidates newly rotated refresh token when backendFetch rotates mid-call", async () => {
    mockCookieStore.values.set("callsync_access_token", "expired-jwt");
    mockCookieStore.values.set("callsync_refresh_token", "ref-before-pwd");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(new Response("{}", { status: 401 }))
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "fresh-jwt",
            refresh_token: "ref-rotated-during-pwd",
            expires_in: 900,
            active_organization_id: "org-a",
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ status: "ok", message: "Changed" }), { status: 200 })
      );
    vi.stubGlobal("fetch", fetchMock);

    const { POST } = await import("@/app/api/auth/change-password/route");
    const res = await POST(
      new NextRequest("http://localhost:3000/api/auth/change-password", {
        method: "POST",
        headers: { origin: "http://localhost:3000", "content-type": "application/json" },
        body: JSON.stringify({ current_password: "old", new_password: "new-password-123" }),
      })
    );
    expect(res.status).toBe(200);

    const { refreshSessionSingleFlight } = await import("@/lib/auth/refresh");
    const retried = await refreshSessionSingleFlight({
      refreshToken: "ref-rotated-during-pwd",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(retried.ok).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(3);
  });

  it("F-06: CSRF blocks missing Origin+Referer unless Sec-Fetch-Site is same-origin; workspace CSP omits unsafe-inline for script-src", () => {
    const noHeadersReq = new NextRequest("http://localhost:3000/api/proxy/crm/accounts", {
      method: "POST",
    });
    expect(validateCsrfRequest(noHeadersReq)?.status).toBe(403);

    const sameOriginMetaReq = new NextRequest("http://localhost:3000/api/proxy/crm/accounts", {
      method: "POST",
      headers: { "sec-fetch-site": "same-origin" },
    });
    expect(validateCsrfRequest(sameOriginMetaReq)).toBeNull();

    const csp = buildWorkspaceCsp("test-nonce-123");
    expect(csp).toContain("script-src 'self' 'nonce-test-nonce-123'");
    const scriptSrc = csp
      .split(";")
      .map((d) => d.trim())
      .find((d) => d.startsWith("script-src"));
    expect(scriptSrc).toBeTruthy();
    expect(scriptSrc).not.toContain("'unsafe-inline'");
  });
});
