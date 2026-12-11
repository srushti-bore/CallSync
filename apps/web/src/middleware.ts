import { NextRequest, NextResponse } from "next/server";

const isDev = process.env.NODE_ENV !== "production";

export function buildWorkspaceCsp(nonce: string): string {
  return [
    "default-src 'self'",
    `script-src 'self' 'nonce-${nonce}'${isDev ? " 'unsafe-eval'" : ""}`,
    "style-src 'self' 'unsafe-inline'",
    "font-src 'self' data:",
    "img-src 'self' data: blob: https:",
    "media-src 'self' blob: https:",
    "connect-src 'self'",
    "frame-ancestors 'none'",
    "base-uri 'self'",
    "form-action 'self'",
  ].join("; ");
}

export function middleware(request: NextRequest) {
  const requestHeaders = new Headers(request.headers);
  const currentPath = `${request.nextUrl.pathname}${request.nextUrl.search}`;
  requestHeaders.set("x-callsync-pathname", currentPath);

  const nonce = btoa(crypto.randomUUID());
  const cspHeader = buildWorkspaceCsp(nonce);
  requestHeaders.set("x-nonce", nonce);
  requestHeaders.set("Content-Security-Policy", cspHeader);

  const response = NextResponse.next({
    request: {
      headers: requestHeaders,
    },
  });
  response.headers.set("Content-Security-Policy", cspHeader);
  return response;
}

export const config = {
  matcher: [
    "/dashboard/:path*",
    "/analytics/:path*",
    "/crm/:path*",
    "/calls/:path*",
    "/settings/:path*",
  ],
};
