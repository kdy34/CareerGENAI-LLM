import type { Analysis, AnalysisCreated, Role } from "./types";

// Same origin in every environment: Vercel routes /api/v1 to the backend service.
const BASE = "/api/v1";

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
    readonly code: string,
    readonly requestId?: string,
  ) {
    super(message);
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = (await res.json()) as { detail?: string; code?: string; request_id?: string };
    return new ApiError(
      body.detail ?? `Request failed (${res.status}).`,
      res.status,
      body.code ?? "error",
      body.request_id,
    );
  } catch {
    const message =
      res.status === 413
        ? "The file is too large. Upload a file under 4 MB."
        : res.status >= 500
          ? "The server had a problem. Please try again in a minute."
          : `Request failed (${res.status}).`;
    return new ApiError(message, res.status, "error");
  }
}

export async function listRoles(signal?: AbortSignal): Promise<Role[]> {
  const res = await fetch(`${BASE}/roles`, { signal });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as Role[];
}

export async function createAnalysis(input: {
  file: File;
  targetRole: string;
  jobPosting?: string;
}): Promise<AnalysisCreated> {
  const form = new FormData();
  form.append("file", input.file);
  form.append("target_role", input.targetRole);
  if (input.jobPosting?.trim()) form.append("job_posting", input.jobPosting.trim());
  let res: Response;
  try {
    res = await fetch(`${BASE}/analyses`, { method: "POST", body: form });
  } catch {
    throw new ApiError("Couldn't reach the server. Check your connection and try again.", 0, "network");
  }
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as AnalysisCreated;
}

export async function getAnalysis(id: string, signal?: AbortSignal): Promise<Analysis> {
  const res = await fetch(`${BASE}/analyses/${encodeURIComponent(id)}`, { signal, cache: "no-store" });
  if (!res.ok) throw await parseError(res);
  return (await res.json()) as Analysis;
}

export async function deleteAnalysis(id: string, token: string): Promise<void> {
  const res = await fetch(`${BASE}/analyses/${encodeURIComponent(id)}`, {
    method: "DELETE",
    headers: { "X-Delete-Token": token },
  });
  if (!res.ok && res.status !== 404) throw await parseError(res);
}

export function reportUrl(id: string): string {
  return `${BASE}/analyses/${encodeURIComponent(id)}/report.pdf`;
}
