# CallSync — Staging Environment Architecture & Implementation Planning

## Mission

Prepare a complete, repository-aware implementation plan for a dedicated CallSync staging environment.

This is a PLAN-ONLY task.

Do not deploy, provision cloud resources, modify application source code, execute migrations, or change the existing development environment.

The purpose is to prepare the infrastructure required to verify all Step 3 integrations using real services before production deployment and Step 4 authorization.

## 1. Read the source-of-truth documents

Read:

1. AGENTS.md
2. Latest CallSync SRS.
3. CallSync TDD.
4. All applicable ADRs.
5. CallSync_Step3_Production_Readiness_Audit.md.
6. CallSync_Step3_Remediation_Report.md.
7. Existing backend configuration and environment examples.
8. Existing worker configuration and deployment documentation.
9. Existing Alembic migrations.

Use the actual repository implementation rather than assuming that documented configuration is already implemented.

## 2. Locked technology architecture

Preserve:

- Python + FastAPI.
- PostgreSQL + SQLAlchemy.
- Centralized Alembic migrations.
- Supabase PostgreSQL for hosted environments.
- Private Supabase Storage.
- Custom FastAPI authentication.
- Redis + Celery.
- Google Gemini only.
- Official google-genai SDK.
- Brevo.
- Render for backend deployment.
- Existing AIProviderPort architecture.

Do not introduce another AI provider or change the approved stack.

## 3. Environment separation

Design three environments:

### Development

Existing local Windows development environment.

- Local PostgreSQL.
- Local FastAPI.
- Existing offline test infrastructure.
- Mocked external integrations where appropriate.

Do not disrupt it.

### Staging

Dedicated isolated cloud environment.

Required services:

- Render FastAPI staging service.
- Render Celery Worker staging service.
- Celery Beat scheduler if required.
- Dedicated Redis instance.
- Dedicated Supabase PostgreSQL project.
- Private Supabase Storage bucket.
- Dedicated Gemini staging API key.
- Brevo staging email configuration.
- Staging observability configuration.

### Production

Future independent environment.

Production credentials and data must never be reused in staging.

## 4. Repository inspection

Inspect the actual code and determine:

- All required environment variables.
- Database connection configuration.
- Redis broker and result-backend configuration.
- Celery worker startup command.
- Celery Beat startup command.
- Worker health checks.
- Alembic migration commands.
- Supabase Storage configuration.
- Gemini model configuration.
- Gemini Files API configuration.
- Brevo configuration.
- SSE configuration.
- CORS and trusted-host configuration.
- Authentication and signing secrets.
- Health and readiness endpoints.
- Background recovery schedules.
- Cleanup schedules.
- Logging and observability settings.

Do not invent environment variable names.

Use existing names wherever they are already implemented.

## 5. Staging deployment architecture

Prepare a detailed service topology.

Specify:

- Service names.
- Responsibilities.
- Build commands.
- Start commands.
- Health checks.
- Environment variables.
- Internal communication.
- External endpoints.
- Dependencies.
- Deployment order.
- Failure and recovery behavior.

Determine whether Celery Worker and Beat should be separate Render services.

Ensure worker and API processes use the same application version and compatible environment configuration.

## 6. Database and Storage plan

Prepare:

- Dedicated Supabase staging project setup.
- PostgreSQL connection configuration.
- Required extensions, including pg_trgm.
- Alembic upgrade procedure.
- Migration verification.
- Private Storage bucket configuration.
- Upload and download verification.
- Signed URL validation.
- Retention and legal-hold testing.
- Database backup and recovery considerations.

Never connect staging to production data.

## 7. Redis and Celery plan

Specify:

- Redis provisioning requirements.
- TLS and authentication.
- Celery broker configuration.
- Result backend requirements.
- Worker queue configuration.
- Beat scheduler configuration.
- Outbox recovery schedule.
- Abandoned-upload cleanup schedule.
- Worker restart and crash testing.
- Retry and dead-letter testing.

Do not claim live worker verification until it is actually executed.

## 8. Gemini verification plan

Use Google Gemini only.

