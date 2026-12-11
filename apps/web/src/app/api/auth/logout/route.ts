import { NextResponse } from "next/server";
import { backendFetch } from "@/lib/api/server";
import { clearSessionCookies, readSessionCookies } from "@/lib/auth/cookies";

export async function POST() {
  const session = await readSessionCookies();
  if (session.refreshToken) {
    await backendFetch("/auth/logout", {
      method: "POST",
      body: JSON.stringify({ refresh_token: session.refreshToken }),
      requireAuth: Boolean(session.accessToken),
    });
  }
  await clearSessionCookies();
  return NextResponse.json({ message: "Signed out" }, { status: 200 });
}
