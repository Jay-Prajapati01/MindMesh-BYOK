"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { ArrowRight, ShieldCheck, TicketPercent } from "lucide-react";
import { getAdminPromos, getEntitlement, type AdminPromo } from "@/lib/commerce";

export default function AdminPage() {
  const [promos, setPromos] = useState<AdminPromo[]>([]);
  const [role, setRole] = useState<string>("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let mounted = true;
    Promise.all([getEntitlement(), getAdminPromos()])
      .then(([entitlement, data]) => {
        if (!mounted) return;
        setRole(entitlement.role);
        setPromos(data.promos);
      })
      .catch((reason: any) => {
        if (!mounted) return;
        setError(reason?.response?.status === 403
          ? "This account does not have administrator access. Sign in with the administrator account."
          : "The admin panel could not load. Check that the API is running, then refresh.");
      })
      .finally(() => { if (mounted) setLoading(false); });
    return () => { mounted = false; };
  }, []);

  const active = promos.filter((promo) => promo.status === "active").length;
  const redemptions = promos.reduce((total, promo) => total + promo.redemptions, 0);

  return <main className="mx-auto max-w-6xl">
    <p className="font-mono text-xs font-bold uppercase tracking-widest text-brand">MindMesh / administration</p>
    <div className="mt-2 flex flex-wrap items-center gap-3">
      <ShieldCheck className="h-8 w-8 text-brand" />
      <h1 className="text-3xl font-extrabold sm:text-4xl">Admin panel</h1>
      {!loading && role && <span className="rounded-full border border-ink/20 bg-surface px-3 py-1 text-xs font-bold uppercase">{role}</span>}
    </div>
    <p className="mt-3 text-muted">Manage access campaigns and review their current usage.</p>

    {error ? <section role="alert" className="mt-6 rounded-2xl border-2 border-red-500/50 bg-red-500/5 p-5 text-sm font-semibold text-red-700 dark:text-red-300">{error}</section> : <>
      <section aria-label="Campaign overview" className="mt-7 grid gap-4 sm:grid-cols-3">
        {[
          ["Campaigns", loading ? "—" : String(promos.length)],
          ["Active campaigns", loading ? "—" : String(active)],
          ["Total redemptions", loading ? "—" : String(redemptions)],
        ].map(([label, value]) => <article key={label} className="rounded-2xl border-2 border-ink bg-card p-5 shadow-card">
          <p className="text-sm font-semibold text-muted">{label}</p>
          <p className="mt-2 text-3xl font-extrabold">{value}</p>
        </article>)}
      </section>

      <section className="mt-7 rounded-3xl border-2 border-ink bg-card p-5 shadow-card sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex gap-3">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-xl bg-orange/10 text-brand"><TicketPercent className="h-5 w-5" /></span>
            <div><h2 className="text-xl font-extrabold">Promo code manager</h2><p className="mt-1 text-sm text-muted">Create Plus and Pro campaigns, then track status and redemptions.</p></div>
          </div>
          <Link href="/admin/promo-codes" className="brut-btn inline-flex items-center gap-2 rounded-xl bg-orange px-4 py-2.5 font-bold">Open campaigns <ArrowRight className="h-4 w-4" /></Link>
        </div>
        <div className="mt-5 border-t border-ink/15 pt-4">
          {loading ? <p className="text-sm text-muted">Loading campaign activity…</p> : promos.length ? <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
            {promos.slice(0, 6).map((promo) => <div key={promo.id} className="rounded-xl border border-ink/20 bg-surface p-4">
              <p className="truncate font-bold">{promo.campaign_name}</p>
              <p className="mt-1 text-xs capitalize text-muted">{promo.allowed_plans.join(", ")} · {promo.status}</p>
              <p className="mt-3 text-sm">{promo.redemptions} / {promo.max_total_redemptions ?? "∞"} used</p>
            </div>)}
          </div> : <p className="text-sm text-muted">No campaigns yet. Create one to get started.</p>}
        </div>
      </section>

      <p className="mt-5 text-xs text-muted">Administrator access is assigned to an account by the backend. Promo codes grant plan access only and cannot grant administrator rights.</p>
    </>}
  </main>;
}
