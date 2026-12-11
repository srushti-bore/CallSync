import fs from "node:fs";
import path from "node:path";
import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { AnalyticsWorkspaceView } from "@/features/analytics/analytics-view";
import { OrganizationSessionProvider } from "@/lib/organization-context/provider";
import type { MeResponse } from "@/types/api";

vi.mock("next/navigation", () => ({
  usePathname: () => "/analytics",
  useRouter: () => ({ push: vi.fn(), replace: vi.fn(), refresh: vi.fn() }),
}));

class MockResizeObserver {
  observe = vi.fn();
  unobserve = vi.fn();
  disconnect = vi.fn();
}

vi.stubGlobal("ResizeObserver", MockResizeObserver);

function walkFiles(dir: string, acc: string[] = []): string[] {
  for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) {
      walkFiles(full, acc);
    } else if (/\.(ts|tsx|css)$/.test(entry.name)) {
      acc.push(full);
    }
  }
  return acc;
}

const viewerUser: MeResponse = {
  user_id: "user-1",
  email: "manager@acme.in",
  full_name: "Manager User",
  active_organization_id: "org-1",
  active_role: "admin",
  active_scope: "organization",
  permissions: ["analytics:read"],
  memberships: [],
};

describe("P0-R4 Stage E (F-05): Metadata Typography & Chart Non-Color Accessibility", () => {
  it("has zero remaining text-[10px] or text-[11px] metadata overrides across apps/web/src", () => {
    const srcDir = path.resolve(__dirname, "../src");
    const matches: string[] = [];
    for (const file of walkFiles(srcDir)) {
      const content = fs.readFileSync(file, "utf-8");
      if (/text-\[(10|11)px\]/.test(content)) {
        matches.push(path.relative(srcDir, file));
      }
    }
    expect(matches).toEqual([]);
  });

  it("renders non-color SVG pattern swatches and interactive aria-pressed legend toggles in AnalyticsWorkspaceView", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async (input: RequestInfo | URL) => {
        const url = String(input);
        if (url.includes("/analytics/dashboard")) {
          return new Response(
            JSON.stringify({
              scope: "organization",
              organization_id: "org-1",
              period: { start_date: "2026-11-11", end_date: "2026-12-11", timezone: "UTC" },
              freshness_timestamp: "2026-12-11T12:00:00Z",
              crm: {
                data_state: "measured",
                accounts_count: 5,
                contacts_count: 8,
                leads_count: 10,
                opportunities_open: 4,
                opportunities_won: 2,
                opportunities_lost: 1,
                open_pipeline_amount: 120000,
              },
              tasks: { total: 6, pending: 2, in_progress: 2, completed: 1, overdue: 1 },
              recordings_and_ai: {
                data_state: "measured",
                total_recordings: 3,
                ai_completed_count: 3,
                reviewed_count: 2,
                failed_count: 0,
                insufficient_evidence_insights: 0,
                coverage_ratio: 1,
                by_state: { ai_completed: 2, reviewed: 1 },
                limitations: "All recordings processed.",
              },
            }),
            { status: 200 }
          );
        }
        return new Response(
          JSON.stringify({
            scope: "organization",
            period: { start_date: "2026-11-11", end_date: "2026-12-11" },
            members: [],
            disclosure: "Authorized scope only.",
          }),
          { status: 200 }
        );
      })
    );

    render(
      <OrganizationSessionProvider initialUser={viewerUser}>
        <AnalyticsWorkspaceView mode="analytics" />
      </OrganizationSessionProvider>
    );

    expect(
      await screen.findByRole("img", {
        name: /Bar chart showing recording count by backend processing lifecycle state/i,
      })
    ).toBeInTheDocument();

    // Non-color SVG pattern definitions are rendered for legend & chart categories
    expect(document.querySelectorAll("pattern").length).toBeGreaterThanOrEqual(5);

    // Interactive legend toggles update aria-pressed state cleanly
    const pendingToggle = screen.getByRole("button", { name: /Pending:\s*2/i });
    expect(pendingToggle).toHaveAttribute("aria-pressed", "true");
    fireEvent.click(pendingToggle);
    expect(pendingToggle).toHaveAttribute("aria-pressed", "false");
  });
});
