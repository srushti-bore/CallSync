import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";
import { readSessionCookies, setSessionCookies } from "@/lib/auth/cookies";
import { invalidateRecentlyRotatedForOrgSwitch } from "@/lib/auth/refresh";
import type { ApiSchemas } from "@/types/api";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: { code: "INVALID_JSON", message: "Invalid JSON request body." } },
      { status: 400 }
    );
  }

  const preSwitchSession = await readSessionCookies();
  const res = await backendFetch<ApiSchemas["SwitchOrganizationResponse"]>(
    "/auth/switch-organization",
    {
      method: "POST",
      body: JSON.stringify(body),
    }
  );

  if (!res.ok || !res.data) {
    return NextResponse.json(
      res.data ?? {
        error: {
          code: "SWITCH_ORG_FAILED",
          message: res.errorMessage ?? "Unable to switch organization.",
        },
      },
      { status: res.status }
    );
  }

  // Supersede any cached or in-flight pre-switch refresh entries for both prior and rotated tokens
  invalidateRecentlyRotatedForOrgSwitch(preSwitchSession.refreshToken);
  invalidateRecentlyRotatedForOrgSwitch(res.refreshedTokens?.refreshToken);

  await setSessionCookies({
    accessToken: res.data.access_token,
    orgId: res.data.active_organization_id,
    expiresInSeconds: res.data.expires_in,
  });

  return NextResponse.json(
    {
      active_organization_id: res.data.active_organization_id,
      role: res.data.role,
      scope: res.data.scope,
      permissions: res.data.permissions,
    },
    { status: 200 }
  );
}
