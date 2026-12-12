export type Row = Record<string, any>;

export class ApiError extends Error {
  constructor(message: string, public status: number, public fields: Record<string, string> = {}) {
    super(message);
  }
}

// The access token lives in memory only; the refresh token is an HttpOnly cookie.
let access = "";
let refreshing: Promise<Row | null> | null = null;
let onSignedOut = () => {};

export const setAccess = (token: string) => { access = token; };
export const whenSignedOut = (fn: () => void) => { onSignedOut = fn; };

export function refreshSession(): Promise<Row | null> {
  refreshing ??= fetch("/api/auth/refresh/", { method: "POST" })
    .then(async (r) => {
      if (r.status === 401) return null;
      if (!r.ok) throw new ApiError("The server is not responding. Try again shortly.", r.status);
      const data = await r.json();
      access = data.access;
      return data.user as Row;
    })
    .finally(() => { refreshing = null; });
  return refreshing;
}

const flat = (v: any): string =>
  Array.isArray(v) ? v.map(flat).filter(Boolean).join(" ") : v && typeof v === "object" ? Object.values(v).map(flat).join(" ") : String(v ?? "");

async function send(path: string, method: string, body?: unknown, retry = true): Promise<Response> {
  const form = body instanceof FormData;
  let r: Response;
  try {
    r = await fetch(`/api/${path}`, {
      method,
      headers: {
        ...(access && { Authorization: `Bearer ${access}` }),
        ...(body !== undefined && !form && { "Content-Type": "application/json" }),
      },
      body: form ? body : body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError("Could not reach the server. Check your connection.", 0);
  }
  if (r.status === 401 && retry && !/^auth\/(login|register|logout)/.test(path)) {
    if (await refreshSession()) return send(path, method, body, false);
    onSignedOut();
  }
  if (!r.ok) {
    const data = await r.json().catch(() => null);
    if (!data || typeof data !== "object") throw new ApiError("Something went wrong on the server.", r.status);
    const fields: Record<string, string> = {};
    for (const [k, v] of Object.entries(data)) if (k !== "detail") fields[k] = flat(v);
    throw new ApiError(data.detail ? flat(data.detail) : Object.values(fields).join(" "), r.status, fields);
  }
  return r;
}

export async function api<T = any>(path: string, method = "GET", body?: unknown): Promise<T> {
  const r = await send(path, method, body);
  return (r.status === 204 ? null : await r.json()) as T;
}

export async function download(path: string, fallback: string) {
  const r = await send(path, "GET");
  const name = /filename="([^"]+)"/.exec(r.headers.get("Content-Disposition") ?? "")?.[1] ?? fallback;
  const url = URL.createObjectURL(await r.blob());
  const a = Object.assign(document.createElement("a"), { href: url, download: name });
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 10_000);
}
