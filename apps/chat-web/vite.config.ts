/// <reference types="vitest/config" />
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Proxy de desenvolvimento: o navegador fala só com a origem da SPA; /api → Orquestrador
// (contracts/orchestrator-consumption.md). A chave, se existir, é injetada aqui, nunca no browser.
const orchestratorUrl = process.env.ORCHESTRATOR_URL ?? "http://localhost:8000";
const orchestratorKey = process.env.ORCHESTRATOR_API_KEY;

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: orchestratorUrl,
        changeOrigin: true,
        timeout: 65_000,
        proxyTimeout: 65_000,
        rewrite: (path) => path.replace(/^\/api/, ""),
        headers: orchestratorKey ? { "X-API-Key": orchestratorKey } : {},
      },
    },
  },
  build: { sourcemap: false, target: "es2022" },
  test: {
    environment: "jsdom",
    setupFiles: ["./tests/setup.ts"],
    include: ["tests/**/*.test.{ts,tsx}"],
    exclude: ["tests/e2e/**", "node_modules/**"],
    css: false,
    restoreMocks: true,
  },
});
