import "server-only";

/**
 * Same-origin proxy from the Next.js app to the FastAPI backend.
 *
 * The browser only ever talks to this origin (`/api/v1/*`), which keeps auth
 * cookies first-party and avoids CORS in every deployment topology. The target
 * is read at runtime, so container images stay environment-agnostic.
 */

/** Request headers forwarded upstream; everything else (incl. hop-by-hop) is dropped. */
const FORWARDED_REQUEST_HEADERS = [
  "accept",
  "accept-language",
  "content-type",
  "content-length",
  "cookie",
  "idempotency-key",
  "x-csrf-token",
  "x-request-id",
  "user-agent",
] as const;

/** Response headers that must not be copied back verbatim. */
const HOP_BY_HOP_RESPONSE_HEADERS = new Set([
  "connection",
  "keep-alive",
  "transfer-encoding",
  "upgrade",
  "proxy-authenticate",
  "proxy-authorization",
  "te",
  "trailer",
  // fetch() already decoded the body; the original encoding/length no longer apply.
  "content-encoding",
  "content-length",
]);

const SAFE_PATH_SEGMENT = /^[A-Za-z0-9._~-]+$/;

export function buildUpstreamUrl(
  backendOrigin: string,
  apiPrefix: string,
  pathSegments: readonly string[],
  search: string,
): URL | null {
  // Reject traversal or encoded separators before they reach the backend.
  for (const segment of pathSegments) {
    if (!SAFE_PATH_SEGMENT.test(segment) || segment === "." || segment === "..") {
      return null;
    }
  }
  const url = new URL(`${apiPrefix}/${pathSegments.join("/")}`, backendOrigin);
  url.search = search;
  return url;
}

export function buildUpstreamHeaders(incoming: Headers, clientIp: string | null): Headers {
  const headers = new Headers();
  for (const name of FORWARDED_REQUEST_HEADERS) {
    const value = incoming.get(name);
    if (value !== null) headers.set(name, value);
  }
  if (clientIp) headers.set("x-forwarded-for", clientIp);
  return headers;
}

export function buildDownstreamHeaders(upstream: Headers): Headers {
  const headers = new Headers();
  upstream.forEach((value, name) => {
    if (
      !HOP_BY_HOP_RESPONSE_HEADERS.has(name.toLowerCase()) &&
      name.toLowerCase() !== "set-cookie"
    ) {
      headers.set(name, value);
    }
  });
  // Multiple Set-Cookie headers must be preserved individually.
  for (const cookie of upstream.getSetCookie()) {
    headers.append("set-cookie", cookie);
  }
  return headers;
}

export function proxyErrorResponse(
  status: 502 | 504 | 404,
  code: string,
  message: string,
): Response {
  return Response.json({ error: { code, message, request_id: null, details: null } }, { status });
}

export interface ProxyOptions {
  backendOrigin: string;
  apiPrefix: string;
  timeoutMs: number;
  fetchImpl?: typeof fetch;
}

export async function proxyToBackend(
  request: Request,
  pathSegments: readonly string[],
  options: ProxyOptions,
): Promise<Response> {
  const incomingUrl = new URL(request.url);
  const target = buildUpstreamUrl(
    options.backendOrigin,
    options.apiPrefix,
    pathSegments,
    incomingUrl.search,
  );
  if (!target) {
    return proxyErrorResponse(404, "not_found", "The requested resource was not found.");
  }

  const clientIp = request.headers.get("x-forwarded-for")?.split(",")[0]?.trim() ?? null;
  const hasBody = !["GET", "HEAD"].includes(request.method);
  const fetchImpl = options.fetchImpl ?? fetch;

  try {
    const upstream = await fetchImpl(target, {
      method: request.method,
      headers: buildUpstreamHeaders(request.headers, clientIp),
      body: hasBody ? request.body : undefined,
      redirect: "manual",
      cache: "no-store",
      signal: AbortSignal.timeout(options.timeoutMs),
      // Required by Node's fetch when streaming a request body.
      ...(hasBody ? { duplex: "half" } : {}),
    } as RequestInit);

    return new Response(upstream.body, {
      status: upstream.status,
      statusText: upstream.statusText,
      headers: buildDownstreamHeaders(upstream.headers),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "TimeoutError") {
      return proxyErrorResponse(504, "upstream_timeout", "The server took too long to respond.");
    }
    // Do not echo internal hostnames or error details to the browser.
    console.error("backend_proxy_error", { name: (error as Error)?.name });
    return proxyErrorResponse(
      502,
      "upstream_unavailable",
      "The service is temporarily unavailable.",
    );
  }
}
