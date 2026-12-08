-- Preserve generated codes in encrypted form so administrators can retrieve
-- them later. HMAC remains the only value used to validate redemptions.
alter table public.mm_promo_codes
  add column if not exists campaign_id uuid not null default gen_random_uuid(),
  add column if not exists encrypted_code bytea,
  add column if not exists encrypted_code_nonce bytea;

create index if not exists mm_promo_codes_campaign_id_idx
  on public.mm_promo_codes(campaign_id, created_at);

-- Older multi-code campaigns were inserted in one transaction and therefore
-- share an exact created_at value. Reuse one row's UUID as the batch id so the
-- admin UI shows one campaign row instead of one row for every individual code.
with historical_batches as (
  select campaign_name, description, kind, allowed_plans, duration_hours,
         redeem_until, max_total_redemptions, max_per_user, status, created_by,
         created_at, min(id) as campaign_id
  from public.mm_promo_codes
  where encrypted_code is null
  group by campaign_name, description, kind, allowed_plans, duration_hours,
           redeem_until, max_total_redemptions, max_per_user, status,
           created_by, created_at
  having count(*) > 1
)
update public.mm_promo_codes p
set campaign_id = b.campaign_id
from historical_batches b
where p.encrypted_code is null
  and p.campaign_name = b.campaign_name
  and p.description is not distinct from b.description
  and p.kind = b.kind
  and p.allowed_plans = b.allowed_plans
  and p.duration_hours = b.duration_hours
  and p.redeem_until is not distinct from b.redeem_until
  and p.max_total_redemptions is not distinct from b.max_total_redemptions
  and p.max_per_user = b.max_per_user
  and p.status = b.status
  and p.created_by is not distinct from b.created_by
  and p.created_at = b.created_at;
