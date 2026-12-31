import type { NextConfig } from "next";

// Deployed as a static site on GitHub Pages. For a project site the app lives under
// /<repo-name>; the deploy workflow passes that in as NEXT_PUBLIC_BASE_PATH.
const basePath = process.env.NEXT_PUBLIC_BASE_PATH || undefined;

const nextConfig: NextConfig = {
  output: "export",
  basePath,
  // GitHub Pages serves /albums/x/index.html reliably; extensionless .html files less so.
  trailingSlash: true,
  images: {
    // No image server on GitHub Pages. Covers are already small (cropped by scripts/crop_covers.py).
    unoptimized: true,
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
