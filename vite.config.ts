import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The console is served by the Python process from dist/; the dev server is for
// front-end work only and stays on loopback, matching the run-time binding rule.
export default defineConfig({
  plugins: [react()],
  worker: { format: "es" },
  server: {
    host: "127.0.0.1",
    port: 5173,
    strictPort: true,
    proxy: {
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
      "/api": "http://127.0.0.1:8000",
      "/mumbai.pmtiles": "http://127.0.0.1:8000",
    },
  },
  preview: { host: "127.0.0.1", port: 4173, strictPort: true },
  build: {
    outDir: "dist",
    assetsInlineLimit: 0,
    rollupOptions: { input: { console: "index.html", article: "case-study/index.html" } },
  },
});
