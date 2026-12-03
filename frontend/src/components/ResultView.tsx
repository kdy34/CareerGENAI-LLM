"use client";

import Link from "next/link";
import { useState } from "react";
import { deleteAnalysis, reportUrl } from "@/lib/api";
import { forgetDeleteToken } from "@/lib/storage";
import type { Analysis, MatchedSkill } from "@/lib/types";

const SOURCE_TEXT: Record<Analysis["requirements_source"], string> = {
  role_profile: "Compared with the CareerGENAI role profile",
  job_posting: "Compared with the job posting you pasted",
  ai_inferred: "Compared with AI-inferred requirements for this role",
  none: "No requirements could be determined",
};

function formatDate(iso: string): string {
  return new Date(iso).toLocaleDateString("en-US", { month: "long", day: "numeric", year: "numeric" });
}

function scoreWords(score: number): string {
  if (score >= 80) return "Strong match";
  if (score >= 60) return "Good foundation";
  if (score >= 40) return "Partial match";
  return "Early stage";
}

function Coverage({ analysis }: { analysis: Analysis }) {
  const { result, score } = analysis;
  const core = result.requirements.filter((r) => r.importance === "core").length;
  const nice = result.requirements.length - core;
  const coreHave = core - result.missing_core.length;
  const niceHave = nice - result.missing_nice.length;
  return (
    <div>
      <p className="text-sm font-semibold text-ink-soft">Readiness</p>
      <p className="mt-1 flex items-baseline gap-2">
        <span className="text-6xl font-bold tracking-tight text-ink">{score}</span>
        <span className="text-lg text-muted">/ 100</span>
      </p>
      <p className="mt-1 font-semibold text-pen">{scoreWords(score)}</p>
      <div className="mt-4 grid gap-3 text-sm">
        <Meter label="Core skills" have={coreHave} total={core} tone="pen" />
        <Meter label="Nice-to-have" have={niceHave} total={nice} tone="amber" />
      </div>
      <p className="mt-3 text-xs text-muted">Core skills count twice. Only skills with a verified quote count.</p>
    </div>
  );
}

