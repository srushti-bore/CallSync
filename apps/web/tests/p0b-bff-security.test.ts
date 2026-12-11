import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  readBoundedChunkBuffer,
  validateProxySegments,
} from "@/lib/api/proxy-security";
import {
  sanitizeInternalRedirectPath,
  validateCsrfRequest,
} from "@/lib/auth/csrf";
import {
  refreshSessionSingleFlight,
  resetRefreshCoordinatorForTests,
} from "@/lib/auth/refresh";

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

const mockHeaders = new Map<string, string>();

vi.mock("next/headers", () => ({
  cookies: async () => mockCookieStore,
  headers: async () => ({
    get: (key: string) => mockHeaders.get(key.toLowerCase()) ?? null,
  }),
}));

describe("Stage C (P0-B): BFF Auth, Concurrency, Proxy, SSE & CSRF Security", () => {
  beforeEach(() => {
    mockCookieStore.values.clear();
    mockCookieStore.setCalls = [];
    mockCookieStore.deleteCalls = [];
    mockHeaders.clear();
    resetRefreshCoordinatorForTests();
    vi.restoreAllMocks();
  });

  it("S-01: getServerSessionState never mutates cookies in RSC and signals needsRefresh", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "refresh-abc");
    mockCookieStore.values.set("callsync_org_id", "org-1");
    mockHeaders.set("x-callsync-pathname", "/crm/accounts?include_archived=true");

    const fetchSpy = vi.fn();
    vi.stubGlobal("fetch", fetchSpy);

    const { getServerSessionState } = await import("@/lib/api/server");
    const state = await getServerSessionState();

    expect(state.user).toBeNull();
    expect(state.needsRefresh).toBe(true);
    expect(state.pathname).toBe("/crm/accounts?include_archived=true");
    expect(mockCookieStore.setCalls).toHaveLength(0);
    expect(mockCookieStore.deleteCalls).toHaveLength(0);
    expect(fetchSpy).not.toHaveBeenCalled();
  });

  it("S-01: GET /api/auth/session-refresh rotates cookies in Route Handler and blocks open redirects", async () => {
    expect(sanitizeInternalRedirectPath("//evil.com")).toBe("/dashboard");
    expect(sanitizeInternalRedirectPath("https://evil.com")).toBe("/dashboard");
    expect(sanitizeInternalRedirectPath("/api/proxy/crm/accounts")).toBe("/dashboard");
    expect(sanitizeInternalRedirectPath("/crm/leads")).toBe("/crm/leads");

    mockCookieStore.values.set("callsync_refresh_token", "refresh-valid");
    mockCookieStore.values.set("callsync_org_id", "org-1");

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(
          JSON.stringify({
            access_token: "new-access",
            refresh_token: "new-refresh",
            expires_in: 900,
            active_organization_id: "org-1",
          }),
          { status: 200 }
        )
      )
    );

    const { GET } = await import("@/app/api/auth/session-refresh/route");
    const req = new NextRequest(
      "http://localhost:3000/api/auth/session-refresh?next=//evil.com"
    );
    const res = await GET(req);

    expect(res.status).toBe(307);
    expect(res.headers.get("location")).toBe("http://localhost:3000/dashboard");
    const setCookies = res.headers.getSetCookie();
    expect(setCookies.some((c) => c.includes("callsync_access_token=new-access"))).toBe(true);
    expect(setCookies.some((c) => c.includes("callsync_refresh_token=new-refresh"))).toBe(true);
  });

  it("S-02: single-flight refresh coalesces concurrent requests and blocks retrying revoked tokens", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: "acc-2",
          refresh_token: "ref-2",
          expires_in: 900,
          active_organization_id: "org-1",
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const results = await Promise.all(
      Array.from({ length: 5 }, () =>
        refreshSessionSingleFlight({
          refreshToken: "ref-1",
          orgId: "org-1",
          apiBaseUrl: "http://localhost:8000",
        })
      )
    );

    expect(fetchMock).toHaveBeenCalledTimes(1);
    for (const r of results) {
      expect(r.ok).toBe(true);
      if (r.ok) {
        expect(r.tokens.refreshToken).toBe("ref-2");
      }
    }

    // Revoked token is cached as invalid and never retried
    fetchMock.mockResolvedValueOnce(
      new Response(JSON.stringify({ error: { message: "Revoked" } }), {
        status: 401,
      })
    );
    const rev1 = await refreshSessionSingleFlight({
      refreshToken: "revoked-token",
      orgId: "org-1",
      apiBaseUrl: "http://localhost:8000",
    });
    const rev2 = await refreshSessionSingleFlight({
      refreshToken: "revoked-token",
      orgId: "org-1",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(rev1.ok).toBe(false);
    expect(rev2.ok).toBe(false);
    expect(fetchMock).toHaveBeenCalledTimes(2);
  });

  it("S-03: validateProxySegments blocks traversal, auth routes, and enforces prefix allowlist", () => {
    expect(validateProxySegments(["..", "health"]).ok).toBe(false);
    expect(validateProxySegments(["%2e%2e", "health"]).ok).toBe(false);
    expect(validateProxySegments(["crm\\accounts"]).ok).toBe(false);
    expect(validateProxySegments(["auth", "login"]).ok).toBe(false);
    expect(validateProxySegments(["events", "stream"]).ok).toBe(false);

    const valid = validateProxySegments([
      "recordings",
      "upload-sessions",
      "11111111-1111-1111-1111-111111111111",
      "chunks",
      "0",
    ]);
    expect(valid.ok).toBe(true);
    if (valid.ok) {
      expect(valid.isChunkUpload).toBe(true);
    }
  });

  it("S-03: readBoundedChunkBuffer enforces max chunk size before buffering", async () => {
    const oversizedHeaderReq = new Request("http://localhost:3000/api/proxy/test", {
      method: "PUT",
      headers: { "content-length": String(11 * 1024 * 1024) },
      body: new Uint8Array([1, 2, 3]),
    });
    const res1 = await readBoundedChunkBuffer(oversizedHeaderReq, 1024);
    expect(res1.ok).toBe(false);
    if (!res1.ok) expect(res1.status).toBe(413);

    const streamTooLargeReq = new Request("http://localhost:3000/api/proxy/test", {
      method: "PUT",
      body: new Uint8Array(2048),
    });
    const res2 = await readBoundedChunkBuffer(streamTooLargeReq, 1024);
    expect(res2.ok).toBe(false);
    if (!res2.ok) expect(res2.status).toBe(413);
  });

  it("S-03 & S-05: SSE proxy refreshes expired access token and returns Set-Cookie headers", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-sse-1");
    mockCookieStore.values.set("callsync_org_id", "org-1");

    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(
          JSON.stringify({
            access_token: "acc-sse-2",
            refresh_token: "ref-sse-2",
            expires_in: 900,
            active_organization_id: "org-1",
          }),
          { status: 200 }
        )
      )
      .mockResolvedValueOnce(
        new Response("event: connected\ndata: {}\n\n", {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        })
      );
    vi.stubGlobal("fetch", fetchMock);

    const { GET } = await import("@/app/api/events/stream/route");
    const req = new NextRequest("http://localhost:3000/api/events/stream");
    const res = await GET(req);

    expect(res.status).toBe(200);
    expect(res.headers.get("content-type")).toBe("text/event-stream");
    expect(
      res.headers.getSetCookie().some((c) => c.includes("callsync_access_token=acc-sse-2"))
    ).toBe(true);
  });

  it("S-05: CSRF check blocks cross-site/mismatched Origin and change-password clears cookies", async () => {
    const crossSiteReq = new NextRequest("http://localhost:3000/api/proxy/crm/accounts", {
      method: "POST",
      headers: { "sec-fetch-site": "cross-site", origin: "https://evil.test" },
    });
    expect(validateCsrfRequest(crossSiteReq)?.status).toBe(403);

    const mismatchOriginReq = new NextRequest("http://localhost:3000/api/auth/login", {
      method: "POST",
      headers: { origin: "https://attacker.test" },
    });
    expect(validateCsrfRequest(mismatchOriginReq)?.status).toBe(403);

    const sameOriginReq = new NextRequest("http://localhost:3000/api/auth/login", {
      method: "POST",
      headers: { origin: "http://localhost:3000", "sec-fetch-site": "same-origin" },
    });
    expect(validateCsrfRequest(sameOriginReq)).toBeNull();

    // change-password clears cookies on 200 OK
    mockCookieStore.values.set("callsync_access_token", "acc-1");
    mockCookieStore.values.set("callsync_refresh_token", "ref-1");
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(JSON.stringify({ status: "ok", message: "Changed" }), {
          status: 200,
        })
      )
    );
    const { POST } = await import("@/app/api/auth/change-password/route");
    const pwdReq = new NextRequest("http://localhost:3000/api/auth/change-password", {
      method: "POST",
      headers: { origin: "http://localhost:3000", "content-type": "application/json" },
      body: JSON.stringify({ current_password: "old", new_password: "new-password-123" }),
    });
    const pwdRes = await POST(pwdReq);
    expect(pwdRes.status).toBe(200);
    expect(mockCookieStore.deleteCalls).toContain("callsync_access_token");
    expect(mockCookieStore.deleteCalls).toContain("callsync_refresh_token");
  });
});
