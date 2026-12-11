import { createHash } from "node:crypto";

export interface RefreshedSessionTokens {
  accessToken: string;
  refreshToken: string;
  expiresIn: number;
  activeOrgId: string | null;
}

export type RefreshResult =
  | { ok: true; tokens: RefreshedSessionTokens }
  | { ok: false; revokedOrInvalid: boolean; status: number; superseded?: boolean };

const RECENT_ROTATION_TTL_MS = 5_000;
const REVOKED_TOKEN_TTL_MS = 60_000;
const MAX_CACHE_ENTRIES = 500;

interface RecentRotationEntry {
  result: RefreshedSessionTokens;
  requestedOrgId: string | null;
  epoch: number;
  expiresAt: number;
}

const inFlightRefreshes = new Map<string, Promise<RefreshResult>>();
const recentlyRotatedCache = new Map<string, RecentRotationEntry>();
const knownRevokedTokens = new Map<string, number>();
// Monotonic per-token-hash mutation epoch bumped on org switch, logout, or password change
// so an overlapping in-flight refresh for an earlier state cannot cache or emit stale cookies.
const tokenMutationEpoch = new Map<string, number>();

function hashRefreshToken(token: string): string {
  return createHash("sha256").update(token).digest("hex");
}

function getFlightKey(tokenKey: string, orgId: string | null): string {
  return `${tokenKey}:${orgId ?? "none"}`;
}

function getMutationEpoch(tokenKey: string): number {
  return tokenMutationEpoch.get(tokenKey) ?? 0;
}

function bumpMutationEpoch(tokenKey: string): number {
  const next = getMutationEpoch(tokenKey) + 1;
  tokenMutationEpoch.set(tokenKey, next);
  return next;
}

function pruneExpiredCaches(now: number) {
  for (const [key, entry] of recentlyRotatedCache.entries()) {
    if (entry.expiresAt <= now) recentlyRotatedCache.delete(key);
  }
  for (const [key, expiresAt] of knownRevokedTokens.entries()) {
    if (expiresAt <= now) knownRevokedTokens.delete(key);
  }
  while (recentlyRotatedCache.size > MAX_CACHE_ENTRIES) {
    const oldest = recentlyRotatedCache.keys().next().value;
    if (!oldest) break;
    recentlyRotatedCache.delete(oldest);
  }
  while (knownRevokedTokens.size > MAX_CACHE_ENTRIES) {
    const oldest = knownRevokedTokens.keys().next().value;
    if (!oldest) break;
    knownRevokedTokens.delete(oldest);
  }
  while (tokenMutationEpoch.size > MAX_CACHE_ENTRIES) {
    const oldest = tokenMutationEpoch.keys().next().value;
    if (!oldest) break;
    tokenMutationEpoch.delete(oldest);
  }
}

export function invalidateRefreshTokenCache(refreshToken?: string | null) {
  if (!refreshToken) return;
  const key = hashRefreshToken(refreshToken);
  bumpMutationEpoch(key);
  for (const flightKey of inFlightRefreshes.keys()) {
    if (flightKey.startsWith(`${key}:`)) {
      inFlightRefreshes.delete(flightKey);
    }
  }
  recentlyRotatedCache.delete(key);
  knownRevokedTokens.set(key, Date.now() + REVOKED_TOKEN_TTL_MS);
}

/**
 * Supersede any cached or in-flight refresh results for this refresh token when
 * the user switches active organizations, preventing stale Org A tokens from
 * overwriting Org B session cookies.
 */
export function invalidateRecentlyRotatedForOrgSwitch(refreshToken?: string | null) {
  if (!refreshToken) return;
  const key = hashRefreshToken(refreshToken);
  bumpMutationEpoch(key);
  recentlyRotatedCache.delete(key);
  for (const flightKey of inFlightRefreshes.keys()) {
    if (flightKey.startsWith(`${key}:`)) {
      inFlightRefreshes.delete(flightKey);
    }
  }
}

export function resetRefreshCoordinatorForTests() {
  inFlightRefreshes.clear();
  recentlyRotatedCache.clear();
  knownRevokedTokens.clear();
  tokenMutationEpoch.clear();
}

