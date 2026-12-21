import { readFileSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { defineConfig, type Plugin } from "vite";
import react from "@vitejs/plugin-react";

/** Pone un identificador distinto en cada build dentro del service worker, para que renueve sus copias. */
function serviceWorkerVersion(): Plugin {
  let outDir = "dist";
  return {
    name: "service-worker-version",
    apply: "build",
    configResolved(config) {
      outDir = config.build.outDir;
    },
    closeBundle() {
      const file = join(outDir, "sw.js");
      writeFileSync(file, readFileSync(file, "utf8").replace('"__BUILD_ID__"', `"${Date.now().toString(36)}"`));
    },
  };
}

// En desarrollo, /api se redirige al backend (por defecto http://localhost:8000).
export default defineConfig({
  plugins: [react(), serviceWorkerVersion()],
  build: { chunkSizeWarningLimit: 1200 },
  server: {
    port: 5173,
    proxy: {
      "/api": process.env.VITE_API_PROXY ?? "http://localhost:8000",
    },
  },
});
