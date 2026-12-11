import * as React from "react";
import { redirect } from "next/navigation";
import { WorkspaceShell } from "@/components/shell/workspace-shell";
import { getServerSessionState } from "@/lib/api/server";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const session = await getServerSessionState();
  if (!session.user) {
    if (session.needsRefresh) {
      redirect(
        `/api/auth/session-refresh?next=${encodeURIComponent(session.pathname)}`
      );
    }
    redirect("/sign-in");
  }

  return (
    <OrganizationSessionProvider initialUser={session.user}>
      <WorkspaceShell>{children}</WorkspaceShell>
    </OrganizationSessionProvider>
  );
}
