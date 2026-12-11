import { NextRequest } from "next/server";
import { getApiBaseUrl } from "@/lib/api/server";
import { readSessionCookies } from "@/lib/auth/cookies";

export const dynamic = "force-dynamic";

export async function GET(request: NextRequest) {
  const session = await readSessionCookies();
  if (!session.accessToken) {
    return new Response("Authentication required", { status: 401 });
  }

  const headers = new Headers();
  headers.set("Authorization", `Bearer ${session.accessToken}`);
  headers.set("Accept", "text/event-stream");
  if (session.orgId) {
    headers.set("X-Organization-ID", session.orgId);
  }

  const upstream = await fetch(`${getApiBaseUrl()}/api/v1/events/stream`, {
    method: "GET",
    headers,
    signal: request.signal,
    cache: "no-store",
  });

  if (!upstream.ok || !upstream.body) {
    return new Response("Unable to connect to event stream", {
      status: upstream.status || 502,
    });
  }

  return new Response(upstream.body, {
    status: 200,
    headers: {
      "Content-Type": "text/event-stream",
      "Cache-Control": "no-cache, no-transform",
      Connection: "keep-alive",
    },
  });
}
