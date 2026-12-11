import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";

export async function POST(request: Request) {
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
