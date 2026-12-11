import type { ApiSchemas, ErrorEnvelope } from "@callsync/api-contracts";

export type { ApiSchemas, ErrorEnvelope };

export type MeResponse = ApiSchemas["MeResponse"];
export type MembershipSummary = ApiSchemas["MembershipSummary"];
export type SwitchOrganizationResponse = ApiSchemas["SwitchOrganizationResponse"];
export type OrganizationResponse = ApiSchemas["OrganizationResponse"];
export type OrgUnitResponse = ApiSchemas["OrgUnitResponse"];
export type RoleResponse = ApiSchemas["RoleResponse"];
export type MembershipResponse = ApiSchemas["MembershipResponse"];
export type InvitationResponse = ApiSchemas["InvitationResponse"];
export type EmployeeImportJobResponse = ApiSchemas["EmployeeImportJobResponse"];
export type EmployeeImportRowResponse = ApiSchemas["EmployeeImportRowResponse"];

export type AccountCreateRequest = ApiSchemas["AccountCreateRequest"];
export type AccountResponse = ApiSchemas["AccountResponse"];
export type AccountUpdateRequest = ApiSchemas["AccountUpdateRequest"];
export type ContactCreateRequest = ApiSchemas["ContactCreateRequest"];
export type ContactResponse = ApiSchemas["ContactResponse"];
export type ContactUpdateRequest = ApiSchemas["ContactUpdateRequest"];
export type LeadCreateRequest = ApiSchemas["LeadCreateRequest"];
export type LeadResponse = ApiSchemas["LeadResponse"];
export type LeadUpdateRequest = ApiSchemas["LeadUpdateRequest"];
export type OpportunityCreateRequest = ApiSchemas["OpportunityCreateRequest"];
export type OpportunityResponse = ApiSchemas["OpportunityResponse"];
export type OpportunityStageTransitionRequest = ApiSchemas["OpportunityStageTransitionRequest"];
export type OpportunityUpdateRequest = ApiSchemas["OpportunityUpdateRequest"];
export type PipelineResponse = ApiSchemas["PipelineResponse"];
export type PipelineStageResponse = ApiSchemas["PipelineStageResponse"];
export type CustomFieldCreateRequest = ApiSchemas["CustomFieldCreateRequest"];
export type CustomFieldResponse = ApiSchemas["CustomFieldResponse"];
export type ActivityCreateRequest = ApiSchemas["ActivityCreateRequest"];
export type ActivityResponse = ApiSchemas["ActivityResponse"];
export type TaskCreateRequest = ApiSchemas["TaskCreateRequest"];
export type TaskResponse = ApiSchemas["TaskResponse"];
export type TaskStatusUpdateRequest = ApiSchemas["TaskStatusUpdateRequest"];
export type MergeLineageResponse = ApiSchemas["MergeLineageResponse"];
export type MergeRecordsRequest = ApiSchemas["MergeRecordsRequest"];

export type ValidReviewStatus =
  | "approved"
  | "corrected"
  | "rejected_insufficient_evidence";

export type CorrectionTargetCategory =
  | "extracted_field"
  | "summary"
  | "customer_intent"
  | "transcript_text"
  | "objection"
  | "commitment"
  | "next_step";

export type MatchCandidateDecision = "select" | "reject";

export type InitiateUploadRequest = ApiSchemas["InitiateUploadRequest"] & {
  source_type: "manual_web_import" | "manual_android_import";
};
export type InitiateUploadResponse = ApiSchemas["InitiateUploadResponse"];
export type RecordingCompleteResponse = ApiSchemas["RecordingCompleteResponse"];
export type RecordingResponse = ApiSchemas["RecordingResponse"];
export type MatchCandidateResponse = ApiSchemas["MatchCandidateResponse"];
export type MatchCandidateReviewRequest = ApiSchemas["MatchCandidateReviewRequest"] & {
  decision: MatchCandidateDecision;
};
export type RecordingCrmLinkRequest = ApiSchemas["RecordingCrmLinkRequest"];
export type LegalHoldRequest = ApiSchemas["LegalHoldRequest"];
export type DeletionRequestBody = ApiSchemas["DeletionRequestBody"];
export type DeletionRequestResponse = ApiSchemas["DeletionRequestResponse"];
export type PlaybackUrlResponse = ApiSchemas["PlaybackUrlResponse"];
export type RetentionPolicyRequest = ApiSchemas["RetentionPolicyRequest"];
export type RetentionPolicyResponse = ApiSchemas["RetentionPolicyResponse"];
export type AsyncJobRunResponse = ApiSchemas["AsyncJobRunResponse"];
export type AIUsageLedgerResponse = ApiSchemas["AIUsageLedgerResponse"];
export type CompleteReviewRequest = ApiSchemas["CompleteReviewRequest"] & {
  review_status: ValidReviewStatus;
};
export type CorrectionRequest = ApiSchemas["CorrectionRequest"] & {
  target_category: CorrectionTargetCategory;
};
export type AcceptSuggestedTaskRequest = ApiSchemas["AcceptSuggestedTaskRequest"];
export type ReviewRecordResponse = ApiSchemas["ReviewRecordResponse"];
export type CorrectionResponse = ApiSchemas["CorrectionResponse"];
export type AuditEventResponse = ApiSchemas["AuditEventResponse"];
export type SupportGrantApproveRequest = ApiSchemas["SupportGrantApproveRequest"];
export type SupportGrantResponse = ApiSchemas["SupportGrantResponse"];
export type UpdateOrganizationRequest = ApiSchemas["UpdateOrganizationRequest"];
export type UpdateMembershipRequest = ApiSchemas["UpdateMembershipRequest"];
export type CreateInvitationRequest = ApiSchemas["CreateInvitationRequest"];
export type CreateOrgUnitRequest = ApiSchemas["CreateOrgUnitRequest"];
export type CreateRoleRequest = ApiSchemas["CreateRoleRequest"];
export type EmployeeImportPreviewRequest = ApiSchemas["EmployeeImportPreviewRequest"];
export type LoginRequest = ApiSchemas["LoginRequest"];
export type RegisterOrganizationRequest = ApiSchemas["RegisterOrganizationRequest"];
export type AcceptInvitationRequest = ApiSchemas["AcceptInvitationRequest"];
export type ChangePasswordRequest = ApiSchemas["ChangePasswordRequest"];
export type PasswordResetAcceptedResponse = ApiSchemas["PasswordResetAcceptedResponse"];
export type PasswordResetRequest = ApiSchemas["PasswordResetRequest"];
export type PasswordResetConfirmRequest = ApiSchemas["PasswordResetConfirmRequest"];
export type SwitchOrganizationRequest = ApiSchemas["SwitchOrganizationRequest"];

