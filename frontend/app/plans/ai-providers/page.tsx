"use client";

import { FormEvent, useEffect, useState } from "react";
import { KeyRound, ShieldCheck } from "lucide-react";
import {
  deleteProviderKey,
  getProviderKeys,
  getProviderModels,
  savePreferences,
  saveProviderKey,
  type AIProvider,
  type ProviderKey,
  type ProviderPreference,
  type ProviderModel,
} from "@/lib/commerce";

type Provider = AIProvider;
const PROVIDERS: Provider[] = ["groq", "gemini", "openai", "anthropic", "mistral"];
const PROVIDER_LABELS: Record<Provider, string> = {
  groq: "Groq",
  gemini: "Gemini",
  openai: "OpenAI",
  anthropic: "Anthropic",
  mistral: "Mistral",
};
const PROVIDER_DESCRIPTIONS: Record<Provider, string> = {
  groq: "Language generation and supported speech transcription.",
  gemini: "Language generation and embeddings with the configured index model.",
  openai: "Language generation. Additional capabilities will be added independently.",
  anthropic: "Language generation through Claude models.",
  mistral: "Language generation through Mistral models.",
};

const KEY_URLS: Record<Provider, string> = {
  groq: "https://console.groq.com/keys", gemini: "https://aistudio.google.com/app/apikey",
  openai: "https://platform.openai.com/api-keys", anthropic: "https://console.anthropic.com/settings/keys",
  mistral: "https://console.mistral.ai/api-keys/",
};

