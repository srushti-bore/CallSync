import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import {
  buildCompleteReviewPayload,
  buildCorrectionPayload,
  REVIEW_STATUS_LABELS,
  VALID_CORRECTION_CATEGORIES,
  VALID_REVIEW_STATUSES,
} from "@/features/intelligence/contracts";
import {
  buildLegalHoldPayload,
  buildMatchCandidateReviewPayload,
} from "@/features/recordings/crm-link";
import {
  buildInitiateUploadPayload,
  resolveAudioMimeType,
} from "@/features/recordings/upload";
import { canAccessCrmWrite, canReviewAi, hasPermission } from "@/lib/permissions";

const OPENAPI_PATH = path.resolve(
  __dirname,
  "../../../contracts/api/v1/openapi.json"
);
const openapi = JSON.parse(fs.readFileSync(OPENAPI_PATH, "utf-8")) as {
  components: {
    schemas: Record<
      string,
      {
        required?: string[];
        properties?: Record<string, { pattern?: string; minimum?: number }>;
      }
    >;
  };
};

describe("Stage B (P0-A): OpenAPI contract payload compliance", () => {
  it("C-01: InitiateUploadRequest matches OpenAPI schema keys, positive duration, and safe MIME validation", () => {
    const schema = openapi.components.schemas.InitiateUploadRequest;
    const payload = buildInitiateUploadPayload({
      filename: "customer-call.m4a",
      browserMime: "",
      fileSizeBytes: 2_048_000,
      sha256Checksum: "a".repeat(64),
      durationInput: "180000",
      organizationId: "11111111-1111-1111-1111-111111111111",
      attemptToken: "attempt00001",
    });

    for (const reqField of schema.required ?? []) {
      expect(payload).toHaveProperty(reqField);
    }
    expect(payload).not.toHaveProperty("idempotency_key");
    expect(payload).not.toHaveProperty("original_filename");
    expect(payload.filename).toBe("customer-call.m4a");
    expect(payload.mime_type).toBe("audio/mp4");
    expect(payload.duration_ms).toBe(180000);
    expect(payload.source_type).toBe("manual_web_import");

    // Same attemptToken reuses client_upload_id; fresh attemptToken creates a distinct client_upload_id
    const retryPayload = buildInitiateUploadPayload({
      filename: "customer-call.m4a",
      browserMime: "",
      fileSizeBytes: 2_048_000,
      sha256Checksum: "a".repeat(64),
      durationInput: "",
      organizationId: "11111111-1111-1111-1111-111111111111",
      attemptToken: "attempt00001",
    });
    expect(retryPayload.client_upload_id).toBe(payload.client_upload_id);
    expect(retryPayload.duration_ms).toBeNull();

    const newUploadPayload = buildInitiateUploadPayload({
      filename: "customer-call.m4a",
      browserMime: "",
      fileSizeBytes: 2_048_000,
      sha256Checksum: "a".repeat(64),
      durationInput: "180000",
      organizationId: "11111111-1111-1111-1111-111111111111",
    });
    expect(newUploadPayload.client_upload_id).not.toBe(payload.client_upload_id);

    // Reject zero duration & non-audio files
    expect(() =>
      buildInitiateUploadPayload({
        filename: "call.mp3",
        browserMime: "audio/mpeg",
        fileSizeBytes: 1024,
        sha256Checksum: "b".repeat(64),
        durationInput: "0",
      })
    ).toThrow();
    expect(() => resolveAudioMimeType("notes.txt", "text/plain")).toThrow();
  });

  it("C-02: CompleteReviewRequest uses review_status and excludes unsupported needs_follow_up", () => {
    const schema = openapi.components.schemas.CompleteReviewRequest;
    const payload = buildCompleteReviewPayload({
      reviewStatus: "rejected_insufficient_evidence",
      reviewerNotes: "Audio unclear at 01:12",
    });

    for (const reqField of schema.required ?? []) {
      expect(payload).toHaveProperty(reqField);
    }
    expect(payload).not.toHaveProperty("status");
    expect(VALID_REVIEW_STATUSES).toEqual([
      "approved",
      "corrected",
      "rejected_insufficient_evidence",
    ]);
    expect(VALID_REVIEW_STATUSES).not.toContain("needs_follow_up");
    expect(Object.keys(REVIEW_STATUS_LABELS).sort()).toEqual(
      [...VALID_REVIEW_STATUSES].sort()
    );
  });

  it("C-03: CorrectionRequest uses singular extracted_field and excludes unsupported sentiment_signal", () => {
    const schema = openapi.components.schemas.CorrectionRequest;
    const payload = buildCorrectionPayload({
      targetCategory: "extracted_field",
      fieldKey: "budget_inr",
      correctedValue: "500000",
      reason: "Clarified at 02:14",
      evidenceReference: "02:14",
    });

    for (const reqField of schema.required ?? []) {
      expect(payload).toHaveProperty(reqField);
    }
    expect(VALID_CORRECTION_CATEGORIES[0]).toBe("extracted_field");
    expect(VALID_CORRECTION_CATEGORIES).not.toContain("extracted_fields");
    expect(VALID_CORRECTION_CATEGORIES).not.toContain("sentiment_signal");
    expect(() =>
      buildCorrectionPayload({
        targetCategory: "extracted_field",
        fieldKey: " ",
        correctedValue: "500000",
        reason: "Missing key",
      })
    ).toThrow();
  });

  it("C-04: LegalHoldRequest requires legal_hold and reason >= 3 chars", () => {
    const schema = openapi.components.schemas.LegalHoldRequest;
    const payload = buildLegalHoldPayload({
      legalHold: true,
      reason: "Regulatory compliance preservation",
    });

    for (const reqField of schema.required ?? []) {
      expect(payload).toHaveProperty(reqField);
    }
    expect(() =>
      buildLegalHoldPayload({ legalHold: true, reason: "no" })
    ).toThrow();
  });

  it("C-05: MatchCandidateReviewRequest uses select/reject matching OpenAPI regex pattern", () => {
    const schema = openapi.components.schemas.MatchCandidateReviewRequest;
    const pattern = new RegExp(schema.properties?.decision?.pattern ?? "");
    const sel = buildMatchCandidateReviewPayload("select");
    const rej = buildMatchCandidateReviewPayload("reject");

    expect(pattern.test(sel.decision)).toBe(true);
    expect(pattern.test(rej.decision)).toBe(true);
    expect(pattern.test("selected")).toBe(false);
    expect(pattern.test("rejected")).toBe(false);
  });

  it("P-01: Supplemental permission guards match backend requirements", () => {
    // Legal hold requires recordings:delete, never org:update alone
    expect(hasPermission(["org:update"], "recordings:delete")).toBe(false);
    expect(hasPermission(["recordings:delete"], "recordings:delete")).toBe(true);

    // Job replay requires recordings:upload
    expect(hasPermission(["recordings:read"], "recordings:upload")).toBe(false);
    expect(hasPermission(["recordings:read", "recordings:upload"], "recordings:upload")).toBe(true);

    // Suggested task acceptance requires both ai:review and crm:write
    expect(canReviewAi(["ai:review"]) && canAccessCrmWrite(["ai:review"])).toBe(false);
    expect(
      canReviewAi(["ai:review", "crm:write"]) &&
        canAccessCrmWrite(["ai:review", "crm:write"])
    ).toBe(true);
  });
});