export interface DashboardAnalyticsResponse {
  scope: string;
  organization_id: string;
  period: {
    start_date: string;
    end_date: string;
    timezone: string;
  };
  freshness_timestamp: string;
  crm: {
    data_state: string;
    accounts_count: number;
    contacts_count: number;
    leads_count: number;
    opportunities_open: number;
    opportunities_won: number;
    opportunities_lost: number;
    open_pipeline_amount: number | string;
  };
  tasks: {
    total: number;
    pending: number;
    in_progress: number;
    completed: number;
    overdue: number;
  };
  recordings_and_ai: {
    data_state: string;
    total_recordings: number;
    ai_completed_count: number;
    reviewed_count: number;
    failed_count: number;
    insufficient_evidence_insights: number;
    coverage_ratio: number | null;
    by_state: Record<string, number>;
    limitations: string;
  };
}

export interface MemberAnalyticsResponse {
  scope: string;
  period: {
    start_date: string;
    end_date: string;
  };
  members: Array<{
    membership_id: string;
    uploaded_recordings_count: number;
  }>;
  disclosure: string;
}

export interface TranscriptSegment {
  speaker?: string | null;
  speaker_label?: string | null;
  start_ms?: number | null;
  end_ms?: number | null;
  text: string;
}

export interface AIClaimItem {
  id: string;
  claim_text: string;
  classification: string;
  confidence?: number | null;
  transcript_start_ms?: number | null;
  transcript_end_ms?: number | null;
  transcript_excerpt?: string | null;
}

export interface SuggestedTaskItem {
  title?: string;
  description?: string;
  reason?: string;
  priority?: string;
  accepted_task_id?: string;
}

export interface CallIntelligenceBundle {
  recording_id: string;
  lifecycle_state: string;
  transcript: {
    id: string;
    model_id: string;
    prompt_version: string;
    language_code: string | null;
    speaker_attribution_reliable: boolean;
    full_text: string;
    segments: TranscriptSegment[];
  } | null;
  original_ai_output: {
    id: string;
    provider_name: string;
    model_id: string;
    prompt_version: string;
    industry_context: string | null;
    summary: string;
    customer_intent: string | null;
    sentiment_signal: string | null;
    sentiment_confidence: number | null;
    extracted_fields: Record<string, unknown>;
    objections: Array<string | Record<string, unknown>>;
    commitments: Array<string | Record<string, unknown>>;
    recommended_next_steps: Array<string | SuggestedTaskItem>;
    industry_evaluation: Record<string, unknown>;
    insufficient_evidence_flags: string[];
    security_flags: string[];
    claims: AIClaimItem[];
  } | null;
  review: {
    id?: string;
    review_status: string;
    reviewed_by_user_id?: string | null;
    reviewer_notes?: string | null;
    reviewed_at?: string | null;
  };
  human_corrections: Array<{
    id: string;
    target_category: string;
    field_key: string;
    original_value: unknown;
    corrected_value: unknown;
    reviewer_user_id: string;
    reason: string;
    evidence_reference: string | null;
    created_at: string;
  }>;
}

export interface CrmSearchResults {
  accounts: Array<{ id: string; name: string; industry?: string | null }>;
  contacts: Array<{ id: string; full_name: string; email?: string | null }>;
  leads: Array<{ id: string; full_name: string; status?: string | null }>;
  opportunities: Array<{ id: string; title: string; status?: string | null }>;
}

export interface TimelineEntry {
  kind: string;
  id: string;
  timestamp: string;
  title?: string;
  summary?: string;
  detail?: Record<string, unknown>;
}
