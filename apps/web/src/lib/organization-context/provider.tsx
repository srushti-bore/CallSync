"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { bffFetch } from "@/lib/api/client";
import type { MeResponse, SwitchOrganizationResponse } from "@/types/api";

interface SessionContextValue {
  user: MeResponse;
  isSwitchingOrg: boolean;
  switchOrganization: (orgId: string) => Promise<void>;
  refreshSession: () => Promise<void>;
  signOut: () => Promise<void>;
  orgSwitchEpoch: number;
}

const SessionContext = React.createContext<SessionContextValue | null>(null);

export function OrganizationSessionProvider({
  initialUser,
  children,
}: {
  initialUser: MeResponse;
  children: React.ReactNode;
}) {
  const router = useRouter();
  const [user, setUser] = React.useState<MeResponse>(initialUser);
  const [isSwitchingOrg, setIsSwitchingOrg] = React.useState(false);
  const [orgSwitchEpoch, setOrgSwitchEpoch] = React.useState(0);

  const refreshSession = React.useCallback(async () => {
    const fresh = await bffFetch<MeResponse>("me", { isAuthRoute: true });
    setUser(fresh);
  }, []);

  const switchOrganization = React.useCallback(
    async (orgId: string) => {
      if (orgId === user.active_organization_id) return;
      setIsSwitchingOrg(true);
      try {
        const res = await bffFetch<
          Pick<
            SwitchOrganizationResponse,
            "active_organization_id" | "role" | "scope" | "permissions"
          >
        >("switch-organization", {
          method: "POST",
          body: { organization_id: orgId },
          isAuthRoute: true,
        });
        setUser((prev) => ({
          ...prev,
          active_organization_id: res.active_organization_id,
          active_role: res.role,
          active_scope: res.scope,
          permissions: res.permissions,
        }));
        setOrgSwitchEpoch((n) => n + 1);
        router.refresh();
      } finally {
        setIsSwitchingOrg(false);
      }
    },
    [router, user.active_organization_id]
  );

  const signOut = React.useCallback(async () => {
    try {
      await bffFetch("logout", { method: "POST", isAuthRoute: true });
    } finally {
      router.replace("/sign-in");
      router.refresh();
    }
  }, [router]);

  return (
    <SessionContext.Provider
      value={{
        user,
        isSwitchingOrg,
        switchOrganization,
        refreshSession,
        signOut,
        orgSwitchEpoch,
      }}
    >
      {children}
    </SessionContext.Provider>
  );
}

export function useSessionContext(): SessionContextValue {
  const ctx = React.useContext(SessionContext);
  if (!ctx) {
    throw new Error(
      "useSessionContext must be used within OrganizationSessionProvider."
    );
  }
  return ctx;
}
