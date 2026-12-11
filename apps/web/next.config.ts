import type { NextConfig } from "next";

const isDev = process.env.NODE_ENV !== "production";

// Public/static routes keep 'unsafe-inline' solely for static Next.js hydration payloads;
// dynamic authenticated workspace routes receive a per-request strict nonce CSP via middleware.ts.
const staticRouteCsp = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "font-src 'self' data:",
  "img-src 'self' data: blob: https:",
  "media-src 'self' blob: https:",
  "connect-src 'self'",
  "frame-ancestors 'none'",
  "base-uri 'self'",
  "form-action 'self'",
].join("; ");

const nextConfig: NextConfig = {
  reactStrictMode: true,
  poweredByHeader: false,
  transpilePackages: ["@callsync/api-contracts"],
  async headers() {
    return [
      {
        source: "/((?!dashboard|analytics|crm|calls|settings).*)",
        headers: [
          {
            key: "Content-Security-Policy",
            value: staticRouteCsp,
          },
        ],
      },
      {
        source: "/(.*)",
        headers: [
          {
            key: "X-Frame-Options",
            value: "DENY",
          },
          {
            key: "X-Content-Type-Options",
            value: "nosniff",
          },
          {
            key: "Referrer-Policy",
            value: "strict-origin-when-cross-origin",
          },
          {
            key: "Permissions-Policy",
            value: "camera=(), microphone=(), geolocation=()",
          },
        ],
      },
    ];
  },
};

export default nextConfig;
