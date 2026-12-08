# Architecture and operations

## Request flow

1. The Next.js web app authenticates with Supabase Auth and calls the FastAPI backend with the session token.
2. The backend resolves a user scope. Authenticated local mode uses the user's UUID as its local namespace; cloud mode checks active workspace membership in Postgres.
3. The provider settings service validates and encrypts connected keys using AES-GCM with the user ID as associated data. A configured backend encryption key is required. The browser receives masked key metadata, not the stored secret.
4. Feature entry points check required capabilities and plan allowances. Supported AI calls use the selected user's provider credentials. Provider availability and actual model permissions remain external dependencies.
5. Content extraction, chunking and processing produce indexed data. The configured Gemini embedding model sends embedding requests using the user's key; Qdrant stores vectors. Metadata, job state and files use local or cloud adapters according to execution mode.

## Main components

| Component | Role |
| --- | --- |
| Next.js frontend | Account UI, pricing, provider setup, capture and search, PWA |
| FastAPI backend | Authenticated APIs, provider routing, metering and processing |
| Supabase Auth | User sign-in and token validation |
| Supabase/Postgres | Cloud account, workspace, commerce, jobs and related state |
| Qdrant | Vector storage and semantic retrieval |
| Local filesystem or cloud storage | Application state and retained files, depending on mode |
| Worker adapters | Asynchronous processing paths for supported cloud deployments |

The repository contains local, Modal and cloud paths inherited from the original application. **They are not all verified for this BYOK implementation.** In particular, the existing Modal configuration validator requires BGE-M3 while BYOK embeddings currently require the configured Gemini index; resolve and test this incompatibility before using that mode. The Docker Compose file is a local development setup, not a hardened deployment template.

## Data and security boundaries

- Store environment files and provider credentials outside Git. Use an operator-managed secret service for production keys, limit access, and plan key backup, rotation and incident response. Do not expose service-role or encryption credentials to the browser.
- Keep the BYOK encryption key stable. Changing it without a migration prevents decrypting previously stored provider keys; plan and test a rotation procedure before attempting it.
- User content is sent to selected external AI providers when the relevant features run. Review provider privacy, retention and billing policies with users.
- Qdrant collections have a fixed vector dimension and must not mix incompatible embedding models. Record the active model and dimension, use a separate collection for a model change, and provide a verified re-index and recovery plan. Per-user model migration is not implemented.
- Protect backend, database, object storage and vector store access. Backups, restore testing, retention, deletion, logging and cross-user isolation require a production review. Do not treat the present code as a completed security audit.
- The service worker only caches a public offline page; it does not provide offline access to private workspace content.

## Metering and jobs

The plan catalog lives in `backend/app/services/commerce.py`; the SQL catalog has corresponding migration records. Local development stores counters in per-user JSON and uses an in-process lock. Cloud uses Postgres usage counters and a request table for idempotency. Reservations happen before processing and are not automatically refunded on failure. The existing code requires integration tests for concurrent requests, queue errors, retries, account isolation and billing before public use.

Cloud startup requires the database migrations and services described by the runtime configuration, including authentication, storage and a protected Qdrant instance. `202612090001_byok_pricing.sql` adds the usage request table; the migration needs to be applied to the intended database before relying on cloud request idempotency. Applying SQL can change or create tables, so review the target and back up first.

## Production readiness

Do not deploy this as a paid service until payment integration and verified subscription lifecycle, provider capability coverage, index migration, backup/restore, storage limits, security review and end-to-end tests are completed. Check [implementation status](BYOK_IMPLEMENTATION_STATUS.md) for the current limitations and [pricing](PRICING_AND_BILLING.md) for metering behavior.
