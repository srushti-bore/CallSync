import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";

export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  const res = await backendFetch("/auth/password-reset/request", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
    requireAuth: false,
  });
  return NextResponse.json(
    res.data ?? { message: res.errorMessage ?? "Reset request processed." },
    { status: res.status }
  );
}
