"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { ResultView } from "@/components/ResultView";
import { ApiError, getAnalysis } from "@/lib/api";
import { readDeleteToken } from "@/lib/storage";
import type { Analysis } from "@/lib/types";

type State =
  | { kind: "loading" }
  | { kind: "ready"; analysis: Analysis; deleteToken: string | null }
  | { kind: "not_found" }
  | { kind: "error"; message: string };

export default function AnalysisPage() {
  const { id } = useParams<{ id: string }>();
  const [state, setState] = useState<State>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();
    getAnalysis(id, controller.signal)
      .then((analysis) => {
        document.title = `${analysis.target_role} · CareerGENAI`;
        setState({ kind: "ready", analysis, deleteToken: readDeleteToken(id) });
      })
      .catch((e: unknown) => {
        if (e instanceof DOMException && e.name === "AbortError") return;
        if (e instanceof ApiError && e.status === 404) setState({ kind: "not_found" });
        else setState({ kind: "error", message: e instanceof Error ? e.message : "Couldn't load this analysis." });
      });
    return () => controller.abort();
  }, [id]);

  if (state.kind === "ready") return <ResultView analysis={state.analysis} deleteToken={state.deleteToken} />;

  return (
    <div className="mx-auto max-w-xl px-5 py-16">
      {state.kind === "loading" && (
        <p role="status" className="text-ink-soft">
          Loading analysis…
        </p>
      )}
      {state.kind === "not_found" && (
        <div className="sheet px-6 py-6">
          <h1 className="text-2xl font-bold">Analysis not found</h1>
          <p className="mt-2 text-ink-soft">
            This link doesn&apos;t match an analysis. It may have expired after 30 days or been deleted by its owner.
          </p>
          <Link href="/analyze" className="btn-primary mt-5">
            Analyze a résumé
          </Link>
        </div>
      )}
      {state.kind === "error" && (
        <div className="sheet px-6 py-6">
          <h1 className="text-2xl font-bold">Couldn&apos;t load this analysis</h1>
          <p className="mt-2 text-ink-soft">{state.message}</p>
          <button type="button" onClick={() => window.location.reload()} className="btn-quiet mt-5">
            Try again
          </button>
        </div>
      )}
    </div>
  );
}
