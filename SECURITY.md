# CallSync Security Policy

## Reporting a Vulnerability

Do not open public issues for suspected security vulnerabilities, tenant-isolation gaps, or exposed credentials. Report findings privately to the CallSync repository owner or designated security maintainer.

## Mandatory Security Controls

- **Tenant Isolation:** Every API endpoint, SQLAlchemy query, Supabase Storage private-bucket object, cache entry, search result, notification, and background job must enforce validated organization scope.
- **Secrets Management:** Never commit `.env` files, API keys (Gemini, Brevo, Razorpay), database credentials, Supabase service-role keys, or signing keys to source control or client bundles.
- **Authentication & Authorization:** Custom FastAPI authentication and server-side RBAC are authoritative; never delegate primary auth to Supabase Auth or rely on client-side checks.
- **Recordings & Privacy:** Store recordings in private Supabase Storage buckets with short-lived, authorized access only; never log passwords, tokens, raw audio, or full transcripts.
