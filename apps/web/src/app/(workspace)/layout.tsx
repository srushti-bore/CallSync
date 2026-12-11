import * as React from "react";
import { redirect } from "next/navigation";
import { WorkspaceShell } from "@/components/shell/workspace-shell";
import { getServerSessionUser } from "@/lib/api/server";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";

export const dynamic = "force-dynamic";

export default async function WorkspaceLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  const user = await getServerSessionUser();
  if (!user) {
    redirect("/sign-in");
  }

  return (
    <OrganizationSessionProvider initialUser={user}>
      <WorkspaceShell>{children}</WorkspaceShell>
    </OrganizationSessionProvider>
  );
}
