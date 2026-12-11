import type { RecordingCrmLinkRequest } from "@/types/api";

/**
 * Per Step 1B Product Owner decision D-04, PATCH /recordings/{id}/crm-link uses
 * full-replacement semantics and the frontend must ALWAYS send all four fields.
 */
export function buildCrmLinkPayload(input: {
  accountId?: string | null;
  contactId?: string | null;
  leadId?: string | null;
  opportunityId?: string | null;
  reason?: string;
}): RecordingCrmLinkRequest {
  const norm = (val?: string | null) => {
    const trimmed = (val ?? "").trim();
    return trimmed.length > 0 ? trimmed : null;
  };

  return {
    account_id: norm(input.accountId),
    contact_id: norm(input.contactId),
    lead_id: norm(input.leadId),
    opportunity_id: norm(input.opportunityId),
    reason: (input.reason ?? "").trim() || "Manual CRM re-link",
  };
}

export function canReviewMatchCandidate(status: string): boolean {
  return status === "pending";
}