function Meter({ label, have, total, tone }: { label: string; have: number; total: number; tone: "pen" | "amber" }) {
  const pct = total ? Math.round((have / total) * 100) : 0;
  return (
    <div>
      <div className="flex justify-between">
        <span className="text-ink-soft">{label}</span>
        <span className="font-semibold text-ink">
          {have} of {total}
        </span>
      </div>
      <div className="mt-1 h-2 rounded-full bg-desk" role="img" aria-label={`${label}: ${have} of ${total}`}>
        <div className={`h-2 rounded-full ${tone === "pen" ? "bg-pen" : "bg-marker-edge"}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

function Actions({ analysis, deleteToken }: { analysis: Analysis; deleteToken: string | null }) {
  const [copied, setCopied] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 2500);
    } catch {
      setError("Couldn't copy automatically. Copy the address from your browser bar.");
    }
  }

  async function remove() {
    if (!deleteToken) return;
    setDeleting(true);
    setError(null);
    try {
      await deleteAnalysis(analysis.id, deleteToken);
      forgetDeleteToken(analysis.id);
      setDeleted(true);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't delete this analysis.");
      setDeleting(false);
    }
  }

  if (deleted) {
    return (
      <div role="status" className="rounded-md bg-pen-wash px-4 py-3 text-sm">
        <p className="font-semibold">Analysis deleted.</p>
        <Link href="/analyze" className="mt-1 inline-block font-semibold text-pen underline underline-offset-2">
          Analyze another résumé
        </Link>
      </div>
    );
  }

  return (
    <div className="grid gap-2">
      <a href={reportUrl(analysis.id)} className="btn-primary">
        Download PDF report
      </a>
      <button type="button" onClick={copyLink} className="btn-quiet">
        {copied ? "Link copied" : "Copy private link"}
      </button>
      {deleteToken &&
        (confirming ? (
          <div className="rounded-md border border-redpen/40 bg-redpen-wash p-3 text-sm">
            <p className="font-semibold text-redpen">Delete this analysis permanently?</p>
            <div className="mt-2 flex gap-2">
              <button type="button" onClick={remove} disabled={deleting} className="btn-danger px-3 py-1.5 text-sm">
                {deleting ? "Deleting…" : "Delete"}
              </button>
              <button type="button" onClick={() => setConfirming(false)} className="btn-quiet px-3 py-1.5 text-sm">
                Keep it
              </button>
            </div>
          </div>
        ) : (
          <button type="button" onClick={() => setConfirming(true)} className="btn-danger">
            Delete analysis
          </button>
        ))}
      {error && (
        <p role="alert" className="text-sm text-redpen">
          {error}
        </p>
      )}
      <p className="mt-1 text-xs text-muted">
        Anyone with the link can view this page. It expires on {formatDate(analysis.expires_at)}.
      </p>
    </div>
  );
}

function Section({ id, title, intro, children }: { id: string; title: string; intro?: string; children: React.ReactNode }) {
  return (
    <section id={id} aria-labelledby={`${id}-title`} className="sheet px-5 py-6 sm:px-7">
      <h2 id={`${id}-title`} className="text-xl font-bold">
        {title}
      </h2>
      {intro && <p className="mt-1 text-sm text-muted">{intro}</p>}
      <div className="mt-5">{children}</div>
    </section>
  );
}

function EvidenceItem({ m }: { m: MatchedSkill }) {
  return (
    <li className="grid gap-1 border-t border-rule py-3 first:border-t-0 first:pt-0 sm:grid-cols-[11rem_1fr] sm:gap-4">
      <div className="flex flex-wrap items-center gap-2">
        <span className="font-semibold">{m.skill}</span>
        {m.importance === "core" && <span className="tag-core">Core</span>}
        {m.importance === "nice" && <span className="tag-nice">Nice-to-have</span>}
      </div>
      <blockquote className="doc-text">
        {m.inferred_from && <span className="mr-1 font-sans text-sm text-muted">via {m.inferred_from}:</span>}
        <span className="highlight">{m.evidence}</span>
      </blockquote>
    </li>
  );
}

export function ResultView({ analysis, deleteToken }: { analysis: Analysis; deleteToken: string | null }) {
  const r = analysis.result;
  const relevant = r.matched.filter((m) => m.importance !== "extra");
  const extra = r.matched.filter((m) => m.importance === "extra");
  const [showExtra, setShowExtra] = useState(false);

  return (
    <div className="mx-auto max-w-6xl px-5 py-10">
      <div className="max-w-3xl">
        <p className="text-sm text-muted">
          Analysis from {formatDate(analysis.created_at)}
        </p>
        <h1 className="mt-1 text-3xl font-bold sm:text-4xl">{analysis.target_role}</h1>
        <p className="mt-2 text-ink-soft">{SOURCE_TEXT[analysis.requirements_source]}.</p>
      </div>

      {r.warnings.length > 0 && (
        <div className="mt-6 max-w-3xl rounded-md border border-marker-edge bg-amber-wash px-4 py-3 text-sm text-amber">
          <ul className="grid gap-1">
            {r.warnings.map((w) => (
              <li key={w}>{w}</li>
            ))}
          </ul>
        </div>
      )}

      <div className="mt-8 grid items-start gap-6 lg:grid-cols-[18rem_1fr]">
        <aside className="grid gap-6 lg:sticky lg:top-6">
          <div className="sheet px-5 py-6">
            <Coverage analysis={analysis} />
          </div>
          <div className="sheet px-5 py-5">
            <Actions analysis={analysis} deleteToken={deleteToken} />
          </div>
          <nav aria-label="Sections" className="hidden px-1 text-sm lg:block">
            <ul className="grid gap-1.5 text-ink-soft">
              <li><a className="hover:text-pen" href="#evidence">Evidence</a></li>
              <li><a className="hover:text-pen" href="#gaps">Gaps</a></li>
              {r.bullets.length > 0 && <li><a className="hover:text-pen" href="#bullets">Bullet rewrites</a></li>}
              <li><a className="hover:text-pen" href="#roadmap">Learning roadmap</a></li>
              <li><a className="hover:text-pen" href="#projects">Project ideas</a></li>
            </ul>
          </nav>
        </aside>

        <div className="grid gap-6">
          <section aria-label="Summary" className="sheet border-l-4 border-l-pen px-5 py-5 sm:px-7">
            <p className="text-[1.05rem] leading-relaxed text-ink">{r.summary}</p>
          </section>

          <Section
            id="evidence"
            title="What your résumé proves"
            intro="Each skill is shown with the exact line from your résumé. Skills without a quote are not counted."
          >
            {relevant.length ? (
              <ul>{relevant.map((m) => <EvidenceItem key={m.skill} m={m} />)}</ul>
            ) : (
              <p className="text-ink-soft">None of the required skills were found in your résumé yet. The roadmap below starts from the basics.</p>
            )}
            {extra.length > 0 && (
              <div className="mt-5 border-t border-rule pt-4">
                <button type="button" aria-expanded={showExtra} onClick={() => setShowExtra((v) => !v)} className="text-sm font-semibold text-pen underline underline-offset-2">
                  {showExtra ? "Hide" : "Show"} {extra.length} other skills found
                </button>
                {showExtra && <ul className="mt-3">{extra.map((m) => <EvidenceItem key={m.skill} m={m} />)}</ul>}
              </div>
            )}
          </Section>

          <Section id="gaps" title="What's missing">
            <div className="grid gap-6 sm:grid-cols-2">
              <div>
                <h3 className="font-semibold text-redpen">Core gaps</h3>
                <p className="text-sm text-muted">Required for this target. Start here.</p>
                {r.missing_core.length ? (
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {r.missing_core.map((s) => (
                      <li key={s} className="rounded border border-redpen/30 bg-redpen-wash px-2 py-1 text-sm font-medium text-redpen">{s}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-3 text-sm font-medium text-ok">You cover every core skill.</p>
                )}
              </div>
              <div>
                <h3 className="font-semibold text-amber">Nice-to-have gaps</h3>
                <p className="text-sm text-muted">Differentiators that strengthen your profile.</p>
                {r.missing_nice.length ? (
                  <ul className="mt-3 flex flex-wrap gap-2">
                    {r.missing_nice.map((s) => (
                      <li key={s} className="rounded border border-marker-edge bg-amber-wash px-2 py-1 text-sm font-medium text-amber">{s}</li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-3 text-sm font-medium text-ok">Nothing missing here.</p>
                )}
              </div>
            </div>
          </Section>

          {r.bullets.length > 0 && (
            <Section id="bullets" title="Rewrite these bullets" intro="Placeholders like [X%] mark where you should add a real number. Nothing is invented for you.">
              <ul className="grid gap-5">
                {r.bullets.map((b) => (
                  <li key={b.original} className="grid gap-2">
                    <p className="doc-text text-muted line-through decoration-redpen/50">{b.original}</p>
                    <p className="doc-text border-l-2 border-pen pl-3 text-ink">{b.improved}</p>
                    <p className="text-sm text-muted">{b.reason}</p>
                  </li>
                ))}
              </ul>
            </Section>
          )}

          <Section id="roadmap" title="Learning roadmap" intro="Paced for about 8 hours a week alongside school or work.">
            <ol className="grid gap-6">
              {r.roadmap.map((p) => (
                <li key={p.phase} className="grid gap-2 sm:grid-cols-[6rem_1fr] sm:gap-5">
                  <div className="text-sm">
                    <p className="font-semibold text-pen">Phase {p.phase}</p>
                    <p className="text-muted">~{p.weeks} weeks</p>
                  </div>
                  <div>
                    <h3 className="font-semibold">{p.title}</h3>
                    <p className="mt-1 text-ink-soft">{p.goal}</p>
                    <ul className="mt-2 grid list-disc gap-1 pl-5 text-ink-soft marker:text-muted">
                      {p.actions.map((a) => <li key={a}>{a}</li>)}
                    </ul>
                  </div>
                </li>
              ))}
            </ol>
          </Section>

          <Section id="projects" title="Portfolio project ideas" intro="Each project is chosen to prove several missing skills at once.">
            <ul className="grid gap-4 md:grid-cols-2">
              {r.projects.map((p) => (
                <li key={p.title} className="rounded-md border border-rule p-4">
                  <h3 className="font-semibold">{p.title}</h3>
                  <p className="mt-1 text-sm text-muted">
                    {p.difficulty[0]?.toUpperCase() + p.difficulty.slice(1)}, about {p.weeks} weeks
                  </p>
                  <p className="mt-2 text-ink-soft">{p.description}</p>
                  {p.skills.length > 0 && (
                    <ul className="mt-3 flex flex-wrap gap-1.5">
                      {p.skills.map((s) => <li key={s} className="tag bg-desk text-ink-soft">{s}</li>)}
                    </ul>
                  )}
                </li>
              ))}
            </ul>
          </Section>

          <p className="text-xs text-muted">
            Generated with {analysis.model} ({analysis.prompt_version}). CareerGENAI gives guidance, not hiring decisions. Check every suggestion before you use it.
          </p>
        </div>
      </div>
    </div>
  );
}
