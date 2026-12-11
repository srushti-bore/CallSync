import { act, render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { WorkspaceShell } from "@/components/shell/workspace-shell";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";
import type { MeResponse } from "@/types/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/dashboard",
  useRouter: () => ({
    push: vi.fn(),
    replace: vi.fn(),
    refresh: vi.fn(),
  }),
}));

class MockEventSource {
  static instances: MockEventSource[] = [];
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  listeners = new Map<string, Set<(ev: Event) => void>>();
  close = vi.fn();

  constructor() {
    MockEventSource.instances.push(this);
  }

  addEventListener(type: string, cb: (ev: Event) => void) {
    if (!this.listeners.has(type)) this.listeners.set(type, new Set());
    this.listeners.get(type)!.add(cb);
  }

  removeEventListener(type: string, cb: (ev: Event) => void) {
    this.listeners.get(type)?.delete(cb);
  }

  emitNamed(type: string, data: string) {
    const evt = new MessageEvent(type, { data });
    for (const cb of this.listeners.get(type) ?? []) {
      cb(evt);
    }
  }
}

vi.stubGlobal("EventSource", MockEventSource);

const sampleUser: MeResponse = {
  user_id: "user-1",
  email: "manager@acme.in",
  full_name: "Manager User",
  active_organization_id: "org-1",
  active_role: "admin",
  active_scope: "organization",
  permissions: [
    "analytics:read",
    "crm:read",
    "crm:write",
    "crm:merge",
    "recordings:read",
    "org:read",
    "members:read",
    "audit:read",
  ],
  memberships: [
    {
      organization_id: "org-1",
      organization_name: "Acme Solutions",
      organization_slug: "acme-solutions",
      role_name: "admin",
      scope: "organization",
      status: "active",
    },
  ],
};

describe("WorkspaceShell approved navigation and V-04 scope", () => {
  it("omits unsupported Catalog & Inventory navigation and labels live SSE vs deferred inbox", async () => {
    render(
      <OrganizationSessionProvider initialUser={sampleUser}>
        <WorkspaceShell>
          <div>Dashboard Body</div>
        </WorkspaceShell>
      </OrganizationSessionProvider>
    );

    expect(screen.queryByText(/Catalog & Inventory/i)).not.toBeInTheDocument();
    expect(screen.getByLabelText("Search CRM records")).toBeInTheDocument();

    const bellButton = screen.getByLabelText("Live processing status events");
    fireEvent.click(bellButton);
    expect(
      screen.getByText(/Persisted notification inbox is deferred/i)
    ).toBeInTheDocument();

    // S-04: Verify named backend SSE events are registered and rendered
    const latestSource = MockEventSource.instances.at(-1);
    expect(latestSource?.listeners.has("connected")).toBe(true);
    expect(latestSource?.listeners.has("recording.job_queued")).toBe(true);
    expect(latestSource?.listeners.has("recording.job_completed")).toBe(true);
    expect(latestSource?.listeners.has("recording.job_failed")).toBe(true);

    act(() => {
      latestSource?.emitNamed(
        "recording.job_completed",
        JSON.stringify({
          recording_id: "12345678-1111-1111-1111-111111111111",
          job_run_id: "abcdef12-1111-1111-1111-111111111111",
        })
      );
    });
    expect(await screen.findByText("recording.job_completed")).toBeInTheDocument();
  });
});
