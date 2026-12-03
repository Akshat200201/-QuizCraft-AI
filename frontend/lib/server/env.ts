import "server-only";

/**
 * Server-only configuration. Values here are read at request time (not inlined at
 * build time), so one build can be pointed at any backend. Never put secrets in
 * `NEXT_PUBLIC_*` variables — those are bundled into browser code.
 */
export interface ServerEnv {
  backendInternalUrl: string;
  backendProxyTimeoutMs: number;
}

const DEFAULT_BACKEND_URL = "http://127.0.0.1:8000";
const DEFAULT_PROXY_TIMEOUT_MS = 120_000;

export function readServerEnv(source: Record<string, string | undefined> = process.env): ServerEnv {
  const rawUrl = source.BACKEND_INTERNAL_URL?.trim() || DEFAULT_BACKEND_URL;
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("BACKEND_INTERNAL_URL must be an absolute http(s) URL");
  }
  if (url.protocol !== "http:" && url.protocol !== "https:") {
    throw new Error("BACKEND_INTERNAL_URL must use http or https");
  }

  const rawTimeout = Number(source.BACKEND_PROXY_TIMEOUT_MS ?? DEFAULT_PROXY_TIMEOUT_MS);
  const timeout =
    Number.isFinite(rawTimeout) && rawTimeout > 0 ? rawTimeout : DEFAULT_PROXY_TIMEOUT_MS;

  return {
    backendInternalUrl: url.origin,
    backendProxyTimeoutMs: timeout,
  };
}
