"use client";

import { useEffect, useState } from "react";

// Approximate stages of the server pipeline, advanced on a timer while the request runs.
const STAGES = [
  { label: "Reading your résumé", after: 0 },
  { label: "Finding evidence for each skill", after: 3 },
  { label: "Comparing with the requirements", after: 14 },
  { label: "Writing your roadmap and project ideas", after: 22 },
];

export function AnalysisProgress() {
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const timer = window.setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => window.clearInterval(timer);
  }, []);

  const current = STAGES.reduce((acc, stage, i) => (seconds >= stage.after ? i : acc), 0);

  return (
    <div className="sheet px-5 py-5" role="status" aria-live="polite">
      <p className="font-semibold">Analyzing… this usually takes 15–40 seconds.</p>
      <ol className="mt-4 grid gap-2.5">
        {STAGES.map((stage, i) => {
          const state = i < current ? "done" : i === current ? "active" : "todo";
          return (
            <li key={stage.label} className="flex items-center gap-3 text-[0.95rem]">
              <span
                aria-hidden
                className={[
                  "flex size-5 shrink-0 items-center justify-center rounded-full border text-[0.7rem] font-bold",
                  state === "done" && "border-ok bg-ok text-white",
                  state === "active" && "animate-pulse border-pen bg-pen-wash text-pen",
                  state === "todo" && "border-rule text-muted",
                ]
                  .filter(Boolean)
                  .join(" ")}
              >
                {state === "done" ? "✓" : i + 1}
              </span>
              <span className={state === "todo" ? "text-muted" : "text-ink"}>
                {stage.label}
                <span className="sr-only">{state === "done" ? " (done)" : state === "active" ? " (in progress)" : ""}</span>
              </span>
            </li>
          );
        })}
      </ol>
    </div>
  );
}
