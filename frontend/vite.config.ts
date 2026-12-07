/// <reference types="vitest/config" />
import path from "node:path";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";

// The dev server proxies /api to the FastAPI app, so the browser sees one origin as in production
// (where FastAPI serves frontend/dist). Override the target with VITE_API_TARGET.
export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), "VITE_"), ...process.env };
  const target = env.VITE_API_TARGET ?? "http://localhost:8090";
  return {
    base: "/",
    plugins: [react(), tailwindcss()],
    resolve: { alias: { "@": path.resolve(import.meta.dirname, "src") } },
    server: { proxy: { "/api": { target, changeOrigin: true } } },
    preview: { proxy: { "/api": { target, changeOrigin: true } } },
    build: {
      // Vendor groups cache independently of app code. The chat stack (assistant-ui + AG-UI + markdown) is the
      // largest at ~1 MB (~290 kB gzipped).
      chunkSizeWarningLimit: 1100,
      rolldownOptions: {
        output: {
          codeSplitting: {
            groups: [
              { name: "react", test: /node_modules[\\/](react|react-dom|scheduler)[\\/]/, priority: 30 },
              { name: "charts", test: /node_modules[\\/](recharts|d3-[^\\/]+|victory-vendor|es-toolkit|@reduxjs|immer|reselect|redux)[\\/]/, priority: 20 },
              { name: "chat", test: /node_modules[\\/](@assistant-ui|@ag-ui|assistant-stream|assistant-cloud|rxjs|zod|remark-[^\\/]+|micromark[^\\/]*|mdast-[^\\/]+|unified|react-markdown|hast-[^\\/]+)[\\/]/, priority: 10 },
              { name: "vendor", test: /node_modules/, priority: 0 },
            ],
          },
        },
      },
    },
    test: { environment: "node", include: ["src/**/*.test.ts"] },
  };
});
