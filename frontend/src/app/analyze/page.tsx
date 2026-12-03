"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { AnalysisProgress } from "@/components/AnalysisProgress";
import { Dropzone } from "@/components/Dropzone";
import { ApiError, createAnalysis, listRoles } from "@/lib/api";
import { saveDeleteToken } from "@/lib/storage";
import type { Role } from "@/lib/types";

const OTHER = "__other__";
const POSTING_LIMIT = 15000;

export default function AnalyzePage() {
  const router = useRouter();
  const [roles, setRoles] = useState<Role[]>([]);
  const [rolesFailed, setRolesFailed] = useState(false);
  const [file, setFile] = useState<File | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [roleChoice, setRoleChoice] = useState("");
  const [customRole, setCustomRole] = useState("");
  const [posting, setPosting] = useState("");
  const [showPosting, setShowPosting] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);

  useEffect(() => {
    document.title = "Analyze your résumé · CareerGENAI";
    const controller = new AbortController();
    listRoles(controller.signal)
      .then(setRoles)
      .catch((e: unknown) => {
        if (!(e instanceof DOMException && e.name === "AbortError")) setRolesFailed(true);
      });
    return () => controller.abort();
  }, []);

  const useCustom = roleChoice === OTHER || rolesFailed;
  const targetRole = useCustom ? customRole.trim() : (roles.find((r) => r.id === roleChoice)?.name ?? "");
  const selectedRole = roles.find((r) => r.id === roleChoice);

  async function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setFormError(null);
    if (!file) return setFileError("Choose your résumé file first.");
    if (fileError) return;
    if (targetRole.length < 2) return setFormError("Choose a target role, or type one under “Other role”.");
    if (posting.length > POSTING_LIMIT) return setFormError("The job posting is too long. Paste only the description and requirements.");

    setSubmitting(true);
    try {
      const created = await createAnalysis({ file, targetRole, jobPosting: showPosting ? posting : undefined });
      saveDeleteToken(created.id, created.delete_token);
      router.push(`/a/${created.id}`);
    } catch (err) {
      setSubmitting(false);
      if (err instanceof ApiError && ["invalid_file", "unsupported_type", "no_text", "file_too_large", "empty_file", "unreadable_file", "encrypted_pdf"].includes(err.code)) {
        setFileError(err.message);
      } else {
        setFormError(err instanceof Error ? err.message : "Something went wrong. Please try again.");
      }
    }
  }

  return (
    <div className="mx-auto max-w-2xl px-5 py-10 sm:py-14">
      <h1 className="text-3xl font-bold">Analyze your résumé</h1>
      <p className="mt-3 text-ink-soft">
        You&apos;ll get the skills your résumé proves, the gaps for your target, bullet rewrites and a learning plan.
      </p>

      {submitting ? (
        <div className="mt-8">
          <AnalysisProgress />
        </div>
      ) : (
        <form onSubmit={onSubmit} noValidate className="sheet mt-8 grid gap-7 px-5 py-6 sm:px-7">
          <Dropzone
            file={file}
            error={fileError}
            onFile={(f, err) => {
              setFile(f);
              setFileError(err);
            }}
          />

          <div>
            <label htmlFor="role" className="field-label">
              Target role
            </label>
            {!rolesFailed && (
              <select
                id="role"
                className="input"
                value={roleChoice}
                onChange={(e) => setRoleChoice(e.target.value)}
              >
                <option value="">Choose a role…</option>
                {roles.map((r) => (
                  <option key={r.id} value={r.id}>
                    {r.name}
                  </option>
                ))}
                <option value={OTHER}>Other role…</option>
              </select>
            )}
            {selectedRole && <p className="field-help">{selectedRole.description}</p>}
            {useCustom && (
              <input
                id={rolesFailed ? "role" : "custom-role"}
                aria-label={rolesFailed ? undefined : "Other role"}
                className="input"
                placeholder="e.g. Machine Learning Researcher"
                maxLength={120}
                value={customRole}
                onChange={(e) => setCustomRole(e.target.value)}
              />
            )}
          </div>

          <div>
            {showPosting ? (
              <>
                <label htmlFor="posting" className="field-label">
                  Job posting <span className="font-normal text-muted">(optional)</span>
                </label>
                <p className="field-help">
                  Paste the description and requirements. We&apos;ll match against this posting instead of the general role profile.
                </p>
                <textarea
                  id="posting"
                  className="input min-h-48 font-doc"
                  value={posting}
                  maxLength={POSTING_LIMIT}
                  onChange={(e) => setPosting(e.target.value)}
                />
                <p className="mt-1 text-right text-xs text-muted">
                  {posting.length.toLocaleString()} / {POSTING_LIMIT.toLocaleString()}
                </p>
              </>
            ) : (
              <button type="button" className="text-left font-semibold text-pen underline underline-offset-2" onClick={() => setShowPosting(true)}>
                Match against a specific job posting instead
              </button>
            )}
          </div>

          {formError && (
            <p role="alert" className="rounded-md bg-redpen-wash px-3 py-2.5 text-sm font-medium text-redpen">
              {formError}
            </p>
          )}

          <div className="flex flex-col-reverse gap-3 border-t border-rule pt-5 sm:flex-row sm:items-center sm:justify-between">
            <p className="text-sm text-muted">
              Your file isn&apos;t stored. Results stay at a private link for 30 days.
            </p>
            <button type="submit" className="btn-primary">
              Analyze my résumé
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
