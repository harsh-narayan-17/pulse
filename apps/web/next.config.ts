import type { NextConfig } from "next";

// Where the FastAPI backend lives. The browser never calls it directly: requests to
// /api/v1/* on the web origin are proxied, so session cookies stay first-party.
const apiUrl = (process.env.API_URL ?? "http://localhost:8000").replace(/\/$/, "");

const nextConfig: NextConfig = {
  cacheComponents: true,
  partialPrefetching: true,
  turbopack: {
    rules: {
      "*.css": {
        loaders: ["@tailwindcss/turbopack"],
        as: "*.css",
      },
    },
  },
  async rewrites() {
    return {
      beforeFiles: [{ source: "/api/v1/:path*", destination: `${apiUrl}/api/v1/:path*` }],
      afterFiles: [],
      fallback: [],
    };
  },
};

export default nextConfig;