Verify:

- Analysis model configuration.
- Transcription model configuration.
- API credentials.
- Files API operation.
- Inline audio handling.
- Long-recording segmentation.
- Timeout configuration.
- Structured output.
- Usage metadata.
- Hindi, Marathi and English pilot recordings.

Include usage and cost monitoring.

Use synthetic or authorized test recordings only.

## 9. Brevo verification plan

Specify:

- Sender verification.
- API key setup.
- Staging recipient restrictions.
- Invitation email testing.
- Expired invitation behavior.
- Revocation behavior.
- Delivery tracking.
- Failure and retry behavior.

Do not send real customer emails.

## 10. Secrets and environment configuration

Produce a complete environment-variable inventory.

For every variable specify:

- Exact variable name.
- Purpose.
- Required or optional.
- Which service consumes it.
- Whether it contains a secret.
- Whether it differs between development and staging.
- Safe generation or acquisition procedure.

Never include actual secret values.

Never ask the owner to paste credentials into Antigravity prompts or GitHub files.

Recommend secure secret storage through Render environment settings and appropriate provider secret management.

## 11. Security requirements

Include:

- Strict database isolation.
- Private audio storage.
- HTTPS-only external communication.
- CORS restrictions.
- Trusted-host configuration.
- Strong staging-only JWT signing secret.
- Refresh-token isolation.
- Tenant-isolation tests across two staging organizations.
- Restricted staging email recipients.
- No production customer data.
- No production credentials.
- No committed .env files.

## 12. Cost and free-tier considerations

The project prefers free-tier infrastructure where practical.

For each proposed service, document:

- Available free-tier option, if any.
- Current limitations requiring verification.
- Whether the service may sleep or become unavailable.
- Storage and bandwidth limits.
- Runtime limitations.
- Potential paid requirements.
- Recommended minimum staging configuration.

Do not silently assume that all services offer a permanently free production-like staging environment.

Separate free-tier feasibility from production suitability.

## 13. Staging validation gates

Prepare a test matrix for:

1. PostgreSQL connectivity.
2. Alembic migration through head.
3. pg_trgm availability.
4. Private Storage uploads and downloads.
5. Signed URL expiration.
6. Real Redis connectivity.
7. Separate Celery worker execution.
8. Celery Beat scheduled tasks.
9. Transactional outbox recovery.
10. Gemini transcription.
11. Gemini analysis.
12. 120-minute recording segmentation behavior.
13. AI usage accounting.
14. Brevo email delivery.
15. SSE subscriber filtering.
16. Tenant isolation across organizations.
17. Worker restart and recovery.
18. Logging and error reporting.

Clearly identify which tests must be executed against real external services.

## 14. Required deliverables

Create:

`docs/deployment/CALLSYNC_STAGING_IMPLEMENTATION_PLAN.md`

`docs/deployment/CALLSYNC_STAGING_ENVIRONMENT_VARIABLES.md`

`docs/deployment/CALLSYNC_STAGING_VALIDATION_MATRIX.md`

The documents must include:

- Architecture diagram.
- Service inventory.
- Deployment sequence.
- Configuration inventory.
- Secret management.
- Security checklist.
- Cost considerations.
- Validation matrix.
- Rollback procedures.
- Outstanding decisions.
- Manual owner actions.

## 15. Strict boundaries

This is a planning task only.

Do not:

- Modify application source code.
- Modify database models.
- Modify migrations.
- Create cloud services.
- Change existing environment variables.
- Change local development configuration.
- Connect production resources.
- Configure production credentials.
- Start Step 4.
- Create web or Android application implementations.

## 16. Final response

Report:

1. Existing infrastructure findings.
2. Proposed staging architecture.
3. Exact services to provision.
4. Exact owner actions.
5. Environment-variable inventory.
6. Deployment sequence.
7. Validation plan.
8. Cost and free-tier limitations.
9. Risks and unresolved decisions.
10. Files created.

Do not claim deployment or live integration verification.

Wait for Product Owner approval before implementing the staging environment.

save this prompt to the prompt folder 
