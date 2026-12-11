import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import type { ApiSchemas } from "@/types/api";

export async function GET() {
  const res = await backendFetch<ApiSchemas["MeResponse"]>("/auth/me", {
    method: "GET",
  });

  if (!res.ok || !res.data) {
    return NextResponse.json(
      res.data ?? {
        error: {
          code: "UNAUTHORIZED",
          message: res.errorMessage ?? "Not authenticated.",
        },
      },
      { status: res.status }
    );
  }

  return NextResponse.json(res.data, { status: 200 });
}
