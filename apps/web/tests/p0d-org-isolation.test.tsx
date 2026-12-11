import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import OpportunitiesPage from "@/app/(workspace)/crm/opportunities/page";
import { WorkspaceShell } from "@/components/shell/workspace-shell";
import { AnalyticsWorkspaceView } from "@/features/analytics/analytics-view";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";
import type { MeResponse } from "@/types/api";

const routerMock = {
  push: vi.fn(),
  replace: vi.fn(),
  refresh: vi.fn(),
};

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => routerMock,
}));

class MockEventSource {
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  addEventListener = vi.fn();
  removeEventListener = vi.fn();
  close = vi.fn();
}

class MockResizeObserver {
  observe = vi.fn();
  unobserve = vi.fn();
  disconnect = vi.fn();
}

vi.stubGlobal("EventSource", MockEventSource);
vi.stubGlobal("ResizeObserver", MockResizeObserver);

const baseUser: MeResponse = {
  user_id: "user-1",
  email: "manager@acme.in",
  full_name: "Manager User",
  active_organization_id: "org-a",
  active_role: "admin",
  active_scope: "organization",
  permissions: [
    "analytics:read",
    "crm:read",
    "crm:write",
    "recordings:read",
    "org:read",
  ],
  memberships: [
    {
      organization_id: "org-a",
      organization_name: "Org Alpha",
      organization_slug: "org-alpha",
      role_name: "admin",
      scope: "organization",
      status: "active",
    },
    {
      organization_id: "org-b",
      organization_name: "Org Beta",
      organization_slug: "org-beta",
      role_name: "viewer",
      scope: "self",
      status: "active",
    },
    {
      organization_id: "org-c",
      organization_name: "Org Gamma",
      organization_slug: "org-gamma",
      role_name: "admin",
      scope: "organization",
      status: "active",
    },
  ],
};

function makeAnalyticsPayload(orgId: string, openAmount: number, accounts: number) {
  return {
    scope: "organization",
    organization_id: orgId,
    period: { start_date: "2026-11-11", end_date: "2026-12-11", timezone: "UTC" },
    freshness_timestamp: "2026-12-11T12:00:00Z",
    crm: {
      data_state: "measured",
      accounts_count: accounts,
      contacts_count: 1,
      leads_count: 1,
      opportunities_open: 1,
      opportunities_won: 0,
      opportunities_lost: 0,
      open_pipeline_amount: openAmount,
    },
    tasks: { total: 1, pending: 1, in_progress: 0, completed: 0, overdue: 0 },
    recordings_and_ai: {
      data_state: "unavailable",
      total_recordings: 0,
      ai_completed_count: 0,
      reviewed_count: 0,
      failed_count: 0,
      insufficient_evidence_insights: 0,
      coverage_ratio: null,
      by_state: {},
      limitations: "No recordings uploaded.",
    },
  };
}

