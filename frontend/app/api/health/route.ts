import { connection } from "next/server";

/** Frontend liveness probe. Evaluated per request, never prerendered. */
export async function GET(): Promise<Response> {
  await connection();
  return Response.json({ status: "ok" }, { headers: { "cache-control": "no-store" } });
}
