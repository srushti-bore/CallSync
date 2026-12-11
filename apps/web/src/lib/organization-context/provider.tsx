"use client";

import * as React from "react";
import { useRouter } from "next/navigation";
import { ApiClientError, bffFetch } from "@/lib/api/client";
import type {
  MeResponse,
  SwitchOrganizationRequest,
  SwitchOrganizationResponse,
} from "@/types/api";

interface SessionContextValue {
  user: MeResponse;
  requestedOrganizationId: string | null;
  isSwitchingOrg: boolean;
  switchError: string | null;
  clearSwitchError: () => void;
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
  const [requestedOrganizationId, setRequestedOrganizationId] = React.useState<
    string | null
  >(initialUser.active_organization_id ?? null);
  const [isSwitchingOrg, setIsSwitchingOrg] = React.useState(false);
  const [switchError, setSwitchError] = React.useState<string | null>(null);
  const [orgSwitchEpoch, setOrgSwitchEpoch] = React.useState(0);

  // Track the latest requested organization independently of settled active_organization_id
  // so rapid A -> B -> A switches resolve to the latest user intent (A) and cancel B.
  const switchSeqRef = React.useRef(0);
  const switchInFlightRef = React.useRef(false);
  const requestedOrgRef = React.useRef<string | null>(
    initialUser.active_organization_id ?? null
  );
  const switchAbortRef = React.useRef<AbortController | null>(null);
  const activeOrgRef = React.useRef(initialUser.active_organization_id ?? null);
  activeOrgRef.current = user.active_organization_id ?? null;

  const refreshSession = React.useCallback(async () => {
    const fresh = await bffFetch<MeResponse>("me", { isAuthRoute: true });
    setUser(fresh);
    if (!switchInFlightRef.current) {
      requestedOrgRef.current = fresh.active_organization_id ?? null;
      setRequestedOrganizationId(fresh.active_organization_id ?? null);
    }
  }, []);

  const clearSwitchError = React.useCallback(() => {
    setSwitchError(null);
  }, []);

  const switchOrganization = React.useCallback(
    async (orgId: string) => {
      const effectiveTarget = switchInFlightRef.current
        ? requestedOrgRef.current
        : activeOrgRef.current;
      if (!orgId || orgId === effectiveTarget) return;

      switchAbortRef.current?.abort();
      const controller = new AbortController();
      switchAbortRef.current = controller;

      const mySeq = ++switchSeqRef.current;
      switchInFlightRef.current = true;
      requestedOrgRef.current = orgId;
      setRequestedOrganizationId(orgId);
      setIsSwitchingOrg(true);
      setSwitchError(null);

      try {
        const res = await bffFetch<
          Pick<
            SwitchOrganizationResponse,
            "active_organization_id" | "role" | "scope" | "permissions"
          >,
          SwitchOrganizationRequest
        >("switch-organization", {
          method: "POST",
          body: { organization_id: orgId },
          isAuthRoute: true,
          signal: controller.signal,
        });

        // Ignore stale switch resolution if user triggered a newer switch in parallel
        if (controller.signal.aborted || mySeq !== switchSeqRef.current) return;

        requestedOrgRef.current = res.active_organization_id;
        setRequestedOrganizationId(res.active_organization_id);
        setUser((prev) => ({
          ...prev,
          active_organization_id: res.active_organization_id,
          active_role: res.role,
          active_scope: res.scope,
          permissions: res.permissions,
        }));
        setOrgSwitchEpoch((n) => n + 1);
        router.refresh();
      } catch (err) {
        if (controller.signal.aborted || mySeq !== switchSeqRef.current) return;
        requestedOrgRef.current = activeOrgRef.current;
        setRequestedOrganizationId(activeOrgRef.current);
        if (err instanceof ApiClientError && err.status === 401) {
          router.replace("/sign-in");
          router.refresh();
          return;
        }
        setSwitchError(
          err instanceof ApiClientError
            ? err.message
            : "Unable to switch organization context."
        );
      } finally {
        if (mySeq === switchSeqRef.current) {
          switchInFlightRef.current = false;
          setIsSwitchingOrg(false);
        }
      }
    },
    [router]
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
        requestedOrganizationId,
        isSwitchingOrg,
        switchError,
        clearSwitchError,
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
