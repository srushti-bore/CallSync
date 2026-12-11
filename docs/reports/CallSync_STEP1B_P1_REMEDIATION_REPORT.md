# CallSync — Step 1B P1 Defect Remediation Report

**Date:** 2026-12-11  
**Triggering Audit:** [CallSync_STEP1B_PRODUCT_OWNER_AUDIT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_PRODUCT_OWNER_AUDIT.md)  
**Implementation Reference:** [CallSync_STEP1B_IMPLEMENTATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md)  
**Verdict:** **Both defects fixed and tests passed**

---

## 1. Executive Summary

Both blocking `P1` defects identified in the Step 1B Product Owner readiness audit (**D-01** and **D-02**) have been remediated with minimal, strictly scoped backend changes and dedicated regression tests. No database migrations were added or modified, no unrelated `P2` changes were performed, and `apps/web/`, `apps/android/`, `packages/`, `infrastructure/`, and `.github/` remain untouched.

---

## 2. Remediated Defects

### D-01: CRM Activities `team` / `hierarchy` Scope Crash (`CRM-007`)
- **File Modified:** [service.py](file:///d:/CallSync/backend/modules/crm/application/service.py#L29-L106)
- **Root Cause:** `CRMService._apply_scope()` evaluated `model.org_unit_id.in_(visible_units)` when `actor.scope in {"team", "hierarchy"}` and `visible_units` was non-empty, causing an `AttributeError` (`500`) on `Activity` because `Activity` does not define `org_unit_id`.
- **Fix Applied:**
  - Imported `OrgUnitMember` alongside `OrgUnit` from `backend.modules.organization.domain.models`.
  - Updated `CRMService._apply_scope()` to branch on `hasattr(model, "org_unit_id")`: models with `org_unit_id` retain the existing filter, while models without `org_unit_id` (`Activity`) filter `model.owner_membership_id` against `OrgUnitMember.membership_id` scoped strictly by `OrgUnitMember.organization_id == actor.organization_id` and `OrgUnitMember.org_unit_id.in_(visible_units)` (alongside `model.owner_membership_id == actor.membership_id`).
  - Preserved existing `self`, `assigned`, `organization`, and cross-tenant isolation behavior with zero schema or migration changes.
- **Regression Test Added:** `test_crm_activities_team_hierarchy_self_org_and_cross_tenant_scope` in [test_step1b_isolation.py](file:///d:/CallSync/tests/tenant-isolation/test_step1b_isolation.py#L221-L367), verifying:
  - `Supervisor` (`team` scope) sees own + `North Team` activities only.
  - `Manager` (`hierarchy` scope) sees own + `North Region` + descendant `North Team` activities only.
  - `Employee` (`assigned` scope) and custom `Self Agent` (`self` scope) see only their own activities.
  - `Organization Owner` (`organization` scope) sees all Org A activities and zero Org B activities, with cross-tenant `entity_id` filtering returning `404`.

### D-02: Recording Match Candidate State-Transition Guard (`REC-003`)
- **File Modified:** [service.py](file:///d:/CallSync/backend/modules/recording/application/service.py#L1312-L1340)
- **Root Cause:** `RecordingService.review_match_candidate()` did not check whether `cand.status == "pending"` prior to applying `select` or `reject`, permitting already-`rejected` or already-`selected` candidates to be re-reviewed and overwrite recording CRM links.
- **Fix Applied:**
  - Added `if cand.status != "pending": raise ConflictError(f"Match candidate has already been reviewed with status '{cand.status}'.")` immediately after tenant, scope, and recording-ownership checks.
  - Non-pending candidates now return HTTP `409 Conflict` (`RESOURCE_CONFLICT`) without mutating candidate status or recording CRM links.
- **Regression Tests Added:** Extended `test_recording_legal_hold_match_candidates_and_crm_relink` in [test_step1b_crm_auth_recording_ops.py](file:///d:/CallSync/apps/api/tests/test_step1b_crm_auth_recording_ops.py#L355-L416), verifying:
  - Pending candidate rejection (`200`, `status == "rejected"`).
  - Pending candidate selection (`200`, `status == "selected"`, links entity).
  - Re-review (`select` and `reject`) of already-`rejected` candidate returns `409 Conflict`.
  - Re-review (`select` and `reject`) of already-`selected` candidate returns `409 Conflict`.
  - Recording `match_status` (`"matched"`), `contact_id`, and candidate statuses remain unchanged after rejected re-review attempts.

---

## 3. Verification Results

| Check | Exact Command | Result |
|---|---|---|
| **Targeted Step 1B Suites** | `.\.venv\Scripts\pytest.exe -v tests\tenant-isolation\test_step1b_isolation.py apps\api\tests\test_step1b_crm_auth_recording_ops.py` | **`7 passed in 14.84s`** |
| **Full Backend Regression Suite** | `.\.venv\Scripts\pytest.exe -v` | **`46 passed in 59.99s`** (`0 failed`, `0 skipped`) |

---

## 4. Changed Files & Git Working-Tree Status

### Files Modified / Created in Remediation
- Modified: [backend/modules/crm/application/service.py](file:///d:/CallSync/backend/modules/crm/application/service.py) (D-01 fix)
- Modified: [backend/modules/recording/application/service.py](file:///d:/CallSync/backend/modules/recording/application/service.py) (D-02 fix)
- Modified: [apps/api/tests/test_step1b_crm_auth_recording_ops.py](file:///d:/CallSync/apps/api/tests/test_step1b_crm_auth_recording_ops.py) (D-02 regression assertions)
- Modified: [tests/tenant-isolation/test_step1b_isolation.py](file:///d:/CallSync/tests/tenant-isolation/test_step1b_isolation.py) (D-01 regression & isolation test)
- Modified: [docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_IMPLEMENTATION_REPORT.md) (Section 6 post-audit remediation addendum)
- Created: [docs/reports/CallSync_STEP1B_P1_REMEDIATION_REPORT.md](file:///d:/CallSync/docs/reports/CallSync_STEP1B_P1_REMEDIATION_REPORT.md) (this report)

*(Pre-existing working-tree files prior to this task: `M AGENTS.md` and `?? docs/reports/CallSync_STEP1B_PRODUCT_OWNER_AUDIT.md`.)*

---

## 5. Final Verdict

**Verdict:** **`Both defects fixed and tests passed`**

All `46` backend tests pass with zero skips and zero failures. Step 1B is ready for final Product Owner re-acceptance and authorization of Step 4 (`apps/web/`).
