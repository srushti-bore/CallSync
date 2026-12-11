import { describe, expect, it } from "vitest";
import {
  buildCrmLinkPayload,
  canReviewMatchCandidate,
} from "@/features/recordings/crm-link";

describe("D-04 PATCH /recordings/{id}/crm-link full-replacement builder", () => {
  it("always emits all four CRM link keys even when empty", () => {
    const payload = buildCrmLinkPayload({
      accountId: "11111111-1111-1111-1111-111111111111",
      contactId: "",
      leadId: "   ",
      opportunityId: null,
      reason: "Corrected account association",
    });

    expect(payload).toEqual({
      account_id: "11111111-1111-1111-1111-111111111111",
      contact_id: null,
      lead_id: null,
      opportunity_id: null,
      reason: "Corrected account association",
    });
    expect(Object.keys(payload).sort()).toEqual([
      "account_id",
      "contact_id",
      "lead_id",
      "opportunity_id",
      "reason",
    ]);
  });

  it("defaults empty reason to Manual CRM re-link", () => {
    const payload = buildCrmLinkPayload({});
    expect(payload.reason).toBe("Manual CRM re-link");
  });
});

describe("D-02 Recording Match Candidate state guard", () => {
  it("allows review only for pending candidates", () => {
    expect(canReviewMatchCandidate("pending")).toBe(true);
    expect(canReviewMatchCandidate("selected")).toBe(false);
    expect(canReviewMatchCandidate("rejected")).toBe(false);
  });
});
