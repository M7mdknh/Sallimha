import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const api = process.env.SALLIMHA_API_ORIGIN ?? "http://127.0.0.1:8100";
const proxy = Object.fromEntries(
  ["/api", "/healthz", "/readyz", "/webhooks"].map((path) => [path, { target: api, changeOrigin: false }]),
);

// Same-origin console: the dev/preview server proxies API paths to Django.
// Development tools (src/dev/tools.d.ts) are compiled in for the dev server and for VITE_SALLIMHA_DEV_TOOLS=1 builds
// only; a production build (the image) leaves them out.
export default defineConfig(({ command }) => ({
  plugins: [react()],
  define: { __SALLIMHA_DEV_TOOLS__: command === "serve" || process.env.VITE_SALLIMHA_DEV_TOOLS === "1" },
  server: { host: "127.0.0.1", proxy },
  preview: { host: "127.0.0.1", proxy },
}));
