import { proxyToBackend } from "@/lib/server/backend-proxy";
import { readServerEnv } from "@/lib/server/env";

const API_PREFIX = "/api/v1";

async function handle(request: Request, ctx: RouteContext<"/api/v1/[...path]">): Promise<Response> {
  const { path } = await ctx.params;
  const env = readServerEnv();
  return proxyToBackend(request, path, {
    backendOrigin: env.backendInternalUrl,
    apiPrefix: API_PREFIX,
    timeoutMs: env.backendProxyTimeoutMs,
  });
}

export {
  handle as DELETE,
  handle as GET,
  handle as HEAD,
  handle as OPTIONS,
  handle as PATCH,
  handle as POST,
  handle as PUT,
};
