import type {
  LegalHoldRequest,
  MatchCandidateReviewRequest,
  RecordingCrmLinkRequest,
} from "@/types/api";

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

export function buildMatchCandidateReviewPayload(
  decision: "select" | "reject"
): MatchCandidateReviewRequest {
  if (decision !== "select" && decision !== "reject") {
    throw new Error(`Unsupported match candidate decision: ${decision}`);
  }
  return { decision };
}

export function buildLegalHoldPayload(input: {
  legalHold: boolean;
  reason: string;
}): LegalHoldRequest {
  const cleanReason = input.reason.trim();
  if (cleanReason.length < 3 || cleanReason.length > 240) {
    throw new Error("Legal hold reason must be between 3 and 240 characters.");
  }
  return {
    legal_hold: input.legalHold,
    reason: cleanReason,
  };
}
