import { render, screen, fireEvent } from "@testing-library/react";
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
  onopen: (() => void) | null = null;
  onmessage: ((ev: { data: string }) => void) | null = null;
  onerror: (() => void) | null = null;
  close = vi.fn();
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
  it("omits unsupported Catalog & Inventory navigation and labels live SSE vs deferred inbox", () => {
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
  });
});
