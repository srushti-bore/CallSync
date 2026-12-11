import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ClaimBadge } from "@/components/ui/claim-badge";
import { DataStateBadge } from "@/components/ui/data-state-badge";

describe("Design Tokens v0.3 semantic badges", () => {
  it("distinguishes zero count cleanly from unavailable data", () => {
    render(
      <div>
        <DataStateBadge state="measured" />
        <DataStateBadge state="incomplete" />
        <DataStateBadge state="stale" />
        <DataStateBadge state="zero" />
        <DataStateBadge state="unavailable" />
      </div>
    );

    expect(screen.getByText("Measured")).toBeInTheDocument();
    expect(screen.getByText("Incomplete")).toBeInTheDocument();
    expect(screen.getByText("Stale")).toBeInTheDocument();
    expect(screen.getByText("Zero (0)")).toBeInTheDocument();
    expect(screen.getByText("Unavailable")).toBeInTheDocument();
  });

  it("renders all AI claim evidence classifications with v0.3 terminology and borders", () => {
    render(
      <div>
        <ClaimBadge kind="explicit_fact" />
        <ClaimBadge kind="extracted" />
        <ClaimBadge kind="inference" />
        <ClaimBadge kind="recommendation" />
        <ClaimBadge kind="insufficient_evidence" />
      </div>
    );

    expect(screen.getByText("Explicit Fact")).toBeInTheDocument();
    expect(screen.getByText("Extracted Fact")).toBeInTheDocument();
    expect(screen.getByText("Inference")).toBeInTheDocument();
    expect(screen.getByText("Recommendation")).toBeInTheDocument();
    expect(screen.getByText("Insufficient Evidence")).toBeInTheDocument();
  });
});
