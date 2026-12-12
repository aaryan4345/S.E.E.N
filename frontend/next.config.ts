import type { NextConfig } from "next";

// Server-side only: where the FastAPI backend listens. Never exposed to the browser.
const backendUrl = process.env.BACKEND_URL ?? "http://127.0.0.1:8000";

const isDev = process.env.NODE_ENV === "development";

// No nonces: they would force every page to render dynamically (this app uses partial
// prerendering). The app loads no third-party scripts, styles, fonts or images, and the browser
// only talks to its own origin. HTTPS upgrades and HSTS are set by the hosting proxy.
const contentSecurityPolicy = [
  "default-src 'self'",
  `script-src 'self' 'unsafe-inline'${isDev ? " 'unsafe-eval'" : ""}`,
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' blob: data:",
  "font-src 'self'",
  `connect-src 'self'${isDev ? " ws: wss:" : ""}`,
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const securityHeaders = [
  { key: "Content-Security-Policy", value: contentSecurityPolicy },
  { key: "X-Content-Type-Options", value: "nosniff" },
  { key: "X-Frame-Options", value: "DENY" },
  { key: "Referrer-Policy", value: "no-referrer" },
  { key: "Permissions-Policy", value: "camera=(), microphone=(), geolocation=(), browsing-topics=()" },
  { key: "Cross-Origin-Opener-Policy", value: "same-origin" },
];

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
  // Sections merged into combined tabs (2026-12-12): old links and bookmarks land in the right
  // place. Temporary (307) so the layout can change again without browsers caching it forever.
  async redirects() {
    return [
      { source: "/chats/:chatId/stats", destination: "/chats/:chatId#statistics", permanent: false },
      ...["map", "group", "wrapped", "lore"].map((section) => ({
        source: `/chats/:chatId/${section}`,
        destination: `/chats/:chatId/story#${section}`,
        permanent: false,
      })),
    ];
  },
  async headers() {
    return [{ source: "/(.*)", headers: securityHeaders }];
  },
  // Same-origin proxy: the browser only ever calls /api/* on this app, so the session cookie is
  // first-party and no CORS is needed.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${backendUrl}/api/:path*` }];
  },
};

export default nextConfig;
