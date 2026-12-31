import type { Metadata } from "next";
import Link from "next/link";
import { DM_Serif_Display, Geist } from "next/font/google";
import { ThemeToggle } from "@/components/theme-toggle";
import { themeScript } from "@/lib/theme";
import "./globals.css";

const sans = Geist({ variable: "--font-geist", subsets: ["latin"] });
const display = DM_Serif_Display({ variable: "--font-display-face", subsets: ["latin"], weight: "400" });

export const metadata: Metadata = {
  title: "Benbow Vinyl",
  description: "A browsable catalog of a family collection of vintage vinyl records.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    // suppressHydrationWarning: the inline theme script sets data-theme on <html> before React hydrates.
    <html lang="en" className={`${sans.variable} ${display.variable} h-full antialiased`} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body className="min-h-full flex flex-col font-sans">
        <header className="border-b border-border">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-4 py-5">
            <Link href="/" className="flex items-center gap-2 font-display text-2xl text-accent">
              <RecordIcon />
              Benbow Vinyl
            </Link>
            <ThemeToggle />
          </div>
        </header>
        <main className="mx-auto w-full max-w-6xl flex-1 px-4 py-8">{children}</main>
      </body>
    </html>
  );
}

function RecordIcon() {
  return (
    <svg viewBox="0 0 24 24" width="24" height="24" aria-hidden="true">
      <circle cx="12" cy="12" r="11" fill="currentColor" />
      <circle cx="12" cy="12" r="7.5" fill="none" stroke="var(--background)" strokeOpacity="0.25" />
      <circle cx="12" cy="12" r="4" fill="var(--background)" />
      <circle cx="12" cy="12" r="1" fill="currentColor" />
    </svg>
  );
}
