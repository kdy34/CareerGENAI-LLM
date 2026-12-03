import type { Metadata, Viewport } from "next";
import Link from "next/link";
import "@fontsource-variable/public-sans";
import "@fontsource-variable/source-serif-4";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "CareerGENAI – résumé skill-gap analysis", template: "%s · CareerGENAI" },
  description:
    "Upload your résumé, pick a role or paste a job posting, and see which skills your résumé proves, what's missing and how to close the gap.",
};

export const viewport: Viewport = { themeColor: "#ffffff" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="flex min-h-dvh flex-col">
        <a
          href="#main"
          className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded focus:bg-paper focus:px-3 focus:py-2"
        >
          Skip to content
        </a>
        <header className="border-b border-rule bg-paper">
          <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3.5">
            <Link href="/" className="text-lg font-bold tracking-tight text-ink">
              Career<span className="text-pen">GENAI</span>
            </Link>
            <nav aria-label="Main" className="flex items-center gap-1 sm:gap-3">
              <Link href="/#how-it-works" className="hidden px-2 py-1 text-sm text-ink-soft hover:text-ink sm:inline">
                How it works
              </Link>
              <Link href="/privacy" className="px-2 py-1 text-sm text-ink-soft hover:text-ink">
                Privacy
              </Link>
              <Link href="/analyze" className="btn-primary whitespace-nowrap px-3 py-2 text-sm">
                Analyze<span className="hidden sm:inline">&nbsp;my résumé</span>
              </Link>
            </nav>
          </div>
        </header>

        <main id="main" className="flex-1">
          {children}
        </main>

        <footer className="border-t border-rule bg-paper">
          <div className="mx-auto flex max-w-6xl flex-col gap-2 px-5 py-6 text-sm text-muted sm:flex-row sm:items-center sm:justify-between">
            <p>
              Built by{" "}
              <a className="text-ink-soft underline underline-offset-2 hover:text-ink" href="https://kutayyazicioglu.com">
                Kutay Deniz Yazicioglu
              </a>
              . Guidance only, not hiring advice.
            </p>
            <p className="flex gap-4">
              <a className="hover:text-ink" href="https://github.com/kdy34/CareerGENAI-LLM">
                Source code
              </a>
              <Link className="hover:text-ink" href="/privacy">
                Privacy
              </Link>
            </p>
          </div>
        </footer>
      </body>
    </html>
  );
}
