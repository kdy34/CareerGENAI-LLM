import type { Metadata } from "next";

export const metadata: Metadata = { title: "Privacy" };

export default function PrivacyPage() {
  return (
    <article className="mx-auto max-w-2xl px-5 py-12">
      <h1 className="text-3xl font-bold">Privacy</h1>
      <p className="mt-2 text-sm text-muted">Last updated December 3, 2026</p>

      <div className="mt-8 grid gap-6 text-ink-soft">
        <section>
          <h2 className="text-xl font-bold">What happens to your résumé</h2>
          <p className="mt-2">
            Your file is read in memory to extract its text and is never saved. The text is sent to Google&apos;s Gemini API to
            find skills and write suggestions, then discarded. Google processes it under its Gemini API terms.
          </p>
        </section>
        <section>
          <h2 className="text-xl font-bold">What we keep</h2>
          <p className="mt-2">
            Only the analysis: the target role, the skills found with short quotes from your résumé, the gaps, the
            suggestions and the plan. It&apos;s stored at a private, unguessable link. Anyone you share the link with can see
            it, so share it only with people you trust.
          </p>
        </section>
        <section>
          <h2 className="text-xl font-bold">How long, and how to delete it</h2>
          <p className="mt-2">
            Every analysis is deleted automatically 30 days after it&apos;s created. You can delete it earlier with the
            “Delete analysis” button, which appears in the browser you used to create it.
          </p>
        </section>
        <section>
          <h2 className="text-xl font-bold">Other data</h2>
          <p className="mt-2">
            To prevent abuse we count requests per visitor using a one-way hash of the IP address. Raw IP addresses are not
            stored. There are no accounts, no advertising and no tracking cookies.
          </p>
        </section>
        <section>
          <h2 className="text-xl font-bold">Contact</h2>
          <p className="mt-2">
            CareerGENAI is a portfolio project by Kutay Deniz Yazicioglu. Questions:{" "}
            <a className="text-pen underline underline-offset-2" href="https://kutayyazicioglu.com">
              kutayyazicioglu.com
            </a>
            .
          </p>
        </section>
      </div>
    </article>
  );
}
