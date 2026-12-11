import { NextRequest } from "next/server";
import { beforeEach, describe, expect, it, vi } from "vitest";
import {
  invalidateRecentlyRotatedForOrgSwitch,
  invalidateRefreshTokenCache,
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

vi.mock("next/headers", () => ({
  cookies: async () => mockCookieStore,
  headers: async () => ({
    get: () => null,
  }),
}));

describe("P0-R1 Stage B (F-02): Organization-Aware Refresh Cache & Switch Concurrency", () => {
  beforeEach(() => {
    mockCookieStore.values.clear();
    mockCookieStore.setCalls = [];
    mockCookieStore.deleteCalls = [];
    resetRefreshCoordinatorForTests();
    vi.restoreAllMocks();
  });

  it("F-02 #1 & #3: Org A refresh followed by Org B switch invalidates cache and refuses Org A cache reuse for Org B", async () => {
    mockCookieStore.values.set("callsync_access_token", "acc-org-a");
    mockCookieStore.values.set("callsync_refresh_token", "ref-shared");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id?: string };
        return new Response(
          JSON.stringify({
            access_token: body.organization_id === "org-b" ? "acc-ref-b" : "acc-ref-a",
            refresh_token: body.organization_id === "org-b" ? "ref-2b" : "ref-2a",
            expires_in: 900,
            active_organization_id: body.organization_id ?? "org-a",
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/auth/switch-organization")) {
        return new Response(
          JSON.stringify({
            access_token: "acc-switched-b",
            expires_in: 900,
            active_organization_id: "org-b",
            role: "admin",
            scope: "organization",
            permissions: ["crm:read"],
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    // 1. Refresh under Org A (populates cache scoped strictly to org-a)
    const rA = await refreshSessionSingleFlight({
      refreshToken: "ref-shared",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(rA.ok).toBe(true);
    if (rA.ok) expect(rA.tokens.activeOrgId).toBe("org-a");

    // 2. Request with same refreshToken for org-b BEFORE explicit cache clear -> MUST NOT reuse org-a cache
    const rBMiss = await refreshSessionSingleFlight({
      refreshToken: "ref-shared",
      orgId: "org-b",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(rBMiss.ok).toBe(true);
    if (rBMiss.ok) {
      expect(rBMiss.tokens.activeOrgId).toBe("org-b");
      expect(rBMiss.tokens.accessToken).toBe("acc-ref-b");
    }
    expect(fetchMock).toHaveBeenCalledTimes(2);

    // 3. Switch organization via Route Handler invalidates prior cache for shared refreshToken
    const { POST: switchOrg } = await import("@/app/api/auth/switch-organization/route");
    const switchRes = await switchOrg(
      new NextRequest("http://localhost:3000/api/auth/switch-organization", {
        method: "POST",
        headers: { origin: "http://localhost:3000", "content-type": "application/json" },
        body: JSON.stringify({ organization_id: "org-b" }),
      })
    );
    expect(switchRes.status).toBe(200);
    expect(mockCookieStore.values.get("callsync_org_id")).toBe("org-b");

    // Subsequent call for org-b must not hit any stale cache from before switch
    const rBAfterSwitch = await refreshSessionSingleFlight({
      refreshToken: "ref-shared",
      orgId: "org-b",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(rBAfterSwitch.ok).toBe(true);
    expect(fetchMock).toHaveBeenCalledTimes(4); // 2 refreshes + 1 switch + 1 fresh refresh
  });

  it("F-02 #2 & #7: overlapping Org A refresh and Org B switch rejects stale Org A tokens and suppresses stale Set-Cookie", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-race");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    let resolveOrgARefresh: ((res: Response) => void) | undefined;
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/refresh")) {
        return new Promise<Response>((resolve) => {
          resolveOrgARefresh = resolve;
        });
      }
      if (url.endsWith("/crm/accounts")) {
        return new Response("[]", { status: 200 });
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    // Start an API call for Org A whose access token is missing -> triggers in-flight Org A refresh
    const { GET: proxyGet } = await import("@/app/api/proxy/[...path]/route");
    const orgAReq = new NextRequest("http://localhost:3000/api/proxy/crm/accounts", {
      method: "GET",
    });
    const inFlightProxy = proxyGet(orgAReq, {
      params: Promise.resolve({ path: ["crm", "accounts"] }),
    });

    await vi.waitFor(() => expect(resolveOrgARefresh).toBeDefined());

    // Meanwhile Org B switch completes and settles Org B cookies
    invalidateRecentlyRotatedForOrgSwitch("ref-race");
    mockCookieStore.set("callsync_access_token", "acc-org-b");
    mockCookieStore.set("callsync_org_id", "org-b");
    const setCountAtSwitch = mockCookieStore.setCalls.length;

    // Now the stale Org A /auth/refresh response settles
    resolveOrgARefresh!(
      new Response(
        JSON.stringify({
          access_token: "stale-acc-org-a",
          refresh_token: "stale-ref-2a",
          expires_in: 900,
          active_organization_id: "org-a",
        }),
        { status: 200 }
      )
    );

    const proxyRes = await inFlightProxy;
    expect(proxyRes.status).toBe(409);
    // Must NEVER overwrite Org B cookies or clear Org B cookies
    expect(mockCookieStore.setCalls.length).toBe(setCountAtSwitch);
    expect(mockCookieStore.values.get("callsync_org_id")).toBe("org-b");
    expect(mockCookieStore.values.get("callsync_access_token")).toBe("acc-org-b");
    expect(mockCookieStore.deleteCalls).toHaveLength(0);
  });

  it("F-02 #4: concurrent refreshes in the same organization coalesce onto one /auth/refresh call with organization_id", async () => {
    const fetchMock = vi.fn().mockResolvedValue(
      new Response(
        JSON.stringify({
          access_token: "acc-same-2",
          refresh_token: "ref-same-2",
          expires_in: 900,
          active_organization_id: "org-a",
        }),
        { status: 200 }
      )
    );
    vi.stubGlobal("fetch", fetchMock);

    const results = await Promise.all(
      Array.from({ length: 5 }, () =>
        refreshSessionSingleFlight({
          refreshToken: "ref-same-1",
          orgId: "org-a",
          apiBaseUrl: "http://localhost:8000",
        })
      )
    );

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const body = JSON.parse(String(fetchMock.mock.calls[0]?.[1]?.body ?? "{}")) as {
      organization_id?: string;
    };
    expect(body.organization_id).toBe("org-a");
    for (const r of results) {
      expect(r.ok).toBe(true);
    }
  });

  it("F-02 #5: logout during an in-flight refresh discards rotated tokens and emits zero Set-Cookie headers", async () => {
    let resolveInFlight: ((res: Response) => void) | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        () =>
          new Promise<Response>((resolve) => {
            resolveInFlight = resolve;
          })
      )
    );

    const refreshPromise = refreshSessionSingleFlight({
      refreshToken: "ref-logout-race",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });

    await vi.waitFor(() => expect(resolveInFlight).toBeDefined());
    invalidateRefreshTokenCache("ref-logout-race");

    resolveInFlight!(
      new Response(
        JSON.stringify({
          access_token: "zombie-acc",
          refresh_token: "zombie-ref",
          expires_in: 900,
          active_organization_id: "org-a",
        }),
        { status: 200 }
      )
    );

    const result = await refreshPromise;
    expect(result.ok).toBe(false);
    if (!result.ok) {
      expect(result.revokedOrInvalid).toBe(true);
      expect(result.status).toBe(401);
    }

    // Must NOT be cached for subsequent attempts
    const second = await refreshSessionSingleFlight({
      refreshToken: "ref-logout-race",
      orgId: "org-a",
      apiBaseUrl: "http://localhost:8000",
    });
    expect(second.ok).toBe(false);
  });

  it("F-02 #6: password change during an in-flight SSE refresh rejects rotated tokens and prevents cookie resurrection", async () => {
    mockCookieStore.values.set("callsync_refresh_token", "ref-pwd-race");
    mockCookieStore.values.set("callsync_org_id", "org-a");

    let resolveSseRefresh: ((res: Response) => void) | undefined;
    vi.stubGlobal(
      "fetch",
      vi.fn(
        () =>
          new Promise<Response>((resolve) => {
            resolveSseRefresh = resolve;
          })
      )
    );

    const { GET: sseGet } = await import("@/app/api/events/stream/route");
    const ssePromise = sseGet(new NextRequest("http://localhost:3000/api/events/stream"));

    await vi.waitFor(() => expect(resolveSseRefresh).toBeDefined());
    // Password change invalidates refresh token while SSE refresh is still awaiting backend
    invalidateRefreshTokenCache("ref-pwd-race");

    resolveSseRefresh!(
      new Response(
        JSON.stringify({
          access_token: "zombie-sse-acc",
          refresh_token: "zombie-sse-ref",
          expires_in: 900,
          active_organization_id: "org-a",
        }),
        { status: 200 }
      )
    );

    const sseRes = await ssePromise;
    expect(sseRes.status).toBe(401);
    expect(sseRes.headers.getSetCookie()).toHaveLength(0);
  });
});
