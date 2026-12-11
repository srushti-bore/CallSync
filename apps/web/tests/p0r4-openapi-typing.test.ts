import fs from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { bffFetch } from "@/lib/api/client";
import type {
  CompleteReviewRequest,
  CorrectionRequest,
  InitiateUploadRequest,
  MatchCandidateReviewRequest,
} from "@/types/api";

describe("P0-R4 Stage F (M-04): Narrowed OpenAPI Request Types & Builder Enforcement", () => {
  it("compile-time narrows literal unions even where openapi-typescript widens to string", () => {
    const validReview: CompleteReviewRequest = {
      review_status: "approved",
      reviewer_notes: null,
    };
    const validCorrection: CorrectionRequest = {
      target_category: "extracted_field",
      field_key: "budget_inr",
      corrected_value: "500000",
      reason: "Speaker clarified amount",
      evidence_reference: null,
    };
    const validCandidate: MatchCandidateReviewRequest = { decision: "select" };
    const validUpload: InitiateUploadRequest = {
      client_upload_id: "web-org-hash-attempt",
      filename: "call.mp3",
      mime_type: "audio/mpeg",
      file_size_bytes: 1024,
      sha256_checksum: "a".repeat(64),
      duration_ms: 1000,
      chunk_size_bytes: 1048576,
      source_type: "manual_web_import",
    };

    // Compile-time negative assertions: tsc MUST reject previously observed bug literals
    // @ts-expect-error unsupported review_status literal must fail tsc
    const badReview: CompleteReviewRequest = { review_status: "needs_follow_up" };
    // @ts-expect-error unsupported plural target_category must fail tsc
    const badCorrectionPlural: CorrectionRequest = { target_category: "extracted_fields", corrected_value: "x", reason: "test" };
    // @ts-expect-error unsupported sentiment_signal category must fail tsc
    const badCorrectionSignal: CorrectionRequest = { target_category: "sentiment_signal", corrected_value: "x", reason: "test" };
    // @ts-expect-error unsupported match candidate decision must fail tsc
    const badDecision: MatchCandidateReviewRequest = { decision: "selected" };
    // @ts-expect-error unapproved source_type must fail tsc
    const badUploadSource: InitiateUploadRequest = { ...validUpload, source_type: "mic_capture" };

    expect(validReview.review_status).toBe("approved");
    expect(validCorrection.target_category).toBe("extracted_field");
    expect(validCandidate.decision).toBe("select");
    expect(validUpload.source_type).toBe("manual_web_import");
    expect(typeof bffFetch).toBe("function");
    expect([badReview, badCorrectionPlural, badCorrectionSignal, badDecision, badUploadSource]).toHaveLength(5);
  });

  it("enforces that callsites use validated builders for upload, review, corrections, legal-hold, crm-link & match-candidates", () => {
    const recPage = fs.readFileSync(
      path.resolve(__dirname, "../src/app/(workspace)/calls/recordings/page.tsx"),
      "utf-8"
    );
    const intelWs = fs.readFileSync(
      path.resolve(__dirname, "../src/features/intelligence/intelligence-workspace.tsx"),
      "utf-8"
    );
    const recDetail = fs.readFileSync(
      path.resolve(__dirname, "../src/features/recordings/recording-detail-client.tsx"),
      "utf-8"
    );

    expect(recPage).toContain("buildInitiateUploadPayload");
    expect(intelWs).toContain("buildCompleteReviewPayload");
    expect(intelWs).toContain("buildCorrectionPayload");
    expect(recDetail).toContain("buildLegalHoldPayload");
    expect(recDetail).toContain("buildMatchCandidateReviewPayload");
    expect(recDetail).toContain("buildCrmLinkPayload");
  });
});
