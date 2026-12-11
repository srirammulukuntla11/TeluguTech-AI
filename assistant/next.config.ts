import path from "node:path";
import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  // Trace from the repository root so serverless functions on Vercel can bundle
  // ../datasets/improved/telugu_eng_cs_tutorials.jsonl without duplicating it
  // or exposing it under public/.
  outputFileTracingRoot: path.join(__dirname, ".."),
  outputFileTracingIncludes: {
    "/api/chat": ["../datasets/improved/telugu_eng_cs_tutorials.jsonl"],
    "/api/health": ["../datasets/improved/telugu_eng_cs_tutorials.jsonl"],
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
