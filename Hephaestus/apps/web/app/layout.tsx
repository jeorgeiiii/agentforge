import { Inter, JetBrains_Mono } from "next/font/google";
import "@xyflow/react/dist/style.css";
import "./globals.css";
import "./material.css";
import { ModulesProvider } from "@/lib/modules";
import { SessionProvider } from "@/lib/session";
import PageGate from "./module-gate";
import AppShell from "@/components/app-shell";
import Ripple from "@/components/ripple";
import { THEME_SCRIPT } from "@/lib/theme-script";

// Aavya typography: Inter for headings, UI and body; JetBrains Mono for code and data labels.
const inter = Inter({ subsets: ["latin"], weight: ["400", "500", "600", "700", "800"], variable: "--font-inter", display: "swap" });
const jetbrainsMono = JetBrains_Mono({ subsets: ["latin"], weight: ["400", "500"], variable: "--font-jetbrains-mono", display: "swap" });

export const metadata = {
  title: "Hephaestus · Aavya",
  description: "Aavya's governed agent platform",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" className={`${inter.variable} ${jetbrainsMono.variable}`} suppressHydrationWarning>
      <head>
        {/* sets the saved light/dark theme before the first paint */}
        <script dangerouslySetInnerHTML={{ __html: THEME_SCRIPT }} />
      </head>
      <body>
        <Ripple />
        <SessionProvider>
          <ModulesProvider>
            <AppShell>
              <PageGate>{children}</PageGate>
            </AppShell>
          </ModulesProvider>
        </SessionProvider>
      </body>
    </html>
  );
}
