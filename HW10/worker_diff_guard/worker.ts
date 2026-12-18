import { scoreDiff } from "./src/index.ts";

export default {
  async fetch(request: Request): Promise<Response> {
    if (request.method !== "POST") {
      return new Response(JSON.stringify({ error: "POST / with { lines: string[] }" }), {
        status: 405,
        headers: { "content-type": "application/json; charset=utf-8" },
      });
    }
    const body = (await request.json()) as { lines?: string[] };
    const report = scoreDiff(Array.isArray(body.lines) ? body.lines : []);
    return new Response(JSON.stringify(report), {
      headers: { "content-type": "application/json; charset=utf-8" },
    });
  },
};