export default function AIProvidersPage() {
  const [keys, setKeys] = useState<ProviderKey[]>([]);
  const [preferences, setPreferences] = useState<ProviderPreference[]>([]);
  const [models, setModels] = useState<Record<Provider, ProviderModel[]>>({ groq: [], gemini: [], openai: [], anthropic: [], mistral: [] });
  const [values, setValues] = useState<Record<Provider, string>>({ groq: "", gemini: "", openai: "", anthropic: "", mistral: "" });
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState("");

  const refresh = async () => {
    try {
      const data = await getProviderKeys();
      setKeys(data.keys);
      setPreferences(data.preferences);
      const modelLists = await Promise.all(
        PROVIDERS.map(async (provider) => {
          if (!data.keys.some((key) => key.provider === provider)) return [provider, []] as const;
          try {
            const result = await getProviderModels(provider, "llm");
            return [provider, result.models] as const;
          } catch {
            return [provider, []] as const;
          }
        }),
      );
      setModels(Object.fromEntries(modelLists) as Record<Provider, ProviderModel[]>);
    } catch {
      setMessage("Could not load provider settings.");
    }
  };

  useEffect(() => {
    void refresh();
  }, []);

  async function connect(provider: Provider, event: FormEvent) {
    event.preventDefault();
    setBusy(provider);
    setMessage("");
    try {
      await saveProviderKey(provider, values[provider]);
      setValues((current) => ({ ...current, [provider]: "" }));
      await refresh();
      setMessage(`${PROVIDER_LABELS[provider]} key connected securely.`);
    } catch (error: any) {
      setMessage(error?.response?.data?.detail?.message || "Could not connect this key.");
    } finally {
      setBusy("");
    }
  }

  async function disconnect(provider: Provider) {
    setBusy(provider);
    setMessage("");
    try {
      await deleteProviderKey(provider);
      await refresh();
      setMessage(`${provider} key disconnected.`);
    } catch {
      setMessage("Could not disconnect this key.");
    } finally {
      setBusy("");
    }
  }

  async function updatePreference(next: ProviderPreference[]) {
    setBusy("preferences");
    setMessage("");
    try {
      const response = await savePreferences(next);
      setPreferences(response.preferences);
      setMessage("AI routing saved. Requests use the provider you selected for each supported task.");
    } catch (error: any) {
      setMessage(error?.response?.data?.detail?.message || "Could not update AI routing.");
    } finally {
      setBusy("");
    }
  }

  function toggle(preference: ProviderPreference) {
    const next: ProviderPreference[] = preferences.map((item) =>
      item.purpose === preference.purpose
        ? { ...item, mode: item.mode === "managed" ? "byok" : "managed" }
        : item,
    );
    void updatePreference(next);
  }

  function chooseProvider(preference: ProviderPreference, provider: Provider) {
    const next: ProviderPreference[] = preferences.map((item) =>
      item.purpose === preference.purpose
        ? { ...item, provider, model: models[provider][0]?.id || "" }
        : item,
    );
    void updatePreference(next);
  }

  function chooseModel(preference: ProviderPreference, model: string) {
    const next = preferences.map((item) =>
      item.purpose === preference.purpose ? { ...item, model } : item,
    );
    void updatePreference(next);
  }

  return (
    <div className="mx-auto max-w-4xl">
      <p className="font-mono text-xs font-bold uppercase tracking-widest text-brand">
        Plans &amp; pricing / AI providers
      </p>
      <h1 className="mt-2 text-4xl font-extrabold">Bring your own key</h1>
      <p className="mt-3 max-w-2xl text-muted">
        API keys are validated and encrypted on the backend. MindMesh never sends a saved key back to
        your browser. BYOK provider requests use your selected provider and do not silently fall back.
      </p>

      <section className="mt-6 rounded-2xl border-2 border-ink bg-surface p-5">
        <h2 className="text-xl font-bold">Set up your keys in three steps</h2>
        <ol className="mt-3 list-decimal space-y-2 pl-5 text-sm">
          <li>Open a provider&apos;s official key page below, sign in, and create an API key. Check its billing and usage limits.</li>
          <li>Copy the key, paste it into its matching card below, and select <strong>Connect securely</strong>.</li>
          <li>Under <strong>Choose resource routing</strong>, select a model where needed and press <strong>Use my key</strong> for each capability.</li>
        </ol>
        <p className="mt-3 text-sm">Start with Gemini for embeddings, Groq for transcription, and a connected language provider for answers. AI provider charges are separate from MindMesh.</p>
        <p className="mt-2 text-sm">An API key is separate from a consumer chat subscription. Keep keys private and revoke them in the provider console if exposed.</p>
      </section>
      <div className="mt-8 grid gap-5 md:grid-cols-2">
        {PROVIDERS.map((provider) => {
          const key = keys.find((item) => item.provider === provider);
          return (
            <section key={provider} className="rounded-3xl border-2 border-ink bg-card p-6 shadow-card">
              <div className="flex items-center gap-3">
                <KeyRound className="h-5 w-5 text-brand" />
                <h2 className="text-xl font-extrabold capitalize">{provider}</h2>
              </div>
              <p className="mt-2 text-sm text-muted">
                  {PROVIDER_DESCRIPTIONS[provider]}
              </p>
              <a href={KEY_URLS[provider]} target="_blank" rel="noopener noreferrer" className="mt-3 inline-block text-sm font-bold underline">Open {PROVIDER_LABELS[provider]} API keys ↗</a>
              {key ? (
                <div className="mt-5 rounded-xl border-2 border-ink bg-surface p-3">
                  <p className="font-mono text-sm">Connected {key.masked_key}</p>
                  <button
                    disabled={busy === provider}
                    onClick={() => void disconnect(provider)}
                    className="mt-3 text-sm font-bold underline"
                  >
                    Disconnect
                  </button>
                </div>
              ) : (
                <form onSubmit={(event) => void connect(provider, event)} className="mt-5">
                  <label className="text-sm font-bold">
                    API key
                    <input
                      required
                      type="password"
                      autoComplete="off"
                      value={values[provider]}
                      onChange={(event) =>
                        setValues((current) => ({ ...current, [provider]: event.target.value }))
                      }
                      className="mt-2 w-full rounded-xl border-2 border-ink bg-surface px-3 py-2"
                    />
                  </label>
                  <button
                    disabled={busy === provider}
                    className="brut-btn mt-3 rounded-xl bg-orange px-4 py-2 font-bold"
                  >
                    {busy === provider ? "Validating…" : "Connect securely"}
                  </button>
                </form>
              )}
            </section>
          );
        })}
      </div>

      <section className="mt-6 rounded-3xl border-2 border-ink bg-card p-6 shadow-card">
        <div className="flex gap-3">
          <ShieldCheck className="h-5 w-5 text-brand" />
          <div>
            <h2 className="text-xl font-extrabold">Choose resource routing</h2>
            <p className="text-sm text-muted">
              Connect your own provider keys. Speech supports Groq; embeddings use Gemini with the configured index model.
            </p>
          </div>
        </div>
        <div className="mt-5 grid gap-3">
          {preferences.map((item) => (
            <div
              key={item.purpose}
              className="flex flex-wrap items-center justify-between gap-3 rounded-xl border-2 border-ink bg-surface p-4"
            >
              <div>
                <p className="font-bold capitalize">{item.purpose}</p>
                <p className="text-sm text-muted">
                  {item.provider} · {item.mode === "byok" ? "Your key" : "Setup required"}
                </p>
                {item.purpose === "llm" && (
                  <div className="mt-2 flex flex-wrap gap-3 text-sm">
                    <label className="flex items-center gap-2">
                      Provider
                      <select
                        value={item.provider}
                        disabled={!!busy}
                        onChange={(event) => chooseProvider(item, event.target.value as Provider)}
                        className="rounded-lg border-2 border-ink bg-card px-2 py-1"
                      >
                        {PROVIDERS.map((provider) => (
                          <option
                            key={provider}
                            value={provider}
                            disabled={item.mode === "byok" && !keys.some((key) => key.provider === provider)}
                          >
                            {PROVIDER_LABELS[provider]}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label className="flex items-center gap-2">
                      Model
                      <select
                        value={item.model}
                        disabled={!!busy || !models[item.provider].length}
                        onChange={(event) => chooseModel(item, event.target.value)}
                        className="max-w-72 rounded-lg border-2 border-ink bg-card px-2 py-1"
                      >
                        {!models[item.provider].some((model) => model.id === item.model) && (
                          <option value={item.model}>{item.model} (saved)</option>
                        )}
                        {models[item.provider].map((model) => (
                          <option key={model.id} value={model.id}>{model.name}</option>
                        ))}
                      </select>
                    </label>
                  </div>
                )}
                {item.purpose === "embeddings" && (
                  <p className="mt-1 text-xs text-muted">Gemini uses the configured index model. Changing models requires re-indexing.</p>
                )}
              </div>
              <button
                disabled={
                  !!busy ||
                  item.mode === "byok" ||
                  (item.purpose === "llm" &&
                    item.mode === "managed" &&
                    !models[item.provider].some((model) => model.id === item.model))
                }
                onClick={() => toggle(item)}
                className="brut-btn rounded-lg bg-card px-4 py-2 font-bold disabled:cursor-not-allowed disabled:opacity-50"
              >
                {item.mode === "byok" ? "Using your key" : "Use my key"}
              </button>
              {item.purpose === "llm" &&
                item.mode === "managed" &&
                keys.some((key) => key.provider === item.provider) &&
                !models[item.provider].some((model) => model.id === item.model) && (
                  <p className="basis-full text-xs text-muted">Choose an available model before enabling BYOK.</p>
                )}
            </div>
          ))}
        </div>
      </section>
      {message && <p role="status" className="mt-5 font-semibold">{message}</p>}
    </div>
  );
}
