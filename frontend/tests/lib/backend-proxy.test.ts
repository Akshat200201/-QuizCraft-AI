// @vitest-environment node
import { describe, expect, it, vi } from "vitest";

import {
  buildDownstreamHeaders,
  buildUpstreamHeaders,
  buildUpstreamUrl,
  proxyToBackend,
} from "@/lib/server/backend-proxy";

const OPTIONS = { backendOrigin: "http://backend:8000", apiPrefix: "/api/v1", timeoutMs: 1000 };

describe("buildUpstreamUrl", () => {
  it("joins prefix, segments and query", () => {
    const url = buildUpstreamUrl("http://backend:8000", "/api/v1", ["quizzes", "abc"], "?page=2");
    expect(url?.toString()).toBe("http://backend:8000/api/v1/quizzes/abc?page=2");
  });

  it.each([[".."], ["."], ["a/b"], ["a%2Fb"], [""]])("rejects unsafe segment %j", (segment) => {
    expect(buildUpstreamUrl("http://backend:8000", "/api/v1", [segment], "")).toBeNull();
  });
});

describe("header filtering", () => {
  it("forwards only allow-listed request headers", () => {
    const incoming = new Headers({
      cookie: "session=1",
      "x-csrf-token": "t",
      host: "evil.example",
      connection: "keep-alive",
      authorization: "Bearer should-not-forward",
    });
    const out = buildUpstreamHeaders(incoming, "203.0.113.7");
    expect(out.get("cookie")).toBe("session=1");
    expect(out.get("x-csrf-token")).toBe("t");
    expect(out.get("x-forwarded-for")).toBe("203.0.113.7");
    expect(out.has("host")).toBe(false);
    expect(out.has("connection")).toBe(false);
    expect(out.has("authorization")).toBe(false);
  });

  it("preserves multiple set-cookie headers and drops hop-by-hop headers", () => {
    const upstream = new Headers();
    upstream.append("set-cookie", "a=1; HttpOnly");
    upstream.append("set-cookie", "b=2; HttpOnly");
    upstream.set("transfer-encoding", "chunked");
    upstream.set("x-request-id", "abc");
    const out = buildDownstreamHeaders(upstream);
    expect(out.getSetCookie()).toEqual(["a=1; HttpOnly", "b=2; HttpOnly"]);
    expect(out.has("transfer-encoding")).toBe(false);
    expect(out.get("x-request-id")).toBe("abc");
  });
});

describe("proxyToBackend", () => {
  it("relays upstream status and body", async () => {
    const fetchImpl = vi.fn(async () =>
      Response.json({ name: "QuizCraft AI API" }, { status: 200 }),
    );
    const res = await proxyToBackend(new Request("http://web/api/v1/meta"), ["meta"], {
      ...OPTIONS,
      fetchImpl,
    });
    expect(res.status).toBe(200);
    expect(await res.json()).toEqual({ name: "QuizCraft AI API" });
    expect(fetchImpl).toHaveBeenCalledWith(
      new URL("http://backend:8000/api/v1/meta"),
      expect.objectContaining({ method: "GET", redirect: "manual" }),
    );
  });

  it("returns a safe 502 without leaking internal details when backend is down", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new TypeError("connect ECONNREFUSED 10.0.0.5:8000");
    });
    vi.spyOn(console, "error").mockImplementation(() => {});
    const res = await proxyToBackend(new Request("http://web/api/v1/meta"), ["meta"], {
      ...OPTIONS,
      fetchImpl,
    });
    expect(res.status).toBe(502);
    const text = await res.text();
    expect(text).toContain("upstream_unavailable");
    expect(text).not.toContain("10.0.0.5");
  });

  it("maps timeouts to 504", async () => {
    const fetchImpl = vi.fn(async () => {
      throw new DOMException("timed out", "TimeoutError");
    });
    const res = await proxyToBackend(new Request("http://web/api/v1/meta"), ["meta"], {
      ...OPTIONS,
      fetchImpl,
    });
    expect(res.status).toBe(504);
  });

  it("returns 404 for traversal attempts without calling the backend", async () => {
    const fetchImpl = vi.fn();
    const res = await proxyToBackend(new Request("http://web/api/v1/x"), ["..", "health"], {
      ...OPTIONS,
      fetchImpl,
    });
    expect(res.status).toBe(404);
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});
