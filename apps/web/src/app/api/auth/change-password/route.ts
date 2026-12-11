import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";

export async function POST(request: Request) {
  const body = await request.json().catch(() => null);
  const res = await backendFetch("/auth/change-password", {
    method: "POST",
    body: JSON.stringify(body ?? {}),
  });
  return NextResponse.json(
    res.data ?? { message: res.errorMessage ?? "Password change failed." },
    { status: res.status }
  );
}
