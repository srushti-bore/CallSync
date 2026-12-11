import { NextRequest, NextResponse } from "next/server";
import { backendFetch, getApiBaseUrl } from "@/lib/api/server";
import { readSessionCookies } from "@/lib/auth/cookies";

type RouteContext = {
  params: Promise<{ path: string[] }>;
};

async function handleProxy(request: NextRequest, context: RouteContext) {
  const { path } = await context.params;
  const joined = path.join("/");
  const search = request.nextUrl.search;
  const targetPath = `/${joined}${search}`;

  const contentType = request.headers.get("content-type") ?? "";
  const chunkSha = request.headers.get("x-chunk-sha256");

  // Binary chunk upload path for PUT /recordings/upload-sessions/{id}/chunks/{idx}
  if (
    request.method === "PUT" &&
    joined.includes("recordings/upload-sessions/") &&
    joined.includes("/chunks/")
  ) {
    const session = await readSessionCookies();
    if (!session.accessToken) {
      return NextResponse.json(
        { error: { code: "UNAUTHORIZED", message: "Authentication required." } },
        { status: 401 }
      );
    }
    const rawBuffer = await request.arrayBuffer();
    const upstreamHeaders = new Headers();
    upstreamHeaders.set("Authorization", `Bearer ${session.accessToken}`);
    if (session.orgId) upstreamHeaders.set("X-Organization-ID", session.orgId);
    if (contentType) upstreamHeaders.set("Content-Type", contentType);
    if (chunkSha) upstreamHeaders.set("X-Chunk-SHA256", chunkSha);

    const upstream = await fetch(`${getApiBaseUrl()}/api/v1${targetPath}`, {
      method: "PUT",
      headers: upstreamHeaders,
      body: rawBuffer,
      cache: "no-store",
    });

    const text = await upstream.text();
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = { message: text };
      }
    }
    return NextResponse.json(payload, { status: upstream.status });
  }

  let body: string | undefined;
  if (!["GET", "HEAD", "DELETE"].includes(request.method)) {
    const raw = await request.text();
    if (raw) body = raw;
  }

  const upstreamHeaders: Record<string, string> = {};
  if (contentType) upstreamHeaders["Content-Type"] = contentType;
  if (chunkSha) upstreamHeaders["X-Chunk-SHA256"] = chunkSha;

  const result = await backendFetch(targetPath, {
    method: request.method,
    body,
    headers: upstreamHeaders,
  });

  if (result.status === 204) {
    return new NextResponse(null, { status: 204 });
  }

  return NextResponse.json(
    result.data ?? {
      error: {
        code: result.ok ? "OK" : "UPSTREAM_ERROR",
        message: result.errorMessage ?? "Request failed.",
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
