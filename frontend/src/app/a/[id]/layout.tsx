import type { Metadata } from "next";

// Analyses are private capability links: keep them out of search engines.
export const metadata: Metadata = { title: "Your analysis", robots: { index: false, follow: false } };

export default function AnalysisLayout({ children }: { children: React.ReactNode }) {
  return children;
}
