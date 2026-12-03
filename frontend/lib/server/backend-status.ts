import "server-only";

import { readServerEnv } from "@/lib/server/env";

export type ServiceState = "ok" | "unavailable";

export interface BackendStatus {
  api: ServiceState;
  database: ServiceState;
}

export function parseReadiness(httpOk: boolean, body: unknown): BackendStatus {
  const checks =
    typeof body === "object" && body !== null && "checks" in body
      ? (body as { checks?: Record<string, unknown> }).checks
      : undefined;
  return {
    api: "ok",
    database: httpOk && checks?.database === "ok" ? "ok" : "unavailable",
  };
}

/** Server-side readiness check used by the foundation status page. */
export async function getBackendStatus(): Promise<BackendStatus> {
  const { backendInternalUrl } = readServerEnv();
  try {
    const response = await fetch(`${backendInternalUrl}/health/ready`, {
      cache: "no-store",
      signal: AbortSignal.timeout(4_000),
    });
    return parseReadiness(response.ok, await response.json().catch(() => null));
  } catch {
    return { api: "unavailable", database: "unavailable" };
  }
}
