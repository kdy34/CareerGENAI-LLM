// Delete tokens live only in the browser that created the analysis.
// localStorage can be unavailable (private mode, blocked storage), so every call is guarded.

const PREFIX = "careergenai:delete-token:";

export function saveDeleteToken(id: string, token: string): void {
  try {
    window.localStorage.setItem(PREFIX + id, token);
  } catch {
    /* storage unavailable: the analysis still expires automatically */
  }
}

export function readDeleteToken(id: string): string | null {
  try {
    return window.localStorage.getItem(PREFIX + id);
  } catch {
    return null;
  }
}

export function forgetDeleteToken(id: string): void {
  try {
    window.localStorage.removeItem(PREFIX + id);
  } catch {
    /* ignore */
  }
}
