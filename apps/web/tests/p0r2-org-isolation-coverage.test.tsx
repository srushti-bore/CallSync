import { act, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import ProcessingJobsPage from "@/app/(workspace)/calls/jobs/page";
import RecordingsListPage from "@/app/(workspace)/calls/recordings/page";
import ActivitiesPage from "@/app/(workspace)/crm/activities/page";
import MergeAndCustomFieldsPage from "@/app/(workspace)/crm/merge/page";
import TasksPage from "@/app/(workspace)/crm/tasks/page";
import AuditAndUsagePage from "@/app/(workspace)/settings/audit/page";
import TeamAndRolesPage from "@/app/(workspace)/settings/members/page";
import OrganizationSettingsPage from "@/app/(workspace)/settings/organization/page";
import { WorkspaceShell } from "@/components/shell/workspace-shell";
import { CrmDetailView } from "@/features/crm/entity-detail-view";
import { CrmDirectoryView } from "@/features/crm/entity-list-view";
import { OpportunityDetailClient } from "@/features/crm/opportunity-detail-client";
import { CrmTimelineAndActivityPanel } from "@/features/crm/timeline-activities";
import { IntelligenceWorkspace } from "@/features/intelligence/intelligence-workspace";
import { RecordingDetailClient } from "@/features/recordings/recording-detail-client";
import {
  OrganizationSessionProvider,
  useSessionContext,
} from "@/lib/organization-context/provider";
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

vi.stubGlobal("EventSource", MockEventSource);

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
    "crm:merge",
    "recordings:read",
    "recordings:upload",
    "recordings:delete",
    "ai:review",
    "org:read",
    "org:update",
    "members:read",
    "members:manage",
    "roles:manage",
    "audit:read",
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
      role_name: "admin",
      scope: "organization",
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

function makeRecording(orgId: string, name: string) {
  return {
    id: `rec-${orgId}`,
    organization_id: orgId,
    uploader_membership_id: "m1",
    org_unit_id: null,
    account_id: null,
    contact_id: null,
    lead_id: null,
    opportunity_id: null,
    original_filename: name,
    mime_type: "audio/mpeg",
    file_size_bytes: 2048,
    duration_ms: 15000,
    source_type: "manual_web_import",
    legal_hold: false,
    retention_expires_at: null,
    deleted_at: null,
    lifecycle_state: "ai_completed",
    upload_status: "completed",
    processing_status: "completed",
    ai_status: "completed",
    review_status: "pending",
    match_status: "unlinked",
    retention_status: "active",
    failure_is_retryable: false,
    failure_code: null,
    failure_reason: null,
    created_at: "2026-12-11T10:00:00Z",
    updated_at: "2026-12-11T10:00:00Z",
  };
}

describe("P0-R2 Stage C (F-03): Rapid A->B->A, Search Cancellation, Playback & Workspace Coverage", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    routerMock.push.mockReset();
    routerMock.replace.mockReset();
    routerMock.refresh.mockReset();
  });

  it("A -> B -> A rapid switch resolves cleanly to A, aborts B, and allows mobile org switching", async () => {
    let resolveB: ((res: Response) => void) | undefined;
    let switchBAborted = false;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id: string };
        if (body.organization_id === "org-b") {
          init?.signal?.addEventListener("abort", () => {
            switchBAborted = true;
          });
          return new Promise<Response>((resolve) => {
            resolveB = resolve;
          });
        }
        return new Response(
          JSON.stringify({
            active_organization_id: body.organization_id,
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      return new Response("[]", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    function OrgProbe() {
      const { user, switchOrganization, isSwitchingOrg } = useSessionContext();
      return (
        <div>
          <span data-testid="active-org">{user.active_organization_id}</span>
          <span data-testid="switching">{String(isSwitchingOrg)}</span>
          <button type="button" onClick={() => void switchOrganization("org-b")}>
            Go B
          </button>
          <button type="button" onClick={() => void switchOrganization("org-a")}>
            Go A
          </button>
        </div>
      );
    }

    render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <OrgProbe />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect(screen.getByTestId("active-org")).toHaveTextContent("org-a");

    const switcher = screen.getByLabelText("Active Organization") as HTMLSelectElement;
    // Start A -> B (remains in-flight)
    fireEvent.change(switcher, { target: { value: "org-b" } });
    await waitFor(() => expect(resolveB).toBeDefined());

    // Immediately click back to A while B is still pending -> MUST abort B and settle on A
    fireEvent.change(switcher, { target: { value: "org-a" } });

    await waitFor(() => expect(screen.getByTestId("switching")).toHaveTextContent("false"));
    expect(screen.getByTestId("active-org")).toHaveTextContent("org-a");
    expect(switcher.value).toBe("org-a");
    expect(switchBAborted).toBe(true);

    // Resolving superseded B must not flip state to B
    await act(async () => {
      resolveB!(
        new Response(
          JSON.stringify({
            active_organization_id: "org-b",
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        )
      );
    });
    expect(screen.getByTestId("active-org")).toHaveTextContent("org-a");

    // Mobile drawer switcher performs real A -> B switch
    fireEvent.click(screen.getByLabelText("Open navigation menu"));
    const mobileSwitcher = screen.getByLabelText("Active Organization", {
      selector: "#mobile-org-switcher",
    }) as HTMLSelectElement;
    // Let next B resolve immediately
    fetchMock.mockImplementation(async (input: RequestInfo | URL, init?: RequestInit) => {
      if (String(input) === "/api/auth/switch-organization") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id: string };
        return new Response(
          JSON.stringify({
            active_organization_id: body.organization_id,
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      return new Response("[]", { status: 200 });
    });
    fireEvent.change(mobileSwitcher, { target: { value: "org-b" } });
    await waitFor(() => expect(screen.getByTestId("active-org")).toHaveTextContent("org-b"));
  });

  it("WorkspaceShell.handleCrmSearch aborts in-flight Org A search on switch to Org B and never renders stale Org A results", async () => {
    let resolveSlowSearch: ((res: Response) => void) | undefined;
    let searchAborted = false;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url.startsWith("/api/proxy/crm/search")) {
        init?.signal?.addEventListener("abort", () => {
          searchAborted = true;
        });
        return new Promise<Response>((resolve) => {
          resolveSlowSearch = resolve;
        });
      }
      if (url === "/api/auth/switch-organization") {
        return new Response(
          JSON.stringify({
            active_organization_id: "org-b",
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      return new Response("[]", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <div>Workspace Body</div>
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    const searchInput = screen.getByLabelText("Search CRM records");
    fireEvent.change(searchInput, { target: { value: "AlphaSecret" } });
    fireEvent.submit(searchInput.closest("form")!);

    await waitFor(() => expect(resolveSlowSearch).toBeDefined());

    fireEvent.change(screen.getByLabelText("Active Organization"), {
      target: { value: "org-b" },
    });
    await waitFor(() =>
      expect(screen.getByLabelText<HTMLSelectElement>("Active Organization").value).toBe("org-b")
    );
    expect(searchAborted).toBe(true);

    // Delayed response from Org A arrives after switch
    await act(async () => {
      resolveSlowSearch!(
        new Response(
          JSON.stringify({
            query: "AlphaSecret",
            accounts: [{ id: "acc-a1", name: "Alpha Confidential Corp" }],
            contacts: [],
            leads: [],
            opportunities: [],
          }),
          { status: 200 }
        )
      );
    });

    expect(screen.queryByText("Alpha Confidential Corp")).not.toBeInTheDocument();
  });

  it("RecordingDetailClient & IntelligenceWorkspace cancel/ignore delayed playback-url and post-mutation reloads after org switch", async () => {
    let activeOrg = "org-a";
    let resolveDelayedPlayback: ((res: Response) => void) | undefined;

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        const next = activeOrg === "org-a" ? "org-b" : "org-a";
        activeOrg = next;
        return new Response(
          JSON.stringify({
            active_organization_id: next,
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/playback-url")) {
        return new Promise<Response>((resolve) => {
          resolveDelayedPlayback = resolve;
        });
      }
      if (url.includes("/intelligence")) {
        return new Response(
          JSON.stringify({
            recording_id: `rec-${activeOrg}`,
            lifecycle_state: "ai_completed",
            transcript: null,
            original_ai_output: null,
            review: { review_status: "pending" },
            human_corrections: [],
          }),
          { status: 200 }
        );
      }
      if (url.includes("/match-candidates")) {
        return new Response("[]", { status: 200 });
      }
      if (url.includes("/api/proxy/recordings/")) {
        return new Response(
          JSON.stringify(makeRecording(activeOrg, `${activeOrg}-recording.mp3`)),
          { status: 200 }
        );
      }
      return new Response("[]", { status: 200 });
    });
    vi.stubGlobal("fetch", fetchMock);

    render(
      <OrganizationSessionProvider initialUser={baseUser}>
        <WorkspaceShell>
          <RecordingDetailClient recordingId="rec-org-a" />
          <IntelligenceWorkspace recordingId="rec-org-a" />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect((await screen.findAllByText("org-a-recording.mp3")).length).toBeGreaterThanOrEqual(1);
    const playbackButtons = screen.getAllByRole("button", {
      name: /Play Audio/i,
    });
    fireEvent.click(playbackButtons[0]);
    await waitFor(() => expect(resolveDelayedPlayback).toBeDefined());

    // Switch Org A -> Org B while playback-url is in flight
    fireEvent.change(screen.getByLabelText("Active Organization"), {
      target: { value: "org-b" },
    });
    expect((await screen.findAllByText("org-b-recording.mp3")).length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText("org-a-recording.mp3")).not.toBeInTheDocument();

    // Late Org A playback response must never render audio URL in Org B
    await act(async () => {
      resolveDelayedPlayback!(
        new Response(
          JSON.stringify({ url: "https://storage.local/org-a-secret.mp3", expires_in: 60 }),
          { status: 200 }
        )
      );
    });
    expect(document.querySelector('audio[src*="org-a-secret"]')).toBeNull();
  });

  it("All remaining workspace views (CRM, Recordings, Jobs, Organization, Members, Audit) purge Org A state on switch to Org B", async () => {
    let activeOrg = "org-a";

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        const body = JSON.parse(String(init?.body ?? "{}")) as { organization_id: string };
        activeOrg = body.organization_id;
        return new Response(
          JSON.stringify({
            active_organization_id: activeOrg,
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/custom-fields")) {
        return new Response(
          JSON.stringify([
            {
              id: `cf-${activeOrg}`,
              entity_type: "lead",
              field_key: `key_${activeOrg}`,
              label: activeOrg === "org-a" ? "Alpha Custom Field" : "Beta Custom Field",
              field_type: "text",
              is_required: false,
              options: [],
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/accounts/acc-1")) {
        return new Response(
          JSON.stringify({
            id: "acc-1",
            name: activeOrg === "org-a" ? "Alpha Detail Account" : "Beta Detail Account",
            archived_at: null,
            custom_fields: {},
            created_at: "2026-12-11T10:00:00Z",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/accounts")) {
        return new Response(
          JSON.stringify([
            {
              id: `a-${activeOrg}`,
              name: activeOrg === "org-a" ? "Alpha Directory Account" : "Beta Directory Account",
              industry: "Tech",
              archived_at: null,
              created_at: "2026-12-11T10:00:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/opportunities/opp-1")) {
        return new Response(
          JSON.stringify({
            id: "opp-1",
            organization_id: activeOrg,
            account_id: null,
            primary_contact_id: null,
            pipeline_id: "p1",
            stage_id: "s1",
            title: activeOrg === "org-a" ? "Alpha Opp Detail" : "Beta Opp Detail",
            amount: "1000",
            currency: "INR",
            expected_close_date: null,
            status: "open",
            lost_reason: null,
            owner_membership_id: "m1",
            org_unit_id: null,
            archived_at: null,
            custom_fields: {},
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/timeline/")) {
        return new Response(
          JSON.stringify([
            {
              id: `tl-${activeOrg}`,
              kind: "note",
              title: activeOrg === "org-a" ? "Alpha Timeline Note" : "Beta Timeline Note",
              summary: null,
              timestamp: "2026-12-11T10:00:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/activities")) {
        return new Response(
          JSON.stringify([
            {
              id: `act-${activeOrg}`,
              entity_type: "account",
              entity_id: "acc-1",
              activity_type: "call_note",
              subject: activeOrg === "org-a" ? "Alpha Call Activity" : "Beta Call Activity",
              body: null,
              occurred_at: "2026-12-11T10:00:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/crm/tasks")) {
        return new Response(
          JSON.stringify([
            {
              id: `t-${activeOrg}`,
              title: activeOrg === "org-a" ? "Alpha Task Item" : "Beta Task Item",
              description: null,
              status: "pending",
              source: "manual",
              due_at: null,
              entity_type: null,
              entity_id: null,
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/recordings/jobs")) {
        return new Response(
          JSON.stringify([
            {
              id: `job-${activeOrg}`,
              job_type: activeOrg === "org-a" ? "alpha_ai_job" : "beta_ai_job",
              target_id: "rec-11111111",
              status: "completed",
              dispatch_status: "dispatched",
              attempt_count: 1,
              max_attempts: 5,
              last_error_code: null,
              last_error_message: null,
              created_at: "2026-12-11T10:00:00Z",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/recordings?")) {
        return new Response(
          JSON.stringify([
            makeRecording(activeOrg, activeOrg === "org-a" ? "alpha-call.mp3" : "beta-call.mp3"),
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/organizations/current")) {
        return new Response(
          JSON.stringify({
            id: activeOrg,
            name: activeOrg === "org-a" ? "Org Alpha Profile" : "Org Beta Profile",
            slug: activeOrg,
            industry_type: activeOrg === "org-a" ? "saas" : "fintech",
          }),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/organizations/memberships")) {
        return new Response(
          JSON.stringify([
            {
              id: `mem-${activeOrg}`,
              user_id: "u1",
              email: activeOrg === "org-a" ? "alpha@member.in" : "beta@member.in",
              full_name: activeOrg === "org-a" ? "Alpha Member" : "Beta Member",
              role_id: "r1",
              role_name: "admin",
              status: "active",
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/organizations/roles")) {
        return new Response(
          JSON.stringify([
            {
              id: "r1",
              name: activeOrg === "org-a" ? "AlphaRole" : "BetaRole",
              scope: "organization",
              permissions: ["crm:read"],
            },
          ]),
          { status: 200 }
        );
      }
      if (url.includes("/api/proxy/audit-events")) {
        return new Response(
          JSON.stringify([
            {
              id: `aud-${activeOrg}`,
              action: activeOrg === "org-a" ? "alpha.audit.event" : "beta.audit.event",
              target_type: "organization",
              target_id: activeOrg,
              outcome: "success",
              occurred_at: "2026-12-11T10:00:00Z",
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
          <CrmDirectoryView entityKey="account" />
          <CrmDetailView entityKey="account" recordId="acc-1" />
          <OpportunityDetailClient opportunityId="opp-1" />
          <CrmTimelineAndActivityPanel entityType="account" entityId="acc-1" />
          <ActivitiesPage />
          <TasksPage />
          <MergeAndCustomFieldsPage />
          <RecordingsListPage />
          <ProcessingJobsPage />
          <OrganizationSettingsPage />
          <TeamAndRolesPage />
          <AuditAndUsagePage />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect(await screen.findByText("Alpha Directory Account")).toBeInTheDocument();
    expect(await screen.findByText("Alpha Detail Account")).toBeInTheDocument();
    expect(await screen.findByText("Alpha Opp Detail")).toBeInTheDocument();
    expect((await screen.findAllByText("Alpha Timeline Note")).length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByText("Alpha Call Activity")).toBeInTheDocument();
    expect(await screen.findByText("Alpha Task Item")).toBeInTheDocument();
    expect((await screen.findAllByText(/Alpha Custom Field/)).length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByText("alpha-call.mp3")).toBeInTheDocument();
    expect(await screen.findByText("alpha_ai_job")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("Org Alpha Profile")).toBeInTheDocument();
    expect(await screen.findByText("Alpha Member")).toBeInTheDocument();
    expect(await screen.findByText("alpha.audit.event")).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText("Active Organization"), {
      target: { value: "org-b" },
    });

    expect(await screen.findByText("Beta Directory Account")).toBeInTheDocument();
    expect(await screen.findByText("Beta Detail Account")).toBeInTheDocument();
    expect(await screen.findByText("Beta Opp Detail")).toBeInTheDocument();
    expect((await screen.findAllByText("Beta Timeline Note")).length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByText("Beta Call Activity")).toBeInTheDocument();
    expect(await screen.findByText("Beta Task Item")).toBeInTheDocument();
    expect((await screen.findAllByText(/Beta Custom Field/)).length).toBeGreaterThanOrEqual(1);
    expect(await screen.findByText("beta-call.mp3")).toBeInTheDocument();
    expect(await screen.findByText("beta_ai_job")).toBeInTheDocument();
    expect(await screen.findByDisplayValue("Org Beta Profile")).toBeInTheDocument();
    expect(await screen.findByText("Beta Member")).toBeInTheDocument();
    expect(await screen.findByText("beta.audit.event")).toBeInTheDocument();

    expect(screen.queryByText("Alpha Directory Account")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Detail Account")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Opp Detail")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Timeline Note")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Call Activity")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Task Item")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Custom Field")).not.toBeInTheDocument();
    expect(screen.queryByText("alpha-call.mp3")).not.toBeInTheDocument();
    expect(screen.queryByText("alpha_ai_job")).not.toBeInTheDocument();
    expect(screen.queryByText("Alpha Member")).not.toBeInTheDocument();
    expect(screen.queryByText("alpha.audit.event")).not.toBeInTheDocument();
  });

  it("cancels in-flight post-mutation reload when org switches A -> B", async () => {
    let activeOrg = "org-a";
    let jobLoadCount = 0;
    let resolvePostReplayReload: ((res: Response) => void) | undefined;
    let postReplayAborted = false;

    const fetchMock = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = String(input);
      if (url === "/api/auth/switch-organization") {
        activeOrg = "org-b";
        return new Response(
          JSON.stringify({
            active_organization_id: "org-b",
            role: "admin",
            scope: "organization",
            permissions: baseUser.permissions,
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/replay")) {
        return new Response("{}", { status: 200 });
      }
      if (url.includes("/api/proxy/recordings/jobs")) {
        jobLoadCount += 1;
        if (activeOrg === "org-a" && jobLoadCount === 2) {
          init?.signal?.addEventListener("abort", () => {
            postReplayAborted = true;
          });
          return new Promise<Response>((resolve) => {
            resolvePostReplayReload = resolve;
          });
        }
        return new Response(
          JSON.stringify([
            {
              id: `job-${activeOrg}`,
              job_type: activeOrg === "org-a" ? "failed_alpha_job" : "fresh_beta_job",
              target_id: "11111111-1111-1111-1111-111111111111",
              status: activeOrg === "org-a" ? "failed" : "completed",
              dispatch_status: "dispatched",
              attempt_count: 1,
              max_attempts: 5,
              last_error_code: null,
              last_error_message: null,
              created_at: "2026-12-11T10:00:00Z",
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
          <ProcessingJobsPage />
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    const replayBtn = await screen.findByRole("button", { name: /Replay/i });
    fireEvent.click(replayBtn);
    await waitFor(() => expect(resolvePostReplayReload).toBeDefined());

    fireEvent.change(screen.getByLabelText("Active Organization"), {
      target: { value: "org-b" },
    });
    expect(await screen.findByText("fresh_beta_job")).toBeInTheDocument();
    expect(postReplayAborted).toBe(true);

    await act(async () => {
      resolvePostReplayReload!(new Response("[]", { status: 200 }));
    });
    expect(screen.getByText("fresh_beta_job")).toBeInTheDocument();
    expect(screen.queryByText("failed_alpha_job")).not.toBeInTheDocument();
  });
});