describe("Stage E (P0-D): Multi-Tenant Organization State Isolation", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    routerMock.push.mockReset();
    routerMock.replace.mockReset();
    routerMock.refresh.mockReset();
  });

  it("Org A -> Org B clears Org A state immediately and renders Org B; handles 403 without stale Org A data", async () => {
    let activeOrg = "org-a";
    let denyOrgB = false;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id: string };
        activeOrg = body.organization_id;
        return new Response(
          JSON.stringify({
            active_organization_id: activeOrg,
            role: denyOrgB && activeOrg === "org-b" ? "viewer" : "admin",
            scope: denyOrgB && activeOrg === "org-b" ? "self" : "organization",
            permissions:
              denyOrgB && activeOrg === "org-b"
                ? ["crm:read"]
                : ["analytics:read", "crm:read"],
          }),
          { status: 200 }
        );
      }
      if (url.startsWith("/api/proxy/analytics/dashboard")) {
        if (activeOrg === "org-b" && denyOrgB) {
          return new Response(
            JSON.stringify({
              error: { code: "FORBIDDEN", message: "Missing analytics:read in Org Beta" },
            }),
            { status: 403 }
          );
        }
        return new Response(
          JSON.stringify(
            activeOrg === "org-a"
              ? makeAnalyticsPayload("org-a", 125000, 11)
              : makeAnalyticsPayload("org-b", 99000, 3)
          ),
          { status: 200 }
        );
      }
      if (url.startsWith("/api/proxy/analytics/members")) {
        return new Response(
          JSON.stringify({
            scope: "organization",
            period: { start_date: "2026-11-11", end_date: "2026-12-11" },
            members: [],
            disclosure: "Authorized scope only.",
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    const { rerender } = render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <AnalyticsWorkspaceView mode="dashboard" />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect(await screen.findByText(/11 accounts/i)).toBeInTheDocument();

    // First switch Org A -> Org B (authorized) and confirm Org B replaces Org A cleanly
    const switcher = screen.getByLabelText("Active Organization");
    fireEvent.change(switcher, { target: { value: "org-b" } });
    expect(await screen.findByText(/3 accounts/i)).toBeInTheDocument();
    expect(screen.queryByText(/11 accounts/i)).not.toBeInTheDocument();

    // Now switch back to Org A, then switch to Org B with analytics:read denied (403)
    fireEvent.change(switcher, { target: { value: "org-a" } });
    expect(await screen.findByText(/11 accounts/i)).toBeInTheDocument();

    denyOrgB = true;
    fireEvent.change(switcher, { target: { value: "org-b" } });

    expect(
      await screen.findByText(/Missing analytics:read in Org Beta/i)
    ).toBeInTheDocument();
    expect(screen.queryByText(/11 accounts/i)).not.toBeInTheDocument();

    // Verify mobile navigation also exposes an organization switcher
    const mobileBtn = screen.getByLabelText("Open navigation menu");
    fireEvent.click(mobileBtn);
    expect(screen.getByLabelText("Active Organization", { selector: "#mobile-org-switcher" })).toBeInTheDocument();

    rerender(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <AnalyticsWorkspaceView mode="dashboard" />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );
  });

  it("handles network error during switch without switching active org and exposes switchError alert", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        throw new Error("Network disconnected");
      }
      if (url.startsWith("/api/proxy/analytics/dashboard")) {
        return new Response(
          JSON.stringify(makeAnalyticsPayload("org-a", 42000, 7)),
          { status: 200 }
        );
      }
      if (url.startsWith("/api/proxy/analytics/members")) {
        return new Response(
          JSON.stringify({
            scope: "organization",
            period: { start_date: "2026-11-11", end_date: "2026-12-11" },
            members: [],
            disclosure: "Scope only.",
          }),
          { status: 200 }
        );
      }
      return new Response("{}", { status: 404 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <AnalyticsWorkspaceView mode="dashboard" />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect(await screen.findByText(/7 accounts/i)).toBeInTheDocument();

    const switcher = screen.getByLabelText("Active Organization") as HTMLSelectElement;
    fireEvent.change(switcher, { target: { value: "org-b" } });

    expect(
      await screen.findByText(/Unable to switch organization context/i)
    ).toBeInTheDocument();
    expect(switcher.value).toBe("org-a");
    expect(await screen.findByText(/7 accounts/i)).toBeInTheDocument();
  });

  it("ignores superseded rapid consecutive switches and aborts in-flight Org A requests, resetting selectedPipelineId", async () => {
    let activeOrg = "org-a";
    let resolveSlowOrgAFetch: ((res: Response) => void) | null = null;
    let resolveSwitchB: ((res: Response) => void) | null = null;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id: string };
        if (body.organization_id === "org-b") {
          return new Promise<Response>((resolve) => {
            resolveSwitchB = resolve;
          });
        }
        activeOrg = body.organization_id;
        return new Response(
          JSON.stringify({
            active_organization_id: body.organization_id,
            role: "admin",
            scope: "organization",
            permissions: ["crm:read", "crm:write"],
          }),
          { status: 200 }
        );
      }

      if (url.startsWith("/api/proxy/crm/pipelines")) {
        if (activeOrg === "org-a") {
          return new Response(
            JSON.stringify([
              {
                id: "pipe-alpha",
                name: "Pipeline Alpha",
                entity_type: "opportunity",
                is_default: true,
                stages: [
                  { id: "st-a1", name: "Stage A1", position: 1, is_won: false, is_lost: false, requires_lost_reason: false, required_fields: [] },
                ],
              },
            ]),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify([
            {
              id: "pipe-gamma",
              name: "Pipeline Gamma",
              entity_type: "opportunity",
              is_default: true,
              stages: [
                { id: "st-g1", name: "Stage G1", position: 1, is_won: false, is_lost: false, requires_lost_reason: false, required_fields: [] },
              ],
            },
          ]),
          { status: 200 }
        );
      }

      if (url.startsWith("/api/proxy/crm/opportunities")) {
        if (activeOrg === "org-a") {
          return new Promise<Response>((resolve) => {
            resolveSlowOrgAFetch = resolve;
          });
        }
        return new Response(
          JSON.stringify([
            {
              id: "opp-gamma-1",
              organization_id: "org-c",
              account_id: null,
              primary_contact_id: null,
              pipeline_id: "pipe-gamma",
              stage_id: "st-g1",
              title: "Gamma Enterprise Deal",
              amount: "50000",
              currency: "INR",
              expected_close_date: null,
              status: "open",
              lost_reason: null,
              owner_membership_id: "m1",
              org_unit_id: null,
              archived_at: null,
              custom_fields: {},
            },
          ]),
          { status: 200 }
        );
      }
      return new Response("[]", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <OpportunitiesPage />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    await waitFor(() => expect(resolveSlowOrgAFetch).not.toBeNull());

    const switcher = screen.getByLabelText("Active Organization") as HTMLSelectElement;
    // Rapid switch: B (pending) followed immediately by C (resolves first)
    fireEvent.change(switcher, { target: { value: "org-b" } });
    fireEvent.change(switcher, { target: { value: "org-c" } });

    expect(await screen.findByText("Gamma Enterprise Deal")).toBeInTheDocument();
    const pipelineSelect = screen.getByLabelText("Select pipeline") as HTMLSelectElement;
    expect(pipelineSelect.value).toBe("pipe-gamma");
    expect(screen.queryByText("Pipeline Alpha")).not.toBeInTheDocument();

    // Now resolve the stale in-flight Org A opportunity response & stale Org B switch
    await act(async () => {
      resolveSlowOrgAFetch?.(
        new Response(
          JSON.stringify([
            {
              id: "opp-alpha-stale",
              organization_id: "org-a",
              account_id: null,
              primary_contact_id: null,
              pipeline_id: "pipe-alpha",
              stage_id: "st-a1",
              title: "Stale Alpha Deal",
              amount: "10000",
              currency: "INR",
              expected_close_date: null,
              status: "open",
              lost_reason: null,
              owner_membership_id: "m1",
              org_unit_id: null,
              archived_at: null,
              custom_fields: {},
            },
          ]),
          { status: 200 }
        )
      );
      resolveSwitchB?.(
        new Response(
          JSON.stringify({
            active_organization_id: "org-b",
            role: "viewer",
            scope: "self",
            permissions: ["crm:read"],
          }),
          { status: 200 }
        )
      );
    });

    expect(screen.queryByText("Stale Alpha Deal")).not.toBeInTheDocument();
    expect(screen.getByText("Gamma Enterprise Deal")).toBeInTheDocument();
    expect(switcher.value).toBe("org-c");
  });
});
