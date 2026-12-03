// @vitest-environment node
import { describe, expect, it } from "vitest";

import { parseReadiness } from "@/lib/server/backend-status";
import { readServerEnv } from "@/lib/server/env";

describe("readServerEnv", () => {
  it("defaults to localhost backend", () => {
    expect(readServerEnv({})).toEqual({
      backendInternalUrl: "http://127.0.0.1:8000",
      backendProxyTimeoutMs: 120_000,
    });
  });

  it("normalises to origin and accepts custom timeout", () => {
    const env = readServerEnv({
      BACKEND_INTERNAL_URL: "http://api.internal:9000/ignored/path",
      BACKEND_PROXY_TIMEOUT_MS: "5000",
    });
    expect(env).toEqual({
      backendInternalUrl: "http://api.internal:9000",
      backendProxyTimeoutMs: 5000,
    });
  });

  it("rejects non-http URLs", () => {
    expect(() => readServerEnv({ BACKEND_INTERNAL_URL: "file:///etc/passwd" })).toThrow();
    expect(() => readServerEnv({ BACKEND_INTERNAL_URL: "not a url" })).toThrow();
  });
});

describe("parseReadiness", () => {
  it("reports database ok only when backend says so", () => {
    expect(parseReadiness(true, { checks: { database: "ok" } })).toEqual({
      api: "ok",
      database: "ok",
    });
    expect(parseReadiness(false, { checks: { database: "unavailable" } })).toEqual({
      api: "ok",
      database: "unavailable",
    });
    expect(parseReadiness(true, null)).toEqual({ api: "ok", database: "unavailable" });
  });
});
