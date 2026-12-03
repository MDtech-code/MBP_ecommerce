import fs from "node:fs";
import path from "node:path";
import process from "node:process";
import { fileURLToPath } from "node:url";

import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type ServerOptions } from "vite";

import { aliases } from "./config/aliases";

const __dirname: string = path.dirname(fileURLToPath(import.meta.url));
console.log(__dirname);

// In Docker, SSL certs are mounted at /app/certs; locally they live in the repo root.
const isDocker: boolean = fs.existsSync("/app/certs");
console.log("isDocker =", isDocker);
const certsDir: string = isDocker ? "/app/certs" : path.resolve(__dirname, "../certs");

const httpsConfig: ServerOptions["https"] = fs.existsSync(`${certsDir}/localhost-key.pem`)
  ? {
      key: fs.readFileSync(`${certsDir}/localhost-key.pem`),
      cert: fs.readFileSync(`${certsDir}/localhost.pem`),
    }
  : undefined;

export default defineConfig(({ mode }) => {
  const env = loadEnv(mode, process.cwd(), "");
  const apiTarget: string = env.VITE_API_ORIGIN || "https://localhost:8000";
  console.log("apiTarget =", apiTarget);

  return {
    plugins: [react(), tailwindcss()],
    resolve: { alias: aliases },

    // ── Dev Server ──────────────────────────────────────────────────────────
    server: {
      host: "0.0.0.0",
      port: 5173,
      hmr: { clientPort: 5173 },
      // Polling is required for reliable file-change detection inside Docker volumes.
      watch: { usePolling: true },
      https: httpsConfig,
      // Proxy backend routes to avoid CORS issues during local HTTPS development.
      proxy: {
        "/api": {
          target: apiTarget,
          changeOrigin: true,
          secure: true,
        },
        "/media": {
          target: apiTarget,
          changeOrigin: true,
          secure: true,
        },
        "/graphql": {
          target: apiTarget,
          changeOrigin: true,
          secure: true,
        },
      },
    },
  };
});
