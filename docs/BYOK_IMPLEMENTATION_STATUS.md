# BYOK implementation status

This copy preserves the existing project and is under development. Do not deploy as production-ready.

- Language generation and audio transcription require the selected user key; missing preferences fail closed. Instagram audio uses the same route.
- Embeddings use the user’s Gemini key and the configured Gemini model and dimension. Set EMBEDDING_PROVIDER=gemini and use a fresh Qdrant collection with EMBEDDING_MODEL=gemini-embedding-2 and EMBEDDING_DIM=768. Existing indexes created with other models require re-indexing; never mix them. Per-user model migration is not implemented.
- OCR and document extraction still include local processing. Provider-based OCR, complete provider coverage and end-to-end isolation review are not complete.
- Free and Pro are shown on pricing; the Pro price is not decided. Payment checkout is not configured. Existing quota values require review; persistent storage limits are not yet implemented.
- Configure authentication, a unique BYOK_ENCRYPTION_KEY and hosted services before use. Secrets and runtime data were intentionally not copied.

## Pricing and setup update
- Free and Pro catalog now matches the pricing design; server-owned Pro grants use ₹199 and the specified monthly allowances. Plus grants remain available only for compatibility.
- Provider-specific setup guides, feature setup dialogs and backend prerequisite checks were added. Gemini embeddings still require a compatible operator-configured index.
- The migration 202612090001_byok_pricing.sql must be applied to a configured Supabase database before cloud idempotency is used. It has not been applied to a live database.
- Live payment checkout and subscription renewals/cancellation are not implemented or configured; the Pro checkout remains unavailable. Existing promo grants are the only supported Pro activation.
- Local quota locking works only within one Python process. The cloud counter uses Postgres; concurrent cloud, job retry, upload failure and user isolation need integration tests on the actual deployment. Quotas are reserved before enqueue, so failed enqueue or processing can consume allowance; refunds and automatic release are not implemented.
- Provider connectivity, existing data/index migration, production secrets and end-to-end browser/device testing require real configured services. OCR provider routing and storage quotas remain incomplete.
