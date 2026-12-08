/// <reference types="vitest/config" />
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Build goes straight into the Python package, which serves it at "/" (ADR-0007).
export default defineConfig({
  plugins: [react()],
  base: "/",
  build: {
    outDir: "../pipeorc/server/static",
    emptyOutDir: true,
    assetsDir: "assets",
    sourcemap: false,
    // o Monaco (DoR-1 da Sprint 3) é um pedaço só de ~2,9 MB, baixado apenas quando o editor de
    // código do construtor abre; os demais pedaços continuam bem abaixo disso
    chunkSizeWarningLimit: 3000,
  },
  server: {
    port: 5173,
    strictPort: false,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:7421",
        changeOrigin: false,
      },
    },
  },
  test: {
    environment: "jsdom",
    include: ["tests/**/*.test.ts", "tests/**/*.test.tsx"],
    globals: false,
  },
});
