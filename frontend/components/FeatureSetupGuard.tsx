"use client";
import { useEffect, useState, type ReactNode } from "react";
import { usePathname } from "next/navigation";
import Link from "next/link";
import { getProviderReadiness, type ProviderReadiness } from "@/lib/commerce";

const ROUTES: Record<string, string> = { "/youtube": "youtube", "/instagram": "instagram", "/pdf": "pdf", "/documents": "documents", "/audio": "audio", "/web": "web", "/search": "search", "/chat": "chat", "/compare": "compare" };
const LABELS: Record<string, string> = { llm: "AI answers and summaries", embeddings: "semantic search and indexing", transcription: "audio transcription" };

export function FeatureSetupGuard({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const feature = ROUTES[pathname];
  const [readiness, setReadiness] = useState<ProviderReadiness | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    let active = true;
    setReadiness(null); setError(false);
    if (feature) getProviderReadiness().then((result) => { if (active) setReadiness(result); }).catch(() => { if (active) setError(true); });
    return () => { active = false; };
  }, [feature]);
  if (!feature) return <>{children}</>;
  const missing = readiness?.features[feature]?.filter((purpose) => !readiness.capabilities[purpose]?.ready) ?? [];
  const blocked = !readiness || missing.length > 0;
  return <>{children}{blocked && <div className="fixed inset-0 z-[110] grid place-items-center bg-black/65 p-4" role="dialog" aria-modal="true" aria-labelledby="setup-title">
    <div className="w-full max-w-lg rounded-3xl border-2 border-ink bg-card p-6 shadow-card">
      <h2 id="setup-title" className="text-2xl font-extrabold">{error ? "Could not check your AI setup" : readiness ? "Set up your AI keys first" : "Checking your AI setup…"}</h2>
      {error ? <p className="mt-3 text-muted">Please try again, or open AI providers to check your settings.</p> : readiness && <><p className="mt-3 text-muted">To use {feature}, connect and enable the following:</p><ul className="mt-3 list-disc space-y-2 pl-6">{missing.map((item) => <li key={item}><strong>{LABELS[item] ?? item}</strong>{readiness.capabilities[item]?.code === "EMBEDDING_MIGRATION_REQUIRED" && <span> — the server&apos;s embedding index needs configuration.</span>}</li>)}</ul><p className="mt-4 text-sm text-muted">Your provider bills API usage separately. MindMesh does not use its own AI key as a fallback.</p></>}
      <div className="mt-5 flex flex-wrap gap-3"><Link className="brut-btn rounded-xl bg-orange px-4 py-2 font-bold" href={`/plans/ai-providers?next=${encodeURIComponent(pathname)}`}>Set up AI providers</Link><Link className="rounded-xl border-2 border-ink px-4 py-2 font-bold" href="/dashboard">Back to dashboard</Link></div>
    </div>
  </div>}</>;
}
