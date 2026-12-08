-- Persist a user's model choice independently for each AI capability.
alter table public.mm_provider_preferences
  add column if not exists model text not null default '';
