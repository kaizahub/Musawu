export interface Env {
  DB: D1Database;
  FILES: R2Bucket;
  CACHE: KVNamespace;
  APP_ENV: string;
  ALLOWED_ORIGINS: string;
}

function json(data: unknown, status = 200, origin?: string): Response {
  const headers = new Headers({
    "content-type": "application/json; charset=utf-8",
    "cache-control": "no-store",
    "x-content-type-options": "nosniff",
    "referrer-policy": "same-origin",
    "x-frame-options": "DENY",
    "content-security-policy": "default-src 'none'; frame-ancestors 'none'",
    "permissions-policy": "camera=(), microphone=(), geolocation=()",
  });
  if (origin) {
    headers.set("access-control-allow-origin", origin);
    headers.set("vary", "Origin");
    headers.set("access-control-allow-credentials", "true");
    headers.set("access-control-allow-headers", "content-type, x-csrf-token");
    headers.set("access-control-allow-methods", "GET, POST, OPTIONS");
  }
  return new Response(JSON.stringify(data), { status, headers });
}

function allowedOrigin(request: Request, env: Env): string | undefined {
  const origin = request.headers.get("Origin");
  if (!origin) return undefined;
  const allowed = env.ALLOWED_ORIGINS.split(",").map((value) => value.trim()).filter(Boolean);
  return allowed.includes(origin) ? origin : undefined;
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const origin = request.headers.get("Origin");
    const approvedOrigin = allowedOrigin(request, env);

    if (request.method === "OPTIONS") {
      if (origin && !approvedOrigin) return json({ error: "origin_not_allowed" }, 403);
      return new Response(null, {
        status: 204,
        headers: approvedOrigin ? {
          "access-control-allow-origin": approvedOrigin,
          "access-control-allow-credentials": "true",
          "access-control-allow-headers": "content-type, x-csrf-token",
          "access-control-allow-methods": "GET, POST, OPTIONS",
          "access-control-max-age": "600",
          "vary": "Origin",
        } : {},
      });
    }

    if (origin && !approvedOrigin) return json({ error: "origin_not_allowed" }, 403, undefined);

    if (url.pathname === "/api/health" && request.method === "GET") {
      return json({
        service: "musawu-api",
        status: "ok",
        environment: env.APP_ENV || "unset",
        timestamp: new Date().toISOString(),
      }, 200, approvedOrigin);
    }

    if (url.pathname === "/api/ready" && request.method === "GET") {
      try {
        await env.DB.prepare("SELECT 1 AS ready").first();
        return json({ service: "musawu-api", status: "ready", database: "connected" }, 200, approvedOrigin);
      } catch {
        return json({ service: "musawu-api", status: "not_ready", database: "unavailable" }, 503, approvedOrigin);
      }
    }

    return json({ error: "not_found", message: "The requested API route does not exist." }, 404, approvedOrigin);
  },
};
