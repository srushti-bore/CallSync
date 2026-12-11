import type {
  CompleteReviewRequest,
  CorrectionRequest,
  CorrectionTargetCategory,
  ValidReviewStatus,
} from "@/types/api";

export type { CorrectionTargetCategory, ValidReviewStatus };

/**
 * Authoritative values enforced by backend ReviewService._VALID_TARGET_CATEGORIES.
 */
export const VALID_CORRECTION_CATEGORIES: readonly CorrectionTargetCategory[] = [
  "extracted_field",
  "summary",
  "customer_intent",
  "transcript_text",
  "objection",
  "commitment",
  "next_step",
] as const;

/**
 * Authoritative values enforced by backend ReviewService._VALID_REVIEW_STATUSES.
 */
export const VALID_REVIEW_STATUSES: readonly ValidReviewStatus[] = [
  "approved",
  "corrected",
  "rejected_insufficient_evidence",
] as const;

export const REVIEW_STATUS_LABELS: Record<ValidReviewStatus, string> = {
  approved: "Approved",
  corrected: "Corrected",
  rejected_insufficient_evidence: "Rejected — insufficient evidence",
};

export function buildCorrectionPayload(input: {
  targetCategory: CorrectionTargetCategory;
  fieldKey?: string;
  correctedValue: string;
  reason: string;
  evidenceReference?: string;
}): CorrectionRequest {
  const cleanCategory = input.targetCategory;
  if (!VALID_CORRECTION_CATEGORIES.includes(cleanCategory)) {
    throw new Error(`Unsupported correction category: ${cleanCategory}`);
  }

  const cleanFieldKey = (input.fieldKey ?? "").trim();
  if (cleanCategory === "extracted_field" && !cleanFieldKey) {
    throw new Error("Field key is required when correcting an extracted_field.");
  }

  const cleanValue = input.correctedValue.trim();
  if (!cleanValue) {
    throw new Error("Corrected value is required.");
  }

  const cleanReason = input.reason.trim();
  if (cleanReason.length < 2) {
    throw new Error("Reason must be at least 2 characters.");
  }

  const cleanEvidence = (input.evidenceReference ?? "").trim();

  return {
    target_category: cleanCategory,
    field_key: cleanFieldKey || null,
    corrected_value: cleanValue,
    reason: cleanReason,
    evidence_reference: cleanEvidence || null,
  };
}

export function buildCompleteReviewPayload(input: {
  reviewStatus: ValidReviewStatus;
  reviewerNotes?: string;
}): CompleteReviewRequest {
  if (!VALID_REVIEW_STATUSES.includes(input.reviewStatus)) {
    throw new Error(`Unsupported review status: ${input.reviewStatus}`);
  }
  const cleanNotes = (input.reviewerNotes ?? "").trim();
  return {
    review_status: input.reviewStatus,
    reviewer_notes: cleanNotes || null,
  };
}
