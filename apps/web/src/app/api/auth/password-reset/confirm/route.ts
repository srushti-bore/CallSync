import { NextRequest, NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { validateCsrfRequest } from "@/lib/auth/csrf";

export async function POST(request: NextRequest) {
  const csrfFailure = validateCsrfRequest(request);
  if (csrfFailure) return csrfFailure;
  const body = await request.json().catch(() => null);
  const res = await backendFetch("/auth/password-reset/confirm", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
    requireAuth: false,
  });
  return NextResponse.json(
    res.data ?? { message: res.errorMessage ?? "Password reset confirm failed." },
    { status: res.status }
  );
}
