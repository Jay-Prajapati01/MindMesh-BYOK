-- Expand BYOK key storage to the additional supported language providers.
alter table public.mm_ai_credentials
  drop constraint if exists mm_ai_credentials_provider_check;

alter table public.mm_ai_credentials
  add constraint mm_ai_credentials_provider_check
  check (provider in ('groq', 'gemini', 'openai', 'anthropic', 'mistral'));
