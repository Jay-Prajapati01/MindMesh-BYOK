import app from "vinext/server/fetch-handler";

type ExecutionContext = {
  waitUntil(promise: Promise<unknown>): void;
  passThroughOnException(): void;
};

type WorkerEnv = {
  API_ORIGIN?: string;
  [binding: string]: unknown;
};

const API_PATH = /^\/api(?:\/|$)/;

export default {
  async fetch(request: Request, env: WorkerEnv, ctx: ExecutionContext) {
    const incoming = new URL(request.url);

    if (!API_PATH.test(incoming.pathname)) {
      return app.fetch(request, env, ctx);
    }

    const configuredOrigin = env.API_ORIGIN?.trim();
    if (!configuredOrigin) {
      return Response.json(
        { detail: "The MindMesh API is not configured yet." },
        { status: 503, headers: { "Cache-Control": "no-store" } },
      );
    }

    let origin: URL;
    try {
      origin = new URL(configuredOrigin);
    } catch {
      return Response.json(
        { detail: "The MindMesh API origin is invalid." },
        { status: 503, headers: { "Cache-Control": "no-store" } },
      );
    }

    // Never forward browser credentials to a plaintext remote origin.
    const isLocalDevelopment =
      origin.protocol === "http:" &&
      (origin.hostname === "localhost" || origin.hostname === "127.0.0.1");
    if (origin.protocol !== "https:" && !isLocalDevelopment) {
      return Response.json(
        { detail: "The MindMesh API origin must use HTTPS." },
        { status: 503, headers: { "Cache-Control": "no-store" } },
      );
    }

    const target = new URL(incoming.pathname + incoming.search, origin);
    const headers = new Headers(request.headers);
    headers.delete("host");
    headers.delete("origin");
    headers.delete("referer");

    const upstreamRequest = new Request(target, request);
    const forwarded = new Request(upstreamRequest, { headers });
    try {
      return await fetch(forwarded);
    } catch {
      return Response.json(
        { detail: "The MindMesh API is currently unreachable." },
        { status: 502, headers: { "Cache-Control": "no-store" } },
      );
    }
  },
};