/**
 * Single-flight refresh coordinator for the Node.js BFF runtime.
 *
 * Deployment topology note:
 * - Within a single Node.js BFF instance, concurrent requests presenting the same refresh
 *   token and organization context share one upstream POST /api/v1/auth/refresh call.
 * - Across horizontally scaled multi-instance serverless nodes without shared Redis access
 *   (TDD §3.1 prohibits direct frontend-to-Redis connections), backend reuse detection
 *   remains authoritative.
 */
export async function refreshSessionSingleFlight(params: {
  refreshToken: string;
  orgId: string | null;
  apiBaseUrl: string;
}): Promise<RefreshResult> {
  const now = Date.now();
  pruneExpiredCaches(now);

  const tokenKey = hashRefreshToken(params.refreshToken);
  const flightKey = getFlightKey(tokenKey, params.orgId);

  // Never retry a token already known to be revoked/invalid
  const revokedUntil = knownRevokedTokens.get(tokenKey);
  if (revokedUntil && revokedUntil > now) {
    return { ok: false, revokedOrInvalid: true, status: 401 };
  }

  // Short grace cache for concurrent browser requests in the SAME organization context
  const startEpoch = getMutationEpoch(tokenKey);
  const recent = recentlyRotatedCache.get(tokenKey);
  if (
    recent &&
    recent.expiresAt > now &&
    recent.epoch === startEpoch &&
    recent.requestedOrgId === params.orgId &&
    (params.orgId === null || recent.result.activeOrgId === params.orgId)
  ) {
    return { ok: true, tokens: recent.result };
  }

  const existingFlight = inFlightRefreshes.get(flightKey);
  if (existingFlight) {
    return existingFlight;
  }

  const flightHolder: { promise?: Promise<RefreshResult> } = {};
  const flight = (async (): Promise<RefreshResult> => {
    try {
      const res = await fetch(`${params.apiBaseUrl}/api/v1/auth/refresh`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          ...(params.orgId ? { "X-Organization-ID": params.orgId } : {}),
        },
        body: JSON.stringify({
          refresh_token: params.refreshToken,
          ...(params.orgId ? { organization_id: params.orgId } : {}),
        }),
        cache: "no-store",
      });

      // Check if logout or password change invalidated this token while upstream fetch was in flight
      const postRevokedUntil = knownRevokedTokens.get(tokenKey);
      if (postRevokedUntil && postRevokedUntil > Date.now()) {
        return { ok: false, revokedOrInvalid: true, superseded: true, status: 401 };
      }

      // Check if an org switch superseded this request's organization context mid-flight
      if (getMutationEpoch(tokenKey) !== startEpoch) {
        return { ok: false, revokedOrInvalid: false, superseded: true, status: 409 };
      }

      if (!res.ok) {
        const revokedOrInvalid = res.status === 401 || res.status === 403;
        if (revokedOrInvalid) {
          knownRevokedTokens.set(tokenKey, Date.now() + REVOKED_TOKEN_TTL_MS);
        }
        return { ok: false, revokedOrInvalid, status: res.status };
      }

      const json = (await res.json()) as {
        access_token: string;
        refresh_token: string;
        expires_in: number;
        active_organization_id?: string | null;
      };

      const tokens: RefreshedSessionTokens = {
        accessToken: json.access_token,
        refreshToken: json.refresh_token,
        expiresIn: json.expires_in,
        activeOrgId: json.active_organization_id ?? params.orgId,
      };

      recentlyRotatedCache.set(tokenKey, {
        result: tokens,
        requestedOrgId: params.orgId,
        epoch: startEpoch,
        expiresAt: Date.now() + RECENT_ROTATION_TTL_MS,
      });

      return { ok: true, tokens };
    } catch {
      return { ok: false, revokedOrInvalid: false, status: 503 };
    } finally {
      if (inFlightRefreshes.get(flightKey) === flightHolder.promise) {
        inFlightRefreshes.delete(flightKey);
      }
    }
  })();

  flightHolder.promise = flight;
  inFlightRefreshes.set(flightKey, flight);
  return flight;
}
