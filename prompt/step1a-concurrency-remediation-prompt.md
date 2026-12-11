I approve implementing the proposed WorkflowJobService concurrency fix and deterministic regression test.

Proceed with the following strict requirements:

1. Implement the shared idempotent outbox-job creation helper.
2. Preserve the existing database uniqueness constraint `uq_async_job_runs_org_idem`.
3. Handle IntegrityError safely. Roll back only the appropriate transaction scope, re-query using organization_id + idempotency_key, and re-raise unrelated database errors.
4. Implement atomic conditional dispatch claiming to prevent concurrent duplicate Celery broker publishing.
5. Ensure dispatching jobs cannot remain permanently stuck. Define safe recovery behaviour for stale dispatching claims, consistent with the existing outbox recovery architecture.
6. Preserve audit-event consistency, tenant isolation, idempotency and dispatch-attempt accounting.
7. Add deterministic concurrency tests using threading.Barrier(2).
8. Verify exactly:
   - One AsyncJobRun.
   - One corresponding AuditEvent.
   - One logical Celery dispatch.
9. Add coverage for concurrent recording deletion enqueueing if it shares the affected code path.
10. Do not weaken database constraints or hide errors with blind retries.

After implementation:

- Run the deterministic concurrency test repeatedly.
- Run the complete backend regression suite.
- Verify SQLite test behaviour and PostgreSQL-compatible transaction behaviour.
- Confirm Alembic remains at `0004_step3_remediation`.
- Confirm no unintended schema changes.
- Provide changed-file details and test evidence.

Create/update `CallSync_STEP1A_CONCURRENCY_REMEDIATION_REPORT.md`.

IMPORTANT:
This approval covers ONLY the concurrency remediation and its tests.

Do not implement Step 1B features.
Do not modify CRM, authentication, recording governance or matching APIs.
Do not begin frontend or Android development.

Stop after successful remediation and regression validation, and report the results for Product Owner review.
