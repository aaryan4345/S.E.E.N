import type { NextConfig } from "next";

// Server-side only: where the FastAPI backend listens. Never exposed to the browser.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  poweredByHeader: false,
  experimental: {
    // Requests through the /api rewrite are buffered up to this size (default 10 MB). Keep it above
    // the backend's MAX_UPLOAD_MB (50 MB) so chat uploads reach the backend, which enforces the
    // real limit and returns a clear 413.
    proxyClientMaxBodySize: "64mb",
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  // Same-origin proxy: the browser only ever calls /api/* on this app, so the session cookie is
  // first-party and no CORS is needed.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
