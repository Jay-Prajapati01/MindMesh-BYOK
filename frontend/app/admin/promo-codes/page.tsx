"use client";

import { Fragment, FormEvent, useCallback, useEffect, useMemo, useState } from "react";
import { Check, ChevronDown, Copy, LoaderCircle, TicketPercent } from "lucide-react";
import { createAdminPromo, getAdminPromoCodes, getAdminPromos, type AdminPromo, type AdminPromoCode } from "@/lib/commerce";

type PlanKey = "plus" | "pro";
type CodeMode = "individual" | "general";
type Campaign = { id: string; items: AdminPromo[]; first: AdminPromo };

export default function PromoAdminPage() {
  const [promos, setPromos] = useState<AdminPromo[]>([]);
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [name, setName] = useState("");
  const [plan, setPlan] = useState<PlanKey>("plus");
  const [mode, setMode] = useState<CodeMode>("individual");
  const [hours, setHours] = useState("720");
  const [quantity, setQuantity] = useState("10");
  const [limit, setLimit] = useState("100");
  const [codesByCampaign, setCodesByCampaign] = useState<Record<string, AdminPromoCode[]>>({});
  const [codeErrors, setCodeErrors] = useState<Record<string, string>>({});
  const [loadingCampaign, setLoadingCampaign] = useState("");
  const [expandedCampaign, setExpandedCampaign] = useState("");
  const [copied, setCopied] = useState(false);

  const refresh = useCallback(async () => {
    try {
      const data = await getAdminPromos();
      setPromos(data.promos);
      setMessage("");
    } catch (error: any) {
      setMessage(error?.response?.status === 403 ? "Your account does not have admin access." : "Promo manager is unavailable.");
    }
  }, []);

  useEffect(() => { void refresh(); }, [refresh]);

  const campaigns = useMemo(() => {
    const groups = new Map<string, Campaign>();
    for (const promo of promos) {
      const id = promo.campaign_id || promo.id;
      const group = groups.get(id);
      if (group) group.items.push(promo);
      else groups.set(id, { id, first: promo, items: [promo] });
    }
    return [...groups.values()].sort((a, b) => Date.parse(b.first.starts_at) - Date.parse(a.first.starts_at));
  }, [promos]);

  async function submit(event: FormEvent) {
    event.preventDefault();
    setBusy(true);
    setMessage("");
    try {
      const result = await createAdminPromo({
        campaign_name: name,
        kind: "plan_grant",
        allowed_plans: [plan],
        duration_hours: Number(hours),
        code_mode: mode,
        code_count: mode === "individual" ? Number(quantity) : 1,
        max_total_redemptions: mode === "individual" ? 1 : Number(limit),
        max_per_user: 1,
      });
      setCodesByCampaign((previous) => ({
        ...previous,
        [result.campaign_id]: result.codes.map((code) => ({ code, redemptions: 0, limit: mode === "individual" ? 1 : Number(limit), status: "active" })),
      }));
      setExpandedCampaign(result.campaign_id);
      setMessage(`${result.codes.length} ${plan.toUpperCase()} ${mode === "individual" ? "single-use code(s)" : "shared campaign code"} created. You can reopen this campaign later to view the codes.`);
      setName("");
      await refresh();
    } catch (error: any) {
      setMessage(error?.response?.data?.detail?.message || "Could not create promo codes.");
    } finally { setBusy(false); }
  }

  async function toggleCampaign(campaign: Campaign) {
    if (expandedCampaign === campaign.id) { setExpandedCampaign(""); return; }
    setExpandedCampaign(campaign.id);
    if (codesByCampaign[campaign.id] || codeErrors[campaign.id]) return;
    setLoadingCampaign(campaign.id);
    try {
      const result = await getAdminPromoCodes(campaign.id);
      setCodesByCampaign((previous) => ({ ...previous, [campaign.id]: result.codes }));
    } catch (error: any) {
      const detail = error?.response?.data?.detail;
      setCodeErrors((previous) => ({ ...previous, [campaign.id]: typeof detail === "string" ? detail : detail?.message || "Could not retrieve codes for this campaign." }));
    } finally { setLoadingCampaign(""); }
  }

  async function copyCodes(campaignId: string) {
    const codes = codesByCampaign[campaignId] || [];
    if (!codes.length) return;
    await navigator.clipboard.writeText(codes.map((item) => item.code).join("\n"));
    setCopied(true);
    window.setTimeout(() => setCopied(false), 1800);
  }

  return <div className="mx-auto max-w-6xl">
    <p className="font-mono text-xs font-bold uppercase tracking-widest text-brand">Admin / campaigns</p>
    <h1 className="mt-2 text-3xl font-extrabold sm:text-4xl">Promo code manager</h1>
    <p className="mt-3 text-muted">Create access campaigns, then open a campaign row to review and copy its codes. Promo codes never grant admin access.</p>

    <form onSubmit={submit} className="mt-7 grid gap-4 rounded-3xl border-2 border-ink bg-card p-4 shadow-card sm:grid-cols-2 sm:p-6">
      <label className="text-sm font-bold">Campaign name<input required minLength={3} maxLength={120} value={name} onChange={(event) => setName(event.target.value)} placeholder="e.g. November Plus launch" className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2" /></label>
      <label className="text-sm font-bold">Plan access<select value={plan} onChange={(event) => setPlan(event.target.value as PlanKey)} className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2"><option value="plus">Plus</option><option value="pro">Pro</option></select></label>
      <label className="text-sm font-bold">Code type<select value={mode} onChange={(event) => setMode(event.target.value as CodeMode)} className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2"><option value="individual">Individual · one use per code</option><option value="general">General · shared code with a limit</option></select></label>
      <label className="text-sm font-bold">Access duration<input required type="number" min="1" max="8760" value={hours} onChange={(event) => setHours(event.target.value)} className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2" /><span className="mt-1 block text-xs font-normal text-muted">Hours (720 hours = 30 days)</span></label>
      {mode === "individual" ? <label className="text-sm font-bold">Number of unique codes<input required type="number" min="1" max="500" value={quantity} onChange={(event) => setQuantity(event.target.value)} className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2" /><span className="mt-1 block text-xs font-normal text-muted">Each code can be redeemed once total.</span></label> : <label className="text-sm font-bold">Total redemption limit<input required type="number" min="2" max="100000" value={limit} onChange={(event) => setLimit(event.target.value)} className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2" /><span className="mt-1 block text-xs font-normal text-muted">One redemption per account.</span></label>}
      <button disabled={busy} className="brut-btn self-end rounded-xl bg-orange px-5 py-3 font-bold disabled:opacity-50 sm:col-span-2">{busy ? "Creating codes…" : `Create ${plan.toUpperCase()} ${mode === "individual" ? "individual codes" : "general code"}`}</button>
    </form>

    {message && <p role="status" className="mt-4 font-bold">{message}</p>}

    <section className="mt-8" aria-label="Promo campaigns">
      <div className="mb-4 flex flex-wrap items-end justify-between gap-3"><div><h2 className="text-xl font-extrabold">Your campaigns</h2><p className="mt-1 text-sm text-muted">{campaigns.length} campaign{campaigns.length === 1 ? "" : "s"} · one row per campaign</p></div><button type="button" onClick={() => void refresh()} className="rounded-lg border-2 border-ink bg-card px-3 py-2 text-sm font-bold">Refresh</button></div>
      {!campaigns.length ? <div className="rounded-xl border border-ink/15 bg-card p-6 text-muted">No promo campaigns are visible yet.</div> : <div className="overflow-x-auto rounded-2xl border-2 border-ink bg-card shadow-card">
        <table className="w-full min-w-[760px] border-collapse text-left text-sm">
          <thead className="bg-surface text-xs uppercase tracking-wide text-muted"><tr><th className="px-4 py-3">Campaign</th><th className="px-4 py-3">Access</th><th className="px-4 py-3">Codes</th><th className="px-4 py-3">Redemptions</th><th className="px-4 py-3">Status</th><th className="px-4 py-3">Details</th></tr></thead>
          <tbody>
            {campaigns.map((campaign) => {
              const first = campaign.first;
              const expanded = expandedCampaign === campaign.id;
              const used = campaign.items.reduce((sum, item) => sum + item.redemptions, 0);
              const max = campaign.items.reduce((sum, item) => sum + (item.max_total_redemptions ?? 0), 0);
              const codes = codesByCampaign[campaign.id];
              return <Fragment key={campaign.id}>
                <tr key={`${campaign.id}-summary`} className={`border-t border-ink/10 transition-colors hover:bg-surface/70 ${expanded ? "bg-surface/70" : ""}`}>
                  <td className="px-4 py-4"><div className="font-bold">{first.campaign_name}</div><div className="mt-1 text-xs text-muted">{first.code_mode === "individual" ? "Individual codes" : "Shared campaign"}</div></td>
                  <td className="px-4 py-4 capitalize">{first.allowed_plans.join(", ")}<div className="mt-1 text-xs text-muted">{first.duration_hours} hours</div></td>
                  <td className="px-4 py-4 tabular-nums">{first.code_mode === "individual" ? campaign.items.length : "1 shared"}</td>
                  <td className="px-4 py-4 tabular-nums">{used} / {max || "∞"}</td>
                  <td className="px-4 py-4"><span className="rounded-full bg-surface px-2.5 py-1 text-xs font-semibold capitalize">{first.status}</span></td>
                  <td className="px-4 py-4"><button type="button" onClick={() => void toggleCampaign(campaign)} aria-expanded={expanded} className="inline-flex items-center gap-2 font-semibold text-brand hover:underline">{expanded ? "Hide codes" : "View codes"}<ChevronDown className={`h-4 w-4 transition-transform ${expanded ? "rotate-180" : ""}`} /></button></td>
                </tr>
                {expanded && <tr key={`${campaign.id}-details`} className="border-t border-ink/10"><td colSpan={6} className="bg-surface/50 px-4 py-4">
                  {loadingCampaign === campaign.id ? <p className="flex items-center gap-2 py-3 text-sm text-muted"><LoaderCircle className="h-4 w-4 animate-spin" />Retrieving campaign codes…</p> : codeErrors[campaign.id] ? <p role="status" className="py-3 text-sm text-muted">{codeErrors[campaign.id]}</p> : codes ? <div className="overflow-hidden">
                    <div className="flex flex-wrap items-center justify-between gap-3 border-b border-ink/10 px-4 py-3"><div><p className="font-semibold">{codes.length} code{codes.length === 1 ? "" : "s"}</p><p className="text-xs text-muted">Codes in this campaign</p></div><button type="button" onClick={() => void copyCodes(campaign.id)} className="inline-flex items-center gap-2 rounded-lg border border-ink/20 bg-surface px-3 py-2 text-xs font-bold">{copied ? <Check className="h-4 w-4" /> : <Copy className="h-4 w-4" />}{copied ? "Copied" : "Copy all codes"}</button></div>
                    <table className="w-full text-left text-sm"><thead className="text-xs uppercase tracking-wide text-muted"><tr><th className="px-4 py-2">#</th><th className="px-4 py-2">Promo code</th><th className="px-4 py-2">Redemptions</th><th className="px-4 py-2">Status</th></tr></thead><tbody>{codes.map((code, index) => <tr key={`${campaign.id}-${index}`} className="border-t border-ink/10"><td className="w-14 px-4 py-3 text-muted">{index + 1}</td><td className="px-4 py-3"><code className="break-all font-mono text-xs sm:text-sm">{code.code}</code></td><td className="px-4 py-3 tabular-nums">{code.redemptions} / {code.limit ?? "∞"}</td><td className="px-4 py-3 capitalize">{code.status}</td></tr>)}</tbody></table>
                  </div> : <p className="py-3 text-sm text-muted">No codes are available.</p>}
                </td></tr>}
              </Fragment>;
            })}
          </tbody>
        </table>
      </div>}
    </section>
    <p className="mt-5 flex items-start gap-2 text-xs text-muted"><TicketPercent className="mt-0.5 h-4 w-4 shrink-0" />Codes are encrypted in the server store and shown only to administrators. Codes from campaigns created before code recovery was enabled cannot be reconstructed.</p>
  </div>;
}
