/**
 * Public API origin used by browser requests.
 *
 * Production builds on Cloudflare use the same-origin /api route, which the
 * Worker forwards to the OCI backend. Local Next/Vite development keeps the
 * local FastAPI default unless NEXT_PUBLIC_API_URL is explicitly configured.
 */
const configuredApiUrl = process.env.NEXT_PUBLIC_API_URL?.trim();

export const API_URL = (
  configuredApiUrl !== undefined
    ? configuredApiUrl
    : process.env.NODE_ENV === "production"
      ? ""
      : "http://localhost:8000"
).replace(/\/+api\/+$/, "").replace(/\/+api$/, "").replace(/\/$/, "");

export const API_DISPLAY_URL = API_URL || "Same origin (/api)";
