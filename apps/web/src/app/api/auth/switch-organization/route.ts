import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { setSessionCookies } from "@/lib/auth/cookies";
import type { ApiSchemas } from "@/types/api";

export async function POST(request: Request) {
  let body: unknown;
  try {
    body = await request.json();
  } catch {
    return NextResponse.json(
      { error: { code: "INVALID_JSON", message: "Invalid JSON request body." } },
      { status: 400 }
    );
  }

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
