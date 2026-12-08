# Pricing, allowances and billing

The current server catalog offers the following monthly limits. The month is the UTC calendar month, not a rolling 30-day subscription period.

| Feature | Free | Pro |
| --- | ---: | ---: |
| Monthly MindMesh price | ₹0 | ₹199 |
| YouTube videos | 3 | 20 |
| Instagram items | 5 | 30 |
| PDFs | 5 | 30 |
| Documents | 10 | 50 |
| Audio files | 3 | 20 |
| Web pages | 10 | 60 |
| Searches | 50 | 500 |
| AI questions | 25 | 200 |

The pricing page also lists knowledge graph, timeline, source comparison, the installable app and BYOK on both plans. AI-dependent actions still require the appropriate configured provider. AI provider charges are separate from these MindMesh prices.

## What is working today

- The backend holds the authoritative plan and limits; the browser does not set its own entitlement.
- Monthly counters and quota errors exist for the eight listed metered feature categories. The usage page shows recorded usage and remaining allowance.
- Existing admin-issued promo grants can temporarily provide Pro access. Legacy Plus grants remain supported for compatibility but Plus is not offered in the public catalog.
- The cloud path uses Postgres counters and request identifiers; authenticated local development uses per-user JSON files. Local locking applies only within one process.

## What is not yet working

**Online checkout, subscription payments, renewals and cancellation are not implemented or configured.** The Pro price describes the intended plan, not an available purchase flow. A real payment gateway, verified webhook handling, entitlement lifecycle and cancellation experience must be implemented and tested before accepting payment. Promo access is not a paid subscription.

Allowance reservations can occur before enqueue or processing finishes; a failed attempt can therefore consume allowance. Automatic refunds or releases are not implemented. Idempotent cloud retry behavior, concurrent use and failure recovery require integration testing against the actual configured deployment. The project does not yet enforce a persistent storage quota or define storage add-ons.

Apply `supabase/migrations/202612090001_byok_pricing.sql` along with the preceding migrations when preparing the cloud database. Do not assume a migration in the repository has already been applied to any environment.
