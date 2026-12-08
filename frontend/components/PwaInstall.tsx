"use client";

import { useEffect, useState } from "react";

type InstallEvent = Event & { prompt: () => Promise<void>; userChoice: Promise<{ outcome: string }> };

export function PwaInstall() {
  const [installEvent, setInstallEvent] = useState<InstallEvent | null>(null);
  useEffect(() => {
    if ("serviceWorker" in navigator && window.isSecureContext) {
      navigator.serviceWorker.register("/sw.js").catch(() => {});
    }
    const onInstall = (event: Event) => {
      event.preventDefault();
      setInstallEvent(event as InstallEvent);
    };
    const onInstalled = () => setInstallEvent(null);
    window.addEventListener("beforeinstallprompt", onInstall);
    window.addEventListener("appinstalled", onInstalled);
    return () => {
      window.removeEventListener("beforeinstallprompt", onInstall);
      window.removeEventListener("appinstalled", onInstalled);
    };
  }, []);

  if (!installEvent) return null;
  return (
    <div role="region" aria-label="Install MindMesh" className="fixed bottom-4 right-4 z-[100] mx-4 flex max-w-sm items-center gap-3 rounded-2xl border-2 border-ink bg-card p-4 text-ink shadow-card">
      <span className="text-sm font-bold">Install MindMesh for quick access</span>
      <button className="brut-btn rounded-lg bg-orange px-3 py-2 text-sm font-bold" onClick={async () => {
        await installEvent.prompt();
        await installEvent.userChoice;
        setInstallEvent(null);
      }}>Install</button>
      <button aria-label="Dismiss install prompt" className="px-1 text-xl" onClick={() => setInstallEvent(null)}>×</button>
    </div>
  );
}
