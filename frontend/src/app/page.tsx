import Link from "next/link";

const steps = [
  {
    title: "Upload your résumé",
    body: "PDF, DOCX or TXT. The file is read in memory and never stored.",
  },
  {
    title: "Pick a role or paste a job posting",
    body: "Thirteen role profiles are built in. A real posting gives the most precise match.",
  },
  {
    title: "Get evidence, gaps and a plan",
    body: "Every skill comes with the line from your résumé that proves it, plus bullet rewrites, a roadmap and project ideas.",
  },
];

function MarkedUpResume() {
  return (
    <figure className="relative" aria-label="Example: a résumé excerpt marked up by CareerGENAI">
      <div className="sheet relative px-6 py-6 shadow-[0_1px_0_var(--color-rule),0_18px_40px_-24px_rgba(27,35,51,0.35)] sm:px-8">
        <p className="text-sm font-semibold text-ink">Projects</p>
        <p className="doc-text mt-2">
          Built an <span className="highlight">LLM-powered résumé analyzer</span> served by a{" "}
          <span className="highlight">FastAPI backend</span> and a Next.js frontend.
        </p>
        <p className="doc-text mt-3">
          Trained a churn model with <span className="highlight">scikit-learn</span> and pandas; tuned
          it with cross-validation.
        </p>
        <p className="mt-5 text-sm font-semibold text-ink">Experience</p>
        <p className="doc-text mt-2 text-muted line-through decoration-redpen/60">
          Worked on data stuff for the analytics team.
        </p>
        <p className="doc-text mt-1 border-l-2 border-pen pl-3 text-ink">
          Built [N] weekly reports for the analytics team, cutting turnaround by [X%].
        </p>
      </div>

      {/* Margin notes, like a reviewer's pen */}
      <ul className="mt-4 grid gap-2 text-sm sm:absolute sm:-right-4 sm:top-6 sm:mt-0 sm:w-52 sm:translate-x-full lg:-right-6">
        <li className="flex items-start gap-2">
          <span aria-hidden className="mt-1.5 size-2 shrink-0 rounded-full bg-marker-edge" />
          <span>
            <strong className="font-semibold">LLM, FastAPI, Scikit-learn</strong>
            <span className="block text-muted">proven, with the quote</span>
          </span>
        </li>
        <li className="flex items-start gap-2">
          <span aria-hidden className="mt-1.5 size-2 shrink-0 rounded-full bg-redpen" />
          <span>
            <strong className="font-semibold">Prompt Engineering</strong>
            <span className="block text-muted">core gap for AI Engineer</span>
          </span>
        </li>
        <li className="flex items-start gap-2">
          <span aria-hidden className="mt-1.5 size-2 shrink-0 rounded-full bg-pen" />
          <span>
            <strong className="font-semibold">Vague bullet</strong>
            <span className="block text-muted">rewritten, no invented numbers</span>
          </span>
        </li>
      </ul>
    </figure>
  );
}

export default function HomePage() {
  return (
    <>
      <section className="bg-paper">
        <div className="mx-auto grid max-w-6xl items-center gap-12 px-5 pb-16 pt-12 sm:pt-16 lg:grid-cols-[1.05fr_1fr] lg:gap-8 lg:pb-24">
          <div className="max-w-xl">
            <h1 className="text-4xl font-bold sm:text-5xl">
              See what your résumé proves, and what it doesn&apos;t.
            </h1>
            <p className="mt-5 text-lg text-ink-soft">
              CareerGENAI reads your résumé the way a reviewer would. It marks the evidence for each
              skill, compares it with the role or job posting you&apos;re aiming for, and shows you
              what to learn and what to rewrite next.
            </p>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Link href="/analyze" className="btn-primary px-5 py-3">
                Analyze my résumé
              </Link>
              <span className="text-sm text-muted">Free, no account, results in under a minute.</span>
            </div>
          </div>
          <div className="lg:pr-56">
            <MarkedUpResume />
          </div>
        </div>
      </section>

      <section id="how-it-works" className="border-t border-rule">
        <div className="mx-auto max-w-6xl px-5 py-16">
          <h2 className="text-2xl font-bold sm:text-3xl">How it works</h2>
          <ol className="mt-8 grid gap-8 md:grid-cols-3">
            {steps.map((step, i) => (
              <li key={step.title} className="border-t-2 border-ink pt-4">
                <p className="text-sm font-semibold text-pen">Step {i + 1}</p>
                <h3 className="mt-1 text-lg font-semibold">{step.title}</h3>
                <p className="mt-2 text-ink-soft">{step.body}</p>
              </li>
            ))}
          </ol>
        </div>
      </section>

      <section className="border-t border-rule bg-paper">
        <div className="mx-auto grid max-w-6xl gap-10 px-5 py-16 md:grid-cols-2">
          <div>
            <h2 className="text-2xl font-bold">Built to be trusted</h2>
            <p className="mt-3 max-w-prose text-ink-soft">
              AI models can invent skills. CareerGENAI only reports a skill when the quote behind it
              is found word for word in your résumé, and the readiness score is calculated from
              those matches, not from the model&apos;s opinion.
            </p>
          </div>
          <ul className="grid gap-4 text-ink-soft">
            <li>
              <strong className="text-ink">Your file is never stored.</strong> Only the analysis is
              kept, behind a private link, and it deletes itself after 30 days.
            </li>
            <li>
              <strong className="text-ink">Delete it any time</strong> from the browser you used to
              create it.
            </li>
            <li>
              <strong className="text-ink">Open source.</strong> FastAPI, Next.js, Postgres and
              Gemini, with tests and an evaluation set.
            </li>
          </ul>
        </div>
      </section>
    </>
  );
}
