import { NextRequest, NextResponse } from "next/server";
import {
  ALLOWED_PROXY_METHODS,
  readBoundedChunkBuffer,
  validateProxySegments,
} from "@/lib/api/proxy-security";
import { backendFetch, getApiBaseUrl } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import {
  clearSessionCookies,
  readSessionCookies,
  setSessionCookies,
} from "@/lib/auth/cookies";
import { refreshSessionSingleFlight } from "@/lib/auth/refresh";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

const SHA256_HEX_RE = /^[0-9a-f]{64}$/i;

function errorResponse(
  status: number,
  code: string,
  message: string
): NextResponse {
  return NextResponse.json(
    { error: { code, message, correlation_id: "", details: [] } },
    { status, headers: { "Cache-Control": "no-store" } }
  );
}

async function handleBinaryChunkUpload(
  request: NextRequest,
  targetPath: string
): Promise<NextResponse> {
  const chunkSha = request.headers.get("x-chunk-sha256")?.trim() ?? "";
  if (!SHA256_HEX_RE.test(chunkSha)) {
    return errorResponse(
      400,
      "VALIDATION_ERROR",
      "X-Chunk-SHA256 must be a 64-character hex digest."
    );
  }

  const bounded = await readBoundedChunkBuffer(request);
  if (!bounded.ok) {
    return errorResponse(bounded.status, "CHUNK_PAYLOAD_INVALID", bounded.message);
  }

  const baseUrl = getApiBaseUrl();
  const session = await readSessionCookies();
  let accessToken = session.accessToken;
  let activeOrgId = session.orgId;

  if (!accessToken && session.refreshToken) {
    const refreshed = await refreshSessionSingleFlight({
      refreshToken: session.refreshToken,
      orgId: activeOrgId,
      apiBaseUrl: baseUrl,
    });
    if (refreshed.ok) {
      accessToken = refreshed.tokens.accessToken;
      activeOrgId = refreshed.tokens.activeOrgId;
      await setSessionCookies({
        accessToken,
        refreshToken: refreshed.tokens.refreshToken,
        orgId: activeOrgId,
        expiresInSeconds: refreshed.tokens.expiresIn,
      });
    } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
      return errorResponse(
        refreshed.status,
        "ORG_CONTEXT_SUPERSEDED",
        "Organization context changed during chunk upload authentication refresh."
      );
    } else if (refreshed.revokedOrInvalid) {
      await clearSessionCookies();
    }
  }

  if (!accessToken) {
    return errorResponse(401, "UNAUTHORIZED", "Authentication required.");
  }

  const sendChunk = async (bearer: string, orgId: string | null) => {
    const upstreamHeaders = new Headers();
    upstreamHeaders.set("Authorization", `Bearer ${bearer}`);
    if (orgId) upstreamHeaders.set("X-Organization-ID", orgId);
    upstreamHeaders.set("Content-Type", "application/octet-stream");
    upstreamHeaders.set("X-Chunk-SHA256", chunkSha);

    return fetch(`${baseUrl}/api/v1${targetPath}`, {
      method: "PUT",
      headers: upstreamHeaders,
      body: bounded.buffer,
      cache: "no-store",
    });
  };

  let upstream: Response;
  try {
    upstream = await sendChunk(accessToken, activeOrgId);
    if (upstream.status === 401 && session.refreshToken) {
      const refreshed = await refreshSessionSingleFlight({
        refreshToken: session.refreshToken,
        orgId: activeOrgId,
        apiBaseUrl: baseUrl,
      });
      if (refreshed.ok) {
        await setSessionCookies({
          accessToken: refreshed.tokens.accessToken,
          refreshToken: refreshed.tokens.refreshToken,
          orgId: refreshed.tokens.activeOrgId,
          expiresInSeconds: refreshed.tokens.expiresIn,
        });
        upstream = await sendChunk(
          refreshed.tokens.accessToken,
          refreshed.tokens.activeOrgId
        );
      } else if (refreshed.superseded && !refreshed.revokedOrInvalid) {
        return errorResponse(
          refreshed.status,
          "ORG_CONTEXT_SUPERSEDED",
          "Organization context changed during chunk upload authentication refresh."
        );
      } else if (refreshed.revokedOrInvalid) {
        await clearSessionCookies();
      }
    }
  } catch (err) {
    return errorResponse(
      503,
      "UPSTREAM_UNAVAILABLE",
      err instanceof Error
        ? `Unable to reach CallSync API: ${err.message}`
        : "Unable to reach CallSync API."
    );
  }

  const text = await upstream.text();
  let payload: unknown = null;
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = {
        error: {
          code: upstream.ok ? "OK" : "UPSTREAM_ERROR",
          message: text,
          correlation_id: "",
          details: [],
        },
      };
    }
  }

  return NextResponse.json(payload, {
    status: upstream.status,
    headers: { "Cache-Control": "no-store" },
  });
}

async function handleProxy(request: NextRequest, context: RouteContext) {
  if (!ALLOWED_PROXY_METHODS.has(request.method.toUpperCase())) {
    return errorResponse(405, "METHOD_NOT_ALLOWED", "HTTP method not permitted.");
  }

  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;

  const { path } = await context.params;
  const validated = validateProxySegments(path);
  if (!validated.ok) {
    return errorResponse(400, "INVALID_PROXY_PATH", validated.message);
  }

  const search = request.nextUrl.search;
  const targetPath = `/${validated.normalizedPath}${search}`;

  if (validated.isChunkUpload && request.method === "PUT") {
    return handleBinaryChunkUpload(request, targetPath);
  }

  let body: string | undefined;
  if (!["GET", "HEAD", "DELETE"].includes(request.method)) {
    const raw = await request.text();
    if (raw) body = raw;
  }

  const upstreamHeaders: Record<string, string> = {};
  const contentType = request.headers.get("content-type");
  if (contentType && contentType.toLowerCase().includes("application/json")) {
    upstreamHeaders["Content-Type"] = "application/json";
  }

  const result = await backendFetch(targetPath, {
    method: request.method,
    body,
    headers: upstreamHeaders,
  });

  if (result.status === 204) {
    return new NextResponse(null, {
      status: 204,
      headers: { "Cache-Control": "no-store" },
    });
  }

  return NextResponse.json(
    result.data ?? {
      error: {
        code: result.ok ? "OK" : "UPSTREAM_ERROR",
        message: result.errorMessage ?? "Request failed.",
        correlation_id: "",
        details: [],
      },
    },
    {
      status: result.status,
      headers: { "Cache-Control": "no-store" },
    }
  );
}

export const GET = handleProxy;
export const POST = handleProxy;
export const PUT = handleProxy;
export const PATCH = handleProxy;
export const DELETE = handleProxy;
