import { NextRequest, NextResponse } from "next/server";

const MUTATING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function getExpectedOrigins(request: NextRequest): Set<string> {
  const origins = new Set<string>();
  origins.add(request.nextUrl.origin);

  const host = request.headers.get("x-forwarded-host") ?? request.headers.get("host");
  const proto =
    request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim() ||
    request.nextUrl.protocol.replace(":", "") ||
    "https";

  if (host) {
    origins.add(`${proto}://${host}`);
    if (host.startsWith("localhost:") || host.startsWith("127.0.0.1:")) {
      origins.add(`http://${host}`);
    }
  }
  return origins;
}

/**
 * Defense-in-depth CSRF check for mutating BFF requests alongside SameSite=Lax HTTP-only cookies.
 * Rejects cross-site Fetch Metadata requests and mismatched Origin/Referer headers.
 */
export function validateCsrfRequest(request: NextRequest): NextResponse | null {
  if (!MUTATING_METHODS.has(request.method.toUpperCase())) {
    return null;
  }

  const secFetchSite = request.headers.get("sec-fetch-site")?.toLowerCase();
  if (secFetchSite === "cross-site") {
    return NextResponse.json(
      {
        error: {
          code: "CSRF_REJECTED",
          message: "Cross-site state-changing request rejected.",
          correlation_id: "",
          details: [],
        },
      },
      { status: 403 }
    );
  }

  const expectedOrigins = getExpectedOrigins(request);
  const originHeader = request.headers.get("origin");
  if (originHeader) {
    try {
      const parsedOrigin = new URL(originHeader).origin;
      if (!expectedOrigins.has(parsedOrigin)) {
        return NextResponse.json(
          {
            error: {
              code: "CSRF_REJECTED",
              message: "Request origin mismatch.",
              correlation_id: "",
              details: [],
            },
          },
          { status: 403 }
        );
      }
      return null;
    } catch {
      return NextResponse.json(
        {
          error: {
            code: "CSRF_REJECTED",
            message: "Malformed Origin header.",
            correlation_id: "",
            details: [],
          },
        },
        { status: 403 }
      );
    }
  }

  const refererHeader = request.headers.get("referer");
  if (refererHeader) {
    try {
      const parsedReferer = new URL(refererHeader).origin;
      if (!expectedOrigins.has(parsedReferer)) {
        return NextResponse.json(
          {
            error: {
              code: "CSRF_REJECTED",
              message: "Request referer mismatch.",
              correlation_id: "",
              details: [],
            },
          },
          { status: 403 }
        );
      }
      return null;
    } catch {
      return NextResponse.json(
        {
          error: {
            code: "CSRF_REJECTED",
            message: "Malformed Referer header.",
            correlation_id: "",
            details: [],
          },
        },
        { status: 403 }
      );
    }
  }

  // Both Origin and Referer are absent: only allow when Fetch Metadata explicitly guarantees same-origin.
  if (secFetchSite === "same-origin") {
    return null;
  }

  return NextResponse.json(
    {
      error: {
        code: "CSRF_REJECTED",
        message: "Missing Origin or Referer header on state-changing request.",
        correlation_id: "",
        details: [],
      },
    },
    { status: 403 }
  );
}

/**
 * Validates internal redirect paths to prevent open redirects.
 */
export function sanitizeInternalRedirectPath(
  candidate: string | null | undefined,
  fallback = "/dashboard"
): string {
  if (!candidate) return fallback;
  const trimmed = candidate.trim();
  if (
    !trimmed.startsWith("/") ||
    trimmed.startsWith("//") ||
    trimmed.startsWith("/\\") ||
    trimmed.includes("://") ||
    trimmed.startsWith("/api/") ||
    trimmed === "/api"
  ) {
    return fallback;
  }
  return trimmed;
}
