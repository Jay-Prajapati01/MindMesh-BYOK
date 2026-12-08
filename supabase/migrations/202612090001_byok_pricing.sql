-- Align the published Pro plan and make retried requests count only once.
update public.mm_plan_catalog set price_paise=19900 where plan_key='pro';
update public.mm_plan_catalog set active=false where plan_key='plus';
update public.mm_plan_limits as dst set monthly_limit=src.monthly_limit
from public.mm_plan_limits as src where dst.plan_key='pro' and src.plan_key='plus' and dst.feature_key=src.feature_key;
create table if not exists public.mm_usage_requests (
  user_id uuid not null references auth.users(id) on delete cascade,
  feature_key text not null, period_key text not null,
  idempotency_key text not null,
  created_at timestamptz not null default now(),
  primary key(user_id, feature_key, period_key, idempotency_key)
);
alter table public.mm_usage_requests enable row level security;
revoke all on public.mm_usage_requests from anon, authenticated;
grant all on public.mm_usage_requests to service_role;
