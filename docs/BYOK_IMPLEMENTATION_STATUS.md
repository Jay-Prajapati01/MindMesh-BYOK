# BYOK implementation status

This repository is under development and is not ready for public production or paid subscriptions.

## Implemented in the current code

- Account-based web app and installable PWA, with an offline reconnect page.
- Server-side encrypted provider-key storage, masked key metadata and provider routing preferences.
- Language generation through supported Groq, Gemini, OpenAI, Anthropic and Mistral adapters; Groq speech transcription; and Gemini embeddings using the operator-configured index model and dimension.
- Feature setup prompts and backend capability checks for the metered features, compare, and graph rebuild. Missing key configuration fails before those metered requests reserve an allowance.
- Free and Pro public catalog: ₹0 and ₹199/month respectively, with the allowances in [pricing](PRICING_AND_BILLING.md). Existing Plus grants remain for compatibility but Plus is not publicly offered.
- Per-period counters and an idempotency mechanism, with local and cloud implementations. Promo grants can temporarily provide Pro access.

## Outstanding work and limits

- **Payments:** live checkout, verified payment webhooks, subscription renewals and cancellation are not implemented or configured. Pro is not currently purchasable.
- **Provider support:** provider-based OCR, broader transcription and embedding provider support, arbitrary per-user embedding model selection, and safe index migration are not complete. Existing extraction and OCR paths can use local processing.
- **Embedding setup:** use a fresh compatible Gemini Qdrant collection and the configured Gemini model/dimension. Existing vectors from other models need re-indexing. Existing Modal startup validation requires BGE-M3 and conflicts with the current Gemini BYOK embedding route.
- **Usage and failures:** local quota locking is per process. Cloud counters and request identifiers require integration testing against a real database. Reservations can remain consumed after enqueue or processing failures; automatic refunds are absent. Persistent storage limits are not implemented.
- **Security and operations:** cloud multi-user isolation, backups and restore, key rotation, production configuration, data retention and user deletion need end-to-end verification and review.
- **Deployment:** `202612090001_byok_pricing.sql` and preceding migrations are present in the repository; their presence does not mean they have been applied to a live database. Real provider credentials, user workflows and payment flows have not been verified end to end here.

The [implementation plan](PRICING_BYOK_IMPLEMENTATION_PLAN.md) describes the target work. Refer to [setup](SETUP.md), [provider guide](BYOK_USER_GUIDE.md), and [operations](ARCHITECTURE_AND_OPERATIONS.md) for current usage and deployment context.
