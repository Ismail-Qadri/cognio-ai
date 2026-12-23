import type { NextConfig } from "next";

const API_URL = process.env.API_URL ?? "http://127.0.0.1:8000";

// A second wall behind components/markdown.tsx: even if an unsafe image got onto the page, the
// browser wouldn't load it. Other websites can't show ours inside a frame either.
const CONTENT_RULES = [
  "img-src 'self' data: blob: https://*.gstatic.com",
  "object-src 'none'",
  "base-uri 'self'",
  "form-action 'self'",
  "frame-ancestors 'none'",
].join("; ");

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  // The browser only talks to this website, which passes /api calls to the backend.
  // That keeps the login cookie on one site, so browsers don't block it.
  async rewrites() {
    return [{ source: "/api/:path*", destination: `${API_URL}/api/:path*` }];
  },
  // Google's sign-in button needs to see which site it is on, even over http during development.
  async headers() {
    return [
      {
        source: "/:path*",
        headers: [
          { key: "Referrer-Policy", value: "no-referrer-when-downgrade" },
          { key: "Content-Security-Policy", value: CONTENT_RULES },
        ],
      },
    ];
  },
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
};

export default nextConfig;
