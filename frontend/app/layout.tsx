import type { Metadata, Viewport } from "next";
import "./globals.css";
import { Providers } from "./providers";
import { Shell } from "@/components/Shell";
import { ThemeEffect } from "@/components/ThemeEffect";
import { CloudAuthGate } from "@/components/CloudAuthGate";
import { PwaInstall } from "@/components/PwaInstall";
import { FeatureSetupGuard } from "@/components/FeatureSetupGuard";

export const metadata: Metadata = {
  manifest: "/manifest.webmanifest",
  applicationName: "MindMesh",
  appleWebApp: { capable: true, title: "MindMesh", statusBarStyle: "default" },
  icons: { icon: "/icon-192.png", apple: "/icon-192.png" },
  title: "MindMesh | Your buddy who remembers everything you save",
  description:
    "Your buddy that remembers everything you save — videos, PDFs, notes, links and more, all in one place you can talk to.",
};

export const viewport: Viewport = { themeColor: "#fff8ed" };

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>
        <PwaInstall />
        <ThemeEffect />
        <Providers>
          <CloudAuthGate><FeatureSetupGuard><Shell>{children}</Shell></FeatureSetupGuard></CloudAuthGate>
        </Providers>
      </body>
    </html>
  );
}
