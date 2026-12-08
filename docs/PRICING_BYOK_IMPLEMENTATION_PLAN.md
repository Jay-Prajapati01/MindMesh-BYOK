# BYOK pricing and access implementation plan

This is a target plan, not a claim that every item is complete. See [implementation status](BYOK_IMPLEMENTATION_STATUS.md) for completed work and remaining gaps.

## Product contract
- Free: ₹0; monthly allowances YouTube 3, Instagram 5, PDFs 5, documents 10, audio 3, web 10, search 50, AI questions 25.
- Pro: ₹199/month; corresponding allowances 20, 30, 30, 50, 20, 60, 500, 200. Billing is separate from AI provider charges. Usage resets on the first day of each UTC calendar month.
- Keep the current knowledge graph, timeline, compare and installable app available to both plans, subject to the providers those actions require.
- Existing Plus entitlements remain supported for compatibility with legacy grants, but are not offered for sale. A verified Pro grant can be used for testing; live checkout must stay disabled until a real gateway and signed webhook lifecycle are implemented and configured.

## Implementation
1. Align the server catalog, existing database catalog, pricing and usage views. Preserve existing account grants and never trust a client-supplied plan.
2. Enforce quota server-side in local and cloud routes, before costly work. Include upload jobs, concurrency and idempotent retries; use per-user atomic durable counters. Define a consistent retry and failure policy; current reservations may be consumed before processing completes and are not automatically refunded.
3. Define capability prerequisites for each operation, validate the current user's saved provider and model before quota or processing, reject missing configuration with actionable errors. Preserve account isolation, encrypted credentials and no managed AI fallback.
4. Add an entry-point guard for each feature with a clear setup dialog and link to provider settings, and enforce the same requirements at the API boundary. Do not block unrelated browsing or provider setup.
5. Give provider-specific, step-by-step links to the official API key consoles, explain separate API billing, save/test/revoke keys without exposing them, and guide users to enable the right capabilities. Supported now: Groq transcription, Gemini embeddings, and Groq/Gemini/OpenAI/Anthropic/Mistral language models. Do not promise OCR provider routing or embedding model migration that is not built.
6. Test the catalog, quota limits, key prerequisites, plan grants, job retry/idempotency, API and UX, and run backend and frontend build checks. Validate real provider connectivity and payments only when real accounts and gateway configuration are available.

## Research
- Groq key console and guide: https://console.groq.com/keys and https://console.groq.com/docs/quickstart
- Gemini API keys: https://aistudio.google.com/app/apikey and https://ai.google.dev/gemini-api/docs/api-key
- OpenAI API keys: https://platform.openai.com/api-keys
- Anthropic console: https://console.anthropic.com/settings/keys
- Mistral console: https://console.mistral.ai/api-keys/